"""E5, E6, F5 · Anbar backend API.

Qalıq ayrıca saxlanmır: hissənin qalığı stock_moves.miqdar-ın cəmidir (C6, stock_balances görünüşü).
Hərəkət silinmir və dəyişdirilmir; inventarizasiya fərqi ayrıca düzəliş hərəkəti ilə yazılır (C2, bölmə 6).
Cavab zərfi E1/E4 ilə eynidir: {success, message, data} və ya {success: false, error: {code, message}}.

    GET  /api/stock/csrf         CSRF token (POST sorğularında X-CSRF-Token)
    GET  /api/stock/parts        hissələr və qalıqlar; q, category, code, state=below_min|at_min|normal
    GET  /api/stock/moves        hərəkət tarixçəsi; part_code, type, fault_id, since, until, limit, offset
    POST /api/stock/issue        məxaric: texnik, yalnız qəbul edib icraya başladığı nasazlıq üçün (E6)
    POST /api/stock/receipt      mədaxil: anbardar
    POST /api/stock/adjustment   inventarizasiya düzəlişi: anbardar, səbəb məcburidir
    GET  /api/stock/orders       sifariş siyahısı: qalıq < min, miqdar = max − qalıq (F5)
    GET  /api/stock/consumption  sərfiyyat: hansı hissə, nə qədər, hansı qurğuya (F5)
    GET  /openapi/anbar.yaml     OpenAPI sənədi

Səlahiyyət (C2, 09_selahiyyet.csv, “anbar”): oxumaq — BAS_MUH, NOV_REIS, texniklər, ANBARDAR;
yazmaq — texniklər yalnız məxaric (10_is_axinlari.md, bölmə 1 və 5), ANBARDAR mədaxil və düzəliş.

Qoşmaq (app/__init__.py):

    from .stock import bp as stock_bp
    app.register_blueprint(stock_bp)
"""

from __future__ import annotations

import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from flask_login import current_user

from .auth import csrf_token
from .models import connect
from .shifts import ApiError, api_auth

bp = Blueprint("stock", __name__)

BAKU_TZ = timezone(timedelta(hours=4))
TEXNIKLER = frozenset({"ELEKTRIK", "AVTOMAT", "MEXANIK"})
NOV_DB_API = {"ilkin": "initial", "medaxil": "receipt", "mexaric": "issue", "duzelis": "adjustment"}
NOV_API_DB = {v: k for k, v in NOV_DB_API.items()}
VEZIYYET_SIRASI = {"below_min": 0, "at_min": 1, "normal": 2}
MAKS_MIQDAR = 100_000
GUN = re.compile(r"\d{4}-\d{2}-\d{2}")
GUN_SAAT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
_HERFLER = str.maketrans({"ə": "e", "ı": "i", "ö": "o", "ü": "u", "ş": "s", "ç": "c", "ğ": "g",
                          "Ə": "e", "I": "i", "İ": "i", "Ö": "o", "Ü": "u", "Ş": "s", "Ç": "c", "Ğ": "g"})


# ---------- Cavab və xətalar ----------

def _ok(data=None, message="Əməliyyat uğurla tamamlandı.", status=200):
    return jsonify({"success": True, "message": message, "data": data if data is not None else {}}), status


@bp.errorhandler(ApiError)
def _handle_api_error(err: ApiError):
    payload = {"success": False, "error": {"code": err.code, "message": err.message}}
    if err.details is not None:
        payload["error"]["details"] = err.details
    return jsonify(payload), err.status_code


@bp.errorhandler(404)
def _not_found(_err):
    return jsonify({"success": False, "error": {"code": "NOT_FOUND", "message": "Məlumat tapılmadı."}}), 404


@bp.errorhandler(405)
def _method_not_allowed(_err):
    return jsonify({"success": False, "error": {"code": "METHOD_NOT_ALLOWED", "message": "Metod icazəli deyil."}}), 405


# ---------- Köməkçilər ----------

def _db():
    conn = connect(current_app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return closing(conn)


def _now_iso() -> str:
    return datetime.now(BAKU_TZ).replace(microsecond=0).isoformat()


def _json_body() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        if request.data:
            raise ApiError(400, "INVALID_JSON", "JSON sorğusu düzgün deyil.")
        return {}
    if not isinstance(data, dict):
        raise ApiError(400, "INVALID_JSON", "JSON obyekt gözlənilir.")
    return data


def _tam_eded(value, field: str, *, minimum: int, maximum: int = MAKS_MIQDAR) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, "VALIDATION_ERROR", f"{field} tam ədəd olmalıdır.")
    if value < minimum or value > maximum:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} {minimum}–{maximum} aralığında olmalıdır.")
    return value


