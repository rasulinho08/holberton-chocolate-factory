"""AI Zavod Köməkçisi, Gündəlik Executive Xülasə və Avtomatik PDF Hesabat modulu.

Tam hibrid arxitektura:
- Xarici LLM açarı (ANTHROPIC_API_KEY / OPENAI_API_KEY / GROQ_API_KEY) varsa
  real SQLite konteksti ilə LLM cavabı alır;
- Açar yoxdursa və ya şəbəkə xətası olarsa, 100% lokal SQL + qayda-əsaslı
  Azərbaycan dili mühərriki ilə dərhal, etibarlı cavab qaytarır.

Marşrutlar:
    GET  /api/ai/executive-summary   Canlı AI gündəlik xülasə və tövsiyələr
    POST /api/ai/chat                Canlı bazaya bağlı AI chatbot (CSRF + login)
    GET  /hesabat/avto               1-klik çap / PDF rəsmi zavod hesabatı
    POST /demo/switch-role           Yalnız lokal/demo rejimdə 1-klik rol keçidi
"""

from __future__ import annotations

import hmac
import os
import re
import sqlite3
from datetime import datetime
from typing import Any

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session
from flask_login import current_user, login_required, login_user

from ai import llm as llm_mod
from .alerts import BAKU_TZ, _load_config
from .auth import CSRF_ACAR, User
from .idare import LOW_STOCK_ROLES, gather_dashboard_data
from .models import connect
from .sablon import ROL_ADLARI, ana_sehife

bp = Blueprint("ai_assistant", __name__)

DEMO_ACCOUNTS = (
    {"login": "bas_muh1", "label": "Baş mühəndis", "role": "BAS_MUH"},
    {"login": "nov_reis_a", "label": "Növbə rəisi", "role": "NOV_REIS"},
    {"login": "oper_a1", "label": "Operator", "role": "OPER"},
    {"login": "mexanik_a", "label": "Mexanik", "role": "MEXANIK"},
    {"login": "anbardar1", "label": "Anbardar", "role": "ANBARDAR"},
    {"login": "admin1", "label": "Admin", "role": "ADMIN"},
)


def _is_production() -> bool:
    return (os.environ.get("CHOCOLATE_FACTORY_ENV") or "").lower() == "production"


def _check_csrf_val(tok: str | None) -> bool:
    expected = session.get(CSRF_ACAR)
    if not expected or not tok:
        return False
    return hmac.compare_digest(str(expected), str(tok))


def _check_api_csrf() -> bool:
    tok = request.headers.get("X-CSRF-Token")
    if not tok:
        body = request.get_json(silent=True) or {}
        tok = body.get("csrf_token") or request.form.get("csrf_token")
    return _check_csrf_val(tok)


def _snapshot(conn: sqlite3.Connection, role: str, user_id: int) -> dict[str, Any]:
    now = datetime.now(BAKU_TZ).replace(microsecond=0)
    cfg = _load_config()
    # İstənilən rol üçün təhlükəsiz data yığımı (icazəsiz hissələr boş qalır)
    effective_role = role if role in ("BAS_MUH", "NOV_REIS") else role
    data = gather_dashboard_data(conn, now, effective_role, user_id, cfg)
    return data


