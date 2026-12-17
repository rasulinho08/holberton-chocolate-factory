"""KakaoOS · yeni "vau" modulları.

    GET  /tv                    Canlı rəqəmsal əkiz — sex ekranı (Andon TV) rejimi
    GET  /api/tv                TV ekranı üçün canlı məlumat (zonalar, KPI, xəbərdarlıq, proqnoz)
    GET  /api/predict           Proqnozlaşdırıcı texniki xidmət: qurğular üzrə risk və "növbəti nasazlığa N gün"
    GET  /api/kakao/search      ⌘K paneli üçün qurğu / zona / nasazlıq axtarışı
    POST /api/ai/fault-parse    Səs mətni və/və ya foto → strukturlaşdırılmış nasazlıq (Gemini, lokal fallback)

Hamısı yalnız oxuyur; nasazlıq yaratmır. AI-nin doldurduğu forma /nasazliq/yeni-də istifadəçi təsdiqi ilə göndərilir.
"""

from __future__ import annotations

import base64
import json
import math
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from ai import llm
from .alerts import BAKU_TZ, _load_config
from .idare import gather_dashboard_data
from .models import connect

bp = Blueprint("kakao", __name__)

# Əsas istehsal axını (01_zonalar / 02_plan_axin)
ESAS_AXIN = ["Z01", "Z02", "Z03", "Z04", "Z05", "Z06", "Z07", "Z08", "Z09", "Z18"]
QISA_AD = {
    "Z01": "Qəbul", "Z02": "Qovurma", "Z03": "Çatlatma", "Z04": "Üyütmə", "Z05": "Konşlama",
    "Z06": "Temperləmə", "Z07": "Qəlibləmə", "Z08": "Qablaşdırma", "Z09": "Hazır anbar", "Z18": "Yükləmə",
}
KRIT_CEKI = {"A": 1.0, "B": 0.7, "C": 0.45}


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return datetime.now(BAKU_TZ).replace(microsecond=0)


def _dt(s):
    try:
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=BAKU_TZ)
    except (TypeError, ValueError):
        return None


def _csrf_ok() -> bool:
    from .ai_assistant import _check_api_csrf
    return _check_api_csrf()


# --------------------------------------------------------------------------- #
# Proqnozlaşdırıcı texniki xidmət
# --------------------------------------------------------------------------- #

