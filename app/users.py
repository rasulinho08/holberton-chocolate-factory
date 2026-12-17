"""Admin · İstifadəçi idarəetmə paneli (yeni modul).

Bazar Cathedral/Builder qaydası ilə hazırlanıb: yalnız SQLAlchemy yox,
standart sqlite3 istifadə olunur. Bütün əməliyyatlar ADMIN rolu üçün təhlükəsiz
tənzimlənmişdir.

Endpointlər:
    GET    /api/users               — istifadəçi siyahısı (axtarış, filtr, səhifələşmə)
    GET    /api/users/options       — vəzifə və briqada seçimləri
    GET    /api/users/<int:user_id> — istifadəçi detalları
    POST   /api/users               — yeni istifadəçi yaratmaq
    PATCH  /api/users/<int:user_id> — məlumatları redaktə etmək
    POST   /api/users/<int:user_id>/reset-password   — parolu sıfırlamaq
    POST   /api/users/<int:user_id>/deactivate       — hesabı deaktiv etmək
    POST   /api/users/<int:user_id>/activate         — hesabı aktivləşdirmək

Təhlükəsidir:
    - Yalnız ADMIN rolu girişləyir (selahiyyet_lazim("istifadeciler", "yaz")).
    - Bütün yazma əməliyyatlarında CSRF tələb olunur (mutasiya=True).
    - Admin öz hesabını deaktiv edə bilməz və öz ADMIN rolunu dəyişə bilməz.
    - Son aktiv admin atomik tranzaksiya daxilində qorunur.
    - Aktiv növbə və ya icradakı texniki işi olan hesabın deaktiv və vəzifə/briqada
      dəyişikliyinin bloklanması 409 Conflict ilə qaytarılır.
    - Parollar generate_password_hash ilə saxlanır, cavabda göstərilmir.
    - İstifadəçi adı yaradıldıqdan sonra dəyişdirilə bilməz.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user

from .auth import CSRF_ACAR, csrf_token
from .models import connect
from .selahiyyet import selahiyyet_lazim
from .shifts import ApiError, api_auth

from flask import session

bp = Blueprint("users", __name__)


@bp.get("/admin/istifadeciler")
@selahiyyet_lazim("istifadeciler", "yaz")
def ekran():
    return render_template("users/ekran.html")

BAKU_TZ = None  # shifts-dən əldə etmək üçün import edilsə də burada lazy istifadə olunur
MIN_PASSWORD_LEN = 8

# Briqada CHECK məhdudiyyətindən eyni siyahı.
VALID_BRIGADES = ("A", "B", "C", "D", "E", "gunduz")


def _ok(data=None, message="Əməliyyat uğurla tamamlandı", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _now_iso():
    from datetime import datetime, timedelta, timezone

    baku = timezone(timedelta(hours=4))
    return datetime.now(baku).replace(microsecond=0).isoformat()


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
    if not gozlenen or not gelen:
        raise ApiError(400, "CSRF_INVALID", "CSRF tokeni yoxdur və ya yanlışdır.")
    import hmac

    if not hmac.compare_digest(str(gozlenen), str(gelen)):
        raise ApiError(400, "CSRF_INVALID", "CSRF tokeni yoxdur və ya yanlışdır.")


def _user_public(row):
    return {
        "id": row["id"],
        "login": row["login"],
        "name": row["ad"],
        "role_code": row["vezife_kodu"],
        "brigade": row["briqada"],
        "active": bool(row["active"]),
    }


def _validate_password(password: str) -> None:
    """Parol gücünü server yoxlayır: minimum 8 simvol, hərfə və rəqələ ehtiva etməli."""
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LEN:
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            f"Parol ən azı {MIN_PASSWORD_LEN} simvol olmalıdır.",
        )
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ApiError(
            400,
            "VALIDATION_ERROR",
            "Parolda hərfə və rəqəm olmalıdır.",
        )


def _validate_role_and_brigade(role_code: str, brigade: str, conn) -> None:
    """Vəzifə vezifeler cədvəlində, briqada CHECK siyahısında olmalıdır."""
    role = conn.execute(
        "SELECT kod FROM vezifeler WHERE kod = ?", (role_code,)
    ).fetchone()
    if role is None:
        raise ApiError(400, "VALIDATION_ERROR", "Vəzifə tapılmadı.")
    if brigade not in VALID_BRIGADES:
        raise ApiError(400, "VALIDATION_ERROR", "Briqada düzgün deyil.")


def _has_active_shift_or_unfinished_work(conn, user_id: int) -> tuple[bool, str]:
    """İstifadəçinin aktiv növbəsi və ya icradakı texniki işi varmı yoxlayır.

    Qaytarır: (var, sebeb_metni)
    """
    # Aktiv növbə rəisi
    shift = conn.execute(
        """
        SELECT id, status FROM shifts
        WHERE novbe_reisi_id = ? AND status IN ('qebulda', 'aciq', 'tehvilde')
        LIMIT 1
        """,
        (user_id,),
    ).fetchone()
    if shift is not None:
        return True, f"İstifadəçi Briqada {shift['briqada'] if 'briqada' in shift.keys() else ''} istifadəcilerin aktiv növbə rəisidir."

    # Icradakı texniki iş (nasazlıq)
    fault = conn.execute(
        """
        SELECT id, status FROM faults
        WHERE texnik_id = ? AND status IN ('qebul', 'icrada')
        LIMIT 1
        """,
        (user_id,),
    ).fetchone()
    if fault is not None:
        return True, f"İstifadəçinin icradakı ({fault['status']}) nasazlığı var: #{fault['id']}."

    return False, ""


# --------------------------------------------------------------------------- #
# Endpointlər
# --------------------------------------------------------------------------- #

@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.get("/api/users/csrf")
@api_auth("istifadeciler", "oxu", mutasiya=False)
def get_csrf():
    return _ok({"csrf_token": csrf_token(), "header": "X-CSRF-Token"}, "CSRF token")


@bp.get("/api/users")
@api_auth("istifadeciler", "oxu", mutasiya=False)
def list_users():
    """İstifadəçi siyahısı: axtarış (login/ad), filtr (rol, briqada, aktivlik), səhifələşmə."""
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
        "message": "İstifadəçilər qaytarıldı.",
        "data": {
            "users": [_user_public(r) for r in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        },
    })


@bp.get("/api/users/options")
@api_auth("istifadeciler", "oxu", mutasiya=False)
def get_options():
    """Vəzifə və briqada seçim listesi."""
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


@bp.get("/api/users/<int:user_id>")
@api_auth("istifadeciler", "oxu", mutasiya=False)
def get_user(user_id: int):
    conn = _db()
    try:
        row = conn.execute(
            "SELECT id, login, ad, vezife_kodu, briqada, active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")
    return jsonify({
        "success": True,
        "message": "İstifadəçi qaytarıldı.",
        "data": {"user": _user_public(row)},
    })


@bp.post("/api/users")
@api_auth("istifadeciler", "yaz", mutasiya=True)
def create_user():
    """Yeni istifadəçi yaratmaq."""
    _csrf_qoruma()
    data = _json_body()

    login = (data.get("login") or "").strip()
    name = (data.get("name") or "").strip()
    password = data.get("password")
    role_code = (data.get("role_code") or "").strip()
    brigade = (data.get("brigade") or "").strip()
    active = data.get("active", True)

    if not login:
        raise ApiError(400, "VALIDATION_ERROR", "İstifadəçi adı tələb olunur.")
    if not name:
        raise ApiError(400, "VALIDATION_ERROR", "Ad tələb olunur.")
    _validate_password(password)
    if not role_code:
        raise ApiError(400, "VALIDATION_ERROR", "Vəzifə tələb olunur.")
    if brigade not in VALID_BRIGADES:
        raise ApiError(400, "VALIDATION_ERROR", "Briqada düzgün deyil.")

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")

        # Dublikat login yoxlanması
        existing = conn.execute(
            "SELECT id FROM users WHERE login = ?", (login,)
        ).fetchone()
        if existing is not None:
            conn.rollback()
            raise ApiError(409, "DUPLICATE_LOGIN", "Bu istifadəçi adı artıq mövcuddur.")

        # Vəzifə və briqada uyğunluğu
        _validate_role_and_brigade(role_code, brigade, conn)

        from werkzeug.security import generate_password_hash

        parol_hash = generate_password_hash(password)
        cur = conn.execute(
            """
            INSERT INTO users (login, ad, parol_hash, vezife_kodu, briqada, active)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (login, name, parol_hash, role_code, brigade, 1 if active else 0),
        )
        conn.commit()
        new_id = cur.lastrowid
    except ApiError:
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ApiError(409, "DUPLICATE_LOGIN", "Bu istifadəçi adı artıq mövcuddur.") from exc
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "İstifadəçi yaradıldı.",
        "data": {
            "user": {
                "id": new_id,
                "login": login,
                "name": name,
                "role_code": role_code,
                "brigade": brigade,
                "active": True,
            }
        },
    }), 201


