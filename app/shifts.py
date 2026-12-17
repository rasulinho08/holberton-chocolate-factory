"""E1 - Növbə modulu (backend API).

JSON API, mövcud D4 auth/CSRF və C6 sxemi ilə işləyir.
E2 frontend bu modulun işinə daxil deyil.
"""

from __future__ import annotations

import hmac
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, Response, current_app, jsonify, request, send_from_directory, session
import os
from flask_login import current_user

from . import selahiyyet as sel
from .auth import CSRF_ACAR, csrf_token
from .models import connect

bp = Blueprint("shifts", __name__)

DB_STATUS_RECEIVING = "qebulda"
DB_STATUS_OPEN = "aciq"
DB_STATUS_HANDOVER_PENDING = "tehvilde"
DB_STATUS_CLOSED = "bagli"
DB_SHIFT_STATUSES = {DB_STATUS_RECEIVING, DB_STATUS_OPEN, DB_STATUS_HANDOVER_PENDING, DB_STATUS_CLOSED}

SHIFT_STATUS_DB_TO_API = {
    "qebulda": "receiving",
    "aciq": "open",
    "tehvilde": "handover_pending",
    "bagli": "closed",
}
SHIFT_STATUS_API_TO_DB = {v: k for k, v in SHIFT_STATUS_DB_TO_API.items()}
ANSWER_TYPE_DB_TO_API = {"he_yox": "yes_no", "reqem": "numeric"}
ACTION_DB_TO_API = {"ozum": "self_resolved", "reis": "reported_to_supervisor", "nasazliq": "fault_reported", "baxildi": "reviewed"}
ACTION_API_TO_DB = {v: k for k, v in ACTION_DB_TO_API.items()}
PRODUCT_DB_TO_API = {"tund": "dark", "sudlu": "milk", "ag": "white"}
PRODUCT_API_TO_DB = {v: k for k, v in PRODUCT_DB_TO_API.items()}
FAULT_STATUS_DB_TO_API = {"aciq": "open", "qebul": "accepted", "icrada": "in_progress", "bagli": "closed"}
WORK_STATUS_DB_TO_API = {"davam_edir": "in_progress", "tamam": "completed", "yarimciq": "incomplete"}
PRODUCT_DB_VALUES = {"tund", "sudlu", "ag"}
ACTION_DB_VALUES = {"ozum", "reis", "nasazliq", "baxildi"}
BAKU_TZ = timezone(timedelta(hours=4))


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


def _err(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    return _err(err)


@bp.errorhandler(400)
def _bad_request(_e):
    msg = "Sorğu düzgün deyil."
    if hasattr(_e, "description") and _e.description:
        msg = str(_e.description)
    return jsonify({"success": False, "error": {"code": "BAD_REQUEST", "message": msg}}), 400


@bp.errorhandler(404)
def _not_found(_e):
    return jsonify({"success": False, "error": {"code": "NOT_FOUND", "message": "Məlumat tapılmadı."}}), 404


@bp.errorhandler(405)
def _method_not_allowed(_e):
    return jsonify({"success": False, "error": {"code": "METHOD_NOT_ALLOWED", "message": "Metod icazəli deyil."}}), 405


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _now_iso():
    return datetime.now(BAKU_TZ).replace(microsecond=0).isoformat()


def _parse_iso(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "VALIDATION_ERROR", f"{field} tələb olunur.")
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} ISO formatda olmalıdır.") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BAKU_TZ)
    return dt


def _json_body():
    data = request.get_json(silent=True)
    if data is None:
        if request.data:
            raise ApiError(400, "INVALID_JSON", "JSON sorğusu düzgün deyil.")
        return {}
    if not isinstance(data, dict):
        raise ApiError(400, "INVALID_JSON", "JSON obyekt gözlənilir.")
    return data


def _csrf_qoruma():
    gozlenen = session.get(CSRF_ACAR)
    gelen = request.headers.get("X-CSRF-Token") or ""
    if not gelen:
        data = request.get_json(silent=True)
        if isinstance(data, dict):
            gelen = data.get("csrf_token") or ""
    if not gelen:
        gelen = request.form.get("csrf_token") or ""
    if not gozlenen or not gelen:
        raise ApiError(400, "CSRF_INVALID", "CSRF tokeni yoxdur və ya yanlışdır.")
    if not hmac.compare_digest(str(gozlenen), str(gelen)):
        raise ApiError(400, "CSRF_INVALID", "CSRF tokeni yoxdur və ya yanlışdır.")


def api_auth(modul="novbe", emel="oxu", mutasiya=False):
    def dekorator(view):
        @wraps(view)
        def sarici(*args, **kwargs):
            if not current_user.is_authenticated:
                return jsonify({"success": False, "error": {"code": "UNAUTHORIZED", "message": "Autentifikasiya tələb olunur."}}), 401
            if not getattr(current_user, "active", False):
                return jsonify({"success": False, "error": {"code": "FORBIDDEN", "message": "Hesab deaktivdir."}}), 403
            if not sel.icaze_var(getattr(current_user, "vezife_kodu", None), modul, emel):
                return jsonify({"success": False, "error": {"code": "FORBIDDEN", "message": "Bu əməliyyat üçün səlahiyyət yoxdur."}}), 403
            if mutasiya:
                _csrf_qoruma()
            return view(*args, **kwargs)
        return sarici
    return dekorator


def _row_dict(row):
    return dict(row) if row is not None else None


def _rows(rows):
    return [dict(r) for r in rows]


def _to_api_status(value):
    return SHIFT_STATUS_DB_TO_API.get(value, value)


def _to_api_answer_type(value):
    return ANSWER_TYPE_DB_TO_API.get(value, value)


def _to_api_action(value):
    return ACTION_DB_TO_API.get(value, value)


def _to_db_action(value, *, allow_reviewed=False):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION_ERROR", "action düzgün deyil.")
    v = value.strip().lower()
    if not v:
        return None
    mapped = ACTION_API_TO_DB.get(v)
    if mapped is None and v in ACTION_DB_VALUES:
        mapped = v
    if mapped is None:
        raise ApiError(400, "VALIDATION_ERROR", "action düzgün deyil.")
    if mapped == "baxildi" and not allow_reviewed:
        raise ApiError(403, "FORBIDDEN", "Baxıldı tədbirini yalnız növbə rəisi təyin edə bilər.")
    return mapped


def _to_api_product(value):
    return PRODUCT_DB_TO_API.get(value, value)


def _to_db_product(value, field="product"):
    if value in PRODUCT_API_TO_DB:
        return PRODUCT_API_TO_DB[value]
    if value in PRODUCT_DB_VALUES:
        return value
    raise ApiError(400, "VALIDATION_ERROR", f"{field} düzgün deyil.")


def _to_api_answer(value):
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in {"he", "bəli", "beli", "yes", "true", "1"}:
        return "yes"
    if v in {"yox", "xeyr", "no", "false", "0"}:
        return "no"
    return value