def predict_maintenance(conn, now=None, limit=8):
    """Hər qurğu üçün nasazlıq tarixçəsindən MTBF, növbəti nasazlıq tarixi və 7 günlük ehtimal.

    Model sadə və izah oluna biləndir (münsiflərə göstərmək üçün):
      MTBF  = ardıcıl nasazlıqlar arasındakı orta interval (gün)
      P(7g) = 1 − e^(−7 / MTBF)          (eksponensial etibarlılıq modeli)
      risk  = 100 · P(7g) · kritiklik çəkisi + açıq nasazlıq / dayanma bonusu
    """
    now = now or _now()
    rows = conn.execute(
        """SELECT f.qurgu_tag, f.acilma, f.status, f.dayanma, f.dayanma_deq, f.komponent_tag,
                  e.ad, e.zona_kodu, e.kritiklik, ft.ad AS nov_ad
           FROM faults f JOIN equipment e ON e.tag = f.qurgu_tag
           LEFT JOIN fault_types ft ON ft.kod = f.nov_kodu
           ORDER BY f.acilma"""
    ).fetchall()
    by_eq = defaultdict(list)
    for r in rows:
        by_eq[r["qurgu_tag"]].append(r)

    # Ehtiyat hissə hazırlığı: qurğunun komponentlərinin ehtiyat hissələri
    stok = {r["kod"]: r for r in conn.execute("SELECT kod, ad, qaliq, min_qaliq, vahid FROM stock_balances")}
    komp = defaultdict(list)
    for r in conn.execute("SELECT tag, qurgu_tag, ehtiyat_hisse_kodu FROM components WHERE ehtiyat_hisse_kodu IS NOT NULL AND ehtiyat_hisse_kodu <> ''"):
        komp[r["qurgu_tag"]].append(r)

    netice = []
    for tag, fl in by_eq.items():
        times = [t for t in (_dt(f["acilma"]) for f in fl) if t]
        if not times:
            continue
        times.sort()
        son = times[-1]
        if len(times) >= 2:
            araliqlar = [(b - a).total_seconds() / 86400 for a, b in zip(times, times[1:])]
            mtbf = max(sum(araliqlar) / len(araliqlar), 0.25)
        else:
            mtbf = 30.0  # bir nasazlıq: konservativ ilkin fərziyyə
        novbeti = son + timedelta(days=mtbf)
        qalan = (novbeti - now).total_seconds() / 86400
        p7 = 1 - math.exp(-7 / mtbf)
        f0 = fl[-1]
        acik = any(f["status"] != "baglandi" for f in fl)
        dayanma = any(f["status"] != "baglandi" and f["dayanma"] for f in fl)
        ceki = KRIT_CEKI.get(f0["kritiklik"], 0.5)
        risk = 100 * p7 * ceki + (12 if acik else 0) + (10 if dayanma else 0) + min(len(fl), 6) * 2
        risk = int(max(1, min(99, round(risk))))
        dayanma_cem = sum(int(f["dayanma_deq"] or 0) for f in fl)

        # Ən çox təkrarlanan nasazlıq növü
        sayim = defaultdict(int)
        for f in fl:
            sayim[f["nov_ad"] or "—"] += 1
        tipik = max(sayim.items(), key=lambda kv: kv[1])[0]

        hisseler = []
        for c in komp.get(tag, [])[:6]:
            s = stok.get(c["ehtiyat_hisse_kodu"])
            if s:
                hisseler.append({"kod": s["kod"], "ad": s["ad"], "qaliq": s["qaliq"], "min": s["min_qaliq"],
                                 "vahid": s["vahid"], "hazir": (s["qaliq"] or 0) > 0})
        hazir = all(h["hazir"] for h in hisseler) if hisseler else None

        if risk >= 70:
            seviyye, tovsiye = "kritik", "Bu növbədə planlı profilaktik baxış (PM) təyin edin"
        elif risk >= 45:
            seviyye, tovsiye = "yuksek", "48 saat ərzində vizual yoxlama və yağlama"
        elif risk >= 25:
            seviyye, tovsiye = "orta", "Həftəlik baxış planına əlavə edin"
        else:
            seviyye, tovsiye = "asagi", "Normal rejim"
        if hazir is False:
            tovsiye += " · ehtiyat hissəsini əvvəlcədən sifariş edin"

        netice.append({
            "tag": tag, "ad": f0["ad"], "zona": f0["zona_kodu"], "kritiklik": f0["kritiklik"],
            "nasazliq_sayi": len(fl), "mtbf_gun": round(mtbf, 1), "son_nasazliq": son.isoformat(),
            "novbeti_proqnoz": novbeti.isoformat(), "qalan_gun": round(qalan, 1),
            "ehtimal_7g": round(min(p7, 0.97) * 100), "risk": risk, "seviyye": seviyye, "tovsiye": tovsiye,
            "acik": acik, "dayanma": dayanma, "dayanma_deq_cem": dayanma_cem, "tipik_nasazliq": tipik,
            "ehtiyat_hisseler": hisseler, "ehtiyat_hazir": hazir,
        })
    netice.sort(key=lambda x: (-x["risk"], x["qalan_gun"]))
    return netice[:limit] if limit else netice


@bp.get("/api/predict")
@login_required
def api_predict():
    conn = _db()
    try:
        data = predict_maintenance(conn, limit=int(request.args.get("limit", 8) or 8))
    finally:
        conn.close()
    return jsonify({"success": True, "data": {"model": "MTBF + eksponensial etibarlılıq", "items": data}})


# --------------------------------------------------------------------------- #
# Canlı rəqəmsal əkiz (TV)
# --------------------------------------------------------------------------- #

@bp.get("/tv")
@login_required
def tv():
    return render_template("tv.html")