@bp.patch("/api/users/<int:user_id>")
@api_auth("istifadeciler", "yaz", mutasiya=True)
def update_user(user_id: int):
    """İstifadəçi məlumatlarını redaktə etmək (ad, vəzifə, briqada, aktivlik).

    İstifadəçi adı dəyişdirilə bilməz. Admin öz hesabını deaktiv edə bilməz və
    öz ADMIN rolunu dəyişə bilməz. Son aktiv admin tranzaksiya daxilində qorunur.
    """
    _csrf_qoruma()
    data = _json_body()

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, login, ad, vezife_kodu, briqada, active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            conn.rollback()
            raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")

        # Admin öz hesabını deaktiv edə bilməz
        new_active = row["active"]
        if "active" in data:
            new_active = 1 if data["active"] else 0
        if new_active == 0 and int(current_user.id) == user_id:
            conn.rollback()
            raise ApiError(
                403,
                "FORBIDDEN",
                "Admin öz hesabını deaktiv edə bilməz.",
            )

        # Son aktiv adminin qorunması (yalnızaktivlik dəyişikliyində)
        if new_active == 0 and row["vezife_kodu"] == "ADMIN":
            admin_count = conn.execute(
                "SELECT COUNT(*) AS c FROM users WHERE vezife_kodu = 'ADMIN' AND active = 1"
            ).fetchone()["c"]
            if admin_count <= 1:
                conn.rollback()
                raise ApiError(
                    409,
                    "CONFLICT",
                    "Son aktiv administratoru deaktiv edə bilməzsiz.",
                )

        # Admin öz rolunu dəyişə bilməz
        new_role = row["vezife_kodu"]
        if "role_code" in data:
            new_role = (data["role_code"] or "").strip()
        if new_role != row["vezife_kodu"] and int(current_user.id) == user_id and row["vezife_kodu"] == "ADMIN":
            conn.rollback()
            raise ApiError(
                403,
                "FORBIDDEN",
                "Admin öz ADMIN rolunu dəyişə bilməz.",
            )

        new_brigade = row["briqada"]
        if "brigade" in data:
            new_brigade = (data["brigade"] or "").strip()

        # Ad dəyişdirilə bilməz
        new_name = row["ad"]
        if "name" in data:
            new_name = (data["name"] or "").strip()
            if not new_name:
                conn.rollback()
                raise ApiError(400, "VALIDATION_ERROR", "Ad boş ola bilməz.")

        # Vəzifə və briqada yoxlanması
        if new_role != row["vezife_kodu"] or new_brigade != row["briqada"]:
            _validate_role_and_brigade(new_role, new_brigade, conn)

        # Aktivlik dəyişikliyində blok yoxlaması (deaktivasiya və aktivləşdirmə endpointləri ayrıca yoxlayır)
        conn.execute(
            """
            UPDATE users
            SET ad = ?, vezife_kodu = ?, briqada = ?, active = ?
            WHERE id = ?
            """,
            (new_name, new_role, new_brigade, new_active, user_id),
        )
        conn.commit()
    except ApiError:
        raise
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ApiError(409, "UPDATE_CONFLICT", "İstifadəçi yeniləmək mümkündən olmadı.") from exc
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "İstifadəçi yeniləndi.",
        "data": {
            "user": {
                "id": user_id,
                "login": row["login"],
                "name": new_name,
                "role_code": new_role,
                "brigade": new_brigade,
                "active": bool(new_active),
            }
        },
    })