def _user_brief(user_id, conn):
    if user_id is None:
        return None
    row = conn.execute("SELECT id, login, ad, vezife_kodu, briqada FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "login": row["login"],
        "name": row["ad"],
        "role_code": row["vezife_kodu"],
        "brigade": row["briqada"],
    }


def _post_public(post):
    d = _row_dict(post)
    if d is None:
        return None
    return {
        "code": d.get("kod"),
        "name": d.get("ad"),
        "zones": d.get("zonalar"),
        "equipment": d.get("qurgular"),
        "location": d.get("yer"),
        "capacity": d.get("novbede_nefer"),
        "role_code": d.get("vezife_kodu"),
        "reason": d.get("sebeb"),
    }


def _checklist_item_public(item):
    d = _row_dict(item)
    return {
        "id": d.get("id"),
        "post_code": d.get("post_kodu"),
        "order": d.get("sira"),
        "item_text": d.get("bend"),
        "answer_type": _to_api_answer_type(d.get("cavab_tipi")),
        "unit": d.get("vahid"),
    }


def _shift_check_public(d):
    if d is None:
        return None
    return {
        "id": d.get("id"),
        "shift_id": d.get("shift_id"),
        "user_id": d.get("user_id"),
        "user_name": d.get("user_ad") or d.get("ad"),
        "user_login": d.get("user_login") or d.get("login"),
        "post_code": d.get("post_kodu"),
        "item_id": d.get("bend_id"),
        "order": d.get("sira"),
        "item_text": d.get("bend"),
        "answer": _to_api_answer(d.get("cavab")),
        "note": d.get("qeyd"),
        "timestamp": d.get("vaxt"),
        "action": _to_api_action(d.get("tedbir")),
        "fault_id": d.get("nasazliq_id"),
        "supervisor_note": d.get("reis_qeyd"),
    }


def _shift_public(shift):
    d = _row_dict(shift)
    if d is None:
        return None
    return {
        "id": d.get("id"),
        "brigade": d.get("briqada"),
        "supervisor_id": d.get("novbe_reisi_id"),
        "supervisor_name": d.get("novbe_reisi_ad"),
        "supervisor_login": d.get("novbe_reisi_login"),
        "supervisor_brigade": d.get("novbe_reisi_briqada"),
        "started_at": d.get("baslama"),
        "ended_at": d.get("bitme"),
        "status": _to_api_status(d.get("status")),
    }


def _shift_by_id(conn, shift_id: int):
    return conn.execute(
        """
        SELECT s.*, u.ad AS novbe_reisi_ad, u.login AS novbe_reisi_login, u.briqada AS novbe_reisi_briqada
        FROM shifts s
        JOIN users u ON u.id = s.novbe_reisi_id
        WHERE s.id = ?
        """,
        (shift_id,),
    ).fetchone()


def _active_shift(conn):
    return conn.execute(
        """
        SELECT s.*, u.ad AS novbe_reisi_ad, u.login AS novbe_reisi_login, u.briqada AS novbe_reisi_briqada
        FROM shifts s
        JOIN users u ON u.id = s.novbe_reisi_id
        WHERE s.status IN ('qebulda','aciq','tehvilde')
        ORDER BY CASE s.status WHEN 'tehvilde' THEN 1 WHEN 'aciq' THEN 2 WHEN 'qebulda' THEN 3 END, s.id DESC
        LIMIT 1
        """
    ).fetchone()


def _current_shift_for_user(conn):
    row = conn.execute(
        """
        SELECT s.*, u.ad AS novbe_reisi_ad, u.login AS novbe_reisi_login, u.briqada AS novbe_reisi_briqada
        FROM shifts s
        JOIN users u ON u.id = s.novbe_reisi_id
        WHERE s.status IN ('qebulda','aciq','tehvilde') AND s.briqada = ?
        ORDER BY CASE s.status WHEN 'aciq' THEN 1 WHEN 'qebulda' THEN 2 WHEN 'tehvilde' THEN 3 END, s.id DESC
        LIMIT 1
        """,
        (current_user.briqada,),
    ).fetchone()
    if row is not None:
        return row
    return _active_shift(conn)


def _ensure_shift_access(conn, shift, *, write=False):
    if shift is None:
        raise ApiError(404, "SHIFT_NOT_FOUND", "Növbə tapılmadı.")
    rol = getattr(current_user, "vezife_kodu", None)
    if rol == "BAS_MUH":
        if write:
            raise ApiError(403, "FORBIDDEN", "Bu əməliyyat üçün səlahiyyət yoxdur.")
        return
    if rol in {"NOV_REIS", "OPER"}:
        if shift["briqada"] != current_user.briqada:
            if (not write) and rol == "NOV_REIS" and shift["status"] == DB_STATUS_HANDOVER_PENDING:
                return
            raise ApiError(403, "FORBIDDEN", "Başqa briqadanın növbəsinə müdaxilə icazəli deyil.")
        return
    if write:
        raise ApiError(403, "FORBIDDEN", "Bu əməliyyat üçün səlahiyyət yoxdur.")


def _get_post(conn, post_code: str):
    return conn.execute("SELECT * FROM posts WHERE kod = ?", (post_code,)).fetchone()


def _get_checklist_rows(conn, post_code: str):
    return conn.execute(
        """
        SELECT id, post_kodu, sira, bend, cavab_tipi, vahid
        FROM checklist
        WHERE post_kodu = ?
        ORDER BY sira, id
        """,
        (post_code,),
    ).fetchall()


def _get_post_state(conn, shift_id: int, post_code: str, capacity: int):
    total = conn.execute("SELECT COUNT(*) AS c FROM checklist WHERE post_kodu = ?", (post_code,)).fetchone()["c"]
    answered = conn.execute(
        "SELECT COUNT(*) AS c FROM shift_checks WHERE shift_id = ? AND post_kodu = ?",
        (shift_id, post_code),
    ).fetchone()["c"]
    negative = conn.execute(
        """
        SELECT COUNT(*) AS c FROM shift_checks
        WHERE shift_id = ? AND post_kodu = ? AND lower(cavab) IN ('xeyr','yox','no','0','false')
        """,
        (shift_id, post_code),
    ).fetchone()["c"]
    pending_review = conn.execute(
        """
        SELECT COUNT(*) AS c FROM shift_checks
        WHERE shift_id = ? AND post_kodu = ? AND lower(cavab) IN ('xeyr','yox','no','0','false')
          AND (tedbir = 'reis' OR (tedbir = 'nasazliq' AND nasazliq_id IS NULL))
          AND (reis_qeyd IS NULL OR trim(reis_qeyd) = '')
        """,
        (shift_id, post_code),
    ).fetchone()["c"]
    operators = conn.execute(
        """
        SELECT DISTINCT u.id, u.login, u.ad
        FROM shift_checks sc JOIN users u ON u.id = sc.user_id
        WHERE sc.shift_id = ? AND sc.post_kodu = ?
        ORDER BY u.ad
        """,
        (shift_id, post_code),
    ).fetchall()
    return {
        "post_code": post_code,
        "checklist_total": total,
        "answered": answered,
        "remaining": max(total - answered, 0),
        "negative_answers": negative,
        "pending_review": pending_review,
        "operators": [{"id": r["id"], "login": r["login"], "name": r["ad"]} for r in operators],
        "operator_count": len(operators),
        "capacity": capacity,
        "is_complete": total > 0 and answered >= total,
    }