def build_executive_summary(data: dict[str, Any]) -> dict[str, Any]:
    """Canlı zavod göstəricilərindən strukturlaşdırılmış AI xülasəsi və tövsiyələr qurur."""
    health = data.get("health_score") or {}
    summary = data.get("summary") or {}
    shift = data.get("active_shift")
    open_faults = data.get("open_faults") or []
    zones = data.get("zone_downtime") or []
    low_stock = data.get("low_stock") or []
    alerts = data.get("alerts") or []
    prod = data.get("production_summary") or {}
    trend7 = (data.get("trend_series") or {}).get("7") or {}

    score = int(health.get("score", 100))
    status = health.get("status", "optimal")
    active_down = int(health.get("active_downtime_count", 0))
    down_24h = int(health.get("downtime_minutes_24h", 0))
    open_cnt = int(summary.get("open_fault_count", 0))
    crit_cnt = int(summary.get("critical_fault_count", 0))
    low_cnt = int(summary.get("low_stock_count", 0))
    staff_cnt = int(summary.get("on_duty_staff_count", 0))
    sched_cnt = int(summary.get("scheduled_staff_count", 0))

    if status == "critical":
        headline = (
            f"Diqqət: Zavodun sağlamlıq skoru {score}/100 səviyyəsindədir — "
            f"{active_down} aktiv dayanma və {crit_cnt} kritik (A) nasazlıq dərhal müdaxilə tələb edir."
        )
    elif status == "warning":
        headline = (
            f"Zavod işlək vəziyyətdədir (skoru {score}/100), lakin {open_cnt} açıq nasazlıq və "
            f"{len(alerts)} aktiv xəbərdarlıq diqqətdə saxlanmalıdır."
        )
    else:
        headline = (
            f"Zavod stabil işləyir (sağlamlıq skoru {score}/100). "
            f"Kritik dayanma qeydə alınmayıb, proseslər normal rejimdədir."
        )

    bullets: list[dict[str, str]] = []
    if shift:
        bullets.append(
            {
                "level": "ok",
                "title": "Növbə və Heyət",
                "text": (
                    f"Briqada {shift['brigade']} aktivdir (rəis: {shift.get('supervisor_name', '–')}). "
                    f"Faktiki {staff_cnt} işçi qeydə alınıb (planlaşdırılan: {sched_cnt} nəfər)."
                ),
            }
        )
    else:
        bullets.append(
            {
                "level": "warning",
                "title": "Növbə Statusu",
                "text": "Hazırda açıq növbə yoxdur. Növbə rəisi tərəfindən yeni növbə açılmalıdır.",
            }
        )

    if open_cnt > 0:
        top_fault = open_faults[0]
        bullets.append(
            {
                "level": "danger" if crit_cnt > 0 or active_down > 0 else "warning",
                "title": "Nasazlıqlar və Dayanma",
                "text": (
                    f"{open_cnt} açıq nasazlıq var (A sinfi kritik: {crit_cnt}, aktiv dayanma: {active_down}). "
                    f"Ən yüksək prioritet: {top_fault['equipment_tag']} ({top_fault['zone_code']} · {top_fault['equipment_name']}). "
                    f"Son 24 saatda ümumi dayanma: {down_24h} dəq."
                ),
            }
        )
    else:
        bullets.append(
            {
                "level": "ok",
                "title": "Avadanlıq Etibarlılığı",
                "text": f"Açıq nasazlıq yoxdur. Son 24 saatda qeydə alınan dayanma: {down_24h} dəq.",
            }
        )

    total_7d = float(trend7.get("total_production_kg") or 0)
    total_all = float(prod.get("total_kg") or 0)
    by_prod = prod.get("by_product") or []
    top_prod = max(by_prod, key=lambda x: x.get("kg", 0)) if by_prod else None
    if total_all > 0 and top_prod:
        bullets.append(
            {
                "level": "info",
                "title": "İstehsalat Dinamikası",
                "text": (
                    f"Son 7 gündə {total_7d:,.0f} kq (cəmi {total_all:,.0f} kq) şokolad istehsal olunub. "
                    f"Ən böyük pay: {top_prod['label']} ({top_prod['share_pct']}%)."
                ).replace(",", " "),
            }
        )

    if low_cnt > 0:
        part_names = ", ".join(f"{p['code']} ({p['balance']}/{p['minimum']} {p['unit']})" for p in low_stock[:3])
        bullets.append(
            {
                "level": "warning",
                "title": "Anbar Riski",
                "text": f"{low_cnt} ehtiyat hissəsi minimum həddən aşağı düşüb: {part_names}.",
            }
        )

    recommendations: list[str] = []
    if open_faults:
        f0 = open_faults[0]
        who = f0.get("assigned_to") or "müvafiq texnik briqadası"
        recommendations.append(
            f"{f0['equipment_tag']} ({f0['zone_code']}) üzrə {f0['criticality']} sinifli nasazlığı prioritet icraya yönləndirin ({who})."
        )
    rep_alerts = [a for a in alerts if a.get("type") == "repeating_fault"]
    if rep_alerts:
        recommendations.append(
            f"Təkrarlanan nasazlıq aşkarlanan {rep_alerts[0].get('entity_id', 'avadanlıq')} üçün planlı profilaktik baxış (PM) təyin edin."
        )
    if low_stock:
        p0 = low_stock[0]
        recommendations.append(
            f"{p0['code']} ({p0['name']}) üçün təcili tədarük sifarişi açın (cari qalıq: {p0['balance']} {p0['unit']}, min: {p0['minimum']})."
        )
    if not recommendations:
        recommendations.append("Bütün göstəricilər normadadır — planlı çeklist və profilaktik baxış qrafikini davam etdirin.")

    # Ən problemli zonaya dair qısa qeyd
    top_zone = max(
        zones,
        key=lambda z: (z.get("active_downtime_faults", 0) * 1000 + z.get("recorded_downtime_minutes", 0)),
        default=None,
    )

    return {
        "generated_at": data.get("checked_at"),
        "provider": "local-ai",
        "health_score": score,
        "health_status": status,
        "headline": headline,
        "bullets": bullets,
        "recommendations": recommendations,
        "hotspot_zone": top_zone,
    }


