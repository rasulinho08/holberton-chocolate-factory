"""F2 · Qayda əsaslı xəbərdarlıqlar servis məntiqi.

Read-only. Heç bir yeni DB cədvəli yaratmır və heç bir cədvəli dəyişdirmir.
Hər GET /api/alerts sorğusunda xəbərdarlıqlar dinamik yenidən hesablanır.
Problem aradan qalxanda xəbərdarlıq aktiv siyahıdan avtomatik düşürür.

Konfiqurasiya: config/alerts.json (repo kökündə; yolu __file__-ə görə,
cari working directory-dən asılı deyil).
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BAKU_TZ = timezone(timedelta(hours=4))
KONFIG_YOLU = Path(__file__).resolve().parent.parent / "config" / "alerts.json"

TECH_ROLES = frozenset({"ELEKTRIK", "AVTOMAT", "MEXANIK"})

# Rol → gözləniləcək alert tipləri (sadə görünmə siyasəti)
ROLE_ALERT_TYPES: dict[str, set[str]] = {
    "BAS_MUH": {"repeating_fault", "low_stock", "overdue_handover"},
    "NOV_REIS": {"repeating_fault", "overdue_handover"},
    "ANBARDAR": {"low_stock"},
    "OPER": {"repeating_fault"},
    "ELEKTRIK": {"repeating_fault"},
    "AVTOMAT": {"repeating_fault"},
    "MEXANIK": {"repeating_fault"},
}

SEVERITY = {
    "repeating_fault": "high",
    "low_stock": "medium",
    "overdue_handover": "high",
}

TYPE_ORDER = {"repeating_fault": 0, "low_stock": 1, "overdue_handover": 2}


def _load_config() -> dict:
    """config/alerts-json konfiqurasiyasını yükləyir və doğrular.

    Etibarsız və ya eksik dəyərərsə ValueError raisingır.
    """
    with open(KONFIG_YOLU, encoding="utf-8") as f:
        cfg = json.load(f)

    if not isinstance(cfg, dict):
        raise ValueError("Konfiq obyekti olmalıdır.")

    rf = cfg.get("repeating_fault")
    if not isinstance(rf, dict):
        raise ValueError("repeating_fault konfiqurasiyası tələb olunur.")
    if (
        isinstance(rf.get("window_days"), bool)
        or not isinstance(rf.get("window_days"), (int, float))
        or rf["window_days"] <= 0
    ):
        raise ValueError("repeating_fault.window_days musbet ədəd olmalıdır.")
    if (
        isinstance(rf.get("min_count"), bool)
        or not isinstance(rf.get("min_count"), int)
        or rf["min_count"] < 1
    ):
        raise ValueError("repeating_fault.min_count 1 və ya daha böyük tam ədəd olmalıdır.")

    oh = cfg.get("overdue_handover")
    if not isinstance(oh, dict):
        raise ValueError("overdue_handover konfiqurasiyası tələb olunur.")
    if (
        isinstance(oh.get("grace_minutes"), bool)
        or not isinstance(oh.get("grace_minutes"), (int, float))
        or oh["grace_minutes"] < 0
    ):
        raise ValueError("overdue_handover.grace_minutes mənfi olmamalıdır.")
    if (
        isinstance(oh.get("shift_duration_hours"), bool)
        or not isinstance(oh.get("shift_duration_hours"), (int, float))
        or oh["shift_duration_hours"] <= 0
    ):
        raise ValueError("overdue_handover.shift_duration_hours musbet ədəd olmalıdır.")

    return cfg


def _parse_iso_aware(value: str | None) -> datetime | None:
    """ISO 8601 (≥04:00 ofsetli) mətnini aware datetime-ə çevirir."""
    if not value:
        return None
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BAKU_TZ)
    return dt


def _saat_araligi(baslama_iso: str | None) -> str:
    """Növbə başlama vaxtına görə pəncərə etiketini qaytarır."""
    if not baslama_iso:
        return "07:00–15:00"
    dt = _parse_iso_aware(baslama_iso)
    if dt is None:
        return "07:00–15:00"
    saat = dt.hour
    if 7 <= saat < 15:
        return "07:00–15:00"
    if 15 <= saat < 23:
        return "15:00–23:00"
    return "23:00–07:00"


def _user_briqada(conn: sqlite3.Connection, user_id: int) -> str | None:
    row = conn.execute("SELECT briqada FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["briqada"] if row else None


def _operator_equipment_tags(conn: sqlite3.Connection, user_id: int) -> set[str]:
    """OPER-in aktiv növbəsində qeyd etdiyi postların qurğu tag-ləri."""
    rows = conn.execute(
        """
        SELECT DISTINCT p.qurgular
        FROM shift_checks sc
        JOIN shifts s ON s.id = sc.shift_id
        JOIN posts p ON p.kod = sc.post_kodu
        WHERE sc.user_id = ? AND s.status IN ('qebulda', 'aciq', 'tehvilde')
        """,
        (user_id,),
    ).fetchall()
    tags: set[str] = set()
    for row in rows:
        for tag in (row["qurgular"] or "").split(";"):
            tag = tag.strip()
            if tag:
                tags.add(tag)
    return tags


def _fault_visible(
    fault: dict, role: str, user_id: int, oper_tags: set[str]
) -> bool:
    """Obyekt səviyyəlilə nasazlıq görünmə yoxlaması (E4 məntiki)."""
    if role in {"NOV_REIS", "BAS_MUH"}:
        return True
    if role == "OPER":
        return fault["acan_id"] == user_id or fault["qurgu_tag"] in oper_tags
    if role == "LABORANT":
        return fault["acan_id"] == user_id
    if role in TECH_ROLES:
        return (
            fault["texnik_id"] == user_id
            or fault["acan_id"] == user_id
            or fault["target_role"] == role
        )
    return False


def rule_repeating_faults(
    conn: sqlite3.Connection,
    now: datetime,
    role: str,
    user_id: int,
    cfg: dict,
) -> list[dict[str, Any]]:
    """Qayda 1: eyni qurğuda window_days ərzində min_count+ nasazlıq.

    Yalnız görünə bilən nasazlıqlar sayılır (obyekt səviyyəli səlahiyyət).
    Açıq, qəbul edilmiş, icrada və bağlı bütün statuslar daxildir.
    """
    window_days = int(cfg["repeating_fault"]["window_days"])
    min_count = int(cfg["repeating_fault"]["min_count"])
    window_start = now - timedelta(days=window_days)

    rows = conn.execute(
        """
        SELECT f.id, f.qurgu_tag, f.acilma, f.status, f.acan_id, f.texnik_id,
               ft.kime_oturulur AS target_role
        FROM faults f
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        WHERE f.acilma IS NOT NULL
        """
    ).fetchall()

    oper_tags: set[str] = set()
    if role == "OPER":
        oper_tags = _operator_equipment_tags(conn, user_id)

    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        fault = dict(row)
        acilma = _parse_iso_aware(fault["acilma"])
        if acilma is None:
            continue
        if not (window_start <= acilma <= now):
            continue
        if not _fault_visible(fault, role, user_id, oper_tags):
            continue
        groups[fault["qurgu_tag"]].append(fault)

    alerts: list[dict[str, Any]] = []
    for tag in sorted(groups):
        faults = groups[tag]
        count = len(faults)
        if count < min_count:
            continue

        eq_row = conn.execute(
            "SELECT ad FROM equipment WHERE tag = ?", (tag,)
        ).fetchone()
        entity_name = eq_row["ad"] if eq_row else tag

        latest = max(_parse_iso_aware(f["acilma"]) for f in faults)

        alerts.append(
            {
                "alert_key": f"repeating_fault:{tag}",
                "type": "repeating_fault",
                "severity": SEVERITY["repeating_fault"],
                "title": "Təkrarlanan nasazlıq",
                "message": (
                    f"{tag} qurğusunda son {window_days} gündə {count} "
                    f"nasazlıq qeyd edilmişdir."
                ),
                "entity_type": "equipment",
                "entity_id": tag,
                "entity_name": entity_name,
                "current_value": count,
                "threshold": min_count,
                "checked_at": now.isoformat(),
                "source": {
                    "rule": "repeating_fault",
                    "window_days": window_days,
                    "fault_ids": [f["id"] for f in faults],
                    "latest_fault_at": latest.isoformat(),
                },
                "links": {
                    "equipment": f"/struktur?qurgu={tag}",
                    "faults": f"/api/faults?equipment_tag={tag}",
                },
            }
        )

    return alerts


def rule_low_stock(
    conn: sqlite3.Connection,
    now: datetime,
    role: str,
    user_id: int,
    cfg: dict,
) -> list[dict[str, Any]]:
    """Qayda 2: stock_balances-də qaliq < min_qaliq (strict).

    Mövcud E6 stock.minimumdan_asagi() funksiyasından istifadə olunur.
    """
    if role not in {"BAS_MUH", "ANBARDAR"}:
        return []

    from .stock import minimumdan_asagi

    parts = minimumdan_asagi(conn)

    alerts: list[dict[str, Any]] = []
    for p in parts:
        alerts.append(
            {
                "alert_key": f"low_stock:{p['code']}",
                "type": "low_stock",
                "severity": SEVERITY["low_stock"],
                "title": "Anbar qalığı minimumdan aşağı",
                "message": (
                    f"{p['code']} ({p['name']}): qalıq {p['balance']} "
                    f"{p['unit']}, minimum {p['min']}."
                ),
                "entity_type": "spare_part",
                "entity_id": p["code"],
                "entity_name": p["name"],
                "current_value": p["balance"],
                "threshold": p["min"],
                "checked_at": now.isoformat(),
                "source": {
                    "rule": "low_stock",
                    "view": "stock_balances",
                    "unit": p["unit"],
                },
                "links": {
                    "stock": f"/anbar?code={p['code']}",
                },
            }
        )

    return alerts


def rule_overdue_handover(
    conn: sqlite3.Connection,
    now: datetime,
    role: str,
    user_id: int,
    cfg: dict,
) -> list[dict[str, Any]]:
    """Qayda 3: planlı bitmədən grace_minutes sonra gecikən aktiv növbə.

    Planlı bitmə = baslama + shift_duration_hours (8 saat).
    bagli statusunda növbə xəbərdarlıq yaratmır.
    NOV_REIS üçün yalnız öz briqadasının növbələri görünür.
    """
    grace_minutes = int(cfg["overdue_handover"]["grace_minutes"])
    shift_duration_hours = int(cfg["overdue_handover"]["shift_duration_hours"])
    grace_delta = timedelta(minutes=grace_minutes)
    duration_delta = timedelta(hours=shift_duration_hours)

    briqada: str | None = None
    if role == "NOV_REIS":
        briqada = _user_briqada(conn, user_id)
        if briqada is None:
            return []

    where = "WHERE s.status IN ('qebulda', 'aciq', 'tehvilde')"
    params: list = []
    if briqada is not None:
        where += " AND s.briqada = ?"
        params.append(briqada)

    rows = conn.execute(
        f"""
        SELECT s.id, s.briqada, s.baslama, s.status
        FROM shifts s
        {where}
        ORDER BY s.id DESC
        """,
        params,
    ).fetchall()

    alerts: list[dict[str, Any]] = []
    for row in rows:
        shift = dict(row)
        baslama = _parse_iso_aware(shift["baslama"])
        if baslama is None:
            continue

        planned_end = baslama + duration_delta
        if now < planned_end + grace_delta:
            continue

        gecikme_minutes = int((now - planned_end).total_seconds() // 60)

        alerts.append(
            {
                "alert_key": f"overdue_handover:{shift['id']}",
                "type": "overdue_handover",
                "severity": SEVERITY["overdue_handover"],
                "title": "Gecikən növbə təhvili",
                "message": (
                    f"Növbə {shift['id']} ({shift['briqada']} briqadası) "
                    f"planlı bitmə vaxtından {gecikme_minutes} dəqiqə sonra gecikir."
                ),
                "entity_type": "shift",
                "entity_id": str(shift["id"]),
                "entity_name": (
                    f"Növbə {shift['id']} · {shift['briqada']} · "
                    f"{_saat_araligi(shift['baslama'])}"
                ),
                "current_value": gecikme_minutes,
                "threshold": grace_minutes,
                "checked_at": now.isoformat(),
                "source": {
                    "rule": "overdue_handover",
                    "planned_end": planned_end.isoformat(),
                    "shift_status": shift["status"],
                    "grace_minutes": grace_minutes,
                },
                "links": {
                    "shift": f"/api/shifts/{shift['id']}",
                },
            }
        )

    return alerts


def get_alerts(
    conn: sqlite3.Connection,
    now: datetime,
    role: str,
    user_id: int,
    cfg: dict,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Bütün effektiv xəbərdarlıqları birləşdirir, rol səviyyəsində filtirləşdirir."""
    allowed = ROLE_ALERT_TYPES.get(role, set())

    alerts: list[dict[str, Any]] = []
    if "repeating_fault" in allowed:
        alerts.extend(rule_repeating_faults(conn, now, role, user_id, cfg))
    if "low_stock" in allowed:
        alerts.extend(rule_low_stock(conn, now, role, user_id, cfg))
    if "overdue_handover" in allowed:
        alerts.extend(rule_overdue_handover(conn, now, role, user_id, cfg))

    # Deterministik sıralama: tipi və sonra entity_id görə.
    alerts.sort(key=lambda a: (TYPE_ORDER.get(a["type"], 99), a["entity_id"]))

    # Dublicat alert_key-əni çıkart.
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for a in alerts:
        if a["alert_key"] not in seen:
            seen.add(a["alert_key"])
            unique.append(a)

    summary = {
        "total": len(unique),
        "by_type": {
            "repeating_fault": sum(1 for a in unique if a["type"] == "repeating_fault"),
            "low_stock": sum(1 for a in unique if a["type"] == "low_stock"),
            "overdue_handover": sum(1 for a in unique if a["type"] == "overdue_handover"),
        },
    }

    return unique, summary