def _handover_details_by_shift(conn, shift_id):
    row = conn.execute("SELECT * FROM handovers WHERE shift_id = ?", (shift_id,)).fetchone()
    if row is None:
        return None
    h = _row_dict(row)
    production = []
    for r in conn.execute(
        "SELECT mehsul, miqdar_kq FROM handover_production WHERE handover_id = ? ORDER BY mehsul", (h["id"],)
    ).fetchall():
        production.append({"product": _to_api_product(r["mehsul"]), "quantity_kg": r["miqdar_kq"]})
    downtime = []
    for r in conn.execute(
        "SELECT id, sebeb, baslama, bitme FROM handover_stops WHERE handover_id = ? ORDER BY id", (h["id"],)
    ).fetchall():
        downtime.append({"id": r["id"], "reason": r["sebeb"], "started_at": r["baslama"], "ended_at": r["bitme"]})
    return {
        "id": h.get("id"),
        "shift_id": h.get("shift_id"),
        "submitted_by_id": h.get("veren_id"),
        "submitted_by": _user_brief(h.get("veren_id"), conn),
        "accepted_by_id": h.get("qebul_eden_id"),
        "accepted_by": _user_brief(h.get("qebul_eden_id"), conn),
        "last_product": _to_api_product(h.get("son_mehsul")),
        "note": h.get("qeyd"),
        "submitted_at": h.get("vaxt"),
        "production": production,
        "downtime_records": downtime,
    }


def _shift_payload(conn, shift):
    if shift is None:
        return None
    payload = _shift_public(shift)
    payload["handover"] = _handover_details_by_shift(conn, shift["id"])
    return payload


def _require_open_shift(conn):
    shift = _current_shift_for_user(conn)
    if shift is None:
        raise ApiError(404, "SHIFT_NOT_FOUND", "Cari növbə tapılmadı.")
    _ensure_shift_access(conn, shift, write=True)
    if shift["status"] not in (DB_STATUS_RECEIVING, DB_STATUS_OPEN):
        raise ApiError(409, "SHIFT_STATUS_INVALID", "Bu əməliyyat cari növbənin statusunda icazəli deyil.")
    return shift


def _get_active_shift_conflict(conn):
    return conn.execute(
        "SELECT id, status, briqada FROM shifts WHERE status IN ('qebulda','aciq','tehvilde') ORDER BY id DESC LIMIT 1"
    ).fetchone()


def _validate_brigade(value):
    if value not in {"A", "B", "C", "D", "E"}:
        raise ApiError(400, "VALIDATION_ERROR", "Briqada düzgün deyil.")
    return value


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(400, "VALIDATION_ERROR", f"{field} rəqəm olmalıdır.")
    num = float(value)
    if math.isnan(num) or math.isinf(num):
        raise ApiError(400, "VALIDATION_ERROR", f"{field} düzgün rəqəm olmalıdır.")
    if num < 0:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} mənfi ola bilməz.")
    return num


def _normalize_check_answer(item, bend):
    answer = item.get("answer")
    answer_type = bend["cavab_tipi"]
    if answer_type == "he_yox":
        if not isinstance(answer, str):
            raise ApiError(400, "VALIDATION_ERROR", "Bəli/Xeyr cavabı mətn olmalıdır.")
        norm = answer.strip().lower()
        if norm in {"he", "bəli", "beli", "yes", "true", "1"}:
            return "he"
        if norm in {"yox", "xeyr", "no", "false", "0"}:
            return "yox"
        raise ApiError(400, "VALIDATION_ERROR", "Bəli/Xeyr cavabı düzgün deyil.")
    if isinstance(answer, bool) or not isinstance(answer, (int, float, str)):
        raise ApiError(400, "VALIDATION_ERROR", "Rəqəm cavabı düzgün deyil.")
    try:
        num = float(answer)
    except (TypeError, ValueError) as exc:
        raise ApiError(400, "VALIDATION_ERROR", "Rəqəm cavabı düzgün deyil.") from exc
    if math.isnan(num) or math.isinf(num):
        raise ApiError(400, "VALIDATION_ERROR", "Rəqəm cavabı düzgün deyil.")
    return str(int(num)) if num.is_integer() else str(num)


def _validate_negative_answer(answer, note, action):
    if answer != "yox":
        return None, None
    note_txt = (note or "").strip() if isinstance(note, str) else ""
    if len(note_txt) < 10:
        raise ApiError(400, "VALIDATION_ERROR", "Mənfi cavab üçün qeyd tələb olunur (ən azı 10 simvol).")
    mapped = _to_db_action(action, allow_reviewed=False)
    if mapped not in ACTION_DB_VALUES or mapped == "baxildi":
        raise ApiError(400, "VALIDATION_ERROR", "Mənfi cavab üçün tədbir düzgün deyil.")
    return note_txt, mapped


def _get_open_faults(conn):
    rows = conn.execute(
        """
        SELECT f.id, f.qurgu_tag, f.komponent_tag, f.nov_kodu, f.tesvir, f.status, f.acan_id,
               f.acilma, u.ad AS acan_ad
        FROM faults f
        LEFT JOIN users u ON u.id = f.acan_id
        WHERE f.status IN ('aciq','qebul','icrada')
        ORDER BY f.id DESC
        """
    ).fetchall()
    return [{
        "id": r["id"],
        "equipment_tag": r["qurgu_tag"],
        "component_tag": r["komponent_tag"],
        "fault_code": r["nov_kodu"],
        "description": r["tesvir"],
        "status": FAULT_STATUS_DB_TO_API.get(r["status"], r["status"]),
        "opened_by_id": r["acan_id"],
        "opened_by_name": r["acan_ad"],
        "opened_at": r["acilma"],
    } for r in rows]


def _get_ongoing_work(conn):
    rows = conn.execute(
        """
        SELECT w.id, w.shift_id, w.user_id, w.qurgu_tag, w."is", w.baslama, w.bitme, w.qeyd, w.status,
               u.ad AS user_ad
        FROM work_logs w
        LEFT JOIN users u ON u.id = w.user_id
        WHERE w.status = 'davam_edir'
        ORDER BY w.id DESC
        """
    ).fetchall()
    return [{
        "id": r["id"],
        "shift_id": r["shift_id"],
        "user_id": r["user_id"],
        "user_name": r["user_ad"],
        "equipment_tag": r["qurgu_tag"],
        "work_description": r["is"],
        "started_at": r["baslama"],
        "ended_at": r["bitme"],
        "note": r["qeyd"],
        "status": WORK_STATUS_DB_TO_API.get(r["status"], r["status"]),
    } for r in rows]