def _answer_local_chat(conn: sqlite3.Connection, message: str, data: dict[str, Any], role: str) -> dict[str, Any]:
    """100% lokal, real SQLite datasına bağlı ağıllı cavab mühərriki."""
    q = (message or "").strip()
    ql = q.lower()

    summary = data.get("summary") or {}
    health = data.get("health_score") or {}
    shift = data.get("active_shift")
    open_faults = data.get("open_faults") or []
    zones = data.get("zone_downtime") or []
    low_stock = data.get("low_stock") or []
    alerts = data.get("alerts") or []
    prod = data.get("production_summary") or {}
    trend7 = (data.get("trend_series") or {}).get("7") or {}

    default_suggestions = [
        "Ümumi vəziyyət və xülasə",
        "Kritik nasazlıqlar hansılardır?",
        "Aşağı anbar qalıqları",
        "Ən çox dayanan zonalar",
        "Son 7 günün şokolad istehsalı",
    ]

    # 1. Konkret qurğu kodu (məs. Z05-KON-01) və ya zona kodu (Z01..Z20)
    eq_match = re.search(r"\b(Z\d{2}-[A-Z]{2,5}-\d{2})\b", q.upper())
    if eq_match:
        tag = eq_match.group(1)
        eq = conn.execute(
            "SELECT tag, ad, zona_kodu, tip, kritiklik, funksiya FROM equipment WHERE tag = ?",
            (tag,),
        ).fetchone()
        if eq:
            f_rows = conn.execute(
                "SELECT id, status, tesvir, sebeb, gorulen_is, dayanma_deq FROM faults WHERE qurgu_tag = ? ORDER BY id DESC LIMIT 4",
                (tag,),
            ).fetchall()
            lines = [
                f"**{eq['tag']} — {eq['ad']}** (Zona: `{eq['zona_kodu']}`, Tip: {eq['tip']}, Kritiklik: **{eq['kritiklik']}**)",
            ]
            if f_rows:
                lines.append(f"Son qeydə alınmış nasazlıqlar ({len(f_rows)} ədəd):")
                for fr in f_rows:
                    sol = f" → Həll: {fr['gorulen_is']}" if fr["gorulen_is"] else ""
                    lines.append(f"• #{fr['id']} [{fr['status']}]: {fr['tesvir']}{sol}")
            else:
                lines.append("Bu qurğuda qeydə alınmış nasazlıq yoxdur.")
            return {
                "reply": "\n".join(lines),
                "quick_links": [{"label": "Strukturda bax", "url": f"/struktur?q={tag}"}],
                "suggested_questions": default_suggestions,
                "mode": "local-sql",
            }

    zone_match = re.search(r"\b(Z\d{2})\b", q.upper())
    if zone_match:
        zcode = zone_match.group(1)
        zrow = conn.execute(
            "SELECT kod, ad, sahe_m2, gigiyena_sinfi, allergen, funksiya FROM zones WHERE kod = ?",
            (zcode,),
        ).fetchone()
        if zrow:
            zstat = next((z for z in zones if z["zone_code"] == zcode), {})
            eq_cnt = conn.execute("SELECT COUNT(*) FROM equipment WHERE zona_kodu = ?", (zcode,)).fetchone()[0]
            allergen = f" · Allergen: {zrow['allergen']}" if zrow["allergen"] else ""
            reply = (
                f"**{zrow['kod']} — {zrow['ad']}** ({zrow['sahe_m2']} m², Gigiyena: {zrow['gigiyena_sinfi']}{allergen})\n"
                f"• Funksiya: {zrow['funksiya']}\n"
                f"• Avadanlıq sayı: **{eq_cnt}**\n"
                f"• Açıq nasazlıq: **{zstat.get('open_fault_count', 0)}**, aktiv dayanma: **{zstat.get('active_downtime_faults', 0)}**, 24s dayanma: **{zstat.get('recorded_downtime_minutes', 0)} dəq**"
            )
            return {
                "reply": reply,
                "quick_links": [{"label": f"{zcode} planına bax", "url": f"/plan?zona={zcode}"}],
                "suggested_questions": default_suggestions,
                "mode": "local-sql",
            }

    # 2. Aşağı anbar qalığı / ehtiyat hissələri
    if any(k in ql for k in ("anbar", "qalıq", "qaliq", "ehtiyat", "sifariş", "sifaris", "hissə", "hisse", "stock")):
        if role not in LOW_STOCK_ROLES and role not in ("ELEKTRIK", "AVTOMAT", "MEXANIK", "NOV_REIS"):
            return {
                "reply": "Sizin rolunuzun anbar qalıqlarına baxış icazəsi yoxdur.",
                "quick_links": [],
                "suggested_questions": default_suggestions,
                "mode": "local-sql",
            }
        rows = conn.execute(
            "SELECT kod, ad, qaliq, min_qaliq, vahid FROM stock_balances WHERE qaliq < min_qaliq ORDER BY (min_qaliq - qaliq) DESC LIMIT 6"
        ).fetchall()
        total_parts = conn.execute("SELECT COUNT(*) FROM spare_parts").fetchone()[0]
        if not rows:
            reply = f"Anbarda cəmi **{total_parts}** ehtiyat hissəsi izlənilir və hamısı minimum həddən yuxarıdır — çatışmazlıq yoxdur."
        else:
            lines = [f"Anbarda **{len(rows)}** ehtiyat hissəsi minimum həddən aşağıdır (ümumi kataloq: {total_parts}):"]
            for r in rows:
                need = max(1, int(r["min_qaliq"]) * 2 - int(r["qaliq"]))
                lines.append(f"• `{r['kod']}` — {r['ad']}: qalıq **{r['qaliq']} {r['vahid']}** (min: {r['min_qaliq']}, tövsiyə sifariş: +{need})")
            reply = "\n".join(lines)
        return {
            "reply": reply,
            "quick_links": [{"label": "Anbara keç", "url": "/anbar"}],
            "suggested_questions": default_suggestions,
            "mode": "local-sql",
        }

    # 3. Kritik / açıq nasazlıqlar
    if any(k in ql for k in ("nasaz", "kritik", "problem", "təmir", "temir", "xəta", "xeta", "fault")):
        if not open_faults:
            reply = "Hazırda heç bir açıq nasazlıq yoxdur — bütün avadanlıqlar işlək vəziyyətdədir."
        else:
            lines = [
                f"Hazırda **{len(open_faults)}** açıq nasazlıq var (A sinfi kritik: **{summary.get('critical_fault_count', 0)}**):"
            ]
            for f in open_faults[:5]:
                tech = f.get("assigned_to") or "Təyin edilməyib"
                dt = " · DAYANMA VAR" if f.get("has_downtime") else ""
                lines.append(
                    f"• **[{f['criticality']}]** `{f['equipment_tag']}` ({f['zone_code']}) — {f['equipment_name']} ({f['status_label']}, cavabdeh: {tech}{dt})"
                )
            reply = "\n".join(lines)
        links = [{"label": "Nasazlıqlar siyahısı", "url": "/nasazliq"}]
        if open_faults:
            links.insert(0, {"label": f"{open_faults[0]['equipment_tag']} kartını aç", "url": open_faults[0]["source_url"]})
        return {
            "reply": reply,
            "quick_links": links,
            "suggested_questions": default_suggestions,
            "mode": "local-sql",
        }

    # 4. Zonalar üzrə dayanma
    if any(k in ql for k in ("dayanma", "zona", "ən çox", "en cox", "xətt", "xett", "downtime")):
        ranked = sorted(
            zones,
            key=lambda z: (z.get("active_downtime_faults", 0) * 1000 + z.get("recorded_downtime_minutes", 0) + z.get("open_fault_count", 0) * 10),
            reverse=True,
        )
        problematic = [z for z in ranked if z.get("recorded_downtime_minutes", 0) > 0 or z.get("open_fault_count", 0) > 0][:5]
        if not problematic:
            reply = "Son 24 saatda heç bir zonada dayanma və ya açıq nasazlıq qeydə alınmayıb."
        else:
            lines = [f"Son 24 saatda ən çox diqqət tələb edən zonalar (cəmi dayanma: **{health.get('downtime_minutes_24h', 0)} dəq**):"]
            for z in problematic:
                lines.append(
                    f"• `{z['zone_code']}` — {z['zone_name']}: **{z['recorded_downtime_minutes']} dəq** dayanma, {z['open_fault_count']} açıq, {z['active_downtime_faults']} aktiv dayanma"
                )
            reply = "\n".join(lines)
        return {
            "reply": reply,
            "quick_links": [{"label": "Canlı zavod planı", "url": "/plan"}],
            "suggested_questions": default_suggestions,
            "mode": "local-sql",
        }

    # 5. İstehsalat / Şokolad statistikası
    if any(k in ql for k in ("istehsal", "şokolad", "sokolad", "tünd", "tund", "südlü", "sudlu", "ağ", "kq", "production")):
        by_prod = prod.get("by_product") or []
        total_all = float(prod.get("total_kg") or 0)
        total_7d = float(trend7.get("total_production_kg") or 0)
        lines = [
            f"İstehsalat göstəriciləri — son 7 gün: **{total_7d:,.0f} kq**, ümumi qeydə alınan: **{total_all:,.0f} kq**.".replace(",", " ")
        ]
        for p in by_prod:
            lines.append(f"• {p['label']}: **{p['kg']:,.0f} kq** ({p['share_pct']}%)".replace(",", " "))
        return {
            "reply": "\n".join(lines),
            "quick_links": [{"label": "İstehsalat statistikası", "url": "/monitor/production"}] if role == "BAS_MUH" else [],
            "suggested_questions": default_suggestions,
            "mode": "local-sql",
        }

    # 6. Növbə və heyət
    if any(k in ql for k in ("növbə", "novbe", "briqada", "heyət", "heyet", "kim", "işçi", "isci", "shift")):
        if not shift:
            reply = "Hazırda aktiv növbə yoxdur. Növbə rəisi `/novbe/qebul` səhifəsindən yeni növbə aça bilər."
        else:
            staff = data.get("on_duty_staff") or []
            names = ", ".join(f"{u['name']} ({u['role']})" for u in staff[:6]) or "hələ çeklist təsdiqləyən yoxdur"
            reply = (
                f"Hazırda **Briqada {shift['brigade']}** növbədədir (status: **{shift['status_label']}**, rəis: {shift.get('supervisor_name', '–')}).\n"
                f"• Qeydə alınmış heyət: **{len(staff)}** / {summary.get('scheduled_staff_count', 0)} nəfər\n"
                f"• Heyət: {names}"
            )
        return {
            "reply": reply,
            "quick_links": [{"label": "Növbə ekranı", "url": "/novbe/qebul"}],
            "suggested_questions": default_suggestions,
            "mode": "local-sql",
        }

    # 7. Xəbərdarlıqlar
    if any(k in ql for k in ("xəbərdar", "xeberdar", "alert", "siqnal", "təkrar", "tekrar")):
        if not alerts:
            reply = "Aktiv qayda-əsaslı xəbərdarlıq (F2) yoxdur."
        else:
            lines = [f"Hazırda **{len(alerts)}** aktiv xəbərdarlıq var:"]
            for a in alerts[:5]:
                lvl = "Yüksək" if a.get("severity") == "high" else "Orta"
                lines.append(f"• **[{lvl}]** {a['title']} — {a['message']}")
            reply = "\n".join(lines)
        return {
            "reply": reply,
            "quick_links": [{"label": "Xəbərdarlıq mərkəzi", "url": "/monitor/alerts"}] if role == "BAS_MUH" else [],
            "suggested_questions": default_suggestions,
            "mode": "local-sql",
        }

    # 8. Default: Executive Xülasə
    exec_sum = build_executive_summary(data)
    lines = [exec_sum["headline"]]
    for b in exec_sum["bullets"][:3]:
        lines.append(f"• **{b['title']}:** {b['text']}")
    if exec_sum["recommendations"]:
        lines.append(f"\n**Tövsiyə:** {exec_sum['recommendations'][0]}")
    links = [{"label": "Avto PDF Hesabat", "url": "/hesabat/avto"}]
    if role in ("BAS_MUH", "NOV_REIS"):
        links.insert(0, {"label": "İdarə paneli", "url": "/idare"})
    return {
        "reply": "\n".join(lines),
        "quick_links": links,
        "suggested_questions": default_suggestions,
        "mode": "local-sql",
    }


