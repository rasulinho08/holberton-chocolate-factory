"""D4 · Giriş, çıxış və sessiya idarəetməsi.

Bu modul yalnız autentifikasiya ilə məşğul olur: Flask-Login istifadəçi
obyekti, SQLite-dan təhlükəsiz oxuma, parol yoxlaması, CSRF və təhlükəsiz
yönləndirmə. Səlahiyyət matrisi ayrıca ``app/selahiyyet.py`` modulundadır.

Təhlükəsizlik qaydaları:
- bütün SQL sorğuları parametrlidir;
- səhv login, səhv parol və deaktiv hesab üçün eyni ümumi xəta göstərilir;
- açıq parol heç bir yerdə saxlanmır və çap edilmir;
- ``next`` yalnız təhlükəsiz lokal marşruta yönləndirir.
"""

from __future__ import annotations

import hmac
import secrets
from urllib.parse import urlsplit

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash

from . import sablon
from .models import connect

bp = Blueprint("auth", __name__)

CSRF_ACAR = "_csrf_token"
_USER_SUTUNLARI = "id, login, ad, vezife_kodu, briqada, active"


class User(UserMixin):
    """Flask-Login üçün istifadəçi; məlumat SQLite-dan gəlir."""

    def __init__(self, row):
        self.id = str(row["id"])
        self.login = row["login"]
        self.ad = row["ad"]
        self.vezife_kodu = row["vezife_kodu"]
        self.briqada = row["briqada"]
        self.active = bool(row["active"])

    @property
    def is_active(self) -> bool:
        """Deaktiv istifadəçi sessiyaya bərpa olunmur."""
        return self.active


def _baglanti():
    return connect(current_app.config["DB_PATH"])


def user_by_login(login: str) -> User | None:
    """Login üzrə istifadəçini parametrli sorğu ilə tapır."""
    conn = _baglanti()
    try:
        row = conn.execute(
            f"SELECT {_USER_SUTUNLARI} FROM users WHERE login = ?",
            (login,),
        ).fetchone()
    finally:
        conn.close()
    return User(row) if row is not None else None


def user_by_id(user_id) -> User | None:
    """ID üzrə istifadəçini parametrli sorğu ilə tapır."""
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None
    conn = _baglanti()
    try:
        row = conn.execute(
            f"SELECT {_USER_SUTUNLARI} FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
    finally:
        conn.close()
    return User(row) if row is not None else None


def authenticate(login: str, parol: str) -> User | None:
    """Login və parolu yoxlayır; uğursuzluqda ``None`` qaytarır.

    Deaktiv hesab da uğursuz autentifikasiya sayılır. ``parol_hash`` yalnız
    bu funksiyanın daxilində oxunur və ``User`` obyektinə ötürülmür.
    """
    conn = _baglanti()
    try:
        row = conn.execute(
            f"SELECT {_USER_SUTUNLARI}, parol_hash FROM users WHERE login = ?",
            (login,),
        ).fetchone()
    finally:
        conn.close()

    if row is None or not bool(row["active"]):
        return None
    if not check_password_hash(row["parol_hash"], parol):
        return None
    return User(row)


def load_user(user_id):
    """Flask-Login sessiyasını bərpa edir; deaktiv/mövcud olmayanı qaytarmır."""
    user = user_by_id(user_id)
    if user is None or not user.active:
        return None
    return user


# --------------------------------------------------------------------------- #
# CSRF
# --------------------------------------------------------------------------- #

def csrf_token() -> str:
    """Sessiya əsaslı CSRF tokenini qaytarır, yoxdursa yaradır."""
    token = session.get(CSRF_ACAR)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_ACAR] = token
    return token


def _csrf_gecerli() -> bool:
    gozlenen = session.get(CSRF_ACAR)
    gelen = request.form.get("csrf_token") or ""
    if not gozlenen or not gelen:
        return False
    return hmac.compare_digest(str(gozlenen), str(gelen))


# --------------------------------------------------------------------------- #
# Təhlükəsiz yönləndirmə
# --------------------------------------------------------------------------- #

def tehlukesiz_next(hedef: str | None) -> str | None:
    """Yalnız təhlükəsiz lokal yolu qaytarır; əks halda ``None``.

    Xarici URL, protokol-relative (``//``), backslash, idarəetmə simvolları
    və başqa sxemlər rədd edilir.
    """
    if not hedef:
        return None
    # Başında/sonunda boşluq olan dəyər qəbul edilmir: yalnız dəqiq "/" ilə
    # başlayan yol təhlükəsiz sayılır.
    if hedef != hedef.strip():
        return None
    if not hedef.startswith("/"):
        return None
    if hedef.startswith("//") or "\\" in hedef:
        return None
    # İdarəetmə simvolları, boşluq və digər görünməz simvollar rədd edilir.
    if any(ord(simvol) <= 0x20 or ord(simvol) == 0x7F for simvol in hedef):
        return None
    hisse = urlsplit(hedef)
    if hisse.scheme or hisse.netloc:
        return None
    return hedef


def _marsrut_var(yol: str) -> bool:
    """Verilmiş yol cari tətbiqdə GET ilə açıla bilirmi?"""
    try:
        current_app.url_map.bind("localhost").match(yol, method="GET")
        return True
    except Exception:
        return False


def _ana_sehife(user: User) -> str:
    """Rolun ana səhifəsi; marşrut hələ yoxdursa ``/``-ə düşür."""
    hedef = sablon.ana_sehife(user.vezife_kodu)
    if not hedef or not _marsrut_var(urlsplit(hedef).path):
        return "/"
    return hedef


# --------------------------------------------------------------------------- #
# Marşrutlar
# --------------------------------------------------------------------------- #

@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(_ana_sehife(current_user))

    if request.method == "POST":
        if not _csrf_gecerli():
            abort(400, description="CSRF tokeni yoxdur və ya yanlışdır.")

        login_deyeri = (request.form.get("login") or "").strip()
        parol = request.form.get("parol") or ""
        user = authenticate(login_deyeri, parol)

        if user is None:
            return render_template("login.html", xeta=True, login=login_deyeri)

        login_user(user)
        hedef = tehlukesiz_next(
            request.args.get("next") or request.form.get("next")
        )
        if hedef is None or not _marsrut_var(urlsplit(hedef).path):
            hedef = _ana_sehife(user)
        return redirect(hedef)

    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    if not _csrf_gecerli():
        abort(400, description="CSRF tokeni yoxdur və ya yanlışdır.")

    logout_user()
    session.clear()
    flash("Çıxış edildi.", "info")
    return redirect(url_for("auth.login"))