def _get_pending_review_items(conn, shift_id):
    rows = conn.execute(
        """
        SELECT sc.id, sc.shift_id, sc.post_kodu, sc.bend_id, c.sira, c.bend, sc.cavab, sc.qeyd, sc.tedbir,
               sc.nasazliq_id, sc.reis_qeyd, sc.vaxt, u.ad AS user_ad, u.login AS user_login
        FROM shift_checks sc
        JOIN checklist c ON c.id = sc.bend_id
        JOIN users u ON u.id = sc.user_id
        WHERE sc.shift_id = ?
          AND lower(sc.cavab) IN ('xeyr','yox','no','0','false')
          AND (sc.tedbir = 'reis' OR (sc.tedbir = 'nasazliq' AND sc.nasazliq_id IS NULL))
          AND (sc.reis_qeyd IS NULL OR trim(sc.reis_qeyd) = '')
        ORDER BY sc.post_kodu, c.sira
        """,
        (shift_id,),
    ).fetchall()
    return [_shift_check_public(dict(r)) for r in rows]


def _collect_handover_view(conn, shift):
    return {
        "shift": _shift_payload(conn, shift),
        "handover": _handover_details_by_shift(conn, shift["id"]),
        "open_faults": _get_open_faults(conn),
        "ongoing_work": _get_ongoing_work(conn),
        "pending_review_items": _get_pending_review_items(conn, shift["id"]),
    }

def _upsert_handover(conn, shift_id, submitted_by_id, last_product, note, production_rows, downtime_rows):
    existing = conn.execute("SELECT id FROM handovers WHERE shift_id=?", (shift_id,)).fetchone()
    if existing:
        handover_id = existing["id"]
        conn.execute(
            "UPDATE handovers SET veren_id=?, son_mehsul=?, qeyd=? WHERE id=?",
            (submitted_by_id, last_product, note, handover_id),
        )
        conn.execute("DELETE FROM handover_production WHERE handover_id=?", (handover_id,))
        conn.execute("DELETE FROM handover_stops WHERE handover_id=?", (handover_id,))
    else:
        cur = conn.execute(
            """
            INSERT INTO handovers (shift_id, veren_id, qebul_eden_id, son_mehsul, qeyd, vaxt)
            VALUES (?,?,?,?,?,NULL)
            """,
            (shift_id, submitted_by_id, None, last_product, note),
        )
        handover_id = cur.lastrowid
    for row in production_rows:
        conn.execute(
            "INSERT INTO handover_production (handover_id, mehsul, miqdar_kq) VALUES (?,?,?)",
            (handover_id, row["product"], row["quantity_kg"]),
        )
    for row in downtime_rows:
        conn.execute(
            "INSERT INTO handover_stops (handover_id, sebeb, baslama, bitme) VALUES (?,?,?,?)",
            (handover_id, row["reason"], row["started_at"], row["ended_at"]),
        )
    return handover_id


def _parse_production(data):
    rows = data.get("production")
    if not isinstance(rows, list) or not rows:
        raise ApiError(400, "VALIDATION_ERROR", "production siyahısı tələb olunur.")
    seen = set()
    out = []
    for item in rows:
        if not isinstance(item, dict):
            raise ApiError(400, "VALIDATION_ERROR", "production elementi düzgün deyil.")
        product = _to_db_product(item.get("product"), "product")
        if product in seen:
            raise ApiError(400, "VALIDATION_ERROR", "Eyni məhsul təkrar göndərilib.")
        seen.add(product)
        quantity = _number(item.get("quantity_kg"), "quantity_kg")
        out.append({"product": product, "quantity_kg": quantity})
    for req in ("tund", "sudlu", "ag"):
        if req not in seen:
            raise ApiError(400, "VALIDATION_ERROR", f"production üçün { _to_api_product(req) } məhsulu tələb olunur.")
    return out


def _parse_downtime(data):
    rows = data.get("downtime_records", [])
    if rows is None:
        rows = []
    if not isinstance(rows, list):
        raise ApiError(400, "VALIDATION_ERROR", "downtime_records siyahı olmalıdır.")
    out = []
    for item in rows:
        if not isinstance(item, dict):
            raise ApiError(400, "VALIDATION_ERROR", "downtime_records elementi düzgün deyil.")
        reason = (item.get("reason") or "").strip()
        if not reason:
            raise ApiError(400, "VALIDATION_ERROR", "Dayanma səbəbi tələb olunur.")
        started_at = _parse_iso(item.get("started_at"), "downtime_records.started_at")
        ended_at = _parse_iso(item.get("ended_at"), "downtime_records.ended_at")
        if ended_at < started_at:
            raise ApiError(400, "VALIDATION_ERROR", "Dayanma bitmə vaxtı başlama vaxtından əvvəl ola bilməz.")
        out.append({"reason": reason, "started_at": started_at.isoformat(), "ended_at": ended_at.isoformat()})
    return out


def _validate_handover_fields(data, *, require_complete=True):
    last_product = _to_db_product(data.get("last_product"), "last_product")
    note = data.get("note")
    note_txt = note.strip() if isinstance(note, str) else ""
    if require_complete and not note_txt:
        raise ApiError(400, "VALIDATION_ERROR", "Növbəti növbəyə qeyd tələb olunur (qeyd yoxdursa 'yoxdur' yazın).")
    production = _parse_production(data) if (require_complete or "production" in data) else []
    if require_complete and not production:
        raise ApiError(400, "VALIDATION_ERROR", "İstehsal məlumatları tələb olunur.")
    downtime_rows = _parse_downtime(data)
    return last_product, (note_txt or None), production, downtime_rows


@bp.get("/api/shifts/csrf")
@api_auth("novbe", "oxu", mutasiya=False)
def get_csrf():
    return _ok({"csrf_token": csrf_token(), "header": "X-CSRF-Token"}, "CSRF token")


@bp.get("/api/shifts/current")
@api_auth("novbe", "oxu")
def get_current_shift():
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        if shift is None:
            return _ok({"shift": None}, "Cari növbə yoxdur.")
        _ensure_shift_access(conn, shift, write=False)
        return _ok({"shift": _shift_payload(conn, shift)})
    finally:
        conn.close()


@bp.post("/api/shifts/open")
@api_auth("novbe", "tesdiq", mutasiya=True)
def open_shift():
    data = _json_body()
    brigade = data.get("brigade") or current_user.briqada
    brigade = _validate_brigade(brigade)
    if brigade != current_user.briqada:
        raise ApiError(403, "FORBIDDEN", "Yalnız öz briqadanız üçün növbə aça bilərsiniz.")
    started_at = data.get("started_at")
    started_dt = _parse_iso(started_at, "started_at") if started_at else datetime.now(BAKU_TZ).replace(microsecond=0)
    started_txt = started_dt.isoformat()
    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conflict = _get_active_shift_conflict(conn)
        if conflict is not None:
            conn.rollback()
            raise ApiError(409, "SHIFT_CONFLICT", "Artıq aktiv və ya təhvil gözləyən növbə mövcuddur.")
        cur = conn.execute(
            """
            INSERT INTO shifts (briqada, novbe_reisi_id, baslama, bitme, status)
            VALUES (?, ?, ?, NULL, 'qebulda')
            """,
            (brigade, int(current_user.id), started_txt),
        )
        shift = _shift_by_id(conn, cur.lastrowid)
        conn.commit()
        return _ok({"shift": _shift_payload(conn, shift)}, "Növbə açıldı.", status=201)
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ApiError(409, "SHIFT_CONFLICT", "Növbə yaradılması konflikti.") from exc
    finally:
        conn.close()


