#!/usr/bin/env python
"""C6 — ``docs/*.csv`` fayllarını SQLite bazasına idxal edir.

Standart rejim::

    python seed.py

- Bazanı və ilkin məlumatları yaradır (əgər yoxdursa).
- Mövcud məlumatları silmir, ``DROP TABLE`` etmir.
- Təkrar idxalda dublikat yaratmır (yalnız çatışmayan sətirləri əlavə edir).
- Mövcud istifadəçilərin parol hash-lərini dəyişdirmir.
- Açıq parolları konsola, fayla və ya Git-ə yazmır.

Tam sıfırlama yalnız açıq təsdiqlə::

    python seed.py --reset

Reset-dən əvvəl mövcud baza ``instance/backups/`` qovluğuna kopyalanır.

Mühit dəyişənləri:
    ``SEED_PASSWORD`` — yalnız **yeni** yaradılan istifadəçilər üçün parol.
    Verilməzsə, yeni istifadəçilər üçün təhlükəsiz təsadüfi parol yaradılır
    və yalnız hash-i bazada saxlanılır.
    ``ZAVOD_DB`` — baza faylının yolunu dəyişir (test/müvəqqəti baza üçün).
"""

from __future__ import annotations

import argparse
import csv
import os
import secrets
import shutil
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from werkzeug.security import check_password_hash, generate_password_hash

from app.models import (
    DB_YOLU,
    TABLES,
    VIEW_ADI,
    connect,
    create_schema,
    drop_schema,
    schema_objects,
)

KÖK = Path(__file__).resolve().parent
DOCS = KÖK / "docs"

# Köhnə seed versiyasının açıq parol faylının markeri. Yalnız bu imzaya
# uyğun fayl silinir; istifadəçinin başqa faylına toxunulmur.
LEGACY_MARKER = "# C6 seed — lokal test parolları."
LEGACY_FORMAT = "# Format: login:parol"
LEGACY_FILES = ("seed_parollar.txt", ".seed_parollar.tmp")

RESET_PROMPT = 'Davam etmək üçün "RESET" yazın: '

# Cədvəl adı -> (CSV faylı, gözlənilən başlıq).
CSV_CONFIG: dict[str, tuple[str, list[str]]] = {
    "vezifeler": (
        "03_vezifeler.csv",
        ["kod", "ad", "tabedir", "novbeli", "vezifeler", "platforma_rolu"],
    ),
    "zones": (
        "01_zonalar.csv",
        [
            "kod",
            "ad",
            "sahe_m2",
            "funksiya",
            "daxil_olan",
            "cixan",
            "gigiyena_sinfi",
            "allergen",
            "post_var",
        ],
    ),
    "spare_parts": (
        "12_ehtiyat_hisseler.csv",
        ["kod", "ad", "kateqoriya", "atributlar", "vahid", "min_qaliq", "max_qaliq", "ref", "sebeb"],
    ),
    "equipment": (
        "05_qurgular.csv",
        ["tag", "ad", "zona_kodu", "tip", "funksiya", "kritiklik", "menbe"],
    ),
    "components": (
        "11_komponentler.csv",
        ["tag", "qurgu_tag", "kateqoriya", "ad", "atributlar", "ehtiyat_hisse_kodu", "menbe"],
    ),
    "fault_types": (
        "14_nasazliqlar.csv",
        ["kod", "kateqoriya", "ad", "elamet", "kime_oturulur", "menbe"],
    ),
    "posts": (
        "06_postlar.csv",
        ["kod", "ad", "zonalar", "qurgular", "yer", "novbede_nefer", "vezife_kodu", "sebeb"],
    ),
    "checklist": (
        "07_ceklist.csv",
        ["post_kodu", "sira", "bend", "cavab_tipi", "vahid"],
    ),
    "users": (
        "13_istifadeciler.csv",
        ["login", "ad", "vezife_kodu", "briqada"],
    ),
    "selahiyyet": (
        "09_selahiyyet.csv",
        ["rol", "novbe", "nasazliq", "is_jurnali", "anbar", "struktur", "istifadeciler"],
    ),
    "stock_moves": (
        "15_qaliqlar.csv",
        ["ehtiyat_hisse_kodu", "miqdar"],
    ),
}

