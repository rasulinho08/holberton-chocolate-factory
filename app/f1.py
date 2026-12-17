"""F1 · AI: oxşar nasazlıq axtarışı (backend API).

Mövcud C6 sxemi, D4 auth/CSRF və E4 API konvensiyaları ilə işləyir.
Yeni cədvəl, sütun və ya migration yaradılmır.
"""

from __future__ import annotations

import os
import sqlite3

from flask import Blueprint, current_app, jsonify, send_from_directory
from flask_login import current_user

from ai.oxsar import find_similar_faults
from .faults import FAULT_STATUS_DB_TO_API
from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("f1", __name__)

TECH_ROLES = frozenset({"ELEKTRIK", "AVTOMAT", "MEXANIK"})


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _can_view(conn, fault: sqlite3.Row, role: str, user_id: int) -> bool:
    """Ob-yekt səviyyəlilə səlahiyyət yoxlaması (E4-_require_visible məntiki)."""
    if fault is None:
        return False
    if role in {"NOV_REIS", "BAS_MUH"}:
        return True
    if role == "OPER":
        if fault["acan_id"] == user_id:
            return True
        # Operatorun aktiv növbəsində qeyd etdiyi postların qurğuları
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
        for row_ in rows:
            for tag in (row_["qurgular"] or "").split(";"):
                tag = tag.strip()
                if tag:
                    tags.add(tag)
        return fault["qurgu_tag"] in tags
    if role == "LABORANT":
        return fault["acan_id"] == user_id
    if role in TECH_ROLES:
        return (
            fault["texnik_id"] == user_id
            or fault["acan_id"] == user_id
            or fault["target_role"] == role
        )
    return False


def _get_fault_public(conn, fault_id: int) -> dict:
    """Nasazlığını pública görünüşdə qaytarır və səlahiyyəti yoxlayır."""
    row = conn.execute(
        """
        SELECT f.*,
               ft.kateqoriya AS category,
               ft.kime_oturulur AS target_role,
               e.tip AS equipment_type,
               e.zona_kodu AS zone_code
        FROM faults f
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        JOIN equipment e ON e.tag = f.qurgu_tag
        WHERE f.id = ?
        """,
        (fault_id,),
    ).fetchone()
    if row is None:
        raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")

    role = current_user.vezife_kodu
    uid = int(current_user.id)
    if not _can_view(conn, row, role, uid):
        raise ApiError(403, "FORBIDDEN", "Bu nasazlığa baxmaq üçün səlahiyyət yoxdur.")

    d = dict(row)
    return {
        "id": d.get("id"),
        "zone_code": d.get("zone_code"),
        "equipment_tag": d.get("qurgu_tag"),
        "equipment_type": d.get("equipment_type"),
        "fault_code": d.get("nov_kodu"),
        "description": d.get("tesvir"),
        "category": d.get("category"),
        "cause": d.get("sebeb"),
        "work_performed": d.get("gorulen_is"),
        "downtime_minutes": d.get("dayanma_deq"),
        "closed_at": d.get("baglanma"),
        "status": FAULT_STATUS_DB_TO_API.get(d.get("status"), d.get("status")),
    }


@bp.get("/api/faults/<int:fault_id>/similar")
@api_auth("nasazliq", "oxu", mutasiya=False)
def get_similar_faults(fault_id: int):
    """Verilmiş nasazlığa ən oxşar bağlanmış nasazlıqları qaytarır."""
    conn = _db()
    try:
        # Sorğulanan nasazlığını oxumaq icazəsi varmı yoxla
        query_fault = _get_fault_public(conn, fault_id)

        # Yalnız bağlanmış nasazlıqları candidate kimi götür
        candidate_rows = conn.execute(
            """
            SELECT f.*,
                   ft.kateqoriya AS category,
                   ft.kime_oturulur AS target_role,
                   e.tip AS equipment_type,
                   e.zona_kodu AS zone_code
            FROM faults f
            JOIN fault_types ft ON ft.kod = f.nov_kodu
            JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE f.status = 'baglandi' AND f.id != ?
            """,
            (fault_id,),
        ).fetchall()

        candidates = []
        for row in candidate_rows:
            d = dict(row)
            candidates.append(
                {
                    "id": d.get("id"),
                    "equipment_tag": d.get("qurgu_tag"),
                    "equipment_type": d.get("equipment_type"),
                    "fault_code": d.get("nov_kodu"),
                    "description": d.get("tesvir"),
                    "category": d.get("category"),
                    "cause": d.get("sebeb"),
                    "work_performed": d.get("gorulen_is"),
                    "downtime_minutes": d.get("dayanma_deq"),
                    "closed_at": d.get("baglanma"),
                    "status": FAULT_STATUS_DB_TO_API.get(d.get("status"), d.get("status")),
                }
            )

        # AI ilə oxşarlıq hesabla
        try:
            similar = find_similar_faults(query_fault, candidates, max_results=3)
        except ImportError as exc:
            raise ApiError(500, "AI_DEPENDENCY_MISSING", str(exc))

        return jsonify(
            {
                "success": True,
                "message": "Oxşar nasazlıqlar tapıldı.",
                "data": {
                    "query_fault_id": fault_id,
                    "similar_faults": similar,
                },
            }
        ), 200

    except ApiError:
        raise
    finally:
        conn.close()


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.errorhandler(404)
def _not_found(_err):
    return jsonify(
        {"success": False, "error": {"code": "NOT_FOUND", "message": "Məlumat tapılmadı."}}
    ), 404


@bp.errorhandler(405)
def _method_not_allowed(_err):
    return jsonify(
        {
            "success": False,
            "error": {
                "code": "METHOD_NOT_ALLOWED",
                "message": "Metod icazəli deyil.",
            },
        }
    ), 405


@bp.get("/openapi/f1.yaml")
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "f1.yaml", mimetype="application/yaml")
