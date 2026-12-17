"""F3 · Növbə xülasəsi (LLM, seçimli) — T5.

    POST /api/shifts/summary   NOV_REIS: cari növbənin qeydlərindən xülasə qaralaması
    GET  /openapi/f3.yaml      OpenAPI sənədi

Bu modul bazaya heç nə yazmır. Qaralama ekranda (EK04, “AI xülasə hazırla”) göstərilir: növbə rəisi
bəndləri redaktə edir və “Təsdiqlə” basanda mətn “Növbəti növbəyə qeyd” sahəsinə düşür. Bazaya yalnız
E1-in “Qaralama saxla” və ya “Təhvil ver” ilə yazılır — təsdiqsiz heç nə yazılmır.

Mənbələr (identifikatorla; AI hər bəndin mənbəsini göstərməlidir):
    C<id>  çeklistin “yox” cavabı: post, bənd, operatorun qeydi, tədbir, rəisin qeydi
    N<id>  bu növbədə açılan və ya bağlanan nasazlıq: qurğu, komponent, növ, təsvir, status, dayanma, səbəb, iş
    J<id>  iş jurnalının qeydi
    D<id>  təhvilə yazılmış əl ilə dayanma
    A<id>  anbardan məxaric və hissənin indiki qalığı
Mənbəsi olmayan və ya naməlum mənbəyə istinad edən bənd atılır (F3 meyarı: hər bənd mənbə qeydə bağlıdır).

LLM açarı mühit dəyişənindən oxunur (ai/llm.py). Açar yoxdursa endpoint 503 qaytarır və düymə görünmür.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime

from flask import Blueprint, current_app, jsonify, send_from_directory
from flask_login import current_user

from ai import llm
from ai import local_summary
from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("xulase", __name__)

MAKS_MENBE = 80
MAKS_BEND = 8
TEDBIR = {"ozum": "operator özü həll edib", "reis": "növbə rəisinə deyilib",
          "nasazliq": "nasazlıq açılır", "baxildi": "rəis baxıb"}
NASAZLIQ_STATUSU = {"aciq": "açıq", "qebul": "qəbul edilib", "icrada": "icrada", "baglandi": "bağlanıb"}
IS_STATUSU = {"davam_edir": "davam edir", "tamam": "tamamlanıb", "yarimciq": "yarımçıq"}

SISTEM = """Sən şokolad zavodunda növbə rəisinin köməkçisisən. Növbəti növbəyə qısa təhvil xülasəsi hazırlayırsan.
Qaydalar:
1. Yalnız verilən qeydlərə əsaslan. Qeydlərdə olmayan fakt, rəqəm, ad, səbəb və ya tövsiyə yazma.
2. 3–7 bənd yaz. Hər bənd bir cümlədir (ən çox 25 söz), Azərbaycan dilində, sadə və dəqiq.
3. Növbəti növbə üçün vacib olanlar əvvəldə olsun: açıq qalan nasazlıqlar, dayanmalar, minimumdan aşağı qalıqlar, rəisin baxmadığı problemlər.
4. Hər bəndin mənbələrini qeydlərin identifikatorları ilə göstər (məs. N12, C5). Mənbəsiz bənd yazma.
5. Yalnız JSON qaytar, başqa mətn yazma: {"bendler": [{"metn": "...", "menbeler": ["N12", "C5"]}]}"""


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return closing(conn)


def _marsrut_var(url):
    try:
        current_app.url_map.bind("localhost").match(url, method="GET")
        return True
    except Exception:
        return False


def _qisa(metn, n=300):
    metn = " ".join(str(metn or "").split())
    return metn if len(metn) <= n else metn[: n - 1] + "…"


def _saat(iso):
    try:
        return datetime.fromisoformat(str(iso)).strftime("%H:%M")
    except ValueError:
        return str(iso or "")[11:16]


def _deq(bas, son):
    try:
        return max(0, int((datetime.fromisoformat(son) - datetime.fromisoformat(bas)).total_seconds() // 60))
    except (TypeError, ValueError):
        return 0


def _aktiv_novbe(conn):
    return conn.execute(
        """
        SELECT id, briqada, baslama, status FROM shifts
        WHERE status IN ('qebulda', 'aciq') AND briqada = ?
        ORDER BY id DESC LIMIT 1
        """,
        (current_user.briqada,),
    ).fetchone()


def menbeler(conn, novbe) -> dict:
    """Növbənin qeydləri: {id: {"type", "text", "label", "url"}} (sıra saxlanır)."""
    bas = str(novbe["baslama"])[:16]
    nasazliq_url = _marsrut_var("/nasazliq/1")
    anbar_url = _marsrut_var("/anbar/hereket")
    jurnal_url = _marsrut_var("/jurnal")
    netice: dict[str, dict] = {}

    for r in conn.execute(
        """
        SELECT sc.id, sc.post_kodu, c.sira, c.bend, sc.qeyd, sc.tedbir, sc.nasazliq_id, sc.reis_qeyd, u.ad
        FROM shift_checks sc
        JOIN checklist c ON c.id = sc.bend_id
        JOIN users u ON u.id = sc.user_id
        WHERE sc.shift_id = ? AND lower(sc.cavab) IN ('yox', 'no', 'xeyr', 'false')
        ORDER BY sc.post_kodu, c.sira
        """,
        (novbe["id"],),
    ):
        metn = f"Çeklist {r['post_kodu']}, bənd {r['sira']} «{_qisa(r['bend'], 160)}»: cavab «yox». Operator ({r['ad']}): «{_qisa(r['qeyd'])}». Tədbir: {TEDBIR.get(r['tedbir'], r['tedbir'] or '—')}."
        if r["nasazliq_id"]:
            metn += f" Nasazlıq #{r['nasazliq_id']} açılıb."
        if r["reis_qeyd"]:
            metn += f" Rəisin qeydi: «{_qisa(r['reis_qeyd'])}»."
        elif r["tedbir"] == "reis" or (r["tedbir"] == "nasazliq" and not r["nasazliq_id"]):
            metn += " Rəis hələ baxmayıb."
        netice[f"C{r['id']}"] = {"type": "checklist", "text": metn, "label": f"Çeklist {r['post_kodu']}/{r['sira']}", "url": None}

    for r in conn.execute(
        """
        SELECT f.id, f.qurgu_tag, e.ad AS qurgu_ad, c.ad AS komponent_ad, ft.ad AS nov_ad, f.tesvir, f.status,
               f.dayanma, f.dayanma_deq, f.sebeb, f.gorulen_is, f.acilma, f.baglanma, t.ad AS texnik_ad
        FROM faults f
        JOIN equipment e ON e.tag = f.qurgu_tag
        JOIN fault_types ft ON ft.kod = f.nov_kodu
        LEFT JOIN components c ON c.tag = f.komponent_tag
        LEFT JOIN users t ON t.id = f.texnik_id
        WHERE substr(f.acilma, 1, 16) >= ? OR (f.baglanma IS NOT NULL AND substr(f.baglanma, 1, 16) >= ?)
        ORDER BY f.id
        """,
        (bas, bas),
    ):
        metn = (f"Nasazlıq #{r['id']}: {r['qurgu_tag']} {r['qurgu_ad']}"
                + (f", komponent {r['komponent_ad']}" if r["komponent_ad"] else ", komponent bilinmir")
                + f", növ «{r['nov_ad']}». Təsvir: «{_qisa(r['tesvir'])}». "
                + f"Açılıb {_saat(r['acilma'])}, status: {NASAZLIQ_STATUSU.get(r['status'], r['status'])}.")
        if r["dayanma"]:
            metn += f" Xətt dayanıb ({r['dayanma_deq']} dəq)." if r["status"] == "baglandi" else " Xətt dayanıb."
        if r["texnik_ad"]:
            metn += f" Texnik: {r['texnik_ad']}."
        if r["status"] == "baglandi":
            metn += f" Bağlanıb {_saat(r['baglanma'])}. Səbəb: «{_qisa(r['sebeb'], 200)}». Görülən iş: «{_qisa(r['gorulen_is'], 200)}»."
        netice[f"N{r['id']}"] = {"type": "fault", "text": metn, "label": f"Nasazlıq #{r['id']}",
                                 "status": r["status"],
                                 "url": f"/nasazliq/{r['id']}" if nasazliq_url else None}

    for r in conn.execute(
        """
        SELECT w.id, w.qurgu_tag, w."is" AS isi, w.status, w.qeyd, u.ad
        FROM work_logs w LEFT JOIN users u ON u.id = w.user_id
        WHERE w.shift_id = ? ORDER BY w.id
        """,
        (novbe["id"],),
    ):
        metn = f"İş jurnalı ({r['ad'] or '—'}): {r['qurgu_tag'] or '—'} — «{_qisa(r['isi'])}», {IS_STATUSU.get(r['status'], r['status'])}."
        if r["qeyd"]:
            metn += f" Qeyd: «{_qisa(r['qeyd'], 200)}»."
        netice[f"J{r['id']}"] = {"type": "work_log", "text": metn, "label": f"İş #{r['id']}", "url": "/jurnal" if jurnal_url else None}

    for r in conn.execute(
        """
        SELECT hs.id, hs.sebeb, hs.baslama, hs.bitme
        FROM handover_stops hs JOIN handovers h ON h.id = hs.handover_id
        WHERE h.shift_id = ? ORDER BY hs.baslama
        """,
        (novbe["id"],),
    ):
        metn = f"Təhvilə yazılmış əl ilə dayanma: «{_qisa(r['sebeb'], 200)}», {_saat(r['baslama'])}–{_saat(r['bitme'])} ({_deq(r['baslama'], r['bitme'])} dəq)."
        netice[f"D{r['id']}"] = {"type": "stop", "text": metn, "label": f"Dayanma {_saat(r['baslama'])}", "url": None}

    for r in conn.execute(
        """
        SELECT sm.id, sm.ehtiyat_hisse_kodu AS kod, sp.ad, sp.vahid, -sm.miqdar AS miqdar, sm.nasazliq_id,
               sb.qaliq, sb.min_qaliq
        FROM stock_moves sm
        JOIN spare_parts sp ON sp.kod = sm.ehtiyat_hisse_kodu
        JOIN stock_balances sb ON sb.kod = sm.ehtiyat_hisse_kodu
        WHERE sm.nov = 'mexaric' AND substr(sm.vaxt, 1, 16) >= ?
        ORDER BY sm.id
        """,
        (bas,),
    ):
        metn = (f"Anbardan məxaric: {r['kod']} {r['ad']}, {r['miqdar']} {r['vahid']}"
                + (f", nasazlıq #{r['nasazliq_id']} üçün" if r["nasazliq_id"] else "")
                + f". İndiki qalıq {r['qaliq']} (min {r['min_qaliq']})"
                + (" — minimumdan aşağıdır." if r["qaliq"] < r["min_qaliq"] else "."))
        netice[f"A{r['id']}"] = {"type": "stock", "text": metn, "label": f"Anbar {r['kod']}",
                                 "url": f"/anbar/hereket?sekme=tarixce&hisse={r['kod']}" if anbar_url else None}

    return dict(list(netice.items())[:MAKS_MENBE])


def _istinad(deyer: str) -> str:
    """“[N12]”, “n 12”, “N-12” → “N12”."""
    return re.sub(r"[\s\[\]\-#]", "", str(deyer)).upper()


def bendleri_yoxla(cavab: str, menbe_idleri) -> tuple[list[dict], int]:
    """AI cavabından bəndləri götürür: naməlum istinadlar silinir, mənbəsiz bənd atılır."""
    tapilan = re.search(r"\{.*\}", cavab, re.S)
    try:
        data = json.loads(tapilan.group(0)) if tapilan else None
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("bendler"), list):
        raise ApiError(502, "AI_BAD_RESPONSE", "AI cavabı gözlənilən formatda deyil. Yenidən cəhd edin.")
    bendler, atilan = [], 0
    for b in data["bendler"]:
        if not isinstance(b, dict) or not isinstance(b.get("metn"), str) or not b["metn"].strip():
            atilan += 1
            continue
        istinadlar = []
        for m in b.get("menbeler") or []:
            kod = _istinad(m)
            if kod in menbe_idleri and kod not in istinadlar:
                istinadlar.append(kod)
        if not istinadlar:
            atilan += 1
            continue
        bendler.append({"text": _qisa(b["metn"], 400), "sources": istinadlar})
    return bendler[:MAKS_BEND], atilan + max(0, len(bendler) - MAKS_BEND)


@bp.post("/api/shifts/summary")
@api_auth("novbe", "tesdiq", mutasiya=True)
def novbe_xulasesi():
    konf = llm.konfiqurasiya()
    if konf is None:
        raise ApiError(503, "AI_NOT_CONFIGURED", "Xülasə modulu konfiqurasiya edilməyib.")
    with _db() as conn:
        novbe = _aktiv_novbe(conn)
        if novbe is None:
            raise ApiError(404, "SHIFT_NOT_FOUND", "Briqadanızın açıq növbəsi yoxdur.")
        qeydler = menbeler(conn, novbe)
    if not qeydler:
        raise ApiError(409, "NO_SOURCES", "Bu növbədə xülasə üçün qeyd yoxdur: çeklist problemi, nasazlıq, iş, dayanma və ya məxaric.")

    shift_context = {
        "briqada": novbe["briqada"],
        "baslama": novbe["baslama"],
        "status": novbe["status"],
    }

    fallback = False
    if konf["provider"] == "local":
        result = local_summary.generate_local_summary(qeydler, shift_context)
        bendler = result["bullets"]
        atilan = result["dropped"]
        used_source_ids = set(result["sources"].keys())
        model = result["model"]
        provider = "local"
    else:
        mesaj = (f"Növbə: Briqada {novbe['briqada']}, başlayıb {str(novbe['baslama'])[:16].replace('T', ' ')}.\n"
                 "Qeydlər:\n" + "\n".join(f"[{k}] {v['text']}" for k, v in qeydler.items()))
        try:
            cavab = llm.cavab_al(SISTEM, mesaj)
        except llm.LLMXetasi:
            # Xarici API xətası zamanı lokal xülasəyə düşür.
            fallback = True
            result = local_summary.generate_local_summary(qeydler, shift_context)
            bendler = result["bullets"]
            atilan = result["dropped"]
            used_source_ids = set(result["sources"].keys())
            model = result["model"]
            provider = "local"
        else:
            bendler, atilan = bendleri_yoxla(cavab, set(qeydler))
            if not bendler:
                raise ApiError(502, "AI_BAD_RESPONSE", "AI mənbəsi göstərilmiş bənd qaytarmadı. Yenidən cəhd edin.")
            used_source_ids = {k for b in bendler for k in b["sources"]}
            model = konf["model"]
            provider = konf["provider"]

    if not bendler:
        return jsonify({
            "success": True,
            "message": "Xülasəyə daxil ediləcək məlumat qeydə alınmayıb.",
            "data": {
                "shift_id": novbe["id"],
                "bullets": [],
                "sources": {},
                "dropped": 0,
                "model": model,
                "provider": provider,
                "fallback": fallback,
                "empty": True,
            },
        }), 200

    istifade = used_source_ids
    return jsonify({
        "success": True,
        "message": "Xülasə qaralaması hazırdır. Bazaya heç nə yazılmayıb.",
        "data": {
            "shift_id": novbe["id"],
            "bullets": bendler,
            "sources": {k: {x: v[x] for x in ("type", "label", "url")} for k, v in qeydler.items() if k in istifade},
            "dropped": atilan,
            "model": model,
            "provider": provider,
            "fallback": fallback,
        },
    }), 200


@bp.get("/openapi/f3.yaml")
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "f3.yaml", mimetype="application/yaml")
