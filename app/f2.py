"""F2 · Qayda əsaslı xəbərdarlıqlar backend API.

Yalnız GET /api/alerts. Read-only, heç bir DB dəyişikliyi.
CSRF tələb olunmur (yalnız GET metodudur).
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

from flask import Blueprint, current_app, jsonify, send_from_directory
from flask_login import current_user

from .alerts import BAKU_TZ, _load_config, get_alerts as _compute_alerts
from .models import connect

bp = Blueprint("alerts", __name__)

# Bu rolların /api/alerts-ə girişi var; görəcəyi alert tipləri
# alerts.py-dəki ROLE_ALERT_TYPES-də təyin edilir.
ALLOWED_ROLES = frozenset(
    {"BAS_MUH", "NOV_REIS", "ANBARDAR", "OPER", "ELEKTRIK", "AVTOMAT", "MEXANIK"}
)


def _check_auth():
    if not current_user.is_authenticated:
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "UNAUTHORIZED",
                        "message": "Autentifikasiya tələb olunur.",
                    },
                }
            ),
            401,
        )
    role = getattr(current_user, "vezife_kodu", None)
    if role not in ALLOWED_ROLES:
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "FORBIDDEN",
                        "message": "Bu endpoint üçün səlahiyyət yoxdur.",
                    },
                }
            ),
            403,
        )
    return None


@bp.get("/api/alerts")
def get_alerts():
    err = _check_auth()
    if err is not None:
        return err

    role = getattr(current_user, "vezife_kodu", None)
    user_id = int(current_user.id)
    now = datetime.now(BAKU_TZ).replace(microsecond=0)

    try:
        cfg = _load_config()
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        current_app.logger.exception("F2 konfiqurasiya xətası")
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "CONFIG_ERROR",
                        "message": "Xəbərdarlıq konfiqurasiyası düzgün deyil.",
                    },
                }
            ),
            500,
        )

    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    try:
        alerts, summary = _compute_alerts(conn, now, role, user_id, cfg)
    except sqlite3.Error:
        current_app.logger.exception("F2 xəbərdarlıq DB xətası")
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "DB_ERROR",
                        "message": "Xəbərdarlıqlar oxunarka xəta baş verdi.",
                    },
                }
            ),
            500,
        )
    finally:
        conn.close()

    return jsonify(
        {
            "success": True,
            "message": "Xəbərdarlıqlar qaytarıldı.",
            "data": {"alerts": alerts, "summary": summary},
        }
    )


@bp.get("/openapi/f2.yaml")
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "f2.yaml", mimetype="application/yaml")