def _try_llm_chat(message: str, data: dict[str, Any], local_res: dict[str, Any]) -> dict[str, Any]:
    """Xarici LLM açarı konfiqurasiya edilibsə real kontekstlə zəngin cavab alır, yoxdursa lokal cavabı qaytarır."""
    konf = llm_mod.konfiqurasiya()
    if not konf or konf.get("provider") == "local":
        return local_res

    exec_sum = build_executive_summary(data)
    context_text = (
        f"Sağlamlıq skoru: {exec_sum['health_score']}/100 ({exec_sum['health_status']})\n"
        f"Xülasə: {exec_sum['headline']}\n"
        f"Lokal SQL tapıntısı:\n{local_res['reply']}\n"
        f"Açıq nasazlıqlar: {[{k: f.get(k) for k in ('qurgu_tag', 'qurgu_ad', 'kritiklik', 'status', 'nov') if k in f} for f in (data.get('open_faults') or [])[:8]]}\n"
        f"Aktiv xəbərdarlıqlar: {[a.get('title', '') + ': ' + a.get('message', '') for a in (data.get('alerts') or [])[:8]]}\n"
        f"Aşağı qalıq: {[{k: s.get(k) for k in ('kod', 'ad', 'qaliq', 'min_qaliq') if k in s} for s in (data.get('low_stock') or [])[:8]]}\n"
        f"Tövsiyələr: {exec_sum.get('recommendations', [])[:4]}"
    )
    sistem = (
        "Sən Şokolad Zavodunun AI əməliyyat köməkçisisən. Yalnız verilən canlı zavod "
        "məlumatlarına əsaslanaraq Azərbaycan dilində qısa, dəqiq və peşəkar cavab ver. "
        "Rəqəm uydurma. Markdown ilə **qalın** vurğu və • siyahı istifadə edə bilərsən. Maksimum 8 sətir."
    )
    try:
        llm_text = llm_mod.cavab_al(
            sistem,
            f"Canlı zavod məlumatları:\n{context_text}\n\nİstifadəçi sualı: {message}",
            max_tokens=1500,
        )
        if llm_text and llm_text.strip():
            return {
                **local_res,
                "reply": llm_text.strip(),
                "mode": konf["provider"],
            }
    except Exception:
        pass
    return local_res