@bp.get("/api/tv")
@login_required
def api_tv():
    now = _now()
    conn = _db()
    try:
        role = getattr(current_user, "vezife_kodu", "")
        # TV ekranı zavodun ümumi vəziyyətini göstərir: baş mühəndis görünüşü ilə yığılır (yalnız oxuma)
        data = gather_dashboard_data(conn, now, "BAS_MUH" if role in ("BAS_MUH", "NOV_REIS", "ADMIN") else role,
                                     int(current_user.id), _load_config())
        zones = {r["kod"]: dict(r) for r in conn.execute("SELECT kod, ad FROM zones")}
        state = {}
        detal = defaultdict(list)
        for r in conn.execute(
            """SELECT e.zona_kodu, f.id, f.qurgu_tag, f.dayanma, f.acilma, e.ad, e.kritiklik
               FROM faults f JOIN equipment e ON e.tag = f.qurgu_tag WHERE f.status <> 'baglandi'"""):
            z = r["zona_kodu"]
            st = "dayanma" if r["dayanma"] else "nasazliq"
            if state.get(z) != "dayanma":
                state[z] = st
            detal[z].append({"id": r["id"], "tag": r["qurgu_tag"], "ad": r["ad"], "dayanma": bool(r["dayanma"]),
                             "kritiklik": r["kritiklik"], "acilma": r["acilma"]})
        line = [{"kod": k, "ad": QISA_AD.get(k, zones.get(k, {}).get("ad", k)), "tam_ad": zones.get(k, {}).get("ad", k),
                 "status": state.get(k, "normal"), "nasazliqlar": detal.get(k, [])} for k in ESAS_AXIN]
        diger = [{"kod": k, "ad": v["ad"], "status": state[k], "nasazliqlar": detal[k]}
                 for k, v in zones.items() if k not in ESAS_AXIN and k in state]
        pred = predict_maintenance(conn, now, limit=4)

        # Bu günün istehsalı (təhvil-təslim qeydlərindən)
        bu_gun = now.date().isoformat()
        try:
            gun_kq = conn.execute(
                """SELECT COALESCE(SUM(hp.miqdar_kq),0) FROM handover_production hp
                   JOIN handovers h ON h.id = hp.handover_id
                   JOIN shifts s ON s.id = h.shift_id WHERE substr(s.baslama,1,10) = ?""", (bu_gun,)).fetchone()[0]
        except sqlite3.Error:
            gun_kq = 0
    finally:
        conn.close()

    shift = data.get("active_shift")
    return jsonify({"success": True, "data": {
        "now": now.isoformat(),
        "health": data.get("health_score") or {},
        "summary": data.get("summary") or {},
        "shift": {"brigade": shift.get("brigade"), "supervisor": shift.get("supervisor_name"),
                  "status": shift.get("status_label")} if shift else None,
        "staff": [{"name": u.get("name"), "role": u.get("role")} for u in (data.get("on_duty_staff") or [])][:10],
        "line": line,
        "other_zones": diger,
        "alerts": [{"title": a.get("title"), "message": a.get("message"), "severity": a.get("severity")}
                   for a in (data.get("alerts") or [])][:12],
        "production": data.get("production_summary") or {},
        "today_kg": gun_kq,
        "trend7": ((data.get("trend_series") or {}).get("7") or {}),
        "predict": pred,
    }})


# --------------------------------------------------------------------------- #
# ⌘K axtarış
# --------------------------------------------------------------------------- #