REFERENCE_TABLES = frozenset(CSV_CONFIG)
RUNTIME_TABLES = tuple(t for t in TABLES if t not in REFERENCE_TABLES)

# Sxem uyğunluğunu yoxlamaq üçün bütün sütunlar (B5/T5 daxil).
REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "users": ("id", "login", "ad", "parol_hash", "vezife_kodu", "briqada", "active"),
    "zones": (
        "kod", "ad", "sahe_m2", "funksiya", "daxil_olan", "cixan",
        "gigiyena_sinfi", "allergen", "post_var",
    ),
    "posts": (
        "kod", "ad", "zonalar", "qurgular", "yer", "novbede_nefer",
        "vezife_kodu", "sebeb",
    ),
    "checklist": ("id", "post_kodu", "sira", "bend", "cavab_tipi", "vahid"),
    "equipment": ("tag", "ad", "zona_kodu", "tip", "funksiya", "kritiklik", "menbe"),
    "components": (
        "tag", "qurgu_tag", "kateqoriya", "ad", "atributlar",
        "ehtiyat_hisse_kodu", "menbe",
    ),
    "spare_parts": (
        "kod", "ad", "kateqoriya", "atributlar", "vahid",
        "min_qaliq", "max_qaliq", "ref", "sebeb",
    ),
    "stock_moves": (
        "id", "ehtiyat_hisse_kodu", "miqdar", "nov", "nasazliq_id",
        "user_id", "vaxt", "qeyd",
    ),
    "shifts": ("id", "briqada", "novbe_reisi_id", "baslama", "bitme", "status"),
    "shift_checks": (
        "id", "shift_id", "user_id", "post_kodu", "bend_id", "cavab",
        "qeyd", "vaxt", "tedbir", "nasazliq_id", "reis_qeyd",
    ),
    "handovers": (
        "id", "shift_id", "veren_id", "qebul_eden_id", "son_mehsul", "qeyd", "vaxt",
    ),
    "fault_types": ("kod", "kateqoriya", "ad", "elamet", "kime_oturulur", "menbe"),
    "faults": (
        "id", "komponent_tag", "qurgu_tag", "nov_kodu", "tesvir", "acan_id",
        "texnik_id", "status", "dayanma", "dayanma_deq", "sebeb", "gorulen_is",
        "acilma", "baglanma",
    ),
    "work_logs": (
        "id", "shift_id", "user_id", "qurgu_tag", "is", "baslama", "bitme",
        "qeyd", "status", "evvelki_id",
    ),
    "vezifeler": ("kod", "ad", "tabedir", "novbeli", "vezifeler", "platforma_rolu"),
    "selahiyyet": (
        "rol", "novbe", "nasazliq", "is_jurnali", "anbar", "struktur", "istifadeciler",
    ),
    "handover_production": ("id", "handover_id", "mehsul", "miqdar_kq"),
    "handover_stops": ("id", "handover_id", "sebeb", "baslama", "bitme"),
}


class ResetNotConfirmed(RuntimeError):
    """Reset açıq şəkildə təsdiqlənmədikdə qaldırılır."""


@dataclass(frozen=True)
class SeedResult:
    db_path: Path
    reset: bool
    backup: Path | None
    new_users: int
    removed_legacy_files: tuple[str, ...]
    counts: dict[str, int]
    runtime_counts: dict[str, int]


# --------------------------------------------------------------------------- #
# CSV oxuma
# --------------------------------------------------------------------------- #

def clean(value: str | None) -> str | None:
    """Boş sətri NULL-a çevirir, mətni olduğu kimi saxlayır."""
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def as_int(value: str | None, field: str) -> int | None:
    text = clean(value)
    if text is None:
        return None
    try:
        return int(text)
    except ValueError as exc:
        raise ValueError(f"{field}: tam ədəd deyil: {text!r}") from exc