# --------------------------------------------------------------------------- #
# Marşrutlar
# --------------------------------------------------------------------------- #

@bp.get("/api/ai/executive-summary")
@login_required
def api_executive_summary():
    role = getattr(current_user, "vezife_kodu", "")
    user_id = int(current_user.id)
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    try:
        data = _snapshot(conn, role, user_id)
        summary = build_executive_summary(data)
    finally:
        conn.close()
    return jsonify({"success": True, "message": "AI xülasəsi hazırdır.", "data": summary})


# --------------------------------------------------------------------------- #
# Hazır cavablar (FAQ): AI çağırılmır, cavablar sabitdir və ya bazadan oxunur
# --------------------------------------------------------------------------- #

def _norm(s: str) -> str:
    s = (s or "").lower()
    for x, y in (("ə", "e"), ("ı", "i"), ("ö", "o"), ("ü", "u"), ("ş", "s"), ("ç", "c"), ("ğ", "g"), ("i̇", "i")):
        s = s.replace(x, y)
    return s


HAZIR_CAVABLAR = [
    {"acar": ("salam", "hello", "sabahin", "axsamin"),
     "cavab": "Salam! 👋 Mən **KakaoOS köməkçisiyəm**. Nasazlıq, anbar, növbə, istehsal və zavodun vəziyyəti barədə soruşa bilərsən. Aşağıdakı düymələrdən birini seç 👇",
     "linkler": []},
    {"acar": ("ne ede bilersen", "kimsen", "komek", "help", "nece isleyir", "imkan"),
     "cavab": "Bunları edə bilirəm:\n• **Ümumi vəziyyət**: zavodun sağlamlıq skoru və xülasə\n• **Nasazlıqlar**: açıq və kritik nasazlıqlar\n• **Anbar**: minimumdan aşağı hissələr\n• **Zonalar**: ən çox dayanan zonalar\n• **İstehsal**: son 7 günün şokolad istehsalı\n• Qurğu kodu yaz (məs. `Z05-KON-01`), pasportunu göstərim",
     "linkler": []},
    {"acar": ("nece bildir", "nasazliq bildir", "nasazliq yaz", "nasazliq ac", "yeni nasazliq", "sesle", "fotoyla"),
     "cavab": "Nasazlığı 3 yolla bildirə bilərsən:\n• **🎙 Səslə**: “Səslə bildir” düyməsinə bas və danış, forma özü dolur\n• **📷 Fotoyla**: qurğunun şəklini çək\n• **Forma**: qurğunu, komponenti və nasazlıq növünü seç\nBildiriş avtomatik olaraq lazımi ixtisasa (mexanik, elektrik, avtomatika) gedir.",
     "linkler": [{"label": "Nasazlıq bildir", "url": "/nasazliq/yeni"}]},
    {"acar": ("tv", "canli", "reqemsal ekiz", "ekiz", "sex ekran"),
     "cavab": "**Canlı TV / Rəqəmsal əkiz**: istehsal xəttini canlı göstərir. Dayanan zona qırmızı yanır, axın kəsilir və səsli elan verilir. Sexdəki böyük ekran üçündür.\n• `F`: tam ekran\n• `S`: səs",
     "linkler": [{"label": "Canlı TV-ni aç", "url": "/tv"}]},
    {"acar": ("proqnoz", "novbeti nasazliq", "mtbf", "risk"),
     "cavab": "**AI proqnozu** hər qurğunun nasazlıq tarixçəsindən orta interval (MTBF) hesablayır və növbəti nasazlığa nə qədər vaxt qaldığını, 7 gün ərzində ehtimalı və ehtiyat hissənin anbarda olub-olmadığını göstərir. İdarə panelində və Canlı TV-də görünür.",
     "linkler": [{"label": "İdarə paneli", "url": "/idare"}]},
    {"acar": ("tehvil", "novbe nece", "novbe qebul", "novbe ver"),
     "cavab": "**Növbə axını:**\n1. Növbə rəisi növbəni açır\n2. Operatorlar postu qəbul edib çeklisti doldurur\n3. Növbə sonunda rəis təhvil formasını doldurur: istehsal, dayanma, yarımçıq işlər\n4. Növbəti briqada təhvili qəbul edir",
     "linkler": [{"label": "Növbə ekranı", "url": "/novbe"}]},
    {"acar": ("cekl", "checklist"),
     "cavab": "**Çeklist**: operator postu qəbul edərkən hər bəndə “Hə / Yox” cavabı verir. “Yox” cavabı mənfi sayılır və növbə rəisinə qeyd kimi düşür. Bütün cavablar Çeklist monitorinqində görünür.",
     "linkler": [{"label": "Çeklist monitorinqi", "url": "/monitor/checklist"}]},
    {"acar": ("hesabat", "pdf", "report"),
     "cavab": "**Avto hesabat** bir kliklə zavodun vəziyyəti, nasazlıqlar, anbar və istehsal üzrə PDF-ə hazır hesabat yaradır.",
     "linkler": [{"label": "Avto PDF hesabat", "url": "/hesabat/avto"}]},
    {"acar": ("parol", "sifre", "giris", "login"),
     "cavab": "Parolu unutmusansa, **administratora** müraciət et: o, istifadəçilər səhifəsindən parolu sıfırlaya bilər.",
     "linkler": []},
    {"acar": ("tesekkur", "sag ol", "sagol", "thanks", "ela", "super"),
     "cavab": "Dəyməz! 🍫 Başqa sualın olsa, buradayam.",
     "linkler": []},
]

