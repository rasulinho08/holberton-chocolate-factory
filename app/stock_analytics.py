"""BAS_MUH · Anbar analitikası (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/stock/analytics   — anbar analitikası (qalığa görə, mədaxil/mexaric, sərfiyyat)

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
    - Mövcud E6 stock_balances görünüşindən istifadə olunur.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("stock_analytics", __name__)


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.get("/monitor/stock")
@api_auth("directory", "oxu", mutasiya=False)
def stock_screen():
    return render_template("stock_analytics/stock.html")


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/api/stock/analytics")
@api_auth("directory", "oxu", mutasiya=False)
def stock_analytics():
    """Anbar analitikası: minimumdan aşağı, ən çox istifadə olunan, mədaxil/mexaric tarixi."""
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    where = []
    params = []

    if date_from:
        where.append("substr(sm.vaxt, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(sm.vaxt, 1, 10) <= ?")
        params.append(date_to)

    where_clause = " AND ".join(where) if where else "1 = 1"

    conn = _db()
    try:
        # Minimumdan aşağı hissələr
        low_stock = conn.execute(
            """
            SELECT kod, ad, kateqoriya, vahid, qaliq, min_qaliq, max_qaliq, ref
            FROM stock_balances
            WHERE qaliq < min_qaliq
            ORDER BY kod
            """
        ).fetchall()

        # Anbar hərəkətləri (son 200)
        moves = conn.execute(
            f"""
            SELECT sm.id, sm.ehtiyat_hisse_kodu, sm.miqdar, sm.nov, sm.vaxt, sm.qeyd,
                   sp.ad AS part_name, sp.vahid,
                   u.login AS user_login, u.ad AS user_name,
                   f.qurgu_tag AS equipment_tag
            FROM stock_moves sm
            JOIN spare_parts sp ON sp.kod = sm.ehtiyat_hisse_kodu
            LEFT JOIN users u ON u.id = sm.user_id
            LEFT JOIN faults f ON f.id = sm.nasazliq_id
            WHERE {where_clause}
            ORDER BY sm.vaxt DESC
            LIMIT 200
            """,
            params,
        ).fetchall()

        # Mədaxil və mexaric cəmi
        in_out = conn.execute(
            f"""
            SELECT
                COALESCE(SUM(CASE WHEN sm.nov = 'medaxil' THEN sm.miqdar ELSE 0 END), 0) AS total_in,
                COALESCE(SUM(CASE WHEN sm.nov = 'mexaric' THEN -sm.miqdar ELSE 0 END), 0) AS total_out,
                COUNT(CASE WHEN sm.nov = 'medaxil' THEN 1 END) AS receipt_count,
                COUNT(CASE WHEN sm.nov = 'mexaric' THEN 1 END) AS issue_count
            FROM stock_moves sm
            WHERE {where_clause}
            """,
            params,
        ).fetchone()

        # Ən çox istifadə olunan hissələr (mexaric üzrə)
        top_usage = conn.execute(
            f"""
            SELECT
                sm.ehtiyat_hisse_kodu AS part_code,
                sp.ad AS part_name,
                sp.vahid AS unit,
                COALESCE(SUM(-sm.miqdar), 0) AS total_issued,
                COUNT(*) AS issue_count
            FROM stock_moves sm
            JOIN spare_parts sp ON sp.kod = sm.ehtiyat_hisse_kodu
            WHERE sm.nov = 'mexaric'
              {f"AND {where_clause}" if where_clause != "1 = 1" else ""}
            GROUP BY sm.ehtiyat_hisse_kodu
            ORDER BY total_issued DESC
            LIMIT 20
            """,
            params,
        ).fetchall()

        # Sifariş ehtiyacı olan hissələr (qaliq < min_qaliq)
        reorder = conn.execute(
            """
            SELECT kod, ad, kateqoriya, vahid, qaliq, min_qaliq, max_qaliq,
                   (max_qaliq - qaliq) AS suggested_order
            FROM stock_balances
            WHERE qaliq < min_qaliq
            ORDER BY kod
            """
        ).fetchall()
    finally:
        conn.close()

    low_stock_list = []
    for r in low_stock:
        low_stock_list.append({
            "part_code": r["kod"],
            "part_name": r["ad"],
            "category": r["kateqoriya"],
            "unit": r["vahid"],
            "balance": r["qaliq"],
            "min": r["min_qaliq"],
            "max": r["max_qaliq"],
            "shelf": r["ref"],
        })

    moves_list = []
    for r in moves:
        moves_list.append({
            "id": r["id"],
            "part_code": r["ehtiyat_hisse_kodu"],
            "part_name": r["part_name"],
            "unit": r["vahid"],
            "type": r["nov"],
            "quantity": r["miqdar"],
            "note": r["qeyd"],
            "timestamp": r["vaxt"],
            "user_login": r["user_login"],
            "user_name": r["user_name"],
            "equipment_tag": r["equipment_tag"],
        })

    top_usage_list = []
    for r in top_usage:
        top_usage_list.append({
            "part_code": r["part_code"],
            "part_name": r["part_name"],
            "unit": r["unit"],
            "total_issued": r["total_issued"],
            "issue_count": r["issue_count"],
        })

    reorder_list = []
    for r in reorder:
        reorder_list.append({
            "part_code": r["kod"],
            "part_name": r["ad"],
            "category": r["kateqoriya"],
            "unit": r["vahid"],
            "balance": r["qaliq"],
            "min": r["min_qaliq"],
            "max": r["max_qaliq"],
            "suggested_order": r["suggested_order"],
        })

    return jsonify({
        "success": True,
        "message": "Anbar analitikası qaytarıldı.",
        "data": {
            "low_stock": low_stock_list,
            "low_stock_count": len(low_stock_list),
            "reorder": reorder_list,
            "reorder_count": len(reorder_list),
            "moves": moves_list,
            "in_out": {
                "total_in": in_out["total_in"],
                "total_out": in_out["total_out"],
                "receipt_count": in_out["receipt_count"],
                "issue_count": in_out["issue_count"],
            },
            "top_usage": top_usage_list,
        },
    })


@bp.get("/openapi/stock_analytics.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "stock_analytics.yaml", mimetype="application/yaml")