@bp.get("/api/shifts/posts")
@api_auth("novbe", "oxu")
def list_posts():
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        rows = conn.execute(
            "SELECT kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb FROM posts ORDER BY kod"
        ).fetchall()
        data = []
        for r in rows:
            item = _post_public(r)
            if shift is not None:
                item["status"] = _get_post_state(conn, shift["id"], r["kod"], r["novbede_nefer"])
            data.append(item)
        return _ok({"shift_id": shift["id"] if shift else None, "posts": data})
    finally:
        conn.close()


@bp.post("/api/shifts/posts/select")
@api_auth("novbe", "yaz", mutasiya=True)
def select_post():
    data = _json_body()
    post_code = (data.get("post_code") or "").strip()
    if not post_code:
        raise ApiError(400, "VALIDATION_ERROR", "post_code tələb olunur.")
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Cari növbə tapılmadı.")
        _ensure_shift_access(conn, shift, write=True)
        if shift["status"] not in (DB_STATUS_RECEIVING, DB_STATUS_OPEN):
            raise ApiError(409, "SHIFT_STATUS_INVALID", "Bu növbədə post seçimi mümkün deyil.")
        post = _get_post(conn, post_code)
        if post is None:
            raise ApiError(404, "POST_NOT_FOUND", "Post tapılmadı.")
        role = current_user.vezife_kodu
        if role == "OPER":
            if post["vezife_kodu"] != "OPER":
                raise ApiError(403, "FORBIDDEN", "Bu post operator üçün icazəli deyil.")
        elif role == "NOV_REIS":
            pass
        else:
            raise ApiError(403, "FORBIDDEN", "Post seçimi bu rol üçün icazəli deyil.")
        state = _get_post_state(conn, shift["id"], post_code, post["novbede_nefer"])
        already = conn.execute(
            "SELECT 1 FROM shift_checks WHERE shift_id = ? AND post_kodu = ? AND user_id = ? LIMIT 1",
            (shift["id"], post_code, int(current_user.id)),
        ).fetchone()
        if not already and state["operator_count"] >= post["novbede_nefer"]:
            raise ApiError(409, "POST_CAPACITY_FULL", "Post üzrə operator tutumu doludur.")
        return _ok({
            "shift_id": shift["id"],
            "post": _post_public(post),
            "status": state,
            "selection_note": "Post seçimi saxlanılmadı; çəklist cavabı göndərildikdə iştirak faktiki qeyd alınır.",
        })
    finally:
        conn.close()


@bp.get("/api/shifts/checklists/<post_code>")
@api_auth("novbe", "oxu")
def get_checklist(post_code):
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Cari növbə tapılmadı.")
        _ensure_shift_access(conn, shift, write=False)
        post = _get_post(conn, post_code)
        if post is None:
            raise ApiError(404, "POST_NOT_FOUND", "Post tapılmadı.")
        bends = _get_checklist_rows(conn, post_code)
        answers = conn.execute(
            """
            SELECT sc.*, u.ad AS user_ad, u.login AS user_login
            FROM shift_checks sc JOIN users u ON u.id=sc.user_id
            WHERE sc.shift_id=? AND sc.post_kodu=?
            """,
            (shift["id"], post_code),
        ).fetchall()
        ans_map = {r["bend_id"]: _shift_check_public(dict(r)) for r in answers}
        items = []
        for b in bends:
            d = _checklist_item_public(b)
            d["existing_answer"] = ans_map.get(b["id"])
            items.append(d)
        return _ok({
            "shift": _shift_payload(conn, shift),
            "post": _post_public(post),
            "items": items,
            "status": _get_post_state(conn, shift["id"], post_code, post["novbede_nefer"]),
        })
    finally:
        conn.close()