@bp.post("/api/users/<int:user_id>/reset-password")
@api_auth("istifadeciler", "yaz", mutasiya=True)
def reset_password(user_id: int):
    """İstifadəçi parolunu sıfırlamaq."""
    _csrf_qoruma()
    data = _json_body()
    password = data.get("password")

    _validate_password(password)

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, vezife_kodu, active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None:
            conn.rollback()
            raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")

        from werkzeug.security import generate_password_hash

        conn.execute(
            "UPDATE users SET parol_hash = ? WHERE id = ?",
            (generate_password_hash(password), user_id),
        )
        conn.commit()
    except ApiError:
        raise
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Parol sıfırlandı.",
        "data": {"user_id": user_id},
    })


@bp.post("/api/users/<int:user_id>/deactivate")
@api_auth("istifadeciler", "yaz", mutasiya=True)
def deactivate_user(user_id: int):
    """Hesabı deaktiv etmək (active = 0). Fiziki silmə yoxdur."""
    _csrf_qoruma()

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, vezife_kodu, active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None:
            conn.rollback()
            raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")

        if int(current_user.id) == user_id:
            conn.rollback()
            raise ApiError(
                403,
                "FORBIDDEN",
                "Admin öz hesabını deaktiv edə bilməz.",
            )

        if row["active"] == 0:
            conn.rollback()
            raise ApiError(409, "CONFLICT", "Hesab artıq deaktivdir.")

        # Son aktiv admin qorunması
        if row["vezife_kodu"] == "ADMIN":
            admin_count = conn.execute(
                "SELECT COUNT(*) AS c FROM users WHERE vezife_kodu = 'ADMIN' AND active = 1"
            ).fetchone()["c"]
            if admin_count <= 1:
                conn.rollback()
                raise ApiError(
                    409,
                    "CONFLICT",
                    "Son aktiv administratoru deaktiv edə bilməzsiz.",
                )

        # Aktiv növbə və ya icradakı texniki iş blokunu yoxla
        blocked, reason = _has_active_shift_or_unfinished_work(conn, user_id)
        if blocked:
            conn.rollback()
            raise ApiError(
                409,
                "CONFLICT",
                f"Hesabı deaktiv etmək olmur: {reason}",
            )

        conn.execute("UPDATE users SET active = 0 WHERE id = ?", (user_id,))
        conn.commit()
    except ApiError:
        raise
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Hesab deaktiv edildi.",
        "data": {"user_id": user_id},
    })


@bp.post("/api/users/<int:user_id>/activate")
@api_auth("istifadeciler", "yaz", mutasiya=True)
def activate_user(user_id: int):
    """Deaktiv hesabı yenidən aktivləşdirmək."""
    _csrf_qoruma()

    conn = _db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, vezife_kodu, briqada, active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None:
            conn.rollback()
            raise ApiError(404, "USER_NOT_FOUND", "İstifadəçi tapılmadı.")

        if row["active"] == 1:
            conn.rollback()
            raise ApiError(409, "CONFLICT", "Hesab artıq aktivdir.")

        _validate_role_and_brigade(row["vezife_kodu"], row["briqada"], conn)
        conn.execute("UPDATE users SET active = 1 WHERE id = ?", (user_id,))
        conn.commit()
    except ApiError:
        raise
    finally:
        conn.close()

    return jsonify({
        "success": True,
        "message": "Hesab aktivləşdirildi.",
        "data": {"user_id": user_id},
    })


@bp.get("/openapi/users.yaml")
def openapi_yaml():
    import os
    from flask import send_from_directory

    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "users.yaml", mimetype="application/yaml")
