"""E2 · Növbə ekranları (T5): səhifə marşrutları və başlıqdakı növbə nişanı.

Ekranlar məlumatı E1-in JSON API-sindən (/api/shifts/..., docs/openapi/e1.yaml)
app/static/js/novbe.js ilə alır. Bu modul bazaya yazmır: yalnız səhifəni açır və
başlıq üçün aktiv növbəni, təhvil ekranı üçün briqadaların heyətini oxuyur.

    /novbe                      → /novbe/qebul
    /novbe/qebul                operator: post seçimi (EK03-B); növbə rəisi və baş mühəndis: növbə paneli (EK03-A)
    /novbe/qebul/<post_kodu>    postun çeklisti
    /novbe/tehvil               növbə təhvili (EK04): növbə rəisi yazır, baş mühəndis oxuyur
    /novbe/tarixce              növbələrin siyahısı
    /novbe/tarixce/<id>         növbənin təhvili

Qoşmaq (app/__init__.py, create_app içində):

    from .novbe import aktiv_novbe_nisani, bp as novbe_bp
    sablon.qos(app, aktiv_novbe=aktiv_novbe_nisani)      # sablon.qos(app) sətrinin yerinə
    app.register_blueprint(novbe_bp)
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import datetime

from flask import Blueprint, abort, current_app, redirect, render_template, url_for
from flask_login import current_user

from ai import llm

from .models import connect
from .selahiyyet import icaze_var, selahiyyet_lazim

bp = Blueprint("novbe", __name__)

POST_KODU = re.compile(r"P\d{2}")
AKTIV_STATUSLAR = ("qebulda", "aciq", "tehvilde")
STATUS_ADLARI = {"qebulda": "qəbulda", "aciq": "açıq", "tehvilde": "təhvildə", "bagli": "bağlı"}
STATUS_API = {"qebulda": "receiving", "aciq": "open", "tehvilde": "handover_pending", "bagli": "closed"}
# B2 (docs/03_novbe_rejimi.md): növbələr 07:00, 15:00 və 23:00-da dəyişir.
NOVBELER = ((7 * 60, "Növbə 1", "07:00–15:00"), (15 * 60, "Növbə 2", "15:00–23:00"), (23 * 60, "Növbə 3", "23:00–07:00"))
TEHVIL_ROLLARI = ("NOV_REIS", "BAS_MUH")
TEXNIK_ADLARI = {"MEXANIK": "mexanik", "ELEKTRIK": "elektrik", "AVTOMAT": "avtomatika"}
# E4 marşrutları yazılanda ekranlarda "Nasazlıq aç" düyməsi və nasazlıq kartına keçid öz-özünə görünür
YENI_NASAZLIQ_URL = "/nasazliq/yeni"  # EK06-A
NASAZLIQ_KARTI_URL = "/nasazliq/"     # EK06-B: /nasazliq/<id>
XULASE_URL = "/api/shifts/summary"   # F3: AI xülasə (app/xulase.py)


def novbe_pencere(baslama):
    """Növbənin qrafikdəki yeri: başlama vaxtına ən yaxın növbə dəyişməsi, məs. ("Növbə 1", "07:00–15:00").

    Növbə bir az tez və ya gec açıla bilər (06:50, 07:10), ona görə saat aralığı yox, ən yaxın sərhəd götürülür.
    """
    try:
        vaxt = datetime.fromisoformat(str(baslama).replace("Z", "+00:00"))
    except ValueError:
        return None
    deqiqe = vaxt.hour * 60 + vaxt.minute
    _, ad, saat = min(NOVBELER, key=lambda n: min(abs(deqiqe - n[0]), 1440 - abs(deqiqe - n[0])))
    return ad, saat


def qisa_ad(ad):
    """'Elvin Məmmədov' → 'Elvin M.' (eskizlərdəki kimi)."""
    hisseler = str(ad or "").split()
    if len(hisseler) < 2:
        return str(ad or "")
    return f"{hisseler[0]} {hisseler[-1][0]}."


def _db():
    return closing(connect(current_app.config["DB_PATH"]))


def _aktiv_novbe():
    """İstifadəçinin briqadasının aktiv növbəsi, o yoxdursa istənilən aktiv növbə (E1 eyni anda birini saxlayır)."""
    briqada = getattr(current_user, "briqada", None)
    try:
        with _db() as db:
            return db.execute(
                f"""
                SELECT id, briqada, baslama, status FROM shifts
                WHERE status IN ({",".join("?" * len(AKTIV_STATUSLAR))})
                ORDER BY (briqada = ?) DESC, id DESC
                LIMIT 1
                """,
                (*AKTIV_STATUSLAR, briqada),
            ).fetchone()
    except sqlite3.Error:
        return None


def aktiv_novbe_nisani():
    """C7 başlığındakı növbə nişanı (sablon.qos-a ötürülür).

    Qaytarır: {"briqada": "A", "saat": "07:00–15:00", "status": "açıq"} və ya None.
    """
    setir = _aktiv_novbe()
    if setir is None:
        return None
    pencere = novbe_pencere(setir["baslama"])
    return {
        "briqada": setir["briqada"],
        "saat": pencere[1] if pencere else "",
        "status": STATUS_ADLARI.get(setir["status"], setir["status"]),
    }


def _heyet():
    """Briqadalara görə növbə rəisləri və texniklər: {"A": {"reis": "Elvin M.", "texnikler": [...]}, ...}."""
    netice = {}
    try:
        with _db() as db:
            setirler = db.execute(
                """
                SELECT ad, vezife_kodu, briqada FROM users
                WHERE active = 1 AND briqada IN ('A', 'B', 'C', 'D', 'E')
                  AND vezife_kodu IN ('NOV_REIS', 'MEXANIK', 'ELEKTRIK', 'AVTOMAT')
                ORDER BY briqada, vezife_kodu, ad
                """
            ).fetchall()
    except sqlite3.Error:
        return netice
    for s in setirler:
        b = netice.setdefault(s["briqada"], {"reis": "", "texnikler": []})
        if s["vezife_kodu"] == "NOV_REIS":
            b["reis"] = b["reis"] or qisa_ad(s["ad"])
        else:
            b["texnikler"].append(f"{qisa_ad(s['ad'])} ({TEXNIK_ADLARI[s['vezife_kodu']]})")
    return netice


def _marsrut_var(url, metod="GET"):
    try:
        current_app.url_map.bind("localhost").match(url, method=metod)
        return True
    except Exception:
        return False


def _sehife(ekran, basliq, tab, **elave):
    rol = getattr(current_user, "vezife_kodu", "")
    aktiv = _aktiv_novbe()
    pencere = novbe_pencere(aktiv["baslama"]) if aktiv else None
    melumat = {
        "ekran": ekran,
        "rol": rol,
        "briqada": getattr(current_user, "briqada", ""),
        "istifadeci_id": int(current_user.id),
        "yaza_biler": icaze_var(rol, "novbe", "yaz"),
        "tesdiq_ede_biler": icaze_var(rol, "novbe", "tesdiq"),
        "login_url": url_for("auth.login"),
        "nasazliq_url": YENI_NASAZLIQ_URL if _marsrut_var(YENI_NASAZLIQ_URL) else "",
        "nasazliq_kart_url": NASAZLIQ_KARTI_URL if _marsrut_var(NASAZLIQ_KARTI_URL + "1") else "",
        # F3 (seçimli): təhvildə “AI xülasə hazırla” yalnız API açarı varsa və marşrut yazılıbsa görünür
        "ai_xulase": (llm.konfiqurasiya() if _marsrut_var(XULASE_URL, "POST") else None) if ekran == "tehvil" else None,
        # API başqa briqadanın növbəsini göstərməyəndə (403) ekran nə baş verdiyini buradan yazır.
        "aktiv": {
            "briqada": aktiv["briqada"],
            "status": STATUS_API.get(aktiv["status"], aktiv["status"]),
            "novbe": pencere[0] if pencere else "",
            "saat": pencere[1] if pencere else "",
        } if aktiv else None,
        "heyet": _heyet() if ekran in ("panel", "tehvil") else {},
        **elave,
    }
    return render_template("novbe/ekran.html", basliq=basliq, tab=tab, ekran=ekran, rol=rol, melumat=melumat)


@bp.get("/novbe")
@selahiyyet_lazim("novbe")
def index():
    return redirect(url_for("novbe.qebul"))


@bp.get("/novbe/qebul")
@selahiyyet_lazim("novbe")
def qebul():
    if getattr(current_user, "vezife_kodu", "") == "OPER":
        return _sehife("ceklist", "Növbə qəbulu", "qebul", post="")
    return _sehife("panel", "Növbə qəbulu", "qebul")


@bp.get("/novbe/qebul/<post_kodu>")
@selahiyyet_lazim("novbe")
def post_ceklisti(post_kodu):
    if not POST_KODU.fullmatch(post_kodu):
        abort(404)
    return _sehife("ceklist", "Növbə qəbulu", "qebul", post=post_kodu)


@bp.get("/novbe/tehvil")
@selahiyyet_lazim("novbe")
def tehvil():
    if getattr(current_user, "vezife_kodu", "") not in TEHVIL_ROLLARI:
        abort(403)
    return _sehife("tehvil", "Növbə təhvili", "tehvil")


@bp.get("/novbe/tarixce")
@selahiyyet_lazim("novbe")
def tarixce():
    return _sehife("tarixce", "Növbə tarixçəsi", "tarixce")


@bp.get("/novbe/tarixce/<int:novbe_id>")
@selahiyyet_lazim("novbe")
def detal(novbe_id):
    return _sehife("detal", f"Növbə №{novbe_id}", "tarixce", novbe_id=novbe_id)

def _hesabat_melumatini_topla(db, novbe_id: int | None = None):
    if novbe_id is not None:
        novbe = db.execute(
            """
            SELECT s.*, u.ad AS reis_adi
            FROM shifts s
            LEFT JOIN users u ON u.id = s.novbe_reisi_id
            WHERE s.id = ?
            """,
            (novbe_id,),
        ).fetchone()
        if novbe is None:
            return None
    else:
        novbe = db.execute(
            """
            SELECT s.*, u.ad AS reis_adi
            FROM shifts s
            LEFT JOIN users u ON u.id = s.novbe_reisi_id
            ORDER BY
                CASE WHEN s.status IN ('qebulda', 'aciq', 'tehvilde') THEN 0 ELSE 1 END,
                s.id DESC
            LIMIT 1
            """
        ).fetchone()

    novbeler = db.execute(
        """
        SELECT id, briqada, baslama, bitme, status
        FROM shifts
        ORDER BY id DESC
        LIMIT 50
        """
    ).fetchall()

    if novbe is None:
        return {
            "novbe": None,
            "novbeler": [dict(r) for r in novbeler],
            "pencere": None,
            "tehvil": None,
            "istehsal": [],
            "istehsal_cemi": 0.0,
            "dayanmalar": [],
            "ceklistler": [],
            "is_jurnali": [],
            "nasazliqlar": [],
            "xetalar": [],
        }

    novbe_dict = dict(novbe)
    pencere = novbe_pencere(novbe_dict.get("baslama"))

    tehvil_row = db.execute(
        """
        SELECT h.*, uv.ad AS veren_adi, uq.ad AS qebul_eden_adi
        FROM handovers h
        LEFT JOIN users uv ON uv.id = h.veren_id
        LEFT JOIN users uq ON uq.id = h.qebul_eden_id
        WHERE h.shift_id = ?
        """,
        (novbe_dict["id"],),
    ).fetchone()
    tehvil_dict = dict(tehvil_row) if tehvil_row else None

    istehsal_rows = []
    istehsal_cemi = 0.0
    dayanma_rows = []
    if tehvil_dict:
        istehsal_rows = [
            dict(r)
            for r in db.execute(
                """
                SELECT mehsul, miqdar_kq
                FROM handover_production
                WHERE handover_id = ?
                ORDER BY id ASC
                """,
                (tehvil_dict["id"],),
            ).fetchall()
        ]
        istehsal_cemi = sum(float(r["miqdar_kq"] or 0) for r in istehsal_rows)
        dayanma_rows = [
            dict(r)
            for r in db.execute(
                """
                SELECT sebeb, baslama, bitme
                FROM handover_stops
                WHERE handover_id = ?
                ORDER BY id ASC
                """,
                (tehvil_dict["id"],),
            ).fetchall()
        ]

    ceklist_rows = [
        dict(r)
        for r in db.execute(
            """
            SELECT sc.*, p.ad AS post_adi, c.bend AS bend_metni, u.ad AS istifadeci_adi
            FROM shift_checks sc
            LEFT JOIN posts p ON p.kod = sc.post_kodu
            LEFT JOIN checklist c ON c.id = sc.bend_id
            LEFT JOIN users u ON u.id = sc.user_id
            WHERE sc.shift_id = ?
            ORDER BY sc.post_kodu ASC, sc.id ASC
            """,
            (novbe_dict["id"],),
        ).fetchall()
    ]

    is_jurnali_rows = [
        dict(r)
        for r in db.execute(
            """
            SELECT wl.*, u.ad AS istifadeci_adi, eq.ad AS qurgu_adi
            FROM work_logs wl
            LEFT JOIN users u ON u.id = wl.user_id
            LEFT JOIN equipment eq ON eq.tag = wl.qurgu_tag
            WHERE wl.shift_id = ?
            ORDER BY wl.id ASC
            """,
            (novbe_dict["id"],),
        ).fetchall()
    ]

    baslama_vaxt = novbe_dict.get("baslama") or ""
    bitme_vaxt = novbe_dict.get("bitme")
    if bitme_vaxt:
        nasazliq_rows = [
            dict(r)
            for r in db.execute(
                """
                SELECT f.*, eq.ad AS qurgu_adi, ft.ad AS nov_adi
                FROM faults f
                LEFT JOIN equipment eq ON eq.tag = f.qurgu_tag
                LEFT JOIN fault_types ft ON ft.kod = f.nov_kodu
                WHERE f.acilma >= ? AND f.acilma <= ?
                ORDER BY f.id DESC
                """,
                (baslama_vaxt, bitme_vaxt),
            ).fetchall()
        ]
    else:
        nasazliq_rows = [
            dict(r)
            for r in db.execute(
                """
                SELECT f.*, eq.ad AS qurgu_adi, ft.ad AS nov_adi
                FROM faults f
                LEFT JOIN equipment eq ON eq.tag = f.qurgu_tag
                LEFT JOIN fault_types ft ON ft.kod = f.nov_kodu
                WHERE f.acilma >= ?
                ORDER BY f.id DESC
                """,
                (baslama_vaxt,),
            ).fetchall()
        ]

    return {
        "novbe": novbe_dict,
        "novbeler": [dict(r) for r in novbeler],
        "pencere": pencere,
        "tehvil": tehvil_dict,
        "istehsal": istehsal_rows,
        "istehsal_cemi": istehsal_cemi,
        "dayanmalar": dayanma_rows,
        "ceklistler": ceklist_rows,
        "is_jurnali": is_jurnali_rows,
        "nasazliqlar": nasazliq_rows,
        "xetalar": [],
    }


@bp.get("/novbe/hesabat")
@selahiyyet_lazim("novbe")
def hesabat():
    from flask import request

    novbe_id_raw = request.args.get("novbe_id", "").strip()
    novbe_id: int | None = None
    if novbe_id_raw:
        if not novbe_id_raw.isdigit():
            abort(400)
        novbe_id = int(novbe_id_raw)

    try:
        with _db() as db:
            data = _hesabat_melumatini_topla(db, novbe_id=novbe_id)
    except sqlite3.Error:
        abort(500)

    if data is None:
        abort(404)

    return render_template(
        "novbe/hesabat.html",
        basliq="Növbə hesabatı",
        tab="hesabat",
        **data,
    )
