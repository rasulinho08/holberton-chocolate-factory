"""BAS_MUH · İstehsalat analitikası (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/production/stats   — günlük, həftəlik və aylıq istehsal statistikası

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
    - Mövcud handover_production cədvəlindən istifadə olunur.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("production_stats", __name__)

MEHSULLAR = ("tund", "sudlu", "ag")


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.get("/monitor/production")
@api_auth("directory", "oxu", mutasiya=False)
def production_screen():
    return render_template("production_stats/production.html")


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/api/production/stats")
@api_auth("directory", "oxu", mutasiya=False)
def production_stats():
    """İstehsalat statistikası: günlük, həftəlik, aylıq, briqada üzrə müqayisə."""
    period = (request.args.get("period") or "daily").strip()
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()
    brigade = (request.args.get("brigade") or "").strip()

    if period not in ("daily", "weekly", "monthly"):
        raise ApiError(400, "VALIDATION_ERROR", "period: daily, weekly və ya monthly olmalıdır.")

    where = []
    params = []

    if date_from:
        where.append("substr(h.vaxt, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(h.vaxt, 1, 10) <= ?")
        params.append(date_to)
    if brigade:
        where.append("s.briqada = ?")
        params.append(brigade)

    where_clause = " AND ".join(where) if where else "1 = 1"

    conn = _db()
    try:
        # Ümumi istehsal (bütün zaman)
        overall = conn.execute(
            f"""
            SELECT
                COUNT(*) AS shift_count,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'tund' THEN hp.miqdar_kq ELSE 0 END), 0) AS tund_kg,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'sudlu' THEN hp.miqdar_kq ELSE 0 END), 0) AS sudlu_kg,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'ag' THEN hp.miqdar_kq ELSE 0 END), 0) AS ag_kg,
                COALESCE(SUM(hp.miqdar_kq), 0) AS total_kg
            FROM handovers h
            JOIN shifts s ON s.id = h.shift_id
            JOIN handover_production hp ON hp.handover_id = h.id
            WHERE {where_clause}
            """,
            params,
        ).fetchone()

        # Gündəlik/qruqlama
        if period == "daily":
            group_sql = "substr(h.vaxt, 1, 10)"
        elif period == "weekly":
            group_sql = "strftime('%Y-%W', substr(h.vaxt, 1, 10))"
        else:
            group_sql = "substr(h.vaxt, 1, 7)"

        rows = conn.execute(
            f"""
            SELECT
                {group_sql} AS period_key,
                COUNT(*) AS shift_count,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'tund' THEN hp.miqdar_kq ELSE 0 END), 0) AS tund_kg,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'sudlu' THEN hp.miqdar_kq ELSE 0 END), 0) AS sudlu_kg,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'ag' THEN hp.miqdar_kq ELSE 0 END), 0) AS ag_kg,
                COALESCE(SUM(hp.miqdar_kq), 0) AS total_kg
            FROM handovers h
            JOIN shifts s ON s.id = h.shift_id
            JOIN handover_production hp ON hp.handover_id = h.id
            WHERE {where_clause}
            GROUP BY period_key
            ORDER BY period_key DESC
            LIMIT 200
            """,
            params,
        ).fetchall()

        # Briqada üzrə müqayisə
        brigade_rows = conn.execute(
            f"""
            SELECT
                s.briqada,
                COUNT(*) AS shift_count,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'tund' THEN hp.miqdar_kq ELSE 0 END), 0) AS tund_kg,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'sudlu' THEN hp.miqdar_kq ELSE 0 END), 0) AS sudlu_kg,
                COALESCE(SUM(CASE WHEN hp.mehsul = 'ag' THEN hp.miqdar_kq ELSE 0 END), 0) AS ag_kg,
                COALESCE(SUM(hp.miqdar_kq), 0) AS total_kg
            FROM handovers h
            JOIN shifts s ON s.id = h.shift_id
            JOIN handover_production hp ON hp.handover_id = h.id
            WHERE {where_clause}
            GROUP BY s.briqada
            ORDER BY s.briqada
            """,
            params,
        ).fetchall()
    finally:
        conn.close()

    series = []
    for r in rows:
        series.append({
            "period": r["period_key"],
            "shift_count": r["shift_count"],
            "tund_kg": r["tund_kg"],
            "sudlu_kg": r["sudlu_kg"],
            "ag_kg": r["ag_kg"],
            "total_kg": r["total_kg"],
        })

    brigade_stats = []
    for r in brigade_rows:
        brigade_stats.append({
            "brigade": r["briqada"],
            "shift_count": r["shift_count"],
            "tund_kg": r["tund_kg"],
            "sudlu_kg": r["sudlu_kg"],
            "ag_kg": r["ag_kg"],
            "total_kg": r["total_kg"],
        })

    return jsonify({
        "success": True,
        "message": "İstehsalat statistikası qaytarıldı.",
        "data": {
            "period": period,
            "overall": {
                "shift_count": overall["shift_count"],
                "tund_kg": overall["tund_kg"],
                "sudlu_kg": overall["sudlu_kg"],
                "ag_kg": overall["ag_kg"],
                "total_kg": overall["total_kg"],
            },
            "series": series,
            "by_brigade": brigade_stats,
        },
    })


@bp.get("/openapi/production_stats.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "production_stats.yaml", mimetype="application/yaml")