def _metn(value, field: str, *, minimum: int = 0, maximum: int = 300) -> str | None:
    if value is None:
        text = ""
    elif isinstance(value, str):
        text = value.strip()
    else:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} mətn olmalıdır.")
    if len(text) > maximum:
        raise ApiError(400, "VALIDATION_ERROR", f"{field} ən çox {maximum} simvol ola bilər.")
    if len(text) < minimum:
        raise ApiError(400, "VALIDATION_ERROR",
                       f"{field} tələb olunur (ən azı {minimum} simvol)." if minimum else f"{field} düzgün deyil.")
    return text or None


def _sade(text: str) -> str:
    """Axtarış üçün: Azərbaycan hərfləri latına, kiçik hərf (“yağ” → “yag”)."""
    return str(text or "").translate(_HERFLER).lower()


def _veziyyet(qaliq: int, minimum: int) -> str:
    if qaliq < minimum:
        return "below_min"
    return "at_min" if qaliq == minimum else "normal"


def _hisse_public(row) -> dict:
    qaliq = int(row["qaliq"])
    return {
        "code": row["kod"],
        "name": row["ad"],
        "category": row["kateqoriya"],
        "attributes": row["atributlar"],
        "unit": row["vahid"],
        "min": row["min_qaliq"],
        "max": row["max_qaliq"],
        "shelf": row["ref"],
        "balance": qaliq,
        "state": _veziyyet(qaliq, row["min_qaliq"]),
    }


def qaliqlar(conn) -> list[dict]:
    """Bütün hissələr və qalıqları (qalıq = hərəkətlərin cəmi)."""
    return [_hisse_public(r) for r in conn.execute("SELECT * FROM stock_balances ORDER BY kod")]


def _hisse(conn, kod: str) -> dict:
    row = conn.execute("SELECT * FROM stock_balances WHERE kod = ?", (kod,)).fetchone()
    if row is None:
        raise ApiError(404, "PART_NOT_FOUND", "Ehtiyat hissə tapılmadı.")
    return _hisse_public(row)


def _hisse_kodu(data) -> str:
    kod = data.get("part_code")
    if not isinstance(kod, str) or not kod.strip():
        raise ApiError(400, "VALIDATION_ERROR", "part_code tələb olunur.")
    return kod.strip()


def minimumdan_asagi(conn) -> list[dict]:
    """Qalığı minimumdan aşağı olan hissələr: xəbərdarlıq (E6) və sifariş siyahısı (F5) eyni siyahıdır."""
    return [h for h in qaliqlar(conn) if h["state"] == "below_min"]


def minimumdan_asagi_say(db_path) -> int:
    """Başlıqdakı 🔔 üçün (anbar.py): minimumdan aşağı hissələrin sayı."""
    with closing(connect(db_path)) as conn:
        return int(conn.execute("SELECT COUNT(*) FROM stock_balances WHERE qaliq < min_qaliq").fetchone()[0])


_HEREKET_SQL = """
    SELECT sm.id, sm.ehtiyat_hisse_kodu, sm.miqdar, sm.nov, sm.nasazliq_id, sm.user_id, sm.vaxt, sm.qeyd,
           sp.ad AS hisse_ad, sp.vahid,
           f.qurgu_tag, e.ad AS qurgu_ad, f.komponent_tag, c.ad AS komponent_ad,
           u.ad AS user_ad, u.login AS user_login
    FROM stock_moves sm
    JOIN spare_parts sp ON sp.kod = sm.ehtiyat_hisse_kodu
    LEFT JOIN faults f ON f.id = sm.nasazliq_id
    LEFT JOIN equipment e ON e.tag = f.qurgu_tag
    LEFT JOIN components c ON c.tag = f.komponent_tag
    LEFT JOIN users u ON u.id = sm.user_id
"""


def _hereket_public(row, hisseler: dict) -> dict:
    hisse = hisseler.get(row["ehtiyat_hisse_kodu"], {})
    return {
        "id": row["id"],
        "time": row["vaxt"],
        "type": NOV_DB_API.get(row["nov"], row["nov"]),
        "quantity": row["miqdar"],
        "note": row["qeyd"],
        "part": {
            "code": row["ehtiyat_hisse_kodu"],
            "name": row["hisse_ad"],
            "unit": row["vahid"],
            "balance": hisse.get("balance"),
            "min": hisse.get("min"),
            "state": hisse.get("state"),
        },
        "fault": None if row["nasazliq_id"] is None else {
            "id": row["nasazliq_id"],
            "equipment_tag": row["qurgu_tag"],
            "equipment_name": row["qurgu_ad"],
            "component_tag": row["komponent_tag"],
            "component_name": row["komponent_ad"],
        },
        "user": None if row["user_id"] is None else {
            "id": row["user_id"], "name": row["user_ad"], "login": row["user_login"],
        },
    }