@bp.get("/api/kakao/search")
@login_required
def api_search():
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"success": True, "data": []})
    like = f"%{q}%"
    out = []
    conn = _db()
    try:
        m = re.fullmatch(r"#?(\d{1,6})", q)
        if m:
            r = conn.execute("SELECT f.id, f.qurgu_tag, f.status, e.ad FROM faults f JOIN equipment e ON e.tag=f.qurgu_tag WHERE f.id=?",
                             (int(m.group(1)),)).fetchone()
            if r:
                out.append({"tip": "nasazliq", "ad": f"Nasazlıq #{r['id']} · {r['ad']}", "alt": r["status"],
                            "url": f"/nasazliq/{r['id']}"})
        for r in conn.execute("SELECT tag, ad, zona_kodu, kritiklik FROM equipment WHERE tag LIKE ? OR ad LIKE ? LIMIT 8",
                              (like, like)):
            out.append({"tip": "qurgu", "ad": f"{r['ad']}", "alt": r["tag"],
                        "url": f"/struktur?q={r['tag']}", "fault_url": f"/nasazliq/yeni?qurgu={r['tag']}"})
        for r in conn.execute("SELECT kod, ad FROM zones WHERE kod LIKE ? OR ad LIKE ? LIMIT 5", (like, like)):
            out.append({"tip": "zona", "ad": r["ad"], "alt": r["kod"], "url": f"/plan?zona={r['kod']}"})
        for r in conn.execute("SELECT kod, ad, qaliq, vahid FROM stock_balances WHERE kod LIKE ? OR ad LIKE ? LIMIT 5",
                              (like, like)):
            out.append({"tip": "hisse", "ad": r["ad"], "alt": f"{r['kod']} · {r['qaliq']} {r['vahid']}", "url": f"/anbar?q={r['kod']}"})
    finally:
        conn.close()
    return jsonify({"success": True, "data": out[:16]})


# --------------------------------------------------------------------------- #
# AI nasazlıq bildirişi: səs mətni / foto → strukturlaşdırılmış forma
# --------------------------------------------------------------------------- #

def _normal(s: str) -> str:
    s = (s or "").lower()
    for a, b in (("ə", "e"), ("ı", "i"), ("ö", "o"), ("ü", "u"), ("ş", "s"), ("ç", "c"), ("ğ", "g"), ("i̇", "i")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9\- ]+", " ", s)


def _kateloq(conn):
    eq = [dict(r) for r in conn.execute("SELECT tag, ad, zona_kodu, tip, kritiklik FROM equipment")]
    ft = [dict(r) for r in conn.execute("SELECT kod, kateqoriya, ad, elamet, kime_oturulur FROM fault_types")]
    comp = [dict(r) for r in conn.execute("SELECT tag, qurgu_tag, kateqoriya, ad FROM components")]
    return eq, ft, comp


DAYANMA_SOZ = ("dayan", "islemir", "isleme", "durdu", "xett durub", "stop", "ise dusmur", "sondu")
DAYANMA_YOX = ("isleyir amma", "dayanmayib", "islemekde", "davam edir")


STOP = {"xett", "xetti", "isleyir", "islemir", "masin", "masinda", "masininda", "aparat", "aparatinda", "qurgu",
        "gelir", "hele", "cox", "var", "yox", "amma", "ve", "bir", "olur", "edir", "dayandi", "dayanib", "zona"}


def _kok(w):
    return w[:5] if len(w) >= 5 else w


def _uygun(a: set, b: set) -> int:
    ka = {_kok(w) for w in a if len(w) >= 3 and w not in STOP}
    kb = {_kok(w) for w in b if len(w) >= 3 and w not in STOP}
    return len(ka & kb)