@bp.post("/api/shifts/checklists/<post_code>")
@api_auth("novbe", "yaz", mutasiya=True)
def save_checklist(post_code):
    data = _json_body()
    answers = data.get("answers")
    if not isinstance(answers, list) or not answers:
        raise ApiError(400, "VALIDATION_ERROR", "answers siyahısı tələb olunur.")
    conn = _db()
    try:
        shift = _require_open_shift(conn)
        post = _get_post(conn, post_code)
        if post is None:
            raise ApiError(404, "POST_NOT_FOUND", "Post tapılmadı.")
        if current_user.vezife_kodu == "OPER" and post["vezife_kodu"] != "OPER":
            raise ApiError(403, "FORBIDDEN", "Bu post operator üçün icazəli deyil.")
        bends = _get_checklist_rows(conn, post_code)
        if not bends:
            raise ApiError(400, "VALIDATION_ERROR", "Bu post üçün çəklist tapılmadı.")
        bend_map = {b["id"]: b for b in bends}
        seen = set()
        now = _now_iso()
        conn.execute("BEGIN IMMEDIATE")
        state = _get_post_state(conn, shift["id"], post_code, post["novbede_nefer"])
        already = conn.execute(
            "SELECT 1 FROM shift_checks WHERE shift_id=? AND post_kodu=? AND user_id=? LIMIT 1",
            (shift["id"], post_code, int(current_user.id)),
        ).fetchone()
        if not already and state["operator_count"] >= post["novbede_nefer"]:
            conn.rollback()
            raise ApiError(409, "POST_CAPACITY_FULL", "Post üzrə operator tutumu doludur.")
        saved = 0
        for item in answers:
            if not isinstance(item, dict):
                conn.rollback()
                raise ApiError(400, "VALIDATION_ERROR", "Hər cavab obyekti düzgün olmalıdır.")
            item_id = item.get("item_id")
            if not isinstance(item_id, int) or item_id not in bend_map:
                conn.rollback()
                raise ApiError(400, "VALIDATION_ERROR", "item_id bu posta aid deyil.")
            if item_id in seen:
                conn.rollback()
                raise ApiError(400, "VALIDATION_ERROR", "Eyni bənd təkrar göndərilib.")
            seen.add(item_id)
            bend = bend_map[item_id]
            answer = _normalize_check_answer(item, bend)
            note_raw = item.get("note")
            note = note_raw.strip() if isinstance(note_raw, str) and note_raw.strip() else None
            action = item.get("action")
            if answer == "yox":
                note, action = _validate_negative_answer(answer, note, action)
            else:
                action = _to_db_action(action, allow_reviewed=False) if action is not None else None
                if action == "baxildi":
                    conn.rollback()
                    raise ApiError(403, "FORBIDDEN", "Baxıldı tədbirini yalnız növbə rəisi təyin edə bilər.")
            existing = conn.execute(
                "SELECT id, user_id FROM shift_checks WHERE shift_id=? AND bend_id=?",
                (shift["id"], item_id),
            ).fetchone()
            if existing:
                if int(existing["user_id"]) != int(current_user.id):
                    conn.rollback()
                    raise ApiError(403, "FORBIDDEN", "Başqa istifadəçinin cavabı dəyişdirilə bilməz.")
                conn.execute(
                    "UPDATE shift_checks SET cavab=?, qeyd=?, vaxt=?, tedbir=? WHERE id=?",
                    (answer, note, now, action, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt, tedbir, nasazliq_id, reis_qeyd)
                    VALUES (?,?,?,?,?,?,?,?,NULL,NULL)
                    """,
                    (shift["id"], int(current_user.id), post_code, item_id, answer, note, now, action),
                )
            saved += 1
        conn.commit()
        return _ok({
            "shift_id": shift["id"],
            "post_code": post_code,
            "saved": saved,
            "status": _get_post_state(conn, shift["id"], post_code, post["novbede_nefer"]),
        }, "Çəklist cavabları saxlanıldı.")
    except ApiError:
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ApiError(409, "CHECK_CONFLICT", "Çəklist cavabı saxlanmadı (konflikt).") from exc
    finally:
        conn.close()


@bp.post("/api/shifts/posts/<post_code>/accept")
@api_auth("novbe", "yaz", mutasiya=True)
def accept_post(post_code):
    conn = _db()
    try:
        shift = _require_open_shift(conn)
        post = _get_post(conn, post_code)
        if post is None:
            raise ApiError(404, "POST_NOT_FOUND", "Post tapılmadı.")
        if current_user.vezife_kodu == "OPER" and post["vezife_kodu"] != "OPER":
            raise ApiError(403, "FORBIDDEN", "Bu post operator üçün icazəli deyil.")
        state = _get_post_state(conn, shift["id"], post_code, post["novbede_nefer"])
        if not state["is_complete"]:
            raise ApiError(409, "CHECKLIST_INCOMPLETE", "Postun bütün çəklist bəndləri tamamlanmayıb.")
        bad = conn.execute(
            """
            SELECT sc.id FROM shift_checks sc
            WHERE sc.shift_id=? AND sc.post_kodu=? AND lower(sc.cavab) IN ('xeyr','yox','no','0','false')
              AND (sc.tedbir IS NULL OR trim(sc.tedbir)='' OR sc.qeyd IS NULL OR length(trim(sc.qeyd)) < 3)
            LIMIT 1
            """,
            (shift["id"], post_code),
        ).fetchone()
        if bad:
            raise ApiError(400, "VALIDATION_ERROR", "Mənfi cavab üçün qeyd və tədbir tamam olmalıdır.")
        conn.execute("BEGIN IMMEDIATE")
        if shift["status"] == DB_STATUS_RECEIVING:
            conn.execute("UPDATE shifts SET status='aciq' WHERE id=? AND status='qebulda'", (shift["id"],))
        conn.commit()
        fresh = _shift_by_id(conn, shift["id"])
        return _ok({"shift": _shift_payload(conn, fresh), "post": _post_public(post), "status": state}, "Post qəbulu qeyd alındı.")
    finally:
        conn.close()


@bp.get("/api/shifts/status")
@api_auth("novbe", "oxu")
def get_shift_status():
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Cari növbə tapılmadı.")
        _ensure_shift_access(conn, shift, write=False)
        posts = conn.execute("SELECT kod, ad, novbede_nefer, vezife_kodu FROM posts ORDER BY kod").fetchall()
        post_states = []
        for p in posts:
            st = _get_post_state(conn, shift["id"], p["kod"], p["novbede_nefer"])
            st["name"] = p["ad"]
            st["role_code"] = p["vezife_kodu"]
            post_states.append(st)
        return _ok({"shift": _shift_payload(conn, shift), "posts": post_states})
    finally:
        conn.close()


@bp.get("/api/shifts/pending-review")
@api_auth("novbe", "oxu")
def get_pending_reviews():
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Cari növbə tapılmadı.")
        _ensure_shift_access(conn, shift, write=False)
        return _ok({"shift_id": shift["id"], "items": _get_pending_review_items(conn, shift["id"])})
    finally:
        conn.close()


@bp.post("/api/shifts/checklists/<int:check_id>/review")
@api_auth("novbe", "tesdiq", mutasiya=True)
def review_checklist_item(check_id):
    data = _json_body()
    note = data.get("supervisor_note")
    note_txt = note.strip() if isinstance(note, str) else ""
    if len(note_txt) < 3:
        raise ApiError(400, "VALIDATION_ERROR", "supervisor_note tələb olunur.")
    conn = _db()
    try:
        row = conn.execute(
            """
            SELECT sc.*, s.briqada, s.status AS shift_status
            FROM shift_checks sc JOIN shifts s ON s.id=sc.shift_id
            WHERE sc.id=?
            """,
            (check_id,),
        ).fetchone()
        if row is None:
            raise ApiError(404, "NOT_FOUND", "Çəklist qeydi tapılmadı.")
        if row["briqada"] != current_user.briqada:
            raise ApiError(403, "FORBIDDEN", "Başqa briqadanın növbəsinə müdaxilə icazəli deyil.")
        if row["shift_status"] not in (DB_STATUS_RECEIVING, DB_STATUS_OPEN, DB_STATUS_HANDOVER_PENDING):
            raise ApiError(409, "SHIFT_STATUS_INVALID", "Bağlanmış növbə dəyişdirilə bilməz.")
        if row["cavab"] != "yox":
            raise ApiError(400, "VALIDATION_ERROR", "Yalnız mənfi cavab üçün baxıldı qeydi yazıla bilər.")
        conn.execute("UPDATE shift_checks SET tedbir='baxildi', reis_qeyd=? WHERE id=?", (note_txt, check_id))
        conn.commit()
        updated = conn.execute("SELECT sc.*, u.ad AS user_ad, u.login AS user_login FROM shift_checks sc JOIN users u ON u.id=sc.user_id WHERE sc.id=?", (check_id,)).fetchone()
        return _ok({"check": _shift_check_public(dict(updated))}, "Problem baxıldı kimi qeyd alındı.")
    finally:
        conn.close()


@bp.get("/api/shifts/handover")
@api_auth("novbe", "oxu")
def get_handover():
    conn = _db()
    try:
        shift = _current_shift_for_user(conn)
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Cari növbə tapılmadı.")
        role = current_user.vezife_kodu
        if not (role == "NOV_REIS" and shift["status"] == DB_STATUS_HANDOVER_PENDING):
            _ensure_shift_access(conn, shift, write=False)
        return _ok(_collect_handover_view(conn, shift))
    finally:
        conn.close()


@bp.post("/api/shifts/handover/draft")
@api_auth("novbe", "yaz", mutasiya=True)
def save_handover_draft():
    data = _json_body()
    conn = _db()
    try:
        shift = _require_open_shift(conn)
        if current_user.vezife_kodu != "NOV_REIS":
            raise ApiError(403, "FORBIDDEN", "Təhvil qaralamasını yalnız növbə rəisi saxlaya bilər.")
        last_product = data.get("last_product")
        if last_product is not None:
            last_product_db = _to_db_product(last_product, "last_product")
        else:
            existing = conn.execute("SELECT son_mehsul FROM handovers WHERE shift_id=?", (shift["id"],)).fetchone()
            if existing:
                last_product_db = existing["son_mehsul"]
            else:
                raise ApiError(400, "VALIDATION_ERROR", "Qaralama üçün last_product tələb olunur.")
        note = data.get("note")
        note_txt = note.strip() if isinstance(note, str) and note.strip() else None
        production = _parse_production(data) if "production" in data else []
        if not production:
            ex = conn.execute("SELECT id FROM handovers WHERE shift_id=?", (shift["id"],)).fetchone()
            if ex:
                production = [{"product": r["mehsul"], "quantity_kg": r["miqdar_kq"]} for r in conn.execute("SELECT mehsul, miqdar_kq FROM handover_production WHERE handover_id=?", (ex["id"],)).fetchall()]
            else:
                production = [{"product": "tund", "quantity_kg": 0}, {"product": "sudlu", "quantity_kg": 0}, {"product": "ag", "quantity_kg": 0}]
        downtime_rows = _parse_downtime(data) if "downtime_records" in data else []
        if "downtime_records" not in data:
            ex = conn.execute("SELECT id FROM handovers WHERE shift_id=?", (shift["id"],)).fetchone()
            if ex:
                downtime_rows = [{"reason": r["sebeb"], "started_at": r["baslama"], "ended_at": r["bitme"]} for r in conn.execute("SELECT sebeb, baslama, bitme FROM handover_stops WHERE handover_id=?", (ex["id"],)).fetchall()]
        conn.execute("BEGIN IMMEDIATE")
        _upsert_handover(conn, shift["id"], int(current_user.id), last_product_db, note_txt, production, downtime_rows)
        conn.execute("UPDATE shifts SET status='aciq' WHERE id=? AND status='qebulda'", (shift["id"],))
        conn.commit()
        fresh = _shift_by_id(conn, shift["id"])
        return _ok(_collect_handover_view(conn, fresh), "Təhvil qaralaması saxlanıldı.")
    finally:
        conn.close()


@bp.post("/api/shifts/handover/submit")
@api_auth("novbe", "tesdiq", mutasiya=True)
def submit_handover():
    data = _json_body()
    conn = _db()
    try:
        shift = _require_open_shift(conn)
        if current_user.vezife_kodu != "NOV_REIS":
            raise ApiError(403, "FORBIDDEN", "Təhvili yalnız növbə rəisi verə bilər.")
        last_product, note_txt, production, downtime_rows = _validate_handover_fields(data, require_complete=True)
        conn.execute("BEGIN IMMEDIATE")
        cur_shift = conn.execute("SELECT * FROM shifts WHERE id=?", (shift["id"],)).fetchone()
        if cur_shift is None:
            conn.rollback(); raise ApiError(404, "SHIFT_NOT_FOUND", "Növbə tapılmadı.")
        if cur_shift["status"] not in (DB_STATUS_RECEIVING, DB_STATUS_OPEN):
            conn.rollback(); raise ApiError(409, "SHIFT_STATUS_INVALID", "Növbə bu statusda təhvil verilə bilməz.")
        if cur_shift["briqada"] != current_user.briqada:
            conn.rollback(); raise ApiError(403, "FORBIDDEN", "Başqa briqadanın növbəsinə müdaxilə icazəli deyil.")
        _upsert_handover(conn, shift["id"], int(current_user.id), last_product, note_txt, production, downtime_rows)
        now = _now_iso()
        conn.execute("UPDATE handovers SET vaxt=? WHERE shift_id=? AND (vaxt IS NULL OR trim(vaxt)='')", (now, shift["id"]))
        conn.execute("UPDATE work_logs SET status='yarimciq', bitme=COALESCE(bitme, ?) WHERE status='davam_edir'", (now,))
        conn.execute("UPDATE shifts SET status='tehvilde' WHERE id=? AND status IN ('qebulda','aciq')", (shift["id"],))
        conn.commit()
        fresh = _shift_by_id(conn, shift["id"])
        return _ok(_collect_handover_view(conn, fresh), "Növbə təhvil verildi.")
    except ApiError:
        conn.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ApiError(409, "HANDOVER_CONFLICT", "Təhvil əməliyyatı konflikti.") from exc
    finally:
        conn.close()


@bp.post("/api/shifts/handover/accept")
@api_auth("novbe", "tesdiq", mutasiya=True)
def accept_handover():
    data = _json_body()
    conn = _db()
    try:
        shift_id = data.get("shift_id")
        conn.execute("BEGIN IMMEDIATE")
        if shift_id is not None:
            if not isinstance(shift_id, int):
                conn.rollback(); raise ApiError(400, "VALIDATION_ERROR", "shift_id düzgün deyil.")
            shift = conn.execute("SELECT * FROM shifts WHERE id=?", (shift_id,)).fetchone()
        else:
            shift = conn.execute("SELECT * FROM shifts WHERE status='tehvilde' ORDER BY id DESC LIMIT 1").fetchone()
        if shift is None:
            conn.rollback(); raise ApiError(404, "SHIFT_NOT_FOUND", "Təhvil gözləyən növbə tapılmadı.")
        if shift["status"] != DB_STATUS_HANDOVER_PENDING:
            conn.rollback(); raise ApiError(409, "SHIFT_STATUS_INVALID", "Növbə təhvil statusunda deyil.")
        if current_user.vezife_kodu != "NOV_REIS":
            conn.rollback(); raise ApiError(403, "FORBIDDEN", "Təhvili yalnız növbə rəisi qəbul edə bilər.")
        if shift["briqada"] == current_user.briqada:
            conn.rollback(); raise ApiError(403, "FORBIDDEN", "Təhvili növbəti briqadanın növbə rəisi qəbul etməlidir.")
        handover = conn.execute("SELECT * FROM handovers WHERE shift_id=?", (shift["id"],)).fetchone()
        if handover is None:
            conn.rollback(); raise ApiError(409, "HANDOVER_MISSING", "Təhvil qeydi tapılmadı.")
        if handover["qebul_eden_id"] is not None:
            conn.rollback(); raise ApiError(409, "ALREADY_ACCEPTED", "Təhvil artıq qəbul edilib.")
        now = _now_iso()
        conn.execute("UPDATE handovers SET qebul_eden_id=? WHERE id=?", (int(current_user.id), handover["id"]))
        conn.execute("UPDATE shifts SET status='bagli', bitme=COALESCE(bitme, ?) WHERE id=? AND status='tehvilde'", (now, shift["id"]))
        started_at = data.get("started_at")
        started_dt = _parse_iso(started_at, "started_at") if started_at else datetime.now(BAKU_TZ).replace(microsecond=0)
        cur = conn.execute(
            """
            INSERT INTO shifts (briqada, novbe_reisi_id, baslama, bitme, status)
            VALUES (?, ?, ?, NULL, 'qebulda')
            """,
            (current_user.briqada, int(current_user.id), started_dt.isoformat()),
        )
        new_shift = _shift_by_id(conn, cur.lastrowid)
        conn.commit()
        return _ok({
            "accepted_shift_id": shift["id"],
            "closed_shift": _shift_payload(conn, _shift_by_id(conn, shift["id"])),
            "new_shift": _shift_payload(conn, new_shift),
        }, "Təhvil qəbul edildi və yeni növbə açıldı.")
    except ApiError:
        conn.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ApiError(409, "SHIFT_CONFLICT", "Təhvil qəbulu konflikti.") from exc
    finally:
        conn.close()


@bp.get("/api/shifts/history")
@api_auth("novbe", "oxu")
def get_shift_history():
    limit = request.args.get("limit", "50")
    try:
        limit_n = max(1, min(int(limit), 200))
    except ValueError:
        raise ApiError(400, "VALIDATION_ERROR", "limit düzgün deyil.")
    conn = _db()
    try:
        role = current_user.vezife_kodu
        params = []
        where = ""
        if role in {"NOV_REIS", "OPER"}:
            where = "WHERE s.briqada = ?"
            params.append(current_user.briqada)
        rows = conn.execute(
            f"""
            SELECT s.*, u.ad AS novbe_reisi_ad, u.login AS novbe_reisi_login, u.briqada AS novbe_reisi_briqada,
                   h.id AS handover_id, h.vaxt AS submitted_at, h.qebul_eden_id
            FROM shifts s
            JOIN users u ON u.id=s.novbe_reisi_id
            LEFT JOIN handovers h ON h.shift_id=s.id
            {where}
            ORDER BY s.id DESC
            LIMIT ?
            """,
            (*params, limit_n),
        ).fetchall()
        shifts = []
        for r in rows:
            d = _shift_public(r)
            d["handover_id"] = r["handover_id"]
            d["handover_submitted_at"] = r["submitted_at"]
            d["accepted_by_id"] = r["qebul_eden_id"]
            shifts.append(d)
        return _ok({"shifts": shifts})
    finally:
        conn.close()


@bp.get("/api/shifts/<int:shift_id>")
@api_auth("novbe", "oxu")
def get_shift_details(shift_id):
    conn = _db()
    try:
        shift = _shift_by_id(conn, shift_id)
        if shift is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Növbə tapılmadı.")
        role = current_user.vezife_kodu
        if role in {"NOV_REIS", "OPER"} and shift["briqada"] != current_user.briqada:
            if not (role == "NOV_REIS" and shift["status"] == DB_STATUS_HANDOVER_PENDING):
                raise ApiError(403, "FORBIDDEN", "Başqa briqadanın növbəsinə müdaxilə icazəli deyil.")
        return _ok(_collect_handover_view(conn, shift))
    finally:
        conn.close()


@bp.get('/openapi/e1.yaml')
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), 'docs', 'openapi')
    return send_from_directory(docs, 'e1.yaml', mimetype='application/yaml')


@bp.get('/swagger')
def swagger_ui():
    html = """<!doctype html>
<html>
<head>
  <meta charset='utf-8'/>
  <title>Chocolate Factory Swagger</title>
  <link rel='stylesheet' href='https://unpkg.com/swagger-ui-dist@5/swagger-ui.css'>
</head>
<body>
  <div id='swagger-ui'></div>
  <script src='https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js'></script>
  <script src='https://unpkg.com/swagger-ui-dist@5/swagger-ui-standalone-preset.js'></script>
  <script>
    window.ui = SwaggerUIBundle({
      urls: [
        {url: '/openapi/e1.yaml', name: 'Shifts'},
        {url: '/openapi/e4.yaml', name: 'Faults'},
        {url: '/openapi/f1.yaml', name: 'AI Similar Faults'},
        {url: '/openapi/anbar.yaml', name: 'Stock'},
        {url: '/openapi/f3.yaml', name: 'Shift Summary (AI)'},
        {url: '/openapi/f2.yaml', name: 'Alerts (F2)'},
        {url: '/openapi/f4.yaml', name: 'Dashboard (F4)'},
        {url: '/openapi/users.yaml', name: 'Users (Admin)'},
        {url: '/openapi/directory.yaml', name: 'Directory'},
        {url: '/openapi/shift_monitor.yaml', name: 'Shift Monitor'},
        {url: '/openapi/checklist_monitor.yaml', name: 'Checklist Monitor'},
        {url: '/openapi/production_stats.yaml', name: 'Production Stats'},
        {url: '/openapi/fault_analytics.yaml', name: 'Fault Analytics'},
        {url: '/openapi/stock_analytics.yaml', name: 'Stock Analytics'},
        {url: '/openapi/alert_center.yaml', name: 'Alert Center'},
      ],
      dom_id: '#swagger-ui',
      presets: [SwaggerUIBundle.presets.apis, SwaggerUIStandalonePreset],
      layout: 'StandaloneLayout',
      withCredentials: true
    });
  </script>
  <p style='padding:12px;font-family:sans-serif'>Qeyd: Swagger UI CDN-dən yüklənir. API sorğuları üçün əvvəlcə /login ilə sessiya açın, sonra POST sorğularında X-CSRF-Token header-i və ya body-də csrf_token göndərin. Token: GET /api/shifts/csrf, GET /api/faults/csrf və ya GET /api/stock/csrf</p>
</body>
</html>"""
    return Response(html, mimetype='text/html')


_STATUS_ETIKET = {
    "qebulda": "qəbulda",
    "aciq": "açıq",
    "tehvilde": "təhvildə",
}


def _saat_araligi(baslama_iso: str | None) -> str:
    if not baslama_iso:
        return "07:00–15:00"
    try:
        dt = datetime.fromisoformat(baslama_iso)
        saat = dt.hour
    except ValueError:
        return "07:00–15:00"
    if 7 <= saat < 15:
        return "07:00–15:00"
    if 15 <= saat < 23:
        return "15:00–23:00"
    return "23:00–07:00"


def aktiv_novbe_tap(db_path: str | None = None) -> dict | None:
    """C7 sablon.qos(..., aktiv_novbe=...) üçün cari aktiv növbə nişanı."""
    yol = db_path or current_app.config["DB_PATH"]
    try:
        conn = connect(yol)
        row = conn.execute(
            """
            SELECT briqada, baslama, status
            FROM shifts
            WHERE status IN ('aciq', 'qebulda', 'tehvilde')
            ORDER BY CASE status
                WHEN 'aciq' THEN 1
                WHEN 'qebulda' THEN 2
                WHEN 'tehvilde' THEN 3
            END, id DESC
            LIMIT 1
            """
        ).fetchone()
        conn.close()
    except sqlite3.Error:
        return None

    if row is None:
        return None
    return {
        "briqada": row["briqada"],
        "saat": _saat_araligi(row["baslama"]),
        "status": _STATUS_ETIKET.get(row["status"], row["status"]),
    }
