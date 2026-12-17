"""E4 — Nasazlıq modulu (backend API).

Mövcud C6 sxemi, D4 auth/CSRF və E1 API konvensiyaları ilə işləyir.
Yeni cədvəl, sütun və ya migration yaradılmır. Tam status audit tarixçəsi
mövcud sxemdə mümkün deyil; API yalnız faktiki mövcud vaxtları qaytarır.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, time, timedelta, timezone

from flask import Blueprint, Response, current_app, jsonify, request, send_from_directory
from flask_login import current_user

from .auth import csrf_token
from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("faults", __name__)

BAKU_TZ = timezone(timedelta(hours=4))
TECH_ROLES = frozenset({"ELEKTRIK", "AVTOMAT", "MEXANIK"})
FAULT_STATUS_DB_TO_API = {
    "aciq": "open",
    "qebul": "accepted",
    "icrada": "in_progress",
    "baglandi": "closed",
}
FAULT_STATUS_API_TO_DB = {v: k for k, v in FAULT_STATUS_DB_TO_API.items()}
NEGATIVE_ANSWERS = frozenset({"xeyr", "yox", "no", "0", "false"})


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
def _bad_request(err):
    message = getattr(err, "description", None) or "Sorğu düzgün deyil."
    return jsonify({"success": False, "error": {"code": "BAD_REQUEST", "message": str(message)}}), 400


@bp.errorhandler(404)
def _not_found(_err):
    return jsonify({"success": False, "error": {"code": "NOT_FOUND", "message": "Məlumat tapılmadı."}}), 404


@bp.errorhandler(405)
def _method_not_allowed(_err):
    return jsonify({"success": False, "error": {"code": "METHOD_NOT_ALLOWED", "message": "Metod icazəli deyil."}}), 405


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _now_iso() -> str:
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


def _to_api_status(value):
    return FAULT_STATUS_DB_TO_API.get(value, value)


def _to_db_status(value):
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION_ERROR", "status düzgün deyil.")
    raw = value.strip().lower()
    mapped = FAULT_STATUS_API_TO_DB.get(raw)
    if mapped is None and raw in FAULT_STATUS_DB_TO_API:
        mapped = raw
    if mapped is None:
        raise ApiError(400, "VALIDATION_ERROR", "status düzgün deyil.")
    return mapped


def _user_brief(user_id, conn):
    if user_id is None:
        return None
    row = conn.execute(
        "SELECT id, login, ad, vezife_kodu, briqada FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "login": row["login"],
        "name": row["ad"],
        "role_code": row["vezife_kodu"],
        "brigade": row["briqada"],
    }


def _fault_select_sql() -> str:
    return """
        SELECT f.*,
               ft.ad AS fault_type_name,
               ft.kateqoriya AS category,
               ft.kime_oturulur AS target_role,
               e.zona_kodu AS zone_code
        FROM faults f
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        JOIN equipment e ON e.tag = f.qurgu_tag
    """


def _get_fault(conn, fault_id: int):
    return conn.execute(
        _fault_select_sql() + " WHERE f.id = ?", (fault_id,)
    ).fetchone()


def _fault_public(conn, row):
    if row is None:
        return None
    d = dict(row)
    return {
        "id": d.get("id"),
        "zone_code": d.get("zone_code"),
        "equipment_tag": d.get("qurgu_tag"),
        "component_tag": d.get("komponent_tag"),
        "fault_code": d.get("nov_kodu"),
        "fault_type_name": d.get("fault_type_name"),
        "category": d.get("category"),
        "description": d.get("tesvir"),
        "status": _to_api_status(d.get("status")),
        "has_downtime": bool(d.get("dayanma")),
        "downtime_minutes": d.get("dayanma_deq"),
        "target_role": d.get("target_role"),
        "opened_by": _user_brief(d.get("acan_id"), conn),
        "assigned_to": _user_brief(d.get("texnik_id"), conn),
        "cause": d.get("sebeb"),
        "work_performed": d.get("gorulen_is"),
        "opened_at": d.get("acilma"),
        "closed_at": d.get("baglanma"),
    }


def _require_text(value, field: str, *, max_length: int | None = None) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "VALIDATION_ERROR", f"{field} boş ola bilməz.")
    text = value.strip()
    if max_length is not None and len(text) > max_length:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} çox uzundur.")
    return text


def _require_bool(value, field: str) -> bool:
    if not isinstance(value, bool):
        raise ApiError(400, "VALIDATION_ERROR", f"{field} boolean olmalıdır.")
    return value


def _optional_text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ApiError(400, "VALIDATION_ERROR", "Mətn gözlənilir.")
    text = value.strip()
    return text or None


def _parse_int(value, field: str, *, minimum: int | None = None, maximum: int | None = None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, "VALIDATION_ERROR", f"{field} tam ədəd olmalıdır.")
    if minimum is not None and value < minimum:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} {minimum}-dən kiçik ola bilməz.")
    if maximum is not None and value > maximum:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} {maximum}-dən böyük ola bilməz.")
    return value


def _query_bool(name: str):
    raw = request.args.get(name)
    if raw is None or raw == "":
        return None
    value = raw.strip().lower()
    if value in {"true", "1", "yes", "bəli", "beli"}:
        return True
    if value in {"false", "0", "no", "xeyr", "yox"}:
        return False
    raise ApiError(400, "VALIDATION_ERROR", f"{name} boolean olmalıdır.")


def _query_datetime(name: str, *, end_of_day: bool = False):
    raw = request.args.get(name)
    if raw is None or not raw.strip():
        return None
    text = raw.strip()
    try:
        if len(text) == 10:
            day = date.fromisoformat(text)
            dt = datetime.combine(day, time.max if end_of_day else time.min, tzinfo=BAKU_TZ)
        else:
            dt = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=BAKU_TZ)
    except ValueError as exc:
        raise ApiError(400, "VALIDATION_ERROR", f"{name} ISO formatda olmalıdır.") from exc
    return dt.isoformat()


def _query_limit():
    raw = request.args.get("limit", "50")
    try:
        limit = int(raw)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "limit düzgün deyil.")
    if limit < 1 or limit > 200:
        raise ApiError(400, "VALIDATION_ERROR", "limit 1–200 aralığında olmalıdır.")
    raw_offset = request.args.get("offset", "0")
    try:
        offset = int(raw_offset)
    except (TypeError, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "offset düzgün deyil.")
    if offset < 0:
        raise ApiError(400, "VALIDATION_ERROR", "offset mənfi ola bilməz.")
    return limit, offset


def _operator_equipment(conn, user_id: int) -> list[str]:
    """Operatorun aktiv növbədə faktiki qeyd etdiyi postların qurğuları."""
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
    return sorted(tags)


def _scope_clause(conn, role: str, user_id: int):
    if role in {"NOV_REIS", "BAS_MUH"}:
        return "", []
    if role == "OPER":
        equipment = _operator_equipment(conn, user_id)
        if not equipment:
            return "f.acan_id = ?", [user_id]
        placeholders = ",".join("?" for _ in equipment)
        return f"(f.acan_id = ? OR f.qurgu_tag IN ({placeholders}))", [user_id, *equipment]
    if role == "LABORANT":
        return "f.acan_id = ?", [user_id]
    if role in TECH_ROLES:
        return "(f.texnik_id = ? OR f.acan_id = ? OR ft.kime_oturulur = ?)", [user_id, user_id, role]
    return "1 = 0", []


def _can_view(conn, fault, role: str, user_id: int) -> bool:
    if fault is None:
        return False
    if role in {"NOV_REIS", "BAS_MUH"}:
        return True
    if role == "OPER":
        return fault["acan_id"] == user_id or fault["qurgu_tag"] in _operator_equipment(conn, user_id)
    if role == "LABORANT":
        return fault["acan_id"] == user_id
    if role in TECH_ROLES:
        return fault["texnik_id"] == user_id or fault["acan_id"] == user_id or fault["target_role"] == role
    return False


def _require_visible(conn, fault):
    if fault is None:
        raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
    if not _can_view(conn, fault, current_user.vezife_kodu, int(current_user.id)):
        raise ApiError(403, "FORBIDDEN", "Bu nasazlığa baxmaq üçün səlahiyyət yoxdur.")
    return fault


def _filter_clauses(user_id: int):
    clauses: list[str] = []
    params: list = []

    raw_status = request.args.get("status")
    if raw_status:
        values = [_to_db_status(part) for part in raw_status.split(",") if part.strip()]
        if not values:
            raise ApiError(400, "VALIDATION_ERROR", "status düzgün deyil.")
        clauses.append("f.status IN (" + ",".join("?" for _ in values) + ")")
        params.extend(values)

    for column, name in (
        ("e.zona_kodu", "zone_code"),
        ("f.qurgu_tag", "equipment_tag"),
        ("f.komponent_tag", "component_tag"),
        ("f.nov_kodu", "fault_code"),
    ):
        value = request.args.get(name)
        if value is not None:
            value = value.strip()
            if not value:
                raise ApiError(400, "VALIDATION_ERROR", f"{name} boş ola bilməz.")
            clauses.append(f"{column} = ?")
            params.append(value)

    target_role = request.args.get("target_role")
    if target_role is not None:
        target_role = target_role.strip()
        if target_role not in TECH_ROLES:
            raise ApiError(400, "VALIDATION_ERROR", "target_role düzgün deyil.")
        clauses.append("ft.kime_oturulur = ?")
        params.append(target_role)

    technician_id = request.args.get("technician_id")
    if technician_id is not None and technician_id != "":
        try:
            tech_id = int(technician_id)
        except (TypeError, ValueError):
            raise ApiError(400, "VALIDATION_ERROR", "technician_id düzgün deyil.")
        if tech_id < 1:
            raise ApiError(400, "VALIDATION_ERROR", "technician_id düzgün deyil.")
        clauses.append("f.texnik_id = ?")
        params.append(tech_id)

    has_downtime = _query_bool("has_downtime")
    if has_downtime is not None:
        clauses.append("f.dayanma = ?")
        params.append(1 if has_downtime else 0)

    if _query_bool("assigned_to_me"):
        clauses.append("f.texnik_id = ?")
        params.append(user_id)

    if _query_bool("reported_by_me"):
        clauses.append("f.acan_id = ?")
        params.append(user_id)

    date_from = _query_datetime("date_from")
    if date_from is not None:
        clauses.append("f.acilma >= ?")
        params.append(date_from)

    date_to = _query_datetime("date_to", end_of_day=True)
    if date_to is not None:
        clauses.append("f.acilma <= ?")
        params.append(date_to)

    closed_since = _query_datetime("closed_since")
    if closed_since is not None:
        clauses.append("f.baglanma IS NOT NULL AND f.baglanma >= ?")
        params.append(closed_since)

    return clauses, params


def _list_faults(conn, base_where: str, base_params: list):
    filters, filter_params = _filter_clauses(int(current_user.id))
    pieces = [p for p in (base_where, *filters) if p]
    where_sql = " WHERE " + " AND ".join(pieces) if pieces else ""
    params = [*base_params, *filter_params]
    limit, offset = _query_limit()

    total = conn.execute(
        """
        SELECT COUNT(*) AS c
        FROM faults f
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        JOIN equipment e ON e.tag = f.qurgu_tag
        """
        + where_sql,
        params,
    ).fetchone()["c"]

    rows = conn.execute(
        _fault_select_sql()
        + where_sql
        + " ORDER BY f.id DESC LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()
    return {
        "faults": [_fault_public(conn, row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _validate_catalog(conn, zone_code, equipment_tag, component_tag, fault_code):
    zone_code = _require_text(zone_code, "zone_code")
    equipment_tag = _require_text(equipment_tag, "equipment_tag")
    fault_code = _require_text(fault_code, "fault_code")

    zone = conn.execute("SELECT * FROM zones WHERE kod = ?", (zone_code,)).fetchone()
    if zone is None:
        raise ApiError(404, "ZONE_NOT_FOUND", "Zona tapılmadı.")

    equipment = conn.execute("SELECT * FROM equipment WHERE tag = ?", (equipment_tag,)).fetchone()
    if equipment is None:
        raise ApiError(404, "EQUIPMENT_NOT_FOUND", "Qurğu tapılmadı.")
    if equipment["zona_kodu"] != zone_code:
        raise ApiError(400, "VALIDATION_ERROR", "Qurğu göstərilən zonaya aid deyil.")

    fault_type = conn.execute("SELECT * FROM fault_types WHERE kod = ?", (fault_code,)).fetchone()
    if fault_type is None:
        raise ApiError(404, "FAULT_TYPE_NOT_FOUND", "Nasazlıq növü tapılmadı.")

    component = None
    if component_tag is not None and str(component_tag).strip():
        component_tag = str(component_tag).strip()
        component = conn.execute("SELECT * FROM components WHERE tag = ?", (component_tag,)).fetchone()
        if component is None:
            raise ApiError(404, "COMPONENT_NOT_FOUND", "Komponent tapılmadı.")
        if component["qurgu_tag"] != equipment_tag:
            raise ApiError(400, "VALIDATION_ERROR", "Komponent göstərilən qurğuya aid deyil.")
        if component["kateqoriya"] != fault_type["kateqoriya"]:
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                "Komponent kateqoriyası nasazlıq növünün kateqoriyası ilə uyğun deyil.",
            )
    else:
        component_tag = None

    return zone, equipment, component, fault_type, component_tag


def _validate_component_for_fault(conn, fault, component_tag):
    component_tag = _require_text(component_tag, "component_tag")
    component = conn.execute("SELECT * FROM components WHERE tag = ?", (component_tag,)).fetchone()
    if component is None:
        raise ApiError(404, "COMPONENT_NOT_FOUND", "Komponent tapılmadı.")
    if component["qurgu_tag"] != fault["qurgu_tag"]:
        raise ApiError(400, "VALIDATION_ERROR", "Komponent göstərilən qurğuya aid deyil.")
    if component["kateqoriya"] != fault["category"]:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Komponent kateqoriyası nasazlıq növünün kateqoriyası ilə uyğun deyil.",
        )
    return component


def _validate_shift_check(conn, shift_check_id, equipment_tag):
    row = conn.execute(
        """
        SELECT sc.*, s.status AS shift_status, s.briqada AS shift_brigade,
               p.qurgular AS post_equipment
        FROM shift_checks sc
        JOIN shifts s ON s.id = sc.shift_id
        JOIN posts p ON p.kod = sc.post_kodu
        WHERE sc.id = ?
        """,
        (shift_check_id,),
    ).fetchone()
    if row is None:
        raise ApiError(404, "SHIFT_CHECK_NOT_FOUND", "Çeklist bəndi tapılmadı.")
    if str(row["cavab"]).strip().lower() not in NEGATIVE_ANSWERS:
        raise ApiError(400, "VALIDATION_ERROR", "Yalnız mənfi çeklist cavabına nasazlıq bağlana bilər.")
    if row["shift_status"] == "bagli":
        raise ApiError(409, "SHIFT_STATUS_INVALID", "Bağlanmış növbəyə nasazlıq bağlana bilməz.")
    if row["nasazliq_id"] is not None:
        raise ApiError(409, "SHIFT_CHECK_CONFLICT", "Bu çeklist bəndinə artıq nasazlıq bağlanıb.")
    role = current_user.vezife_kodu
    if int(row["user_id"]) != int(current_user.id) and role != "NOV_REIS":
        raise ApiError(403, "FORBIDDEN", "Bu çeklist bəndinə nasazlıq bağlamaq üçün səlahiyyət yoxdur.")
    post_tags = {
        tag.strip()
        for tag in (row["post_equipment"] or "").split(";")
        if tag.strip()
    }
    if equipment_tag not in post_tags:
        raise ApiError(400, "VALIDATION_ERROR", "Qurğu çeklist postuna aid deyil.")
    return row


# --------------------------------------------------------------------------- #
# Marşrutlar
# --------------------------------------------------------------------------- #

@bp.get("/api/faults/csrf")
@api_auth("nasazliq", "oxu", mutasiya=False)
def get_csrf():
    return _ok({"csrf_token": csrf_token(), "header": "X-CSRF-Token"}, "CSRF token")


@bp.get("/api/faults/options")
@api_auth("nasazliq", "oxu")
def get_options():
    zone_code = (request.args.get("zone_code") or "").strip() or None
    equipment_tag = (request.args.get("equipment_tag") or "").strip() or None
    conn = _db()
    try:
        if zone_code is not None:
            zone = conn.execute("SELECT kod FROM zones WHERE kod = ?", (zone_code,)).fetchone()
            if zone is None:
                raise ApiError(404, "ZONE_NOT_FOUND", "Zona tapılmadı.")

        zones = [
            {"code": r["kod"], "name": r["ad"]}
            for r in conn.execute("SELECT kod, ad FROM zones ORDER BY kod").fetchall()
        ]

        equipment = []
        if zone_code is not None:
            equipment = [
                {
                    "tag": r["tag"],
                    "name": r["ad"],
                    "zone_code": r["zona_kodu"],
                    "type": r["tip"],
                    "criticality": r["kritiklik"],
                }
                for r in conn.execute(
                    "SELECT tag, ad, zona_kodu, tip, kritiklik FROM equipment WHERE zona_kodu = ? ORDER BY tag",
                    (zone_code,),
                ).fetchall()
            ]

        if equipment_tag is not None:
            item = conn.execute(
                "SELECT tag, zona_kodu FROM equipment WHERE tag = ?", (equipment_tag,)
            ).fetchone()
            if item is None:
                raise ApiError(404, "EQUIPMENT_NOT_FOUND", "Qurğu tapılmadı.")
            if zone_code is not None and item["zona_kodu"] != zone_code:
                raise ApiError(400, "VALIDATION_ERROR", "Qurğu göstərilən zonaya aid deyil.")
            if zone_code is None:
                equipment = [
                    {
                        "tag": r["tag"],
                        "name": r["ad"],
                        "zone_code": r["zona_kodu"],
                        "type": r["tip"],
                        "criticality": r["kritiklik"],
                    }
                    for r in conn.execute(
                        "SELECT tag, ad, zona_kodu, tip, kritiklik FROM equipment WHERE zona_kodu = ? ORDER BY tag",
                        (item["zona_kodu"],),
                    ).fetchall()
                ]

        components = []
        if equipment_tag is not None:
            components = [
                {
                    "tag": r["tag"],
                    "name": r["ad"],
                    "equipment_tag": r["qurgu_tag"],
                    "category": r["kateqoriya"],
                    "spare_part_code": r["ehtiyat_hisse_kodu"],
                }
                for r in conn.execute(
                    "SELECT tag, ad, qurgu_tag, kateqoriya, ehtiyat_hisse_kodu "
                    "FROM components WHERE qurgu_tag = ? ORDER BY tag",
                    (equipment_tag,),
                ).fetchall()
            ]

        return _ok({"zones": zones, "equipment": equipment, "components": components})
    finally:
        conn.close()


@bp.get("/api/faults/types")
@api_auth("nasazliq", "oxu")
def get_fault_types():
    category = (request.args.get("category") or "").strip() or None
    target_role = (request.args.get("target_role") or "").strip() or None
    if target_role is not None and target_role not in TECH_ROLES:
        raise ApiError(400, "VALIDATION_ERROR", "target_role düzgün deyil.")
    sql = "SELECT kod, kateqoriya, ad, elamet, kime_oturulur, menbe FROM fault_types"
    clauses = []
    params = []
    if category is not None:
        clauses.append("kateqoriya = ?")
        params.append(category)
    if target_role is not None:
        clauses.append("kime_oturulur = ?")
        params.append(target_role)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY kateqoriya, kod"
    conn = _db()
    try:
        rows = conn.execute(sql, params).fetchall()
        return _ok({
            "fault_types": [
                {
                    "code": r["kod"],
                    "category": r["kateqoriya"],
                    "name": r["ad"],
                    "symptom": r["elamet"],
                    "target_role": r["kime_oturulur"],
                    "source": r["menbe"],
                }
                for r in rows
            ]
        })
    finally:
        conn.close()


@bp.get("/api/faults")
@api_auth("nasazliq", "oxu")
def list_faults():
    conn = _db()
    try:
        where, params = _scope_clause(conn, current_user.vezife_kodu, int(current_user.id))
        return _ok(_list_faults(conn, where, params))
    finally:
        conn.close()


@bp.get("/api/faults/my-jobs")
@api_auth("nasazliq", "oxu")
def my_jobs():
    role = current_user.vezife_kodu
    uid = int(current_user.id)
    conn = _db()
    try:
        if role in TECH_ROLES:
            where = (
                "((f.texnik_id = ? AND f.status IN ('qebul', 'icrada')) "
                "OR (f.status = 'aciq' AND ft.kime_oturulur = ? "
                "AND (f.texnik_id IS NULL OR f.texnik_id = ?)) "
                "OR f.acan_id = ?)"
            )
            params = [uid, role, uid, uid]
        elif role in {"NOV_REIS", "BAS_MUH"}:
            where = "f.status IN ('aciq', 'qebul', 'icrada')"
            params = []
        else:
            where, params = _scope_clause(conn, role, uid)
        return _ok(_list_faults(conn, where, params))
    finally:
        conn.close()


@bp.post("/api/faults")
@api_auth("nasazliq", "yaz", mutasiya=True)
def create_fault():
    data = _json_body()
    zone_code = data.get("zone_code")
    equipment_tag = data.get("equipment_tag")
    component_tag = data.get("component_tag")
    fault_code = data.get("fault_code")
    description = _require_text(data.get("description"), "description")
    has_downtime = _require_bool(data.get("has_downtime"), "has_downtime")

    shift_check_id = data.get("shift_check_id")
    if shift_check_id is not None:
        _parse_int(shift_check_id, "shift_check_id", minimum=1)

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _zone, _equipment, _component, _fault_type, component_tag = _validate_catalog(
            conn, zone_code, equipment_tag, component_tag, fault_code
        )
        check_row = None
        if shift_check_id is not None:
            check_row = _validate_shift_check(conn, shift_check_id, equipment_tag)

        now = _now_iso()
        cur = conn.execute(
            """
            INSERT INTO faults
                (komponent_tag, qurgu_tag, nov_kodu, tesvir, acan_id, texnik_id,
                 status, dayanma, dayanma_deq, sebeb, gorulen_is, acilma, baglanma)
            VALUES (?, ?, ?, ?, ?, NULL, 'aciq', ?, NULL, NULL, NULL, ?, NULL)
            """,
            (
                component_tag,
                equipment_tag,
                fault_code,
                description,
                int(current_user.id),
                1 if has_downtime else 0,
                now,
            ),
        )
        fault_id = cur.lastrowid

        if check_row is not None:
            updated = conn.execute(
                """
                UPDATE shift_checks
                SET nasazliq_id = ?, tedbir = 'nasazliq'
                WHERE id = ? AND nasazliq_id IS NULL
                """,
                (fault_id, shift_check_id),
            )
            if updated.rowcount != 1:
                conn.rollback()
                raise ApiError(409, "SHIFT_CHECK_CONFLICT", "Çeklist bəndinə nasazlıq bağlana bilmədi.")

        conn.commit()
        fault = _get_fault(conn, fault_id)
        return _ok(
            {"fault": _fault_public(conn, fault)},
            "Nasazlıq yaradıldı.",
            status=201,
        )
    except ApiError:
        if conn.in_transaction:
            conn.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        if conn.in_transaction:
            conn.rollback()
        raise ApiError(409, "FAULT_CONFLICT", "Nasazlıq yaradılması konflikti.") from exc
    finally:
        conn.close()


@bp.get("/api/faults/<int:fault_id>")
@api_auth("nasazliq", "oxu")
def get_fault(fault_id):
    conn = _db()
    try:
        fault = _require_visible(conn, _get_fault(conn, fault_id))
        return _ok({"fault": _fault_public(conn, fault)})
    finally:
        conn.close()


@bp.post("/api/faults/<int:fault_id>/accept")
@api_auth("nasazliq", "yaz", mutasiya=True)
def accept_fault(fault_id):
    role = current_user.vezife_kodu
    uid = int(current_user.id)
    if role not in TECH_ROLES:
        raise ApiError(403, "FORBIDDEN", "Nasazlığı yalnız texniki işçi qəbul edə bilər.")
    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fault = _get_fault(conn, fault_id)
        if fault is None:
            conn.rollback()
            raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
        if fault["target_role"] != role:
            conn.rollback()
            raise ApiError(403, "FORBIDDEN", "Nasazlıq bu ixtisasa yönləndirilməyib.")
        if fault["status"] != "aciq":
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Nasazlıq bu statusda qəbul edilə bilməz.")
        if fault["texnik_id"] is not None and int(fault["texnik_id"]) != uid:
            conn.rollback()
            raise ApiError(403, "FORBIDDEN", "Nasazlıq başqa texnikə təyin edilib.")
        updated = conn.execute(
            """
            UPDATE faults SET status = 'qebul', texnik_id = ?
            WHERE id = ? AND status = 'aciq' AND (texnik_id IS NULL OR texnik_id = ?)
            """,
            (uid, fault_id, uid),
        )
        if updated.rowcount != 1:
            conn.rollback()
            raise ApiError(409, "FAULT_ALREADY_ACCEPTED", "Nasazlıq artıq qəbul edilib.")
        conn.commit()
        fresh = _get_fault(conn, fault_id)
        return _ok({"fault": _fault_public(conn, fresh)}, "Nasazlıq qəbul edildi.")
    except ApiError:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


@bp.post("/api/faults/<int:fault_id>/start")
@api_auth("nasazliq", "yaz", mutasiya=True)
def start_fault(fault_id):
    role = current_user.vezife_kodu
    uid = int(current_user.id)
    if role not in TECH_ROLES:
        raise ApiError(403, "FORBIDDEN", "İcraya yalnız texniki işçi başlaya bilər.")
    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fault = _get_fault(conn, fault_id)
        if fault is None:
            conn.rollback()
            raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
        if fault["texnik_id"] is None or int(fault["texnik_id"]) != uid:
            conn.rollback()
            raise ApiError(403, "FORBIDDEN", "Bu nasazlıq sizə təyin edilməyib.")
        if fault["status"] != "qebul":
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "İcraya yalnız qəbul edilmiş nasazlıqda başlamaq olar.")
        updated = conn.execute(
            "UPDATE faults SET status = 'icrada' WHERE id = ? AND status = 'qebul' AND texnik_id = ?",
            (fault_id, uid),
        )
        if updated.rowcount != 1:
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Nasazlıq statusu dəyişdi.")
        conn.commit()
        fresh = _get_fault(conn, fault_id)
        return _ok({"fault": _fault_public(conn, fresh)}, "Nasazlıq icraya başladı.")
    except ApiError:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


@bp.post("/api/faults/<int:fault_id>/close")
@api_auth("nasazliq", "yaz", mutasiya=True)
def close_fault(fault_id):
    data = _json_body()
    cause = _require_text(data.get("cause"), "cause")
    work_performed = _require_text(data.get("work_performed"), "work_performed")
    role = current_user.vezife_kodu
    uid = int(current_user.id)
    if role not in TECH_ROLES:
        raise ApiError(403, "FORBIDDEN", "Nasazlığı yalnız texniki işçi bağlaya bilər.")

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fault = _get_fault(conn, fault_id)
        if fault is None:
            conn.rollback()
            raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
        if fault["texnik_id"] is None or int(fault["texnik_id"]) != uid:
            conn.rollback()
            raise ApiError(403, "FORBIDDEN", "Bu nasazlıq sizə təyin edilməyib.")
        if fault["status"] != "icrada":
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Bağlamaq üçün nasazlıq icrada olmalıdır.")

        raw_minutes = data.get("downtime_minutes")
        if raw_minutes is not None:
            minutes = _parse_int(raw_minutes, "downtime_minutes", minimum=0)
        else:
            minutes = None

        if fault["dayanma"]:
            if minutes is None:
                opened = _parse_iso(fault["acilma"], "opened_at")
                now_dt = datetime.now(BAKU_TZ)
                minutes = max(0, int((now_dt - opened).total_seconds() // 60))
        else:
            if minutes is not None and minutes != 0:
                conn.rollback()
                raise ApiError(400, "VALIDATION_ERROR", "Dayanma yoxdursa downtime_minutes 0 olmalıdır.")
            minutes = 0

        now = _now_iso()
        updated = conn.execute(
            """
            UPDATE faults
            SET status = 'baglandi', sebeb = ?, gorulen_is = ?,
                dayanma_deq = ?, baglanma = ?
            WHERE id = ? AND status = 'icrada' AND texnik_id = ?
            """,
            (cause, work_performed, minutes, now, fault_id, uid),
        )
        if updated.rowcount != 1:
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Nasazlıq statusu dəyişdi.")
        conn.commit()
        fresh = _get_fault(conn, fault_id)
        return _ok({"fault": _fault_public(conn, fresh)}, "Nasazlıq bağlandı.")
    except ApiError:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


@bp.patch("/api/faults/<int:fault_id>/component")
@api_auth("nasazliq", "yaz", mutasiya=True)
def set_fault_component(fault_id):
    if current_user.vezife_kodu != "NOV_REIS":
        raise ApiError(403, "FORBIDDEN", "Komponenti yalnız növbə rəisi müəyyənləşdirə bilər.")
    data = _json_body()
    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fault = _get_fault(conn, fault_id)
        if fault is None:
            conn.rollback()
            raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
        if fault["status"] != "aciq":
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Komponent yalnız qəbul edilməmiş nasazlıqda dəyişdirilə bilər.")
        if fault["komponent_tag"] is not None:
            conn.rollback()
            raise ApiError(409, "COMPONENT_ALREADY_SET", "Nasazlığın komponenti artıq müəyyən edilib.")
        component = _validate_component_for_fault(conn, fault, data.get("component_tag"))
        updated = conn.execute(
            "UPDATE faults SET komponent_tag = ? WHERE id = ? AND status = 'aciq' AND komponent_tag IS NULL",
            (component["tag"], fault_id),
        )
        if updated.rowcount != 1:
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Komponent təyini konflikti.")
        conn.commit()
        fresh = _get_fault(conn, fault_id)
        return _ok({"fault": _fault_public(conn, fresh)}, "Komponent müəyyənləşdirildi.")
    except ApiError:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


@bp.post("/api/faults/<int:fault_id>/assign")
@api_auth("nasazliq", "yaz", mutasiya=True)
def assign_fault(fault_id):
    """Növbə rəisi açıq nasazlığı ixtisas və/və ya konkret texnikə ötürür.

    Mövcud sxemdə yalnız ``texnik_id`` var; ötürməni kimin və nə vaxt etdiyi
    saxlanıla bilmir. Buna görə status dəyişdirilmir və audit tarixçəsi
    yaradılmır. Bu məhdudiyyət README-də qeyd olunub.
    """
    if current_user.vezife_kodu != "NOV_REIS":
        raise ApiError(403, "FORBIDDEN", "Nasazlığı yalnız növbə rəisi ötürə bilər.")
    data = _json_body()
    has_fault_code = "fault_code" in data
    has_technician = "technician_id" in data
    if not has_fault_code and not has_technician:
        raise ApiError(400, "VALIDATION_ERROR", "fault_code və ya technician_id tələb olunur.")

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fault = _get_fault(conn, fault_id)
        if fault is None:
            conn.rollback()
            raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
        if fault["status"] != "aciq":
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Yalnız açıq nasazlıq ötürülə bilər.")

        new_fault_code = fault["nov_kodu"]
        if has_fault_code:
            new_fault_code = _require_text(data.get("fault_code"), "fault_code")
            fault_type = conn.execute(
                "SELECT * FROM fault_types WHERE kod = ?", (new_fault_code,)
            ).fetchone()
            if fault_type is None:
                conn.rollback()
                raise ApiError(404, "FAULT_TYPE_NOT_FOUND", "Nasazlıq növü tapılmadı.")
            if fault["komponent_tag"] is not None and fault_type["kateqoriya"] != fault["category"]:
                conn.rollback()
                raise ApiError(
                    400,
                    "VALIDATION_ERROR",
                    "Yeni nasazlıq növü komponent kateqoriyası ilə uyğun deyil.",
                )
            target_role = fault_type["kime_oturulur"]
        else:
            target_role = fault["target_role"]

        new_technician_id = fault["texnik_id"]
        if has_technician:
            raw_tech = data.get("technician_id")
            if raw_tech is None:
                new_technician_id = None
            else:
                new_technician_id = _parse_int(raw_tech, "technician_id", minimum=1)
                user = conn.execute(
                    "SELECT id, vezife_kodu, active FROM users WHERE id = ?", (new_technician_id,)
                ).fetchone()
                if user is None:
                    conn.rollback()
                    raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")
                if not bool(user["active"]):
                    conn.rollback()
                    raise ApiError(400, "VALIDATION_ERROR", "İstifadəçi aktiv deyil.")
                if user["vezife_kodu"] != target_role:
                    conn.rollback()
                    raise ApiError(400, "VALIDATION_ERROR", "Texnik nasazlığın hədəf ixtisasına uyğun deyil.")
        elif new_technician_id is not None:
            user = conn.execute(
                "SELECT vezife_kodu FROM users WHERE id = ?", (new_technician_id,)
            ).fetchone()
            if user is None or user["vezife_kodu"] != target_role:
                conn.rollback()
                raise ApiError(400, "VALIDATION_ERROR", "Təyin edilmiş texnik yeni ixtisasa uyğun deyil.")

        updated = conn.execute(
            "UPDATE faults SET nov_kodu = ?, texnik_id = ? WHERE id = ? AND status = 'aciq'",
            (new_fault_code, new_technician_id, fault_id),
        )
        if updated.rowcount != 1:
            conn.rollback()
            raise ApiError(409, "FAULT_STATUS_INVALID", "Ötürmə konflikti.")
        conn.commit()
        fresh = _get_fault(conn, fault_id)
        return _ok({"fault": _fault_public(conn, fresh)}, "Nasazlıq ötürüldü.")
    except ApiError:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


@bp.get("/openapi/e4.yaml")
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "e4.yaml", mimetype="application/yaml")