def _lokal_parse(metn, eq, ft, comp, zonalar=None):
    """Açar olmadan: tag/regex + açar söz uyğunluğu ilə ən yaxşı təxmin."""
    n = _normal(metn)
    sozler = set(w for w in n.split() if len(w) > 2)
    zona_bal = {}
    for kod, ad in (zonalar or {}).items():
        sc = _uygun(sozler, set(_normal(ad).split()))
        if sc:
            zona_bal[kod] = sc
    qurgu = None
    m = re.search(r"z\s?(\d{2})\s?[- ]?\s?([a-z]{3})\s?[- ]?\s?(\d{2})", n)
    if m:
        tag = f"Z{m.group(1)}-{m.group(2).upper()}-{m.group(3)}"
        qurgu = next((e for e in eq if e["tag"] == tag), None)
    if not qurgu:
        best, bs = None, 0
        for e in eq:
            sc = 2 * _uygun(sozler, set(_normal(e["ad"]).split())) + _uygun(sozler, set(_normal(e["tip"] or "").split()))
            sc += zona_bal.get(e["zona_kodu"], 0) * 1.5
            sc += {"A": 0.2, "B": 0.1}.get(e["kritiklik"], 0)  # bərabərlikdə kritik qurğu
            if sc > bs:
                best, bs = e, sc
        qurgu = best if bs else None
    komponent = None
    if qurgu:
        best, bs = None, 0
        for c in (c for c in comp if c["qurgu_tag"] == qurgu["tag"]):
            sc = _uygun(sozler, set(_normal(c["ad"] + " " + (c["kateqoriya"] or "")).split()))
            if sc > bs:
                best, bs = c, sc
        komponent = best
    best, bs = None, 0
    for t in ft:
        sc = _uygun(sozler, set(_normal(f"{t['ad']} {t['elamet']}").split())) * 2 + \
            _uygun(sozler, set(_normal(t["kateqoriya"] or "").split()))
        if komponent and _normal(komponent["kateqoriya"] or "")[:6] == _normal(t["kateqoriya"] or "")[:6]:
            sc += 2
        if sc > bs:
            best, bs = t, sc
    nov = best if bs else None
    dayanma = None
    if any(k in n for k in DAYANMA_YOX):
        dayanma = False
    elif any(k in n for k in DAYANMA_SOZ):
        dayanma = True
    elif "isleyir" in n:
        dayanma = False
    eminlik = 0.35 + (0.25 if qurgu else 0) + (0.2 if nov else 0) + (0.1 if komponent else 0)
    return {
        "qurgu": qurgu["tag"] if qurgu else None,
        "komponent": komponent["tag"] if komponent else None,
        "nov": nov["kod"] if nov else None,
        "dayanma": dayanma,
        "qeyd": metn.strip()[:500],
        "izah": "Lokal açar-söz analizi (AI açarı qoşulmayıb).",
        "eminlik": round(min(eminlik, 0.9), 2),
    }


AI_SISTEM = """Sən şokolad zavodunda nasazlıq bildirişlərini strukturlaşdıran AI-san.
Operatorun səsli mətnini və/və ya fotoşəklini analiz et və YALNIZ verilmiş kataloqdan seç.
Cavabı yalnız JSON ver, bu açarlarla:
{"qurgu": "<equipment tag və ya null>", "komponent": "<component tag və ya null>",
 "nov": "<fault_type kod və ya null>", "dayanma": true|false|null,
 "qeyd": "<texnik üçün 1-2 cümləlik aydın Azərbaycan dilində təsvir>",
 "izah": "<niyə bu seçimi etdin, 1 cümlə>", "foto_musahide": "<fotoda nə gördün, yoxdursa boş>",
 "eminlik": <0..1>}
Tag uydurma. Əmin deyilsənsə null yaz."""