FAQ_TEKLIFLER = [
    "Ümumi vəziyyət və xülasə",
    "Kritik nasazlıqlar hansılardır?",
    "Aşağı anbar qalıqları",
    "Nasazlığı necə bildirim?",
    "Canlı TV nədir?",
    "Son 7 günün şokolad istehsalı",
]


def _hazir_cavab(message: str) -> dict[str, Any] | None:
    n = " " + _norm(message) + " "
    for c in HAZIR_CAVABLAR:
        if any(a in n for a in c["acar"]):
            return {"reply": c["cavab"], "quick_links": c["linkler"],
                    "suggested_questions": FAQ_TEKLIFLER, "mode": "faq"}
    return None


@bp.post("/api/ai/chat")
@login_required
def api_chat():
    if not _check_api_csrf():
        return jsonify({"success": False, "error": {"code": "CSRF_INVALID", "message": "CSRF token etibarsızdır."}}), 400
    body = request.get_json(silent=True) or {}
    msg = (body.get("message") or "").strip()
    if not msg:
        return jsonify({"success": False, "error": {"code": "EMPTY_MESSAGE", "message": "Sual boş ola bilməz."}}), 400

    role = getattr(current_user, "vezife_kodu", "")
    user_id = int(current_user.id)
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    try:
        data = _snapshot(conn, role, user_id)
        # AI istifadə olunmur: əvvəl hazır cavablar, sonra bazadan oxunan cavablar
        final_res = _hazir_cavab(msg) or _answer_local_chat(conn, msg, data, role)
    finally:
        conn.close()

    return jsonify({"success": True, "data": final_res})


