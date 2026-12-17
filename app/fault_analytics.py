"""BAS_MUH · Nasazlıq və qurğu analitikası (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/faults/analytics   — qurğular üzrə nasazlıq statistikası

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
    - MTTR və MTBF yalnız düzgün hesablanması üçün kifayət qədər faktiki
      məlumat varsa göstərilir.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("fault_analytics", __name__)


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.get("/monitor/faults")
@api_auth("directory", "oxu", mutasiya=False)
def faults_screen():
    return render_template("fault_analytics/faults.html")


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/api/faults/analytics")
@api_auth("directory", "oxu", mutasiya=False)
def fault_analytics():
    """Nasazlıq və qurğu analitikası: sayı, kritiklik, təkrarlanma, dayanma."""
    zone_code = (request.args.get("zone_code") or "").strip()
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    where = []
    params = []

    if zone_code:
        where.append("e.zona_kodu = ?")
        params.append(zone_code)
    if date_from:
        where.append("substr(f.acilma, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(f.acilma, 1, 10) <= ?")
        params.append(date_to)

    where_clause = " AND ".join(where) if where else "1 = 1"

    conn = _db()
    try:
        # Növbəti nömrə üzrə nasazlıq sayı
        equipment_stats = conn.execute(
            f"""
            SELECT
                f.qurgu_tag AS equipment_tag,
                e.ad AS equipment_name,
                e.zona_kodu,
                e.kritiklik,
                COUNT(*) AS fault_count,
                COALESCE(SUM(CASE WHEN f.status = 'baglandi' AND f.dayanma_deq IS NOT NULL THEN f.dayanma_deq ELSE 0 END), 0) AS total_downtime_min
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE {where_clause}
            GROUP BY f.qurgu_tag
            ORDER BY fault_count DESC
            LIMIT 50
            """,
            params,
        ).fetchall()

        # Status bölgüsü
        status_stats = conn.execute(
            f"""
            SELECT
                f.status,
                COUNT(*) AS count
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE {where_clause}
            GROUP BY f.status
            """,
            params,
        ).fetchall()

        # Kritiklik üzrə bölgüsü
        crit_stats = conn.execute(
            f"""
            SELECT
                e.kritiklik AS krit,
                COUNT(*) AS count
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE {where_clause}
            GROUP BY e.kritiklik
            """,
            params,
        ).fetchall()

        # Təkrarlanan qurğular (eyni qurğuda 2 və daha çox nasazlıq)
        repeating = conn.execute(
            f"""
            SELECT
                f.qurgu_tag AS equipment_tag,
                e.ad AS equipment_name,
                COUNT(*) AS fault_count
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE {where_clause}
            GROUP BY f.qurgu_tag
            HAVING COUNT(*) >= 2
            ORDER BY fault_count DESC
            LIMIT 20
            """,
            params,
        ).fetchall()

        # Texniklər üzrə tamamlanmış işlər
        tech_stats = conn.execute(
            f"""
            SELECT
                f.texnik_id,
                u.login AS tech_login,
                u.ad AS tech_name,
                COUNT(*) AS closed_count
            FROM faults f
            JOIN users u ON u.id = f.texnik_id
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE f.status = 'baglandi' AND f.texnik_id IS NOT NULL
              {f"AND {where_clause}" if where_clause != "1 = 1" else ""}
            GROUP BY f.texnik_id
            ORDER BY closed_count DESC
            LIMIT 20
            """,
            params,
        ).fetchall()

        # Zonalar üzrə dayanma (son 24 saat / seçilmiş interval)
        zone_downtime = conn.execute(
            f"""
            SELECT
                e.zona_kodu AS zone_code,
                z.ad AS zone_name,
                COUNT(*) AS open_fault_count,
                COALESCE(SUM(CASE WHEN f.status = 'baglandi' AND f.dayanma_deq IS NOT NULL THEN f.dayanma_deq ELSE 0 END), 0) AS total_downtime_min
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            JOIN zones z ON z.kod = e.zona_kodu
            WHERE {where_clause}
            GROUP BY e.zona_kodu
            ORDER BY e.zona_kodu
            """,
            params,
        ).fetchall()

        # MTTR (orta təmir müddəti): bağlanmış nasazlıqların dayanma_deq cəmi / sayı
        mttr_rows = conn.execute(
            f"""
            SELECT
                COUNT(*) AS closed_count,
                COALESCE(AVG(f.dayanma_deq), 0) AS mttr_min
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE f.status = 'baglandi'
              AND f.dayanma_deq IS NOT NULL
              {f"AND {where_clause}" if where_clause != "1 = 1" else ""}
            """,
            params,
        ).fetchone()

        # Toplam fault sayı
        total_faults = conn.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM faults f
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE {where_clause}
            """,
            params,
        ).fetchone()["total"]
    finally:
        conn.close()

    equipment_list = []
    for r in equipment_stats:
        equipment_list.append({
            "equipment_tag": r["equipment_tag"],
            "equipment_name": r["equipment_name"],
            "zone_code": r["zona_kodu"],
            "kritiklik": r["kritiklik"],
            "fault_count": r["fault_count"],
            "total_downtime_min": r["total_downtime_min"],
        })

    status_list = []
    for r in status_stats:
        status_list.append({
            "status": r["status"],
            "count": r["count"],
        })

    crit_list = []
    for r in crit_stats:
        crit_list.append({
            "kritiklik": r["krit"],
            "count": r["count"],
        })

    repeating_list = []
    for r in repeating:
        repeating_list.append({
            "equipment_tag": r["equipment_tag"],
            "equipment_name": r["equipment_name"],
            "fault_count": r["fault_count"],
        })

    tech_list = []
    for r in tech_stats:
        tech_list.append({
            "tech_id": r["texnik_id"],
            "tech_login": r["tech_login"],
            "tech_name": r["tech_name"],
            "closed_count": r["closed_count"],
        })

    zone_list = []
    for r in zone_downtime:
        zone_list.append({
            "zone_code": r["zone_code"],
            "zone_name": r["zone_name"],
            "open_fault_count": r["open_fault_count"],
            "total_downtime_min": r["total_downtime_min"],
        })

    return jsonify({
        "success": True,
        "message": "Nasazlıq və qurğu analitikası qaytarıldı.",
        "data": {
            "total_faults": total_faults,
            "by_equipment": equipment_list,
            "by_status": status_list,
            "by_criticality": crit_list,
            "repeating_equipment": repeating_list,
            "by_technician": tech_list,
            "zone_downtime": zone_list,
            "mttr": {
                "closed_count": mttr_rows["closed_count"],
                "mttr_minutes": round(mttr_rows["mttr_min"], 2) if mttr_rows["closed_count"] > 0 else None,
            },
        },
    })


@bp.get("/openapi/fault_analytics.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "fault_analytics.yaml", mimetype="application/yaml")
