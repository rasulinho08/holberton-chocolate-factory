"""BAS_MUH · Çeklist monitorinqi (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/checklist/all              — bütün postların çeklist cavabları (filtr, səhifələşmə)
    GET    /api/checklist/post/<int:post_code> — konkret postun çeklist cavabları

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
    - Bu mərhələdə çeklist şablonlarının yaradılması, dəyişdirilməsi və silinməsi
      implementasiya edilmir.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("checklist_monitor", __name__)


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.get("/monitor/checklist")
@api_auth("directory", "oxu", mutasiya=False)
def checklist_screen():
    return render_template("checklist_monitor/checklist.html")


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


def _build_checklist_items(conn, where_clause, params, limit, offset):
    """Ortak cədvəl qurucu funksiya."""
    total = conn.execute(
        f"""
        SELECT COUNT(*) AS c
        FROM shift_checks sc
        WHERE {where_clause}
        """,
        params,
    ).fetchone()["c"]
    rows = conn.execute(
        f"""
        SELECT sc.id, sc.shift_id, sc.post_kodu, sc.bend_id, sc.cavab, sc.qeyd,
               sc.vaxt, sc.tedbir, sc.reis_qeyd,
               p.ad AS post_name, c.bend, u.login AS user_login, u.ad AS user_name,
               s.baslama AS shift_started_at, s.status AS shift_status
        FROM shift_checks sc
        JOIN checklist c ON c.id = sc.bend_id
        JOIN posts p ON p.kod = sc.post_kodu
        JOIN users u ON u.id = sc.user_id
        JOIN shifts s ON s.id = sc.shift_id
        WHERE {where_clause}
        ORDER BY sc.vaxt DESC
        LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    ).fetchall()

    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "shift_id": r["shift_id"],
            "post_code": r["post_kodu"],
            "post_name": r["post_name"],
            "item_id": r["bend_id"],
            "item_text": r["bend"],
            "answer": r["cavab"],
            "note": r["qeyd"],
            "timestamp": r["vaxt"],
            "action": r["tedbir"],
            "supervisor_note": r["reis_qeyd"],
            "operator_login": r["user_login"],
            "operator_name": r["user_name"],
            "shift_started_at": r["shift_started_at"],
            "shift_status": r["shift_status"],
            "is_negative": r["cavab"].strip().lower() in ("xeyr", "yox", "no", "0", "false"),
        })
    return items, total


@bp.get("/api/checklist/all")
@api_auth("directory", "oxu", mutasiya=False)
def list_all_checklists():
    """Bütün postların çeklist cavabları: növbə, tarix, post üzrə filtrləmə."""
    post_code = (request.args.get("post_code") or "").strip()
    shift_id = request.args.get("shift_id")
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()
    negative_only = request.args.get("negative_only", "").strip().lower() == "true"

    try:
        limit = int(request.args.get("limit", "50"))
        offset = int(request.args.get("offset", "0"))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "limit və offset tam ədəd olmalıdır.")
    if not 1 <= limit <= 200 or offset < 0:
        raise ApiError(400, "VALIDATION_ERROR", "limit 1–200, offset ≥ 0 olmalıdır.")

    where = []
    params = []

    if post_code:
        where.append("sc.post_kodu = ?")
        params.append(post_code)
    if shift_id:
        try:
            where.append("sc.shift_id = ?")
            params.append(int(shift_id))
        except ValueError:
            raise ApiError(400, "VALIDATION_ERROR", "shift_id tam ədəd olmalıdır.")
    if date_from:
        where.append("substr(sc.vaxt, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(sc.vaxt, 1, 10) <= ?")
        params.append(date_to)
    if negative_only:
        where.append("lower(sc.cavab) IN ('xeyr', 'yox', 'no', '0', 'false')")

    where_clause = " AND ".join(where) if where else "1 = 1"

    conn = _db()
    try:
        items, total = _build_checklist_items(conn, where_clause, params, limit, offset)
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Çeklist cavabları qaytarıldı.",
        "data": {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        },
    })


@bp.get("/api/checklist/post/<int:post_code>")
@api_auth("directory", "oxu", mutasiya=False)
def get_post_checklists(post_code: int):
    """Konkret postun bütün çeklist cavabları."""
    shift_id = request.args.get("shift_id")
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    try:
        limit = int(request.args.get("limit", "50"))
        offset = int(request.args.get("offset", "0"))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "limit və offset tam ədəd olmalıdır.")
    if not 1 <= limit <= 200 or offset < 0:
        raise ApiError(400, "VALIDATION_ERROR", "limit 1–200, offset ≥ 0 olmalıdır.")

    where = ["sc.post_kodu = ?"]
    params = [post_code]

    if shift_id:
        try:
            where.append("sc.shift_id = ?")
            params.append(int(shift_id))
        except ValueError:
            raise ApiError(400, "VALIDATION_ERROR", "shift_id tam ədəd olmalıdır.")
    if date_from:
        where.append("substr(sc.vaxt, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(sc.vaxt, 1, 10) <= ?")
        params.append(date_to)

    where_clause = " AND ".join(where)

    conn = _db()
    try:
        items, total = _build_checklist_items(conn, where_clause, params, limit, offset)
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": f"Post {post_code} üçün çeklist cavabları qaytarıldı.",
        "data": {
            "post_code": post_code,
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        },
    })


@bp.get("/openapi/checklist_monitor.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "checklist_monitor.yaml", mimetype="application/yaml")
