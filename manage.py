#!/usr/bin/env python
"""D4 · Lokal parol idarəetmə aləti.

Bu alət veb endpoint deyil; yalnız komanda sətrindən işləyir və açıq parolu
konsola, fayla və ya loglara yazmır.

İstifadə::

    python manage.py --set-password LOGIN
    python manage.py --reset-test-passwords

``--reset-test-passwords`` yalnız ``docs/13_istifadeciler.csv`` faylında
sadalanan test hesablarını yeniləyir. Hər əməliyyatdan əvvəl bazanın ehtiyat
nüsxəsi yaradılır, dəyişiklik tranzaksiya içindədir və xəta olduqda rollback
edilir. Heç bir ``DROP TABLE`` icra olunmur.

Baza yolu ``ZAVOD_DB`` mühit dəyişəni ilə dəyişdirilə bilər; default C6 ilə
uyğun olaraq ``instance/zavod.db``-dir.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import io
import sys
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

from app.models import connect
from seed import backup_database, resolve_db_path

TEST_USERS_CSV = Path(__file__).resolve().parent / "docs" / "13_istifadeciler.csv"
RESET_PROMPT = 'Bütün test istifadəçilərinin parolu dəyişdiriləcək. Davam etmək üçün "RESET" yazın: '


def test_logins(csv_path: Path | str = TEST_USERS_CSV) -> list[str]:
    """``13_istifadeciler.csv``-dən unikal login siyahısını oxuyur."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Test istifadəçiləri faylı tapılmadı: {path}")

    with path.open(encoding="utf-8-sig", newline="") as f:
        setirler = [
            setir
            for setir in f.read().splitlines()
            if setir.strip() and not setir.lstrip().startswith("#")
        ]

    reader = csv.DictReader(io.StringIO("\n".join(setirler)))
    logins: list[str] = []
    for row in reader:
        login = (row.get("login") or "").strip()
        if login:
            logins.append(login)

    if len(logins) != len(set(logins)):
        raise RuntimeError("13_istifadeciler.csv-də təkrar login var")
    return logins


def _yoxla(conn, login: str, password: str) -> None:
    row = conn.execute(
        "SELECT parol_hash FROM users WHERE login = ?", (login,)
    ).fetchone()
    if row is None or not check_password_hash(row["parol_hash"], password):
        raise RuntimeError(f"Parol hash yoxlaması alınmadı: {login}")


def set_password(
    db_path: Path | str, login: str, password: str
) -> tuple[Path | None, int]:
    """Bir istifadəçinin yalnız ``parol_hash`` sütununu yeniləyir."""
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"Baza tapılmadı: {db_path}")
    if not login or not password:
        raise ValueError("Login və parol boş ola bilməz")

    backup = backup_database(db_path)
    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id FROM users WHERE login = ?", (login,)
        ).fetchone()
        if row is None:
            raise LookupError(f"İstifadəçi tapılmadı: {login}")

        yeni_hash = generate_password_hash(password)
        conn.execute(
            "UPDATE users SET parol_hash = ? WHERE login = ?",
            (yeni_hash, login),
        )
        _yoxla(conn, login, password)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

    return backup, 1


def reset_test_passwords(
    db_path: Path | str,
    password: str,
    csv_path: Path | str = TEST_USERS_CSV,
) -> tuple[Path | None, int]:
    """Yalnız CSV-dəki test hesablarının parolunu yeniləyir."""
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"Baza tapılmadı: {db_path}")
    if not password:
        raise ValueError("Parol boş ola bilməz")

    logins = test_logins(csv_path)
    backup = backup_database(db_path)
    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        movcud = {
            row["login"]
            for row in conn.execute("SELECT login FROM users").fetchall()
        }
        catismayan = sorted(set(logins) - movcud)
        if catismayan:
            raise RuntimeError(
                "CSV-dəki test hesabları bazada yoxdur: "
                + ", ".join(catismayan)
            )

        for login in logins:
            yeni_hash = generate_password_hash(password)
            conn.execute(
                "UPDATE users SET parol_hash = ? WHERE login = ?",
                (yeni_hash, login),
            )
        for login in logins:
            _yoxla(conn, login, password)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

    return backup, len(logins)


def _parol_sorusu() -> str | None:
    birinci = getpass.getpass("Yeni parol: ")
    ikinci = getpass.getpass("Yeni parolu təkrarlayın: ")
    if birinci != ikinci:
        print("XƏTA: parollar uyğun deyil.", file=sys.stderr)
        return None
    if not birinci:
        print("XƏTA: parol boş ola bilməz.", file=sys.stderr)
        return None
    return birinci


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="D4: lokal test istifadəçilərinin parolunu təhlükəsiz yeniləyir."
    )
    qrup = parser.add_mutually_exclusive_group(required=True)
    qrup.add_argument(
        "--set-password",
        metavar="LOGIN",
        help="Yalnız bir istifadəçinin parolunu yeniləyir.",
    )
    qrup.add_argument(
        "--reset-test-passwords",
        action="store_true",
        help="13_istifadeciler.csv-dəki bütün test hesablarının parolunu yeniləyir.",
    )
    args = parser.parse_args(argv)

    db_path = resolve_db_path()
    print(f"Baza: {db_path}")

    if args.reset_test_passwords:
        try:
            cavab = input(RESET_PROMPT)
        except (EOFError, KeyboardInterrupt):
            print("\nLəğv edildi.", file=sys.stderr)
            return 2
        if cavab.strip().upper() != "RESET":
            print("Ləğv edildi; heç bir məlumat dəyişmədi.", file=sys.stderr)
            return 2

    parol = _parol_sorusu()
    if parol is None:
        return 2

    try:
        if args.set_password:
            backup, say = set_password(db_path, args.set_password, parol)
        else:
            backup, say = reset_test_passwords(db_path, parol)
    except (EOFError, KeyboardInterrupt):
        print("\nLəğv edildi.", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 — CLI üçün yığcam xəta hesabatı
        print(f"XƏTA: {exc}", file=sys.stderr)
        return 1

    if backup is not None:
        print(f"Ehtiyat nüsxə: {backup}")
    print(f"Yenilənən istifadəçi: {say}")
    print("Açıq parol konsola, fayla və ya loglara yazılmadı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
