"""BAS_MUH · İşçi heyəti monitorinqi (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/directory               — işçi siyahısı (axtarış, filtr, səhifələşmə)
    GET    /api/directory/options       — vəzifə və briqada seçimləri
    GET    /api/directory/<int:user_id> — işçi detalları və shift tarixi

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
    - İstifadəçi idarəsi (yaratma, deaktivasiya, parol sıfırlama) yalnız ADMIN
      rolu ilə qalıb; burada yoxdur.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("directory", __name__)

VALID_BRIGADES = ("A", "B", "C", "D", "E", "gunduz")


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


def _json_body():
    return {}


def _user_public(row):
    return {
        "id": row["id"],
        "login": row["login"],
        "name": row["ad"],
        "role_code": row["vezife_kodu"],
        "brigade": row["briqada"],
        "active": bool(row["active"]),
    }


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/monitor/staff")
@api_auth("directory", "oxu", mutasiya=False)
def staff_screen():
    return render_template("directory/staff.html")


@bp.get("/api/directory/csrf")
@api_auth("directory", "oxu", mutasiya=False)
def get_csrf():
    from .auth import csrf_token
    return _ok({"csrf_token": csrf_token(), "header": "X-CSRF-Token"}, "CSRF token")


@bp.get("/api/directory")
@api_auth("directory", "oxu", mutasiya=False)
def list_directory():
    """İşçi heyəti siyahısı: axtarış (login/ad), filtr (rol, brigada, aktivlik), səhifələşmə."""
    q = (request.args.get("q") or "").strip()
    role = (request.args.get("role") or "").strip()
    brigade = (request.args.get("brigade") or "").strip()
    active = (request.args.get("active") or "").strip()

    try:
        limit = int(request.args.get("limit", "50"))
        offset = int(request.args.get("offset", "0"))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "limit və offset tam ədəd olmalıdır.")
    if not 1 <= limit <= 200 or offset < 0:
        raise ApiError(400, "VALIDATION_ERROR", "limit 1–200, offset ≥ 0 olmalıdır.")

    where = []
    params = []

    if q:
        where.append("(login LIKE ? OR ad LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like])
    if role:
        where.append("vezife_kodu = ?")
        params.append(role)
    if brigade:
        where.append("briqada = ?")
        params.append(brigade)
    if active == "1":
        where.append("active = 1")
    elif active == "0":
        where.append("active = 0")

    where_sql = " WHERE " + " AND ".join(where) if where else ""

    conn = _db()
    try:
        total = conn.execute(
            f"SELECT COUNT(*) AS c FROM users{where_sql}", params
        ).fetchone()["c"]
        rows = conn.execute(
            f"""
            SELECT id, login, ad, vezife_kodu, briqada, active
            FROM users{where_sql}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (*params, limit, offset),
        ).fetchall()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "İşçi heyəti qaytarıldı.",
        "data": {
            "users": [_user_public(r) for r in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        },
    })


@bp.get("/api/directory/options")
@api_auth("directory", "oxu", mutasiya=False)
def get_options():
    """Vəzifə və brigada seçim listesi."""
    conn = _db()
    try:
        roles = conn.execute(
            "SELECT kod, ad FROM vezifeler ORDER BY kod"
        ).fetchall()
    finally:
        conn.close()
    return jsonify({
        "success": True,
        "message": "Seçimlər qaytarıldı.",
        "data": {
            "roles": [{"code": r["kod"], "name": r["ad"]} for r in roles],
            "brigades": list(VALID_BRIGADES),
        },
    })


@bp.get("/api/directory/<int:user_id>")
@api_auth("directory", "oxu", mutasiya=False)
def get_directory_user(user_id: int):
    """İşçi detalları və shift tarixi (son 10 shift)."""
    conn = _db()
    try:
        row = conn.execute(
            "SELECT id, login, ad, vezife_kodu, briqada, active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")

        shifts = conn.execute(
            """
            SELECT s.id, s.briqada, s.baslama, s.bitme, s.status,
                   h.id AS handover_id, h.qebul_eden_id
            FROM shifts s
            LEFT JOIN handovers h ON h.shift_id = s.id
            WHERE s.novbe_reisi_id = ?
            ORDER BY s.id DESC
            LIMIT 10
            """,
            (user_id,),
        ).fetchall()

        checks = conn.execute(
            """
            SELECT sc.id, sc.shift_id, sc.post_kodu, c.bend, sc.cavab, sc.qeyd, sc.vaxt
            FROM shift_checks sc
            JOIN checklist c ON c.id = sc.bend_id
            WHERE sc.user_id = ?
            ORDER BY sc.vaxt DESC
            LIMIT 10
            """,
            (user_id,),
        ).fetchall()

        faults = conn.execute(
            """
            SELECT f.id, f.qurgu_tag, f.nov_kodu, f.status, f.acilma, f.baglanma
            FROM faults f
            WHERE f.acan_id = ? OR f.texnik_id = ?
            ORDER BY f.acilma DESC
            LIMIT 10
            """,
            (user_id, user_id),
        ).fetchall()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "İstifadəçi detalları qaytarıldı.",
        "data": {
            "user": _user_public(row),
            "shifts": [dict(r) for r in shifts],
            "checks": [dict(r) for r in checks],
            "faults": [dict(r) for r in faults],
        },
    })


@bp.get("/openapi/directory.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "directory.yaml", mimetype="application/yaml")
