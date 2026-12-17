"""F4 · İdarə paneli (baş mühəndis).

READ-ONLY dashboard. Yeni DB cədvəli yaratmır və heç bir cədvəli dəyişdirmir.
E1 (növbə), E4 (nasazlıq), E6 (anbar) və F2 (xəbərdarlıq) modullarının
mövcud məlumat və servis funksiyalarından istifadə eder.

Marşrutlar:
    GET /idare              HTML dashboard (yalnız BAS_MUH və NOV_REIS)
    GET /api/dashboard      JSON müqaviləsi (eyni rol filteri)
    GET /openapi/f4.yaml    OpenAPI 3.0.3 sənədi
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from flask import Blueprint, current_app, jsonify, render_template, send_from_directory
from flask_login import current_user

from .alerts import BAKU_TZ, _load_config, get_alerts as _compute_alerts
from .models import connect

bp = Blueprint("idare", __name__)

# Yalnız baş mühəndis və növbə rəisinin girişə icazəsi var.
ALLOWED_ROLES = frozenset({"BAS_MUH", "NOV_REIS"})

# Anbar xəbərdarlığını görmək hüququ — F2 rule_low_stock ilə eyni.
LOW_STOCK_ROLES = frozenset({"BAS_MUH", "ANBARDAR"})

DOWNTIME_PERIOD_HOURS = 24


def _check_auth():
    if not current_user.is_authenticated:
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "UNAUTHORIZED",
                        "message": "Autentifikasiya tələb olunur.",
                    },
                }
            ),
            401,
        )
    role = getattr(current_user, "vezife_kodu", None)
    if role not in ALLOWED_ROLES:
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "FORBIDDEN",
                        "message": "Bu səhifəyə giriş hüququnuz yoxdur.",
                    },
                }
            ),
            403,
        )
    return None


@bp.get("/idare")
def idare():
    err = _check_auth()
    if err is not None:
        if err[1] == 401:
            return current_app.login_manager.unauthorized()
        return err
    return render_template("idare.html")


@bp.get("/api/dashboard")
def api_dashboard():
    err = _check_auth()
    if err is not None:
        return err

    role = getattr(current_user, "vezife_kodu", None)
    user_id = int(current_user.id)
    now = datetime.now(BAKU_TZ).replace(microsecond=0)

    try:
        cfg = _load_config()
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        current_app.logger.exception("F4 konfiqurasiya xətası")
        return (
            jsonify(
                {
                    "success": False,
                    "error": {"code": "CONFIG_ERROR", "message": "Konfiqurasiya düzgün deyil."},
                }
            ),
            500,
        )

    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    try:
        data = gather_dashboard_data(conn, now, role, user_id, cfg)
    except sqlite3.Error:
        current_app.logger.exception("F4 dashboard DB xətası")
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "DB_ERROR",
                        "message": "Məlumatlar oxunarka xəta baş verdi.",
                    },
                }
            ),
            500,
        )
    finally:
        conn.close()

    return jsonify(
        {
            "success": True,
            "message": "İdarə panelinin məlumatları qaytarıldı.",
            "data": data,
        }
    )


@bp.get("/openapi/f4.yaml")
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "f4.yaml", mimetype="application/yaml")


# --------------------------------------------------------------------------- #
# Servis funksiyası — read-only, conn və now parametri ilə test edilə bilər
# --------------------------------------------------------------------------- #

def gather_dashboard_data(conn, now, role, user_id, cfg):
    """Dashboard-u construct edən bütün məlumatları toplayır. Read-only."""
    result = {
        "checked_at": now.isoformat(),
        "summary": {
            "on_duty_staff_count": 0,
            "scheduled_staff_count": 0,
            "open_fault_count": 0,
            "critical_fault_count": 0,
            "low_stock_count": 0,
            "active_alert_count": 0,
        },
        "active_shift": None,
        "on_duty_staff": [],
        "scheduled_staff": [],
        "open_faults": [],
        "zone_downtime": [],
        "low_stock": [],
        "alerts": [],
        "downtime_period": {
            "type": "last_24_hours",
            "start": (now - timedelta(hours=DOWNTIME_PERIOD_HOURS)).isoformat(),
            "end": now.isoformat(),
        },
        "links": {"plan": "/plan"},
    }

    # 1. Aktiv növbə və faktiki qeyd edilmiş heyət
    active_shift = _get_active_shift(conn)
    if active_shift:
        result["active_shift"] = {
            "id": active_shift["id"],
            "brigade": active_shift["briqada"],
            "supervisor_id": active_shift["novbe_reisi_id"],
            "supervisor_name": active_shift["novbe_reisi_ad"],
            "started_at": active_shift["baslama"],
            "status": active_shift["status"],
            "status_label": {
                "qebulda": "Qəbuldə",
                "aciq": "Açıq",
                "tehvilde": "Təhvildə",
            }.get(active_shift["status"], active_shift["status"]),
        }
        shift_id = active_shift["id"]
        brigade = active_shift["briqada"]

        # Faktiki udział edən heyət: shift_checks cədvəlində shift_id ilə bağlı,
        # unikal user_id olan istifadəçilər.
        staff = _get_on_duty_staff(conn, shift_id)
        result["on_duty_staff"] = staff
        result["summary"]["on_duty_staff_count"] = len(staff)

        # Planlaşdırılmış heyət: eyni briqadadakı bütün active istifadəçilər.
        scheduled = _get_scheduled_staff(conn, brigade)
        result["scheduled_staff"] = scheduled
        result["summary"]["scheduled_staff_count"] = len(scheduled)

        # Növbə rəisinin iştirakı ayrıca göstərilir.
        result["active_shift"]["supervisor_on_duty"] = any(
            s["id"] == active_shift["novbe_reisi_id"] for s in staff
        )

    # 2. Açıq nasazlıqlar (kritikliyə görə, obyekt səviyyəli səlahiyyətlə)
    faults = _get_open_faults(conn, role, user_id)
    result["open_faults"] = faults
    result["summary"]["open_fault_count"] = len(faults)
    result["summary"]["critical_fault_count"] = sum(
        1 for f in faults if f["criticality"] == "A"
    )

    # 3. Zonalar üzrə dayanma (aktiv + son 24 saatda bağlanmış)
    result["zone_downtime"] = _get_zone_downtime(conn, now)

    # 4. Anbar xəbərdarlığı — F2 rule_low_stock Hüququ ilə eyni
    if role in LOW_STOCK_ROLES:
        result["low_stock"] = _get_low_stock(conn)
        result["summary"]["low_stock_count"] = len(result["low_stock"])

    # 5. Qayda əsaslı xəbərdarlıqlar (F2 servisindən direct çağırış)
    alerts, _ = _compute_alerts(conn, now, role, user_id, cfg)
    result["alerts"] = alerts
    result["summary"]["active_alert_count"] = len(alerts)

    # 6. Zavod Sağlamlıq Skoru (0–100) və analitik xülasələr (UI qrafikləri üçün)
    result["health_score"] = _compute_health_score(result)
    result["production_summary"] = _get_production_summary(conn)
    result["fault_breakdown"] = _get_fault_breakdown(faults)
    result["trend_series"] = _get_trend_series(conn, now)

    return result


def _get_active_shift(conn):
    row = conn.execute(
        """
        SELECT s.id, s.briqada, s.baslama, s.status, s.novbe_reisi_id,
               u.ad AS novbe_reisi_ad
        FROM shifts s
        JOIN users u ON u.id = s.novbe_reisi_id
        WHERE s.status IN ('qebulda', 'aciq', 'tehvilde')
        ORDER BY CASE s.status
            WHEN 'tehvilde' THEN 1
            WHEN 'aciq' THEN 2
            WHEN 'qebulda' THEN 3
        END, s.id DESC
        LIMIT 1
        """
    ).fetchone()
    return dict(row) if row else None


def _get_on_duty_staff(conn, shift_id: int):
    """Faktiki iştirakı qeyd edilmiş heyət: shift_checks-də shift_id ilə bağlı
    unikal user_id olan istifadəçilər. Faktiki CATMAQ sübutu.shift_checks
    cədvəli。”
    """
    rows = conn.execute(
        """
        SELECT DISTINCT u.id, u.login, u.ad, u.vezife_kodu, u.briqada
        FROM shift_checks sc
        JOIN users u ON u.id = sc.user_id
        WHERE sc.shift_id = ? AND u.active = 1
        ORDER BY u.vezife_kodu, u.ad
        """,
        (shift_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "login": r["login"],
            "name": r["ad"],
            "role": r["vezife_kodu"],
            "brigade": r["briqada"],
        }
        for r in rows
    ]


def _get_scheduled_staff(conn, brigade: str):
    """Planlaşdırılmış heyət: eyni briqadadakı bütün active istifadəçilər.
    Bu Factoriki iştirakı tæsdiqlämir, yalnız planı göstərir.
    """
    rows = conn.execute(
        """
        SELECT id, login, ad, vezife_kodu, briqada, active
        FROM users
        WHERE briqada = ? AND active = 1
        ORDER BY vezife_kodu, ad
        """,
        (brigade,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "login": r["login"],
            "name": r["ad"],
            "role": r["vezife_kodu"],
            "brigade": r["briqada"],
        }
        for r in rows
    ]


def _get_open_faults(conn, role, user_id):
    scope, params = _scope_clause(conn, role, user_id)
    sql = """
        SELECT f.id, f.qurgu_tag, f.komponent_tag, f.nov_kodu, f.tesvir, f.status,
               f.dayanma, f.dayanma_deq, f.acilma, f.texnik_id, f.acan_id,
               e.ad AS equipment_name, e.zona_kodu, e.kritiklik,
               ft.ad AS fault_type_name,
               u_texnik.ad AS texnik_ad, u_acan.ad AS acan_ad
        FROM faults f
        JOIN equipment e ON e.tag = f.qurgu_tag
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        LEFT JOIN users u_texnik ON u_texnik.id = f.texnik_id
        LEFT JOIN users u_acan ON u_acan.id = f.acan_id
        WHERE f.status <> 'baglandi'
    """
    if scope:
        sql += " AND (" + scope + ")"
    sql += (
        " ORDER BY CASE e.kritiklik WHEN 'A' THEN 1 WHEN 'B' THEN 2 "
        "WHEN 'C' THEN 3 ELSE 4 END, f.id ASC"
    )

    rows = conn.execute(sql, params).fetchall()
    faults = []
    status_map = {
        "aciq": "Açıq",
        "qebul": "Qəbul edildi",
        "icrada": "İcrada",
        "baglandi": "Bağlandı",
    }
    for r in rows:
        faults.append(
            {
                "id": r["id"],
                "equipment_tag": r["qurgu_tag"],
                "equipment_name": r["equipment_name"],
                "zone_code": r["zona_kodu"],
                "criticality": r["kritiklik"],
                "fault_code": r["nov_kodu"],
                "fault_type_name": r["fault_type_name"],
                "status": r["status"],
                "status_label": status_map.get(r["status"], r["status"]),
                "assigned_to": r["texnik_ad"],
                "opened_by": r["acan_ad"],
                "opened_at": r["acilma"],
                "has_downtime": bool(r["dayanma"]),
                "downtime_minutes": r["dayanma_deq"],
                "source_url": "/nasazliq/" + str(r["id"]),
            }
        )
    return faults


def _scope_clause(conn, role, user_id):
    """E4-_scope_clause obyekt səviyyəli səlahiyyət məntikindən istifadə."""
    try:
        from .faults import _scope_clause as e4_scope

        return e4_scope(conn, role, user_id)
    except Exception:
        if role in {"NOV_REIS", "BAS_MUH"}:
            return "", []
        return "f.acan_id = ?", [user_id]


def _get_zone_downtime(conn, now):
    zones = {}
    zone_rows = conn.execute("SELECT kod, ad FROM zones ORDER BY kod").fetchall()
    for z in zone_rows:
        zones[z["kod"]] = {
            "zone_code": z["kod"],
            "zone_name": z["ad"],
            "recorded_downtime_minutes": 0,
            "active_downtime_faults": 0,
            "open_fault_count": 0,
        }

    # Aktiv dayanma: dayanma=1 və status != baglandi
    active_rows = conn.execute(
        """
        SELECT e.zona_kodu, COUNT(*) AS cnt
        FROM faults f
        JOIN equipment e ON e.tag = f.qurgu_tag
        WHERE f.dayanma = 1 AND f.status <> 'baglandi'
        GROUP BY e.zona_kodu
        """
    ).fetchall()
    for r in active_rows:
        if r["zona_kodu"] in zones:
            zones[r["zona_kodu"]]["active_downtime_faults"] = r["cnt"]

    # Tarixi: son 24 saatda baglandi və dayanma_deq var.
    # Gələcək tarixli qeydlər daxil edilmir (baglanma <= now).
    since = (now - timedelta(hours=DOWNTIME_PERIOD_HOURS)).isoformat()
    hist_rows = conn.execute(
        """
        SELECT e.zona_kodu, COALESCE(SUM(f.dayanma_deq), 0) AS total_min
        FROM faults f
        JOIN equipment e ON e.tag = f.qurgu_tag
        WHERE f.status = 'baglandi'
          AND f.baglanma IS NOT NULL
          AND f.baglanma >= ?
          AND f.baglanma <= ?
        GROUP BY e.zona_kodu
        """,
        (since, now.isoformat()),
    ).fetchall()
    for r in hist_rows:
        if r["zona_kodu"] in zones:
            zones[r["zona_kodu"]]["recorded_downtime_minutes"] = int(
                r["total_min"] or 0
            )

    # Açıq nasazlıq sayı zonaya görə
    open_rows = conn.execute(
        """
        SELECT e.zona_kodu, COUNT(*) AS cnt
        FROM faults f
        JOIN equipment e ON e.tag = f.qurgu_tag
        WHERE f.status <> 'baglandi'
        GROUP BY e.zona_kodu
        """
    ).fetchall()
    for r in open_rows:
        if r["zona_kodu"] in zones:
            zones[r["zona_kodu"]]["open_fault_count"] = r["cnt"]

    return [zones[k] for k in sorted(zones)]


def _get_low_stock(conn):
    """Mövcud E6 stock.minimumdan_asagi() funksiyasından istifadə."""
    from .stock import minimumdan_asagi

    parts = minimumdan_asagi(conn)
    return [
        {
            "code": p["code"],
            "name": p["name"],
            "balance": p["balance"],
            "minimum": p["min"],
            "unit": p["unit"],
        }
        for p in parts
    ]


def _compute_health_score(data: dict[str, Any]) -> dict[str, Any]:
    """Zavodun cari sağlamlıq indeksini (0–100) canlı göstəricilərə görə hesablayır."""
    summary = data.get("summary") or {}
    zones = data.get("zone_downtime") or []
    alerts = data.get("alerts") or []

    active_downtime = sum(int(z.get("active_downtime_faults") or 0) for z in zones)
    downtime_24h = sum(int(z.get("recorded_downtime_minutes") or 0) for z in zones)
    critical_faults = int(summary.get("critical_fault_count") or 0)
    open_faults = int(summary.get("open_fault_count") or 0)
    other_faults = max(0, open_faults - critical_faults)
    low_stock = int(summary.get("low_stock_count") or 0)
    high_alerts = sum(1 for a in alerts if a.get("severity") == "high")

    penalty = (
        min(42, active_downtime * 18)
        + min(30, critical_faults * 10)
        + min(16, other_faults * 3)
        + min(12, low_stock * 3)
        + min(12, high_alerts * 4)
    )
    score = max(0, min(100, 100 - penalty))

    if score >= 80:
        status, label = "optimal", "Stabil işləyir"
    elif score >= 55:
        status, label = "warning", "Diqqət tələb edir"
    else:
        status, label = "critical", "Kritik vəziyyət"

    return {
        "score": score,
        "status": status,
        "label": label,
        "active_downtime_count": active_downtime,
        "downtime_minutes_24h": downtime_24h,
    }


def _get_production_summary(conn) -> dict[str, Any]:
    """Təhvil hesabatları üzrə şokolad istehsalı bölgüsü (kq)."""
    labels = {"tund": "Tünd şokolad", "sudlu": "Südlü şokolad", "ag": "Ağ şokolad"}
    totals = {"tund": 0.0, "sudlu": 0.0, "ag": 0.0}
    rows = conn.execute(
        """
        SELECT hp.mehsul, COALESCE(SUM(hp.miqdar_kq), 0) AS total_kg
        FROM handover_production hp
        GROUP BY hp.mehsul
        """
    ).fetchall()
    for r in rows:
        code = r["mehsul"]
        if code in totals:
            totals[code] = round(float(r["total_kg"] or 0.0), 1)

    total_kg = round(sum(totals.values()), 1)
    by_product = []
    for code in ("tund", "sudlu", "ag"):
        kg = totals[code]
        share = round((kg / total_kg) * 100, 1) if total_kg > 0 else 0.0
        by_product.append(
            {
                "code": code,
                "label": labels[code],
                "kg": kg,
                "share_pct": share,
            }
        )
    return {"total_kg": total_kg, "by_product": by_product}


def _get_fault_breakdown(open_faults: list[dict[str, Any]]) -> dict[str, Any]:
    """Açıq nasazlıqların kritiklik və status bölgüsü."""
    by_crit = {"A": 0, "B": 0, "C": 0}
    by_status = {"aciq": 0, "qebul": 0, "icrada": 0}
    for f in open_faults:
        c = f.get("criticality")
        if c in by_crit:
            by_crit[c] += 1
        s = f.get("status")
        if s in by_status:
            by_status[s] += 1
    return {"by_criticality": by_crit, "by_status": by_status}


def _get_trend_series(conn, now: datetime) -> dict[str, Any]:
    """Son 7, 14 və 30 gün üzrə gündəlik istehsal (kq) və dayanma/nasazlıq seriyası."""
    prod_by_day: dict[str, float] = {}
    rows = conn.execute(
        """
        SELECT substr(COALESCE(h.vaxt, s.baslama), 1, 10) AS gun,
               COALESCE(SUM(hp.miqdar_kq), 0) AS kg
        FROM handover_production hp
        JOIN handovers h ON h.id = hp.handover_id
        JOIN shifts s ON s.id = h.shift_id
        GROUP BY gun
        """
    ).fetchall()
    for r in rows:
        if r["gun"]:
            prod_by_day[r["gun"]] = round(float(r["kg"] or 0.0), 1)

    fault_by_day: dict[str, int] = {}
    down_by_day: dict[str, int] = {}
    frows = conn.execute(
        """
        SELECT substr(acilma, 1, 10) AS gun,
               COUNT(*) AS cnt,
               COALESCE(SUM(COALESCE(dayanma_deq, 0)), 0) AS dmin
        FROM faults
        GROUP BY gun
        """
    ).fetchall()
    for r in frows:
        if r["gun"]:
            fault_by_day[r["gun"]] = int(r["cnt"] or 0)
            down_by_day[r["gun"]] = int(r["dmin"] or 0)

    def build_window(days: int) -> dict[str, Any]:
        dates: list[str] = []
        labels: list[str] = []
        prod_vals: list[float] = []
        prev_prod_vals: list[float] = []
        fault_vals: list[int] = []
        down_vals: list[int] = []

        for offset in range(days - 1, -1, -1):
            d = (now - timedelta(days=offset)).date()
            iso = d.isoformat()
            prev_iso = (d - timedelta(days=days)).isoformat()
            dates.append(iso)
            labels.append(d.strftime("%d.%m"))
            prod_vals.append(prod_by_day.get(iso, 0.0))
            prev_prod_vals.append(prod_by_day.get(prev_iso, 0.0))
            fault_vals.append(fault_by_day.get(iso, 0))
            down_vals.append(down_by_day.get(iso, 0))

        # Əgər əvvəlki dövr boşdursa, orta xətt kimi cari dövrün ortalamasını hesabla
        avg_val = round(sum(prod_vals) / max(1, sum(1 for v in prod_vals if v > 0)), 1) if any(prod_vals) else 0.0
        if not any(prev_prod_vals) and avg_val > 0:
            prev_prod_vals = [avg_val for _ in prod_vals]

        return {
            "days": days,
            "dates": dates,
            "labels": labels,
            "production_kg": prod_vals,
            "previous_kg": prev_prod_vals,
            "fault_counts": fault_vals,
            "downtime_minutes": down_vals,
            "total_production_kg": round(sum(prod_vals), 1),
            "total_faults": sum(fault_vals),
            "total_downtime_minutes": sum(down_vals),
        }

    return {
        "7": build_window(7),
        "14": build_window(14),
        "30": build_window(30),
    }