@bp.post("/api/ai/fault-parse")
@login_required
def api_fault_parse():
    if not _csrf_ok():
        return jsonify({"success": False, "error": {"code": "CSRF_INVALID", "message": "CSRF token etibarsızdır."}}), 400
    body = request.get_json(silent=True) or {}
    metn = (body.get("text") or "").strip()[:2000]
    sekil = body.get("image") or ""
    sekil_tuple = None
    if sekil:
        m = re.match(r"data:(image/(?:png|jpeg|jpg|webp));base64,(.+)", sekil, re.S)
        if not m:
            return jsonify({"success": False, "error": {"code": "BAD_IMAGE", "message": "Şəkil formatı dəstəklənmir."}}), 400
        raw = m.group(2)
        if len(raw) > 7_000_000:
            return jsonify({"success": False, "error": {"code": "IMAGE_TOO_LARGE", "message": "Şəkil çox böyükdür."}}), 413
        try:
            base64.b64decode(raw[:100] + "=" * (-len(raw[:100]) % 4))
        except ValueError:
            return jsonify({"success": False, "error": {"code": "BAD_IMAGE", "message": "Şəkil oxunmadı."}}), 400
        sekil_tuple = (m.group(1).replace("jpg", "jpeg"), raw)
    if not metn and not sekil_tuple:
        return jsonify({"success": False, "error": {"code": "EMPTY", "message": "Danışın, yazın və ya foto əlavə edin."}}), 400

    conn = _db()
    try:
        eq, ft, comp = _kateloq(conn)
    finally:
        conn.close()
    eq_map = {e["tag"]: e for e in eq}
    ft_map = {t["kod"]: t for t in ft}
    comp_map = {c["tag"]: c for c in comp}

    konf = llm.konfiqurasiya()
    netice = None
    mode = "local"
    xeta = None
    if konf and konf.get("provider") != "local":
        kataloq = {
            "equipment": [f"{e['tag']} | {e['ad']} | zona {e['zona_kodu']} | {e['tip']}" for e in eq],
            "fault_types": [f"{t['kod']} | {t['kateqoriya']} | {t['ad']} | əlamət: {t['elamet']}" for t in ft],
            "components": [f"{c['tag']} | qurğu {c['qurgu_tag']} | {c['kateqoriya']} | {c['ad']}" for c in comp],
        }
        sorgu = f"KATALOQ:\n{json.dumps(kataloq, ensure_ascii=False)}\n\nOPERATORUN MƏTNİ: {metn or '(mətn yoxdur, yalnız foto)'}"
        try:
            cavab = llm.cavab_al(AI_SISTEM, sorgu, max_tokens=2500, sekil=sekil_tuple, json_rejimi=True)
            j = re.search(r"\{.*\}", cavab, re.S)
            netice = json.loads(j.group(0)) if j else None
            mode = konf["provider"]
        except (llm.LLMXetasi, ValueError, AttributeError) as exc:
            xeta = str(exc)
            netice = None
    if netice is None:
        if not metn:
            return jsonify({"success": False, "error": {"code": "AI_REQUIRED",
                            "message": xeta or "Foto analizi üçün GEMINI_API_KEY qoşulmalıdır. Mətn və ya səslə cəhd edin."}}), 503
        conn = _db()
        try:
            zonalar = {r["kod"]: r["ad"] for r in conn.execute("SELECT kod, ad FROM zones")}
        finally:
            conn.close()
        netice = _lokal_parse(metn, eq, ft, comp, zonalar)
        if xeta:
            netice["izah"] = f"AI cavab vermədi ({xeta}); lokal analiz istifadə olundu."

    # Kataloqa qarşı yoxlama — uydurma tag-lar atılır
    q = netice.get("qurgu") if netice.get("qurgu") in eq_map else None
    k = netice.get("komponent") if netice.get("komponent") in comp_map else None
    if k and q and comp_map[k]["qurgu_tag"] != q:
        k = None
    if k and not q:
        q = comp_map[k]["qurgu_tag"]
    n = netice.get("nov") if netice.get("nov") in ft_map else None
    d = netice.get("dayanma")
    d = d if isinstance(d, bool) else None
    qeyd = (netice.get("qeyd") or metn or "").strip()[:500]

    from urllib.parse import urlencode
    params = {"ai": "1", "qeyd": qeyd}
    if k:
        params["komponent"] = k
    elif q:
        params["qurgu"] = q
    if n:
        params["nov"] = n
    if d is not None:
        params["dayanma"] = "1" if d else "0"

    try:
        eminlik = float(netice.get("eminlik") or 0)
    except (TypeError, ValueError):
        eminlik = 0.0
    return jsonify({"success": True, "data": {
        "mode": mode,
        "qurgu": {"tag": q, "ad": eq_map[q]["ad"], "zona": eq_map[q]["zona_kodu"], "kritiklik": eq_map[q]["kritiklik"]} if q else None,
        "komponent": {"tag": k, "ad": comp_map[k]["ad"]} if k else None,
        "nov": {"kod": n, "ad": ft_map[n]["ad"], "kateqoriya": ft_map[n]["kateqoriya"],
                "kime": ft_map[n]["kime_oturulur"]} if n else None,
        "dayanma": d,
        "qeyd": qeyd,
        "izah": netice.get("izah") or "",
        "foto_musahide": netice.get("foto_musahide") or "",
        "eminlik": round(max(0.0, min(eminlik, 1.0)), 2),
        "form_url": "/nasazliq/yeni?" + urlencode(params),
    }})