def _hereket(conn, move_id: int) -> dict:
    row = conn.execute(_HEREKET_SQL + " WHERE sm.id = ?", (move_id,)).fetchone()
    hisse = _hisse(conn, row["ehtiyat_hisse_kodu"])
    return _hereket_public(row, {hisse["code"]: hisse})


def _yaz(conn, kod: str, miqdar: int, nov: str, qeyd: str | None, nasazliq_id: int | None = None) -> int:
    cur = conn.execute(
        """
        INSERT INTO stock_moves (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (kod, miqdar, nov, nasazliq_id, int(current_user.id), _now_iso(), qeyd),
    )
    return cur.lastrowid


def _vaxt_hududu(ad: str, *, son: bool) -> str | None:
    """since/until: “YYYY-MM-DD” bütün günü, “YYYY-MM-DDTHH:MM” dəqiqəni bildirir (Bakı vaxtı)."""
    deyer = (request.args.get(ad) or "").strip()
    if not deyer:
        return None
    if GUN.fullmatch(deyer):
        deyer += "T23:59" if son else "T00:00"
    elif not GUN_SAAT.fullmatch(deyer):
        raise ApiError(400, "VALIDATION_ERROR", f"{ad} YYYY-MM-DD və ya YYYY-MM-DDTHH:MM formatında olmalıdır.")
    try:
        datetime.strptime(deyer, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise ApiError(400, "VALIDATION_ERROR", f"{ad} düzgün tarix deyil.") from exc
    return deyer


def _rol() -> str:
    return getattr(current_user, "vezife_kodu", "")


# ---------- Oxumaq ----------

@bp.get("/api/stock/csrf")
@api_auth("anbar", "oxu")
def get_csrf():
    return _ok({"csrf_token": csrf_token(), "header": "X-CSRF-Token"}, "CSRF token")


@bp.get("/api/stock/parts")
@api_auth("anbar", "oxu")
def list_parts():
    state = (request.args.get("state") or "").strip()
    if state and state not in VEZIYYET_SIRASI:
        raise ApiError(400, "VALIDATION_ERROR", "state: below_min, at_min və ya normal.")
    axtar = _sade(request.args.get("q") or "").strip()
    kateqoriya = (request.args.get("category") or "").strip()
    kod = (request.args.get("code") or "").strip()
    with _db() as conn:
        hamisi = qaliqlar(conn)
    secilen = [
        h for h in hamisi
        if (not state or h["state"] == state)
        and (not kateqoriya or h["category"] == kateqoriya)
        and (not kod or h["code"] == kod)
        and (not axtar or axtar in _sade(h["code"] + " " + h["name"]))
    ]
    secilen.sort(key=lambda h: (VEZIYYET_SIRASI[h["state"]], h["code"]))
    return _ok({
        "parts": secilen,
        "summary": {
            "total": len(hamisi),
            "below_min": sum(h["state"] == "below_min" for h in hamisi),
            "at_min": sum(h["state"] == "at_min" for h in hamisi),
        },
        "categories": sorted({h["category"] for h in hamisi}),
    })


@bp.get("/api/stock/moves")
@api_auth("anbar", "oxu")
def list_moves():
    where, params = [], []
    kod = (request.args.get("part_code") or "").strip()
    if kod:
        where.append("sm.ehtiyat_hisse_kodu = ?")
        params.append(kod)
    novler = [n.strip() for n in (request.args.get("type") or "").split(",") if n.strip()]
    if novler:
        if any(n not in NOV_API_DB for n in novler):
            raise ApiError(400, "VALIDATION_ERROR", "type: initial, receipt, issue, adjustment (vergüllə bir neçəsi).")
        where.append(f"sm.nov IN ({','.join('?' * len(novler))})")
        params.extend(NOV_API_DB[n] for n in novler)
    fault_id = (request.args.get("fault_id") or "").strip()
    if fault_id:
        if not fault_id.isdigit():
            raise ApiError(400, "VALIDATION_ERROR", "fault_id tam ədəd olmalıdır.")
        where.append("sm.nasazliq_id = ?")
        params.append(int(fault_id))
    since, until = _vaxt_hududu("since", son=False), _vaxt_hududu("until", son=True)
    if since:
        where.append("substr(sm.vaxt, 1, 16) >= ?")
        params.append(since)
    if until:
        where.append("substr(sm.vaxt, 1, 16) <= ?")
        params.append(until)
    try:
        limit = int(request.args.get("limit", "50"))
        offset = int(request.args.get("offset", "0"))
    except ValueError as exc:
        raise ApiError(400, "VALIDATION_ERROR", "limit və offset tam ədəd olmalıdır.") from exc
    if not 1 <= limit <= 200 or offset < 0:
        raise ApiError(400, "VALIDATION_ERROR", "limit 1–200, offset ≥ 0 olmalıdır.")
    sert = (" WHERE " + " AND ".join(where)) if where else ""
    with _db() as conn:
        cem = conn.execute(f"SELECT COUNT(*) FROM stock_moves sm{sert}", params).fetchone()[0]
        rows = conn.execute(_HEREKET_SQL + sert + " ORDER BY sm.vaxt DESC, sm.id DESC LIMIT ? OFFSET ?",
                            (*params, limit, offset)).fetchall()
        hisseler = {h["code"]: h for h in qaliqlar(conn)}
    return _ok({"moves": [_hereket_public(r, hisseler) for r in rows], "total": cem, "limit": limit, "offset": offset})


@bp.get("/api/stock/orders")
@api_auth("anbar", "oxu")
def list_orders():
    with _db() as conn:
        siyahi = minimumdan_asagi(conn)
    sifarisler = [dict(h, order_quantity=h["max"] - h["balance"]) for h in siyahi]
    cemi: dict[str, int] = {}
    for s in sifarisler:
        cemi[s["unit"]] = cemi.get(s["unit"], 0) + s["order_quantity"]
    return _ok({"orders": sifarisler, "count": len(sifarisler), "totals": cemi})


@bp.get("/api/stock/consumption")
@api_auth("anbar", "oxu")
def consumption():
    bu_gun = datetime.now(BAKU_TZ).date()
    since = (request.args.get("since") or "").strip() or (bu_gun - timedelta(days=29)).isoformat()
    until = (request.args.get("until") or "").strip() or bu_gun.isoformat()
    for ad, deyer in (("since", since), ("until", until)):
        try:
            if not GUN.fullmatch(deyer):
                raise ValueError
            datetime.strptime(deyer, "%Y-%m-%d")
        except ValueError as exc:
            raise ApiError(400, "VALIDATION_ERROR", f"{ad} YYYY-MM-DD formatında olmalıdır.") from exc
    if since > until:
        raise ApiError(400, "VALIDATION_ERROR", "since until-dən sonra ola bilməz.")
    with _db() as conn:
        rows = conn.execute(
            """
            SELECT sm.ehtiyat_hisse_kodu AS kod, sp.ad, sp.vahid, f.qurgu_tag, e.ad AS qurgu_ad,
                   -SUM(sm.miqdar) AS miqdar, COUNT(*) AS say, MAX(sm.vaxt) AS son
            FROM stock_moves sm
            JOIN spare_parts sp ON sp.kod = sm.ehtiyat_hisse_kodu
            LEFT JOIN faults f ON f.id = sm.nasazliq_id
            LEFT JOIN equipment e ON e.tag = f.qurgu_tag
            WHERE sm.nov = 'mexaric' AND substr(sm.vaxt, 1, 10) BETWEEN ? AND ?
            GROUP BY sm.ehtiyat_hisse_kodu, f.qurgu_tag
            ORDER BY sm.ehtiyat_hisse_kodu, miqdar DESC, f.qurgu_tag
            """,
            (since, until),
        ).fetchall()
    setirler, hisseler = [], {}
    for r in rows:
        hisse = {"code": r["kod"], "name": r["ad"], "unit": r["vahid"]}
        setirler.append({
            "part": hisse,
            "equipment": {"tag": r["qurgu_tag"], "name": r["qurgu_ad"]} if r["qurgu_tag"] else None,
            "quantity": r["miqdar"],
            "issues": r["say"],
            "last_time": r["son"],
        })
        cem = hisseler.setdefault(r["kod"], {"part": hisse, "quantity": 0, "issues": 0})
        cem["quantity"] += r["miqdar"]
        cem["issues"] += r["say"]
    by_part = sorted(hisseler.values(), key=lambda x: (-x["quantity"], x["part"]["code"]))
    return _ok({"since": since, "until": until, "rows": setirler, "by_part": by_part,
                "total_issues": sum(x["issues"] for x in by_part)})


# ---------- Yazmaq ----------

@bp.post("/api/stock/issue")
@api_auth("anbar", "yaz", mutasiya=True)
def issue():
    if _rol() not in TEXNIKLER:
        raise ApiError(403, "FORBIDDEN", "Məxaric yalnız texnik tərəfindən, nasazlıq kartından edilir.")
    data = _json_body()
    fault_id = _tam_eded(data.get("fault_id"), "fault_id", minimum=1, maximum=10**9)
    kod = _hisse_kodu(data)
    miqdar = _tam_eded(data.get("quantity"), "quantity", minimum=1)
    qeyd = _metn(data.get("note"), "note")
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            fault = conn.execute("SELECT id, status, texnik_id FROM faults WHERE id = ?", (fault_id,)).fetchone()
            if fault is None:
                raise ApiError(404, "FAULT_NOT_FOUND", "Nasazlıq tapılmadı.")
            if fault["texnik_id"] != int(current_user.id):
                raise ApiError(403, "FORBIDDEN", "Hissəni yalnız nasazlığı qəbul edən texnik götürə bilər.")
            if fault["status"] != "icrada":
                raise ApiError(409, "FAULT_NOT_IN_PROGRESS",
                               "Hissə yalnız icradakı iş üçün götürülür: əvvəlcə kartda “İşə başla” basın.")
            hisse = _hisse(conn, kod)
            if miqdar > hisse["balance"]:
                raise ApiError(409, "INSUFFICIENT_STOCK",
                               f"Anbarda {hisse['balance']} {hisse['unit']} var, {miqdar} götürmək olmaz.",
                               {"balance": hisse["balance"]})
            move_id = _yaz(conn, kod, -miqdar, "mexaric", qeyd, fault_id)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        hisse = _hisse(conn, kod)
        move = _hereket(conn, move_id)
    asagi = hisse["state"] == "below_min"
    mesaj = "Məxaric edildi."
    if asagi:
        mesaj += " Qalıq minimumdan aşağı düşdü: anbardar və baş mühəndis xəbərdar edildi."
    return _ok({"move": move, "part": hisse, "below_min": asagi}, mesaj, status=201)


@bp.post("/api/stock/receipt")
@api_auth("anbar", "yaz", mutasiya=True)
def receipt():
    if _rol() != "ANBARDAR":
        raise ApiError(403, "FORBIDDEN", "Mədaxili yalnız anbardar yazır.")
    data = _json_body()
    kod = _hisse_kodu(data)
    miqdar = _tam_eded(data.get("quantity"), "quantity", minimum=1)
    qeyd = _metn(data.get("note"), "note (sənəd və ya təchizatçı)", minimum=3)
    with _db() as conn:
        _hisse(conn, kod)
        move_id = _yaz(conn, kod, miqdar, "medaxil", qeyd)
        conn.commit()
        hisse = _hisse(conn, kod)
        move = _hereket(conn, move_id)
    return _ok({"move": move, "part": hisse}, "Mədaxil yazıldı.", status=201)


@bp.post("/api/stock/adjustment")
@api_auth("anbar", "yaz", mutasiya=True)
def adjustment():
    if _rol() != "ANBARDAR":
        raise ApiError(403, "FORBIDDEN", "İnventarizasiya düzəlişini yalnız anbardar yazır.")
    data = _json_body()
    kod = _hisse_kodu(data)
    faktiki = _tam_eded(data.get("actual_quantity"), "actual_quantity", minimum=0)
    sistemdeki = data.get("system_quantity")
    if sistemdeki is not None:
        sistemdeki = _tam_eded(sistemdeki, "system_quantity", minimum=-MAKS_MIQDAR)
    sebeb = _metn(data.get("reason"), "reason (səbəb)", minimum=5)
    with _db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            hisse = _hisse(conn, kod)
            if sistemdeki is not None and sistemdeki != hisse["balance"]:
                raise ApiError(409, "STOCK_CHANGED",
                               f"Qalıq bu arada dəyişib: indi {hisse['balance']} {hisse['unit']}. Yenidən baxın.",
                               {"balance": hisse["balance"]})
            ferq = faktiki - hisse["balance"]
            if ferq == 0:
                raise ApiError(400, "NO_DIFFERENCE", "Fərq yoxdur: faktiki say sistemdəkinə bərabərdir.")
            move_id = _yaz(conn, kod, ferq, "duzelis", sebeb)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        hisse = _hisse(conn, kod)
        move = _hereket(conn, move_id)
    return _ok({"move": move, "part": hisse, "difference": ferq}, "Düzəliş yazıldı.", status=201)


@bp.get("/openapi/anbar.yaml")
def openapi_yaml():
    docs = os.path.join(os.path.dirname(current_app.root_path), "docs", "openapi")
    return send_from_directory(docs, "anbar.yaml", mimetype="application/yaml")
