"""E5, E6, F5 · Anbar ekranları: EK07 qalıqlar, EK08 hərəkət, anbar hesabatı.

Ekranlar hər əməliyyatı anbar API-si ilə edir (app/stock.py, docs/openapi/anbar.yaml);
app/static/js/anbar.js onu çağırır. Bu modul bazaya yazmır. Səhifəyə yalnız rol bayraqlarını,
URL-dən gələn ilkin seçimləri və məxaric üçün nasazlığın qısa məlumatını qoyur.

    /anbar             EK07 · qalıqlar; ?asagi=1 yalnız minimumdan aşağılar, ?kateqoriya=, ?q=
    /anbar/hereket     EK08 · məxaric, mədaxil, düzəliş, tarixçə; ?nasazliq=<id> (kartdan məxaric),
                       ?hisse=<kod>, ?sekme=mexaric|medaxil|duzelis|tarixce
    /anbar/hesabat     F5 · sifariş siyahısı və sərfiyyat

Başlıqdakı 🔔 (C7): ANBARDAR və BAS_MUH minimumdan aşağı hissələrin sayını görür (E6, C2 bölmə 5).

Qoşmaq (app/__init__.py, stock blueprint-i ilə birlikdə):

    from .anbar import bp as anbar_bp
    app.register_blueprint(anbar_bp)
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, g, render_template, request, url_for
from flask_login import current_user

from .models import connect
from .selahiyyet import icaze_var, selahiyyet_lazim
from .stock import minimumdan_asagi_say

bp = Blueprint("anbar", __name__)

TEXNIK_ROLLARI = ("ELEKTRIK", "AVTOMAT", "MEXANIK")
XEBERDAR_ROLLARI = ("ANBARDAR", "BAS_MUH")
SEKMELER = ("mexaric", "medaxil", "duzelis", "tarixce")
KOD = re.compile(r"[A-Z0-9]+(?:-[A-Z0-9]+){1,3}")
STATUS_API = {"aciq": "open", "qebul": "accepted", "icrada": "in_progress", "baglandi": "closed"}


def _db():
    return closing(connect(current_app.config["DB_PATH"]))


def _marsrut_var(url):
    try:
        current_app.url_map.bind("localhost").match(url, method="GET")
        return True
    except Exception:
        return False


def _sekmeler(rol):
    """EK08: anbardar mədaxil, düzəliş, tarixçə; texnik məxaric, tarixçə; NOV_REIS və BAS_MUH tarixçə."""
    if rol == "ANBARDAR":
        return ["medaxil", "duzelis", "tarixce"]
    if rol in TEXNIK_ROLLARI:
        return ["mexaric", "tarixce"]
    return ["tarixce"]


def _nasazliq(db, fault_id, uid):
    """Məxaric formasının başlığı: yalnız nasazlığı qəbul edən texnikə (başqasına təfərrüat verilmir)."""
    row = db.execute(
        """
        SELECT f.id, f.status, f.texnik_id, f.qurgu_tag, e.ad AS qurgu_ad, f.komponent_tag,
               c.ad AS komponent_ad, c.ehtiyat_hisse_kodu, ft.ad AS nov_ad
        FROM faults f
        JOIN equipment e ON e.tag = f.qurgu_tag
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        LEFT JOIN components c ON c.tag = f.komponent_tag
        WHERE f.id = ?
        """,
        (fault_id,),
    ).fetchone()
    if row is None:
        return {"id": fault_id, "xeta": "Nasazlıq tapılmadı."}
    if row["texnik_id"] != uid:
        return {"id": fault_id, "xeta": "Bu nasazlıq üçün hissəni yalnız onu qəbul edən texnik götürə bilər."}
    esas = row["ehtiyat_hisse_kodu"]
    if esas and db.execute("SELECT 1 FROM spare_parts WHERE kod = ?", (esas,)).fetchone() is None:
        esas = None  # komponentdə “saxlanmır, səbəb: …” yazılıb
    melumat = {
        "id": row["id"],
        "status": STATUS_API.get(row["status"], row["status"]),
        "qurgu_tag": row["qurgu_tag"],
        "qurgu_ad": row["qurgu_ad"],
        "komponent_tag": row["komponent_tag"],
        "komponent_ad": row["komponent_ad"],
        "esas_hisse": esas,
        "nov_ad": row["nov_ad"],
    }
    if row["status"] != "icrada":
        melumat["xeta"] = "Hissə yalnız icradakı iş üçün götürülür: əvvəlcə kartda “İşə başla” basın."
    return melumat


def _sehife(ekran, basliq):
    rol = getattr(current_user, "vezife_kodu", "")
    uid = int(current_user.id)
    args = request.args
    hisse = args.get("hisse", "").strip()
    sekmeler = _sekmeler(rol)
    sekme = args.get("sekme", "")
    if sekme not in sekmeler:
        sekme = "mexaric" if "mexaric" in sekmeler and args.get("nasazliq") else sekmeler[0]
    melumat = {
        "ekran": ekran,
        "rol": rol,
        "istifadeci_id": uid,
        "login_url": url_for("auth.login"),
        "anbardar": rol == "ANBARDAR",
        "texnik": rol in TEXNIK_ROLLARI,
        "sekmeler": sekmeler,
        "sekme": sekme,
        "nasazliq_url": "/nasazliq/" if icaze_var(rol, "nasazliq", "oxu") and _marsrut_var("/nasazliq") else "",
        "ilkin": {
            "asagi": args.get("asagi") == "1",
            "kateqoriya": args.get("kateqoriya", "").strip()[:60],
            "q": args.get("q", "").strip()[:60],
            "hisse": hisse if KOD.fullmatch(hisse) else "",
        },
        "nasazliq": None,
    }
    nasazliq = args.get("nasazliq", "")
    if ekran == "hereket" and rol in TEXNIK_ROLLARI and nasazliq.isdigit() and len(nasazliq) <= 9:
        try:
            with _db() as db:
                melumat["nasazliq"] = _nasazliq(db, int(nasazliq), uid)
        except sqlite3.Error:
            current_app.logger.exception("EK08 üçün nasazlıq oxunmadı")
    return render_template("anbar/ekran.html", basliq=basliq, ekran=ekran, melumat=melumat)


@bp.get("/anbar")
@selahiyyet_lazim("anbar")
def qaliqlar():
    return _sehife("qaliqlar", "Anbar qalıqları")


@bp.get("/anbar/hereket")
@selahiyyet_lazim("anbar")
def hereket():
    return _sehife("hereket", "Anbar hərəkəti")


@bp.get("/anbar/hesabat")
@selahiyyet_lazim("anbar")
def hesabat():
    return _sehife("hesabat", "Anbar hesabatı")


# ---------- 🔔 Başlıqdakı xəbərdarlıq (C7, sablon.qos) ----------

def _asagi_say():
    """Bir sorğu ərzində bir dəfə hesablanır (say və ünvan eyni rəqəmə baxır)."""
    if "anbar_asagi_say" not in g:
        try:
            g.anbar_asagi_say = minimumdan_asagi_say(current_app.config["DB_PATH"])
        except sqlite3.Error:
            g.anbar_asagi_say = 0
    return g.anbar_asagi_say


def xeberdarliq_sayi(istifadeci) -> int:
    """ANBARDAR və BAS_MUH: minimumdan aşağı hissələrin sayı; başqa rollar üçün 0."""
    if getattr(istifadeci, "vezife_kodu", "") not in XEBERDAR_ROLLARI:
        return 0
    return _asagi_say()


def xeberdarliq_url(istifadeci):
    """Xəbərdarlıq varsa 🔔 minimumdan aşağı hissələrin siyahısını açır; yoxdursa sablon öz ünvanını qoyur."""
    if xeberdarliq_sayi(istifadeci) and _marsrut_var("/anbar"):
        return "/anbar?asagi=1"
    return None