@bp.get("/hesabat/avto")
@login_required
def avto_hesabat():
    """1-klik Avtomatik Rəsmi Zavod Hesabatı (ekranda baxış + PDF/Çap)."""
    role = getattr(current_user, "vezife_kodu", "")
    user_id = int(current_user.id)
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    try:
        data = _snapshot(conn, role, user_id)
        ai_summary = build_executive_summary(data)
    finally:
        conn.close()

    return render_template(
        "avto_hesabat.html",
        data=data,
        ai_summary=ai_summary,
        rol_adi_full=ROL_ADLARI.get(role, role),
    )


@bp.post("/demo/switch-role")
@login_required
def demo_switch_role():
    """Lokal / pitch demo rejimində 1 kliklə rol dəyişmək (production-da deaktivdir)."""
    if _is_production() and os.environ.get("DEMO_MODE") != "1":
        abort(403)
    if not _check_csrf_val(request.form.get("csrf_token")):
        abort(400)

    target_login = (request.form.get("login") or "").strip()
    allowed_logins = {a["login"] for a in DEMO_ACCOUNTS}
    if target_login not in allowed_logins:
        abort(400)

    conn = connect(current_app.config["DB_PATH"])
    try:
        row = conn.execute(
            "SELECT id, login, ad, vezife_kodu, briqada, active FROM users WHERE login = ? AND active = 1",
            (target_login,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        abort(404)

    user = User(row)
    login_user(user)
    return redirect(ana_sehife(user.vezife_kodu))