def as_float(value: str | None, field: str) -> float | None:
    text = clean(value)
    if text is None:
        return None
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"{field}: ədəd deyil: {text!r}") from exc


def read_csv(file_name: str, expected_header: list[str]) -> list[dict[str, str | None]]:
    """CSV-ni UTF-8 (BOM daxil) və ya cp1254 ilə oxuyur.

    - ``#`` ilə başlayan şərh sətirləri və boş sətirlər atlanır.
    - Ayırıcı başlıqdan müəyyən edilir: ``;`` və ya ``,``.
    - Başlıq gözlənilən sütunlarla eyni olmalıdır.
    """
    path = DOCS / file_name
    raw = path.read_bytes()
    text: str | None = None
    used_encoding = ""
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            text = raw.decode(encoding)
            used_encoding = encoding
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise UnicodeDecodeError(
            "unknown",
            raw[:40],
            0,
            min(len(raw), 40),
            f"{file_name}: UTF-8 və cp1254 ilə oxunmadı",
        )

    lines = [
        line
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not lines:
        raise ValueError(f"{file_name}: başlıq sətri yoxdur")

    header_line = lines[0]
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","

    reader = csv.DictReader(lines, delimiter=delimiter)
    header = reader.fieldnames or []
    if header != expected_header:
        raise ValueError(
            f"{file_name}: başlıq uyğun deyil.\n"
            f"  gözlənilən: {expected_header}\n"
            f"  tapılan:    {header}\n"
            f"  kodlaşdırma: {used_encoding}, ayırıcı: {delimiter!r}"
        )

    rows: list[dict[str, str | None]] = []
    for row in reader:
        if None in row:
            raise ValueError(f"{file_name}: sətirdə artıq sütun var: {row[None]!r}")
        rows.append(row)

    if not rows:
        raise ValueError(f"{file_name}: məlumat sətri yoxdur")

    return rows


# --------------------------------------------------------------------------- #
# Parol faylı / backup / sxem yoxlaması
# --------------------------------------------------------------------------- #

def _is_seed_created_password_file(path: Path) -> bool:
    """Yalnız köhnə seed-in yaratdığı açıq parol faylını tanıyır."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return False
    if len(lines) < 2:
        return False
    return lines[0].startswith(LEGACY_MARKER) and lines[1].strip() == LEGACY_FORMAT


def remove_legacy_password_files(directory: Path) -> tuple[str, ...]:
    """Köhnə seed-in yaratdığı açıq parol fayllarını silir.

    Başqa məzmunlu fayllara toxunmur.
    """
    removed: list[str] = []
    for name in LEGACY_FILES:
        path = directory / name
        if path.is_file() and _is_seed_created_password_file(path):
            path.unlink()
            removed.append(name)
    return tuple(removed)


def backup_database(db_path: Path) -> Path | None:
    """Reset-dən əvvəl bazanın ehtiyat nüsxəsini yaradır."""
    if not db_path.exists():
        return None
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = backup_dir / f"{db_path.stem}-{stamp}.db"
    shutil.copy2(db_path, backup)
    if not backup.is_file() or backup.stat().st_size == 0:
        raise RuntimeError(f"Ehtiyat nüsxə yaradıla bilmədi: {backup}")
    return backup


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f'PRAGMA table_info("{table}")')}


def check_existing_schema(conn: sqlite3.Connection) -> None:
    """Mövcud sxemin C6 sxemi ilə uyğunluğunu yoxlayır.

    Uyğunsuzluq varsa heç nə silinmir; istifadəçiyə ``--reset`` təklif olunur.
    """
    objects = schema_objects(conn)
    tables = {name for name, kind in objects.items() if kind == "table"}
    views = {name for name, kind in objects.items() if kind == "view"}

    unknown = (tables - set(TABLES)) | (views - {VIEW_ADI})
    if unknown:
        raise RuntimeError(
            "Bazada tanınmayan obyektlər var; seed dayandırıldı: "
            + ", ".join(sorted(unknown))
        )

    for table in tables & set(TABLES):
        missing = set(REQUIRED_COLUMNS[table]) - _table_columns(conn, table)
        if missing:
            raise RuntimeError(
                f"{table}: çatışmayan sütunlar {sorted(missing)}. "
                "Sxem köhnədir; `python seed.py --reset` istifadə edin."
            )

    if VIEW_ADI in views:
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'view' AND name = ?",
            (VIEW_ADI,),
        ).fetchone()
        sql = (row["sql"] or "") if row else ""
        if "SUM" not in sql.upper() or "stock_moves" not in sql:
            raise RuntimeError(
                f"{VIEW_ADI} view-u gözlənilən tərifə uyğun deyil; "
                "`python seed.py --reset` istifadə edin."
            )


# --------------------------------------------------------------------------- #
# İdxal
# --------------------------------------------------------------------------- #

def insert_rows(
    conn: sqlite3.Connection,
    table: str,
    columns: tuple[str, ...] | list[str],
    data: list[tuple],
) -> None:
    """Çatışmayan sətirləri əlavə edir; mövcud sətirlərə toxunmur.

    ``ON CONFLICT DO NOTHING`` yalnız unikallıq toqquşmasını udur;
    CHECK/NOT NULL pozuntuları xəta kimi qalxır.
    """
    if not data:
        return
    quoted = ", ".join(f'"{c}"' for c in columns)
    placeholders = ", ".join("?" for _ in columns)
    conn.executemany(
        f'INSERT INTO "{table}" ({quoted}) VALUES ({placeholders}) '
        "ON CONFLICT DO NOTHING",
        data,
    )


def insert_vezifeler(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["kod"]),
            clean(r["ad"]),
            clean(r["tabedir"]),
            clean(r["novbeli"]),
            clean(r["vezifeler"]),
            clean(r["platforma_rolu"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "vezifeler",
        ("kod", "ad", "tabedir", "novbeli", "vezifeler", "platforma_rolu"),
        data,
    )


def insert_zones(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["kod"]),
            clean(r["ad"]),
            as_float(r["sahe_m2"], "zones.sahe_m2"),
            clean(r["funksiya"]),
            clean(r["daxil_olan"]),
            clean(r["cixan"]),
            clean(r["gigiyena_sinfi"]),
            clean(r["allergen"]),
            clean(r["post_var"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "zones",
        (
            "kod", "ad", "sahe_m2", "funksiya", "daxil_olan", "cixan",
            "gigiyena_sinfi", "allergen", "post_var",
        ),
        data,
    )


def insert_spare_parts(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["kod"]),
            clean(r["ad"]),
            clean(r["kateqoriya"]),
            clean(r["atributlar"]),
            clean(r["vahid"]),
            as_int(r["min_qaliq"], "spare_parts.min_qaliq"),
            as_int(r["max_qaliq"], "spare_parts.max_qaliq"),
            clean(r["ref"]),
            clean(r["sebeb"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "spare_parts",
        ("kod", "ad", "kateqoriya", "atributlar", "vahid", "min_qaliq", "max_qaliq", "ref", "sebeb"),
        data,
    )


def insert_equipment(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["tag"]),
            clean(r["ad"]),
            clean(r["zona_kodu"]),
            clean(r["tip"]),
            clean(r["funksiya"]),
            clean(r["kritiklik"]),
            clean(r["menbe"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "equipment",
        ("tag", "ad", "zona_kodu", "tip", "funksiya", "kritiklik", "menbe"),
        data,
    )


def insert_components(conn: sqlite3.Connection, rows: list[dict]) -> None:
    # ehtiyat_hisse_kodu sərbəst mətndir: "saxlanmır, səbəb: ..." itirilmir.
    data = [
        (
            clean(r["tag"]),
            clean(r["qurgu_tag"]),
            clean(r["kateqoriya"]),
            clean(r["ad"]),
            clean(r["atributlar"]),
            clean(r["ehtiyat_hisse_kodu"]),
            clean(r["menbe"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "components",
        ("tag", "qurgu_tag", "kateqoriya", "ad", "atributlar", "ehtiyat_hisse_kodu", "menbe"),
        data,
    )


def insert_fault_types(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["kod"]),
            clean(r["kateqoriya"]),
            clean(r["ad"]),
            clean(r["elamet"]),
            clean(r["kime_oturulur"]),
            clean(r["menbe"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "fault_types",
        ("kod", "kateqoriya", "ad", "elamet", "kime_oturulur", "menbe"),
        data,
    )


def insert_posts(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["kod"]),
            clean(r["ad"]),
            clean(r["zonalar"]),
            clean(r["qurgular"]),
            clean(r["yer"]),
            as_int(r["novbede_nefer"], "posts.novbede_nefer"),
            clean(r["vezife_kodu"]),
            clean(r["sebeb"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "posts",
        ("kod", "ad", "zonalar", "qurgular", "yer", "novbede_nefer", "vezife_kodu", "sebeb"),
        data,
    )


def insert_checklist(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["post_kodu"]),
            as_int(r["sira"], "checklist.sira"),
            clean(r["bend"]),
            clean(r["cavab_tipi"]),
            clean(r["vahid"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "checklist",
        ("post_kodu", "sira", "bend", "cavab_tipi", "vahid"),
        data,
    )


def insert_selahiyyet(conn: sqlite3.Connection, rows: list[dict]) -> None:
    data = [
        (
            clean(r["rol"]),
            clean(r["novbe"]),
            clean(r["nasazliq"]),
            clean(r["is_jurnali"]),
            clean(r["anbar"]),
            clean(r["struktur"]),
            clean(r["istifadeciler"]),
        )
        for r in rows
    ]
    insert_rows(
        conn,
        "selahiyyet",
        ("rol", "novbe", "nasazliq", "is_jurnali", "anbar", "struktur", "istifadeciler"),
        data,
    )


def insert_users(
    conn: sqlite3.Connection, rows: list[dict], seed_password: str | None
) -> list[tuple[str, str]]:
    """Yalnız çatışmayan istifadəçiləri yaradır.

    Mövcud istifadəçilərin ``parol_hash`` sütununa toxunmur. Yeni
    istifadəçilər üçün ``SEED_PASSWORD`` və ya təsadüfi parol istifadə olunur;
    açıq parol yalnız yaddaşda saxlanılır (hash yoxlaması üçün) və heç bir
    yerə yazılmır.
    """
    existing = {
        row["login"] for row in conn.execute("SELECT login FROM users")
    }
    new_credentials: list[tuple[str, str]] = []
    data: list[tuple] = []

    for r in rows:
        login = clean(r["login"])
        if login in existing:
            continue
        password = seed_password if seed_password else secrets.token_urlsafe(24)
        new_credentials.append((login or "", password))
        data.append(
            (
                login,
                clean(r["ad"]),
                generate_password_hash(password),
                clean(r["vezife_kodu"]),
                clean(r["briqada"]),
                1,
            )
        )

    insert_rows(
        conn,
        "users",
        ("login", "ad", "parol_hash", "vezife_kodu", "briqada", "active"),
        data,
    )

    # Hash-in həqiqətən işlədiyini yoxla; açıq parolu çap etmə.
    for login, password in new_credentials:
        stored = conn.execute(
            "SELECT parol_hash FROM users WHERE login = ?", (login,)
        ).fetchone()
        if stored is None or not check_password_hash(stored["parol_hash"], password):
            raise RuntimeError(f"Parol hash yoxlaması alınmadı: {login}")

    return new_credentials


def insert_stock_moves(conn: sqlite3.Connection, rows: list[dict]) -> None:
    """15_qaliqlar.csv sətirlərini ilkin (+) hərəkətlər kimi yazır.

    Artıq hərəkəti olan ehtiyat hissəsinə ilkin sətir əlavə olunmur ki,
    mövcud real qalıq tarixçəsi dəyişməsin.
    """
    existing = {
        row["ehtiyat_hisse_kodu"]
        for row in conn.execute(
            "SELECT DISTINCT ehtiyat_hisse_kodu FROM stock_moves"
        )
    }
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    data = [
        (
            clean(r["ehtiyat_hisse_kodu"]),
            as_int(r["miqdar"], "stock_moves.miqdar"),
            "ilkin",
            None,
            None,
            now,
            "15_qaliqlar.csv ilkin qalıq",
        )
        for r in rows
        if clean(r["ehtiyat_hisse_kodu"]) not in existing
    ]
    insert_rows(
        conn,
        "stock_moves",
        ("ehtiyat_hisse_kodu", "miqdar", "nov", "nasazliq_id", "user_id", "vaxt", "qeyd"),
        data,
    )


def insert_all(
    conn: sqlite3.Connection,
    rows: dict[str, list[dict]],
    seed_password: str | None,
) -> list[tuple[str, str]]:
    """Bütün seed məlumatını FK asılılıq sırası ilə əlavə edir."""
    insert_vezifeler(conn, rows["vezifeler"])
    new_credentials = insert_users(conn, rows["users"], seed_password)
    insert_zones(conn, rows["zones"])
    insert_spare_parts(conn, rows["spare_parts"])
    insert_equipment(conn, rows["equipment"])
    insert_components(conn, rows["components"])
    insert_fault_types(conn, rows["fault_types"])
    insert_posts(conn, rows["posts"])
    insert_checklist(conn, rows["checklist"])
    insert_selahiyyet(conn, rows["selahiyyet"])
    insert_stock_moves(conn, rows["stock_moves"])
    return new_credentials


# --------------------------------------------------------------------------- #
# Yoxlama
# --------------------------------------------------------------------------- #

def table_count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]


def snapshot_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {table: table_count(conn, table) for table in TABLES}


def snapshot_hashes(conn: sqlite3.Connection) -> dict[str, str]:
    return {
        row["login"]: row["parol_hash"]
        for row in conn.execute("SELECT login, parol_hash FROM users")
    }


def validate(
    conn: sqlite3.Connection,
    rows: dict[str, list[dict]],
    *,
    before_counts: dict[str, int],
    before_hashes: dict[str, str],
    new_credentials: list[tuple[str, str]],
    reset: bool,
) -> None:
    """Commit-dən əvvəl bütövlük, FK, qalıq və parol yoxlamaları."""
    objects = schema_objects(conn)
    tables = {name for name, kind in objects.items() if kind == "table"}
    views = {name for name, kind in objects.items() if kind == "view"}
    if tables != set(TABLES):
        raise RuntimeError(
            f"cədvəl fərqi: əskik={sorted(set(TABLES) - tables)}, "
            f"artıq={sorted(tables - set(TABLES))}"
        )
    if VIEW_ADI not in views:
        raise RuntimeError(f"{VIEW_ADI} view-u yoxdur")

    # İstinad cədvəlləri: seed sətirləri tam olmalıdır (əlavə real sətir ola bilər).
    for table in REFERENCE_TABLES:
        expected = len(rows[table])
        actual = table_count(conn, table)
        if actual < expected:
            raise RuntimeError(
                f"{table}: ən azı {expected} sətir gözlənilir, bazada {actual} var"
            )

    # Runtime cədvəlləri: standart rejimdə dəyişməməli, reset-də boş olmalı.
    for table in RUNTIME_TABLES:
        actual = table_count(conn, table)
        if reset:
            if actual != 0:
                raise RuntimeError(f"{table}: reset-dən sonra {actual} sətir qalıb")
        elif actual != before_counts[table]:
            raise RuntimeError(
                f"{table}: standart seed runtime məlumatını dəyişdi "
                f"({before_counts[table]} -> {actual})"
            )

    # Mövcud parol hash-ləri dəyişməməlidir.
    for login, old_hash in before_hashes.items():
        row = conn.execute(
            "SELECT parol_hash FROM users WHERE login = ?", (login,)
        ).fetchone()
        if row is None:
            raise RuntimeError(f"mövcud istifadəçi itdi: {login}")
        if row["parol_hash"] != old_hash:
            raise RuntimeError(f"mövcud parol hash-i dəyişdi: {login}")

    # Yeni istifadəçilərin hash-i yoxlanılır (açıq parol yaddaşdan çıxmır).
    for login, password in new_credentials:
        row = conn.execute(
            "SELECT parol_hash FROM users WHERE login = ?", (login,)
        ).fetchone()
        if row is None or not check_password_hash(row["parol_hash"], password):
            raise RuntimeError(f"yeni istifadəçi hash yoxlaması alınmadı: {login}")

    # Qalıq = SUM(stock_moves.miqdar).
    balances = {
        row["ehtiyat_hisse_kodu"]: row["miqdar"]
        for row in conn.execute(
            """
            SELECT ehtiyat_hisse_kodu, SUM(miqdar) AS miqdar
            FROM stock_moves
            GROUP BY ehtiyat_hisse_kodu
            """
        )
    }
    view_rows = conn.execute(
        f"SELECT kod, qaliq FROM {VIEW_ADI}"
    ).fetchall()
    if len(view_rows) != table_count(conn, "spare_parts"):
        raise RuntimeError(
            f"{VIEW_ADI}: spare_parts ilə eyni sayda sətir olmalıdır"
        )
    for row in view_rows:
        if row["qaliq"] != balances.get(row["kod"], 0):
            raise RuntimeError(
                f"{VIEW_ADI}.{row['kod']}: gözlənilən {balances.get(row['kod'], 0)}, "
                f"tapıldı {row['qaliq']}"
            )

    # Bir ehtiyat hissəsi üçün birdən çox ilkin qalıq olmamalıdır.
    duplicates = conn.execute(
        """
        SELECT ehtiyat_hisse_kodu, COUNT(*) AS say
        FROM stock_moves
        WHERE nov = 'ilkin'
        GROUP BY ehtiyat_hisse_kodu
        HAVING say > 1
        """
    ).fetchall()
    if duplicates:
        raise RuntimeError(f"stock_moves: təkrarlanan ilkin qalıq: {duplicates}")

    # Komponentlərdəki sərbəst mətn itməməlidir.
    free_text = conn.execute(
        "SELECT COUNT(*) FROM components WHERE ehtiyat_hisse_kodu LIKE 'saxlanmır%'"
    ).fetchone()[0]
    free_text_csv = sum(
        1
        for r in rows["components"]
        if (clean(r["ehtiyat_hisse_kodu"]) or "").startswith("saxlanmır")
    )
    if free_text < free_text_csv:
        raise RuntimeError(
            f"components: sərbəst mətn {free_text_csv} ədəd gözlənilirdi, "
            f"bazada {free_text} ədəd var"
        )

    fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk_errors:
        raise RuntimeError(f"foreign_key_check: {len(fk_errors)} pozuntu")

    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"integrity_check: {integrity}")


# --------------------------------------------------------------------------- #
# Əsas əməliyyat
# --------------------------------------------------------------------------- #

def seed_database(
    db_path: str | Path,
    *,
    reset: bool = False,
    confirm: Callable[[str], str] | None = None,
) -> SeedResult:
    """Seed əməliyyatını icra edir.

    ``reset=True`` olduqda əvvəlcə açıq təsdiq tələb olunur və mövcud baza
    ehtiyat nüsxələnir. Bütün əməliyyat tranzaksiya içindədir; xəta olduqda
    ``rollback`` edilir.
    """
    db_path = Path(db_path)
    seed_password = os.environ.get("SEED_PASSWORD") or None

    # CSV-lər əvvəlcə oxunur: fayl xətası varsa baza heç açılmır.
    csv_rows: dict[str, list[dict]] = {
        table: read_csv(file_name, header)
        for table, (file_name, header) in CSV_CONFIG.items()
    }

    removed_legacy = remove_legacy_password_files(db_path.parent)

    backup: Path | None = None
    if reset:
        if confirm is None:
            raise ValueError("reset üçün açıq təsdiq funksiyası tələb olunur")
        answer = confirm(RESET_PROMPT)
        if answer.strip().upper() != "RESET":
            raise ResetNotConfirmed(
                "Reset təsdiqlənmədi; heç bir məlumat silinmədi."
            )
        backup = backup_database(db_path)

    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if reset:
                before_counts = {table: 0 for table in TABLES}
                before_hashes: dict[str, str] = {}
                drop_schema(conn)
                create_schema(conn)
            else:
                # `IF NOT EXISTS`: yeni bazada yaradır, mövcud bazaya toxunmur.
                create_schema(conn)
                check_existing_schema(conn)
                before_counts = snapshot_counts(conn)
                before_hashes = snapshot_hashes(conn)

            new_credentials = insert_all(conn, csv_rows, seed_password)

            validate(
                conn,
                csv_rows,
                before_counts=before_counts,
                before_hashes=before_hashes,
                new_credentials=new_credentials,
                reset=reset,
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise

        counts = snapshot_counts(conn)
        return SeedResult(
            db_path=db_path,
            reset=reset,
            backup=backup,
            new_users=len(new_credentials),
            removed_legacy_files=removed_legacy,
            counts=counts,
            runtime_counts={table: counts[table] for table in RUNTIME_TABLES},
        )
    finally:
        conn.close()


def resolve_db_path() -> Path:
    override = os.environ.get("ZAVOD_DB")
    return Path(override) if override else DB_YOLU


def _stdout_safe() -> None:
    """Windows cp1252 kimi məhdud konsollarda Unicode xətasının qarşısını alır."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            encoding = (getattr(stream, "encoding", None) or "utf-8")
            if encoding.lower().replace("_", "-") in {"utf-8", "utf8"}:
                reconfigure(encoding=encoding, errors="replace")
            else:
                reconfigure(errors="replace")
        except Exception:
            # Çıxış axını dəyişdirilə bilmirsə, seed məntiqi davam etməlidir.
            continue


def main(argv: list[str] | None = None) -> int:
    _stdout_safe()
    parser = argparse.ArgumentParser(
        description="C6: docs/*.csv fayllarını SQLite bazasına idxal edir."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Bütün C6 cədvəllərini silib yenidən yaradır (açıq təsdiq tələb olunur).",
    )
    args = parser.parse_args(argv)

    db_path = resolve_db_path()
    print(f"C6 seed: {DOCS}/*.csv -> {db_path}")
    print("Rejim:", "RESET" if args.reset else "standart (mövcud məlumat qorunur)")

    def confirm(prompt: str) -> str:
        return input(prompt)

    if args.reset:
        print("XƏBƏRDARLIQ: bütün C6 cədvəlləri silinib yenidən yaradılacaq.")
        print(f"Əvvəlcə ehtiyat nüsxə yaradılacaq: {db_path.parent / 'backups'}")

    try:
        result = seed_database(db_path, reset=args.reset, confirm=confirm)
    except ResetNotConfirmed as exc:
        print(str(exc))
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\nReset ləğv edildi; heç bir məlumat silinmədi.")
        return 2
    except Exception as exc:  # noqa: BLE001 — CLI üçün yığcam xəta hesabatı
        print(f"XƏTA: {exc}", file=sys.stderr)
        return 1

    if result.removed_legacy_files:
        print(
            "Köhnə seed-in açıq parol faylı silindi: "
            + ", ".join(result.removed_legacy_files)
        )
    if result.backup is not None:
        print(f"Ehtiyat nüsxə: {result.backup}")
    print(
        f"Yeni yaradılan istifadəçi: {result.new_users} "
        "(parollar yalnız hash kimi saxlanıldı)"
    )

    print("\nCədvəl sayları:")
    for table in TABLES:
        print(f"  {table:<22} {result.counts[table]:>4}")
    print(f"  {VIEW_ADI:<22} {result.counts['spare_parts']:>4} (view)")

    print(
        "\nYoxlamalar: integrity_check=ok, foreign_key_check=0 pozuntu, "
        f"{VIEW_ADI} qalıqları SUM(stock_moves.miqdar) ilə uyğundur."
    )
    print("Açıq parol konsola, fayla və ya Git-ə yazılmadı.")
    print("Hazır.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
