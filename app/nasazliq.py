"""E4 · Nasazlıq ekranları (T5): EK05 siyahı, EK06-A yeni nasazlıq, EK06-B nasazlıq kartı.

Ekranlar hər əməliyyatı T4-ün E4 API-si ilə edir (app/faults.py, docs/openapi/e4.yaml);
app/static/js/nasazliq.js onu çağırır. Bu modul bazaya yazmır. Səhifəyə yalnız API-də olmayan
oxu məlumatını qoyur: qurğu və komponent adları, qurğunun kritikliyi, operatorun postu,
çeklist bəndi (nasazlıq ondan açılırsa), texniklər (ötürmə üçün) və cari növbənin başlanğıcı.

    /nasazliq          EK05 · siyahı: rola görə sekmələr, filtrlər
    /nasazliq/yeni     EK06-A · nasazlıq bildir (nasazlıq modulunda yazmaq hüququ olanlar)
    /nasazliq/<id>     EK06-B · kart: qəbul et, işə başla, bağla, ötür

    /nasazliq/yeni parametrləri (hamısı könüllü):
        zona=Z05, qurgu=Z05-KON-01, komponent=Z05-KON-01-GB01   seçimlər dolu açılır (məs. struktur səhifəsindən)
        cek=<shift_checks.id>, post=P04, qeyd=...               çeklistin “Nasazlıq açıram” bəndindən (E2)

Qoşmaq (app/__init__.py, faults blueprint-dən sonra):

    from .nasazliq import bp as nasazliq_bp
    app.register_blueprint(nasazliq_bp)
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing

from flask import Blueprint, current_app, render_template, request, url_for
from flask_login import current_user

from .models import connect
from .selahiyyet import icaze_var, selahiyyet_lazim

bp = Blueprint("nasazliq", __name__)

TEXNIK_ROLLARI = ("ELEKTRIK", "AVTOMAT", "MEXANIK")
ZONA = re.compile(r"Z\d{2}")
TAG = re.compile(r"[A-Z0-9]+(?:-[A-Z0-9]+){1,4}")
POST = re.compile(r"P\d{2}")
# E6 (T3) və E3 (T1) marşrutları varsa ekranlarda keçid görünür
EHTIYAT_URL = "/anbar/hereket"     # EK08: “+ Ehtiyat hissə götür”
STRUKTUR_URL = "/struktur"         # EK09: qurğu və komponent kartı


def _db():
    return closing(connect(current_app.config["DB_PATH"]))


def _marsrut_var(url):
    try:
        current_app.url_map.bind("localhost").match(url, method="GET")
        return True
    except Exception:
        return False


def qisa_ad(ad):
    """'Samir Tağıyev' → 'Samir T.' (eskizlərdəki kimi)."""
    hisseler = str(ad or "").split()
    if len(hisseler) < 2:
        return str(ad or "")
    return f"{hisseler[0]} {hisseler[-1][0]}."


def _siyahi(metn):
    return [x.strip() for x in str(metn or "").split(";") if x.strip()]


def _struktur(db):
    """Adlar və kritiklik: {"zonalar": {kod: ad}, "qurgular": {tag: [ad, zona, kritiklik]}, "komponentler": {tag: [ad, kateqoriya]}}."""
    return {
        "zonalar": {r["kod"]: r["ad"] for r in db.execute("SELECT kod, ad FROM zones ORDER BY kod")},
        "qurgular": {
            r["tag"]: [r["ad"], r["zona_kodu"], r["kritiklik"]]
            for r in db.execute("SELECT tag, ad, zona_kodu, kritiklik FROM equipment ORDER BY tag")
        },
        "komponentler": {
            r["tag"]: [r["ad"], r["kateqoriya"]]
            for r in db.execute("SELECT tag, ad, kateqoriya FROM components ORDER BY tag")
        },
    }


def _post(setir):
    return {"kod": setir["kod"], "ad": setir["ad"], "zonalar": _siyahi(setir["zonalar"]), "qurgular": _siyahi(setir["qurgular"])}


def _operator_postlari(db, user_id):
    """Operatorun aktiv növbədə çeklistini doldurduğu postlar (E1-in shift_checks cədvəlindən)."""
    setirler = db.execute(
        """
        SELECT DISTINCT p.kod, p.ad, p.zonalar, p.qurgular
        FROM shift_checks sc
        JOIN shifts s ON s.id = sc.shift_id
        JOIN posts p ON p.kod = sc.post_kodu
        WHERE sc.user_id = ? AND s.status IN ('qebulda', 'aciq', 'tehvilde')
        ORDER BY p.kod
        """,
        (user_id,),
    ).fetchall()
    return [_post(s) for s in setirler]


def _cek(db, cek_id, user_id, rol):
    """Nasazlıq açılacaq çeklist bəndi. E4 API-si kimi: bəndi yazan istifadəçi və ya növbə rəisi görür."""
    setir = db.execute(
        """
        SELECT sc.id, sc.user_id, sc.qeyd, sc.nasazliq_id, c.sira, c.bend,
               p.kod, p.ad, p.zonalar, p.qurgular, u.ad AS muellif, s.status AS novbe_statusu
        FROM shift_checks sc
        JOIN checklist c ON c.id = sc.bend_id
        JOIN posts p ON p.kod = sc.post_kodu
        JOIN shifts s ON s.id = sc.shift_id
        JOIN users u ON u.id = sc.user_id
        WHERE sc.id = ?
        """,
        (cek_id,),
    ).fetchone()
    if setir is None or (setir["user_id"] != user_id and rol != "NOV_REIS"):
        return None
    return {
        "id": setir["id"],
        "sira": setir["sira"],
        "bend": setir["bend"],
        "qeyd": setir["qeyd"] or "",
        "muellif": qisa_ad(setir["muellif"]),
        "nasazliq_id": setir["nasazliq_id"],
        "novbe_bagli": setir["novbe_statusu"] == "bagli",
        "post": _post(setir),
    }


def _texnikler(db):
    return [
        {"id": r["id"], "ad": qisa_ad(r["ad"]), "rol": r["vezife_kodu"], "briqada": r["briqada"]}
        for r in db.execute(
            f"""
            SELECT id, ad, vezife_kodu, briqada FROM users
            WHERE active = 1 AND vezife_kodu IN ({",".join("?" * len(TEXNIK_ROLLARI))})
            ORDER BY vezife_kodu, briqada, ad
            """,
            TEXNIK_ROLLARI,
        )
    ]


def _aktiv_novbe(db):
    setir = db.execute(
        "SELECT briqada, baslama FROM shifts WHERE status IN ('qebulda', 'aciq', 'tehvilde') ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return {"briqada": setir["briqada"], "baslama": setir["baslama"]} if setir else None


def _ilkin(db, args):
    """Formanın dolu açılması üçün parametrlər; səhv dəyər nəzərə alınmır, son yoxlamanı API edir."""
    ilkin = {}
    komponent = args.get("komponent", "")
    qurgu = args.get("qurgu", "")
    zona = args.get("zona", "")
    if TAG.fullmatch(komponent):
        setir = db.execute(
            "SELECT c.tag, c.qurgu_tag, e.zona_kodu FROM components c JOIN equipment e ON e.tag = c.qurgu_tag WHERE c.tag = ?",
            (komponent,),
        ).fetchone()
        if setir:
            ilkin.update(komponent=setir["tag"], qurgu=setir["qurgu_tag"], zona=setir["zona_kodu"])
    if "qurgu" not in ilkin and TAG.fullmatch(qurgu):
        setir = db.execute("SELECT tag, zona_kodu FROM equipment WHERE tag = ?", (qurgu,)).fetchone()
        if setir:
            ilkin.update(qurgu=setir["tag"], zona=setir["zona_kodu"])
    if "zona" not in ilkin and ZONA.fullmatch(zona) and db.execute("SELECT 1 FROM zones WHERE kod = ?", (zona,)).fetchone():
        ilkin["zona"] = zona
    qeyd = args.get("qeyd", "").strip()
    if qeyd:
        ilkin["qeyd"] = qeyd[:500]
    nov = args.get("nov", "").strip()
    if nov and len(nov) <= 20 and db.execute("SELECT 1 FROM fault_types WHERE kod = ?", (nov,)).fetchone():
        ilkin["nov"] = nov  # AI (səs/foto) ilə doldurulmuş forma
    if args.get("dayanma") in ("1", "0"):
        ilkin["dayanma"] = args.get("dayanma") == "1"
    if args.get("ai") == "1":
        ilkin["ai"] = True
    qebul = args.get("qebul", "")
    if POST.fullmatch(qebul):
        ilkin["qebul"] = qebul  # E2: post indicə qəbul edilib
    return ilkin


def _sehife(ekran, basliq, **elave):
    rol = getattr(current_user, "vezife_kodu", "")
    uid = int(current_user.id)
    melumat = {
        "ekran": ekran,
        "rol": rol,
        "briqada": getattr(current_user, "briqada", ""),
        "istifadeci_id": uid,
        "yaza_biler": icaze_var(rol, "nasazliq", "yaz"),
        "login_url": url_for("auth.login"),
        "ehtiyat_url": EHTIYAT_URL if _marsrut_var(EHTIYAT_URL) else "",
        "anbar_oxu": icaze_var(rol, "anbar", "oxu") and _marsrut_var("/api/stock/moves"),
        "struktur_url": STRUKTUR_URL if _marsrut_var(STRUKTUR_URL) else "",
        "novbe_url": "/novbe/qebul" if _marsrut_var("/novbe/qebul") else "",
        "struktur": {"zonalar": {}, "qurgular": {}, "komponentler": {}},
        "postlar": [],
        "texnikler": [],
        "novbe": None,
        **elave,
    }
    try:
        with _db() as db:
            melumat["struktur"] = _struktur(db)
            melumat["novbe"] = _aktiv_novbe(db)
            if rol == "OPER":
                melumat["postlar"] = _operator_postlari(db, uid)
            if ekran == "kart" and rol == "NOV_REIS":
                melumat["texnikler"] = _texnikler(db)
            if ekran == "yeni":
                melumat["ilkin"] = _ilkin(db, request.args)
                cek = request.args.get("cek", "")
                if cek.isdigit() and len(cek) <= 9:
                    melumat["cek"] = _cek(db, int(cek), uid, rol)
    except sqlite3.Error:
        current_app.logger.exception("E4 ekranı üçün məlumat oxunmadı")
    return render_template("nasazliq/ekran.html", basliq=basliq, ekran=ekran, melumat=melumat)


@bp.get("/nasazliq")
@selahiyyet_lazim("nasazliq")
def siyahi():
    return _sehife("siyahi", "Nasazlıqlar")


@bp.get("/nasazliq/yeni")
@selahiyyet_lazim("nasazliq", "yaz")
def yeni():
    return _sehife("yeni", "Nasazlıq bildir", ilkin={}, cek=None)


@bp.get("/nasazliq/<int:fault_id>")
@selahiyyet_lazim("nasazliq")
def kart(fault_id):
    return _sehife("kart", f"Nasazlıq №{fault_id}", fault_id=fault_id)
