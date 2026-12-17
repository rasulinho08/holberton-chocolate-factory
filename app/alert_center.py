"""BAS_MUH · Mərkəzləşdirilmiş xəbərdarlıq paneli (read-only).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/alerts/center   — F2 qaydalarından xəbərdarlıklar (filtrləmə ilə)

Təhlükəsidir:
    - Yalnız BAS_MUH rolu girişləyir (api_auth("directory", "oxu")).
    - Heç bir yazma əməliyyatı yoxdur (CSRF tələb olunmur).
    - Mövcud F2 qaydaları və təsdiqlənmiş hədlər dəyişmir.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .alerts import BAKU_TZ, _load_config, get_alerts as _compute_alerts
from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("alert_center", __name__)


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.get("/monitor/alerts")
@api_auth("directory", "oxu", mutasiya=False)
def alerts_screen():
    return render_template("alert_center/alerts.html")


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/api/alerts/center")
@api_auth("directory", "oxu", mutasiya=False)
def alert_center():
    """Mərkəzləşdirilmiş xəbərdarlıq paneli: F2 qaydalarından xəbərdarlıqlar."""
    alert_type = (request.args.get("type") or "").strip()
    severity = (request.args.get("severity") or "").strip()

    from datetime import datetime

    now = datetime.now(BAKU_TZ).replace(microsecond=0)

    try:
        cfg = _load_config()
    except Exception:
        cfg = None

    conn = _db()
    try:
        role = getattr(current_user, "vezife_kodu", None)
        user_id = int(current_user.id)
        alerts, summary = _compute_alerts(conn, now, role, user_id, cfg)
    finally:
        conn.close()

    # Filtrləmə
    if alert_type:
        alerts = [a for a in alerts if a.get("type") == alert_type]
    if severity:
        alerts = [a for a in alerts if a.get("severity") == severity]

    # Yenidən hesabla summary filtrdən sonra
    filtered_summary = {
        "total": len(alerts),
        "by_type": {
            "repeating_fault": sum(1 for a in alerts if a.get("type") == "repeating_fault"),
            "low_stock": sum(1 for a in alerts if a.get("type") == "low_stock"),
            "overdue_handover": sum(1 for a in alerts if a.get("type") == "overdue_handover"),
        },
    }

    return jsonify({
        "success": True,
        "message": "Xəbərdarlıqlar qaytarıldı.",
        "data": {
            "alerts": alerts,
            "summary": filtered_summary,
        },
    })


@bp.get("/openapi/alert_center.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "alert_center.yaml", mimetype="application/yaml")
