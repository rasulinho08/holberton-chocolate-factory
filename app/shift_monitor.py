"""BAS_MUH · Növbə monitorinqi (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/shifts/all               — bütün növbələr (filtr, səhifələşmə)
    GET    /api/shifts/<int:shift_id>    — bütün növbələrin detalları

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("shift_monitor", __name__)

VALID_BRIGADES = ("A", "B", "C", "D", "E", "gunduz")


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.get("/monitor/shifts")
@api_auth("directory", "oxu", mutasiya=False)
def shifts_screen():
    return render_template("shift_monitor/shifts.html")


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/api/shifts/all")
@api_auth("directory", "oxu", mutasiya=False)
def list_all_shifts():
    """Bütün növbələrin siyahısı: tarix, briqada, status üzrə filtrləmə."""
    brigade = (request.args.get("brigade") or "").strip()
    status = (request.args.get("status") or "").strip()
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    try:
        limit = int(request.args.get("limit", "50"))
        offset = int(request.args.get("offset", "0"))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "limit və offset tam ədəd olmalıdır.")
    if not 1 <= limit <= 200 or offset < 0:
        raise ApiError(400, "VALIDATION_ERROR", "limit 1–200, offset ≥ 0 olmalıdır.")

    where = []
    params = []

    if brigade:
        where.append("s.briqada = ?")
        params.append(brigade)
    if status:
        where.append("s.status = ?")
        params.append(status)
    if date_from:
        where.append("substr(s.baslama, 1, 10) >= ?")
        params.append(date_from)
    if date_to:
        where.append("substr(s.baslama, 1, 10) <= ?")
        params.append(date_to)

    where_sql = " WHERE " + " AND ".join(where) if where else ""

    conn = _db()
    try:
        total = conn.execute(
            f"""
            SELECT COUNT(*) AS c
            FROM shifts s
            {where_sql}
            """,
            params,
        ).fetchone()["c"]
        rows = conn.execute(
            f"""
            SELECT s.id, s.briqada, s.baslama, s.bitme, s.status,
                   u.login AS supervisor_login, u.ad AS supervisor_name
            FROM shifts s
            JOIN users u ON u.id = s.novbe_reisi_id
            {where_sql}
            ORDER BY s.id DESC
            LIMIT ? OFFSET ?
            """,
            (*params, limit, offset),
        ).fetchall()
    finally:
        conn.close()

    shifts = []
    for r in rows:
        shifts.append({
            "id": r["id"],
            "brigade": r["briqada"],
            "started_at": r["baslama"],
            "ended_at": r["bitme"],
            "status": r["status"],
            "supervisor_login": r["supervisor_login"],
            "supervisor_name": r["supervisor_name"],
        })

    return jsonify({
        "success": True,
        "message": "Bütün növbələr qaytarıldı.",
        "data": {
            "shifts": shifts,
            "total": total,
            "limit": limit,
            "offset": offset,
        },
    })


@bp.get("/api/shift-monitor/<int:shift_id>")
@api_auth("directory", "oxu", mutasiya=False)
def get_shift_details(shift_id: int):
    """Bütün növbənin detalları: handover, istehsal, dayanma, ceklist, nasazlıq."""
    conn = _db()
    try:
        shift = conn.execute(
            """
            SELECT s.id, s.briqada, s.baslama, s.bitme, s.status,
                   u.login AS supervisor_login, u.ad AS supervisor_name
            FROM shifts s
            JOIN users u ON u.id = s.novbe_reisi_id
            WHERE s.id = ?
            """,
            (shift_id,),
        ).fetchone()
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Növbə tapılmadı.")

        handover = conn.execute(
            """
            SELECT h.id, h.veren_id, h.qebul_eden_id, h.son_mehsul, h.qeyd, h.vaxt,
                   u1.login AS veren_login, u1.ad AS veren_name,
                   u2.login AS qebul_eden_login, u2.ad AS qebul_eden_name
            FROM handovers h
            LEFT JOIN users u1 ON u1.id = h.veren_id
            LEFT JOIN users u2 ON u2.id = h.qebul_eden_id
            WHERE h.shift_id = ?
            """,
            (shift_id,),
        ).fetchone()

        production = []
        if handover is not None:
            production = conn.execute(
                """
                SELECT mehsul, miqdar_kq
                FROM handover_production
                WHERE handover_id = ?
                ORDER BY id
                """,
                (handover["id"],),
            ).fetchall()

        stops = []
        if handover is not None:
            stops = conn.execute(
                """
                SELECT sebeb, baslama, bitme
                FROM handover_stops
                WHERE handover_id = ?
                ORDER BY id
                """,
                (handover["id"],),
            ).fetchall()

        checks = conn.execute(
            """
            SELECT sc.id, sc.post_kodu, c.bend, sc.cavab, sc.qeyd, sc.vaxt,
                   sc.tedbir, sc.reis_qeyd, u.login AS user_login, u.ad AS user_name
            FROM shift_checks sc
            JOIN checklist c ON c.id = sc.bend_id
            JOIN users u ON u.id = sc.user_id
            WHERE sc.shift_id = ?
            ORDER BY sc.post_kodu, c.sira
            """,
            (shift_id,),
        ).fetchall()

        faults = conn.execute(
            """
            SELECT f.id, f.qurgu_tag, f.nov_kodu, f.status, f.acilma, f.baglanma,
                   f.sebeb, f.gorulen_is, f.dayanma_deq
            FROM faults f
            WHERE substr(f.acilma, 1, 10) BETWEEN substr(?, 1, 10) AND COALESCE(?, substr(?, 1, 10))
            ORDER BY f.acilma
            """,
            (shift["baslama"], shift["bitme"], shift["baslama"]),
        ).fetchall()
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Növbə detalları qaytarıldı.",
        "data": {
            "shift": {
                "id": shift["id"],
                "brigade": shift["briqada"],
                "started_at": shift["baslama"],
                "ended_at": shift["bitme"],
                "status": shift["status"],
                "supervisor_login": shift["supervisor_login"],
                "supervisor_name": shift["supervisor_name"],
            },
            "handover": {
                "id": handover["id"] if handover else None,
                "veren_login": handover["veren_login"] if handover else None,
                "veren_name": handover["veren_name"] if handover else None,
                "qebul_eden_login": handover["qebul_eden_login"] if handover else None,
                "qebul_eden_name": handover["qebul_eden_name"] if handover else None,
                "son_mehsul": handover["son_mehsul"] if handover else None,
                "qeyd": handover["qeyd"] if handover else None,
                "vaxt": handover["vaxt"] if handover else None,
            } if handover else None,
            "production": [
                {"product": r["mehsul"], "quantity_kg": r["miqdar_kq"]}
                for r in production
            ],
            "stops": [
                {"reason": r["sebeb"], "started_at": r["baslama"], "ended_at": r["bitme"]}
                for r in stops
            ],
            "checklists": [
                {
                    "id": r["id"],
                    "post_code": r["post_kodu"],
                    "item": r["bend"],
                    "answer": r["cavab"],
                    "note": r["qeyd"],
                    "timestamp": r["vaxt"],
                    "action": r["tedbir"],
                    "supervisor_note": r["reis_qeyd"],
                    "operator_login": r["user_login"],
                    "operator_name": r["user_name"],
                }
                for r in checks
            ],
            "faults": [
                {
                    "id": r["id"],
                    "equipment_tag": r["qurgu_tag"],
                    "fault_code": r["nov_kodu"],
                    "status": r["status"],
                    "opened_at": r["acilma"],
                    "closed_at": r["baglanma"],
                    "cause": r["sebeb"],
                    "work_performed": r["gorulen_is"],
                    "downtime_minutes": r["dayanma_deq"],
                }
                for r in faults
            ],
        },
    })


@bp.get("/openapi/shift_monitor.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "shift_monitor.yaml", mimetype="application/yaml")
