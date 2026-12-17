"""D3 · İnteraktiv zavod planı: /plan səhifəsi (T1 + T5).

Bütün məlumat docs/ qovluğundakı CSV fayllarından oxunur, kodda zona yazılmayıb:

    01_zonalar.csv     B1, T1   zonalar; zona kartı bu fayldan qurulur
    05_qurgular.csv    B3, T3   qurğular (fayl yoxdursa, kartda qeyd görünür)
    06_postlar.csv     C1, T1   postlar və plandakı nöqtələr (fayl yoxdursa, kartda qeyd görünür)
    02_plan_duzum.csv  D3       zonaların plandakı yeri və qısa adı (plan 836 × 490 vahiddir)
    02_plan_axin.csv   D3       oxlar: esas (material axını), tekrar (təkrar emal), komekci; "-" zavodun xarici deməkdir

Qoşmaq (app/__init__.py, create_app içində):

    from .plan import bp as plan_bp
    app.register_blueprint(plan_bp)
"""
import csv
import io
import os
import re

from flask import Blueprint, current_app, render_template, request
import sqlite3
from collections import defaultdict
from contextlib import closing

from flask_login import current_user, login_required

from .faults import _scope_clause
from .models import connect

bp = Blueprint("plan", __name__)

PLAN_EN, PLAN_HUNDUR = 836, 490
GORUNUSLER = ("gigiyena", "veziyyet")
SUSMA_GORUNUS = "veziyyet"
ZONA_KODU = re.compile(r"Z\d{2}")
SUAL_HERF = re.compile(r"\w\?\w")  # “Q?bul”: fayl UTF-8 olmadan saxlanıb, hərf itib


def live_snapshot():
    """Zonaların vəziyyəti, görünən nasazlıqlar və cari post operatorları."""
    states = {}
    faults = defaultdict(list)
    operators = defaultdict(list)

    with closing(connect(current_app.config["DB_PATH"])) as db:
        # Hər üç sorğu bazanın eyni andakı vəziyyətini oxuyur.
        db.execute("BEGIN")

        state_rows = db.execute("""
            SELECT
                e.zona_kodu,
                MAX(f.dayanma) AS stopped
            FROM faults AS f
            JOIN equipment AS e ON e.tag = f.qurgu_tag
            WHERE f.status <> 'baglandi'
            GROUP BY e.zona_kodu
        """)

        for row in state_rows:
            states[row["zona_kodu"]] = (
                "dayanma" if row["stopped"] else "nasazliq"
            )

        # Kartda E4 modulunun eyni görünüş icazələri tətbiq olunur.
        scope, params = _scope_clause(
            db,
            current_user.vezife_kodu,
            int(current_user.id),
        )

        fault_sql = """
            SELECT
                e.zona_kodu,
                f.id,
                f.qurgu_tag,
                f.tesvir
            FROM faults AS f
            JOIN equipment AS e ON e.tag = f.qurgu_tag
            JOIN fault_types AS ft ON ft.kod = f.nov_kodu
            WHERE f.status <> 'baglandi'
        """
        if scope:
            fault_sql += " AND (" + scope + ")"

        fault_sql += " ORDER BY f.id DESC"

        for row in db.execute(fault_sql, params):
            faults[row["zona_kodu"]].append(dict(row))

        operator_rows = db.execute("""
            SELECT DISTINCT
                p.kod,
                p.zonalar,
                u.id,
                u.ad
            FROM shift_checks AS sc
            JOIN shifts AS s ON s.id = sc.shift_id
            JOIN users AS u ON u.id = sc.user_id
            JOIN posts AS p ON p.kod = sc.post_kodu
            WHERE s.status = 'aciq'
            ORDER BY p.kod, u.ad
        """)

        for row in operator_rows:
            for zone_code in ZONA_KODU.findall(row["zonalar"]):
                operators[zone_code].append(f"{row['kod']} · {row['ad']}")

    return states, faults, operators


def _docs_qovlugu():
    return current_app.config.get("DOCS_DIR") or os.path.join(os.path.dirname(current_app.root_path), "docs")


def _oxu(fayl, xeberdarliqlar):
    """CSV-ni oxuyur: (sətirlər, sütunlar, problem). Fayl yoxdursa (None, None, None).

    Fayl UTF-8 deyilsə oxunmur (problem qaytarılır). Ayırıcı vergül və ya nöqtəli vergül ola bilər (Excel).
    """
    yol = os.path.join(_docs_qovlugu(), fayl)
    if not os.path.exists(yol):
        return None, None, None
    try:
        with open(yol, encoding="utf-8-sig", newline="") as f:
            metn = f.read()
        basliq = metn.split("\n", 1)[0]
        oxuyucu = csv.DictReader(io.StringIO(metn), delimiter=";" if basliq.count(";") > basliq.count(",") else ",")
        setirler = [{k.strip(): (v or "").strip() for k, v in s.items() if k} for s in oxuyucu]
    except UnicodeDecodeError:
        problem = f"{fayl} UTF-8 deyil, oxunmadı. Faylı “CSV UTF-8” kimi yenidən saxlayın."
        xeberdarliqlar.append(problem)
        return None, None, problem
    except csv.Error as e:
        problem = f"{fayl} oxunmadı: {e}."
        xeberdarliqlar.append(problem)
        return None, None, problem
    zedeli = [next(iter(s.values()), "?") for s in setirler if any(SUAL_HERF.search(v) for v in s.values())]
    if zedeli:
        xeberdarliqlar.append(f"{fayl}: hərflərin yerində “?” var ({', '.join(zedeli[:3])}). "
                              "Fayl hərflər itmiş halda saxlanıb, orijinaldan “CSV UTF-8” kimi yenidən saxlayın.")
    return setirler, [s.strip() for s in (oxuyucu.fieldnames or [])], None


def _elave_fayl(fayl, menbe, lazim, xeberdarliqlar):
    """05 və 06 üçün: (sətirlər, kartda göstəriləcək qeyd). Fayl yoxdursa və ya sütun çatmırsa, sətirlər None olur."""
    setirler, sutunlar, problem = _oxu(fayl, xeberdarliqlar)
    if problem:
        return None, problem
    if setirler is None:
        return None, f"{fayl} hələ yoxdur ({menbe})."
    catmir = [s for s in lazim if s not in sutunlar]
    if catmir:
        qeyd = f"{fayl}-də {', '.join(catmir)} sütunu yoxdur."
        xeberdarliqlar.append(qeyd)
        return None, qeyd
    return setirler, None


def _faiz(deyer, umumi):
    return round(deyer / umumi * 100, 3)


def _merkez(q):
    return q[0] + q[2] / 2, q[1] + q[3] / 2


def _ox_noqteleri(a, b, nov):
    """İki zona (x, y, en, hündürlük) arasında oxun nöqtələri, plan vahidləri ilə. a və ya b None ola bilər (giriş/çıxış)."""
    if a is None:                                   # xaricdən giriş: zonaya yuxarıdan
        x = b[0] + 12
        return [(x, b[1] - 20), (x, b[1] - 3)]
    if b is None:                                   # xaricə çıxış: zonadan aşağı
        x = a[0] + 12
        return [(x, a[1] + a[3] + 2), (x, a[1] + a[3] + 20)]
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    oy1, oy2 = max(ay, by), min(ay + ah, by + bh)
    if oy2 > oy1:                                   # eyni sıra: üfüqi
        y = (oy1 + oy2) / 2
        return [(ax + aw + 2, y), (bx - 3, y)] if bx >= ax + aw else [(ax - 2, y), (bx + bw + 3, y)]
    ox1, ox2 = max(ax, bx), min(ax + aw, bx + bw)
    if ox2 > ox1:                                   # eyni sütun: şaquli
        x = (ox1 + ox2) / 2
        return [(x, ay + ah + 2), (x, by - 3)] if by >= ay + ah else [(x, ay - 2), (x, by + bh + 3)]
    x1, y1 = _merkez(a)                             # künc: üfüqi, sonra şaquli
    x2 = bx + bw / 2
    return [(x1, y1), (x2, y1), (x2, by - 3 if by > y1 else by + bh + 3)]


def _tekrar_noqteleri(qruplar, qutular):
    """Təkrar emal oxları blokların altından U ilə gedir. Eyni zonaya gələnlər pillələnir ki, kəsişməsin:
    yaxın mənbə yuxarı pillədə, uzaq mənbə aşağı pillədə və hədəfin o biri tərəfində bitir."""
    netice = {}
    for haraya, setirler in qruplar.items():
        b = qutular[haraya]
        bx, _ = _merkez(b)
        setirler.sort(key=lambda s: abs(_merkez(qutular[s["haradan"]])[0] - bx))
        alt0 = max([b[1] + b[3]] + [qutular[s["haradan"]][1] + qutular[s["haradan"]][3] for s in setirler]) + 16
        n = len(setirler)
        for i, s in enumerate(setirler):
            a = qutular[s["haradan"]]
            ax, _ = _merkez(a)
            yon = 1 if ax < bx else -1
            alt = alt0 + 10 * i
            son_x = bx + yon * (i - (n - 1) / 2) * 16
            netice[id(s)] = ([(ax, a[1] + a[3] + 2), (ax, alt), (son_x, alt), (son_x, b[1] + b[3] + 3)],
                             alt0 + 10 * (n - 1))
    return netice


def plan_melumati():
    """Səhifə üçün bütün məlumat. Qaytarır: (məlumat, xəbərdarlıqlar)."""
    xeberdarliqlar = []
    zonalar_csv, _, problem = _oxu("01_zonalar.csv", xeberdarliqlar)
    if zonalar_csv is None:
        return None, xeberdarliqlar if problem else ["docs/01_zonalar.csv tapılmadı (B1)."]
    kodlar = {z["kod"] for z in zonalar_csv}

    duzum_csv, _, problem = _oxu("02_plan_duzum.csv", xeberdarliqlar)
    if duzum_csv is None and not problem:
        xeberdarliqlar.append("docs/02_plan_duzum.csv tapılmadı: zonaların plandakı yeri yoxdur.")
    duzum = {s["kod"]: s for s in duzum_csv or []}
    for kod in sorted(set(duzum) - kodlar):
        xeberdarliqlar.append(f"02_plan_duzum.csv: {kod} 01_zonalar.csv-də yoxdur, planda çəkilmir.")

    qurgular, qurgu_qeydi = _elave_fayl("05_qurgular.csv", "B3, T3", ["tag", "ad", "zona_kodu"], xeberdarliqlar)
    postlar, post_qeydi = _elave_fayl("06_postlar.csv", "C1, T1", ["kod", "ad", "zonalar"], xeberdarliqlar)
    for q in qurgular or []:
        if q["zona_kodu"] not in kodlar:
            xeberdarliqlar.append(f"05_qurgular.csv: {q['tag'] or '?'} qurğusunun zonası ({q['zona_kodu'] or 'boş'}) 01_zonalar.csv-də yoxdur.")
    for p in postlar or []:
        yad = [k for k in ZONA_KODU.findall(p["zonalar"]) if k not in kodlar]
        if yad or not ZONA_KODU.findall(p["zonalar"]):
            xeberdarliqlar.append(f"06_postlar.csv: {p['kod'] or '?'} postunun zonaları 01_zonalar.csv ilə uyğun deyil ({p['zonalar'] or 'boş'}).")

    try:
        veziyyet, faults, operators = live_snapshot()
    except sqlite3.Error:
        current_app.logger.exception("Zavod planının canlı məlumatı oxunmadı")
        veziyyet, faults, operators = None, {}, {}
    zonalar, qutular = [], {}
    for z in zonalar_csv:
        z = dict(z)
        zone_code = z["kod"]
        z["veziyyet"] = (
            veziyyet.get(zone_code, "normal") if veziyyet is not None else ""
        )
        z["faults"] = faults.get(zone_code, [])
        z["operators"] = operators.get(zone_code, [])
        z["qurgular"] = None if qurgular is None else [q for q in qurgular if q["zona_kodu"] == z["kod"]]
        z["postlar"] = None if postlar is None else [p for p in postlar if z["kod"] in ZONA_KODU.findall(p["zonalar"])]
        z["qurgu_qeydi"], z["post_qeydi"] = qurgu_qeydi, post_qeydi
        z["uygunsuzluq"] = None
        if z["postlar"] is not None:
            if z.get("post_var") == "bəli" and not z["postlar"]:
                z["uygunsuzluq"] = "Yoxlayın: 01_zonalar.csv-də post_var = bəli, amma 06_postlar.csv-də bu zonaya post bağlanmayıb."
            elif z.get("post_var") != "bəli" and z["postlar"]:
                adlar = ", ".join(p["kod"] for p in z["postlar"])
                z["uygunsuzluq"] = f"Yoxlayın: 01_zonalar.csv-də post_var = {z.get('post_var') or 'boş'}, amma 06_postlar.csv-də zona {adlar} postuna bağlanıb."
        d = duzum.get(z["kod"])
        if d:
            x, y, en, hund = (float(d[k]) for k in ("x", "y", "en", "hundurluk"))
            qutular[z["kod"]] = (x, y, en, hund)
            z["qisa_ad"] = d.get("qisa_ad") or z["ad"]
            z["kicik"] = hund < 90
            z["stil"] = (f"left:{_faiz(x, PLAN_EN)}%;top:{_faiz(y, PLAN_HUNDUR)}%;"
                         f"width:{_faiz(en, PLAN_EN)}%;height:{_faiz(hund, PLAN_HUNDUR)}%")
        elif duzum:
            xeberdarliqlar.append(f"{z['kod']}: 02_plan_duzum.csv-də yeri yoxdur, planda çəkilmir.")
        zonalar.append(z)

    # Oxlar
    axin, _, _ = _oxu("02_plan_axin.csv", xeberdarliqlar)
    duzgun, tekrar_qruplari = [], {}
    for s in axin or []:
        haradan, haraya = s.get("haradan", ""), s.get("haraya", "")
        s["nov"] = s.get("nov") if s.get("nov") in ("esas", "tekrar", "komekci") else "esas"
        yoxdur = [k for k in (haradan, haraya) if k != "-" and k not in qutular]
        if yoxdur or haradan == haraya == "-":
            xeberdarliqlar.append(f"02_plan_axin.csv: {haradan} → {haraya} oxu çəkilmir, zona planda yoxdur.")
            continue
        if s["nov"] == "tekrar" and "-" not in (haradan, haraya):
            tekrar_qruplari.setdefault(haraya, []).append(s)
        duzgun.append(s)
    tekrar = _tekrar_noqteleri(tekrar_qruplari, qutular)

    oxlar, etiketler = [], []
    for s in duzgun:
        a = None if s["haradan"] == "-" else qutular[s["haradan"]]
        b = None if s["haraya"] == "-" else qutular[s["haraya"]]
        if id(s) in tekrar:
            noqteler, en_asagi = tekrar[id(s)]
        else:
            noqteler, en_asagi = _ox_noqteleri(a, b, s["nov"]), None
        oxlar.append({"nov": s["nov"], "noqteler": " ".join(f"{x:g},{y:g}" for x, y in noqteler)})
        if s.get("etiket"):
            (x1, y1), (x2, y2) = noqteler[0], noqteler[-1]
            if en_asagi is not None:                # təkrar emal: ən aşağı xəttin altında
                ex, ey = min(p[0] for p in noqteler), en_asagi + 3
            elif x1 == x2:                          # şaquli ox: sağında
                ex, ey = x1 + 8, (y1 + y2) / 2 - 7
            else:                                   # üfüqi ox: üstündə
                ex, ey = (x1 + x2) / 2 - 20, y1 - 18
            etiketler.append({"metn": s["etiket"], "nov": s["nov"],
                              "stil": f"left:{_faiz(ex, PLAN_EN)}%;top:{_faiz(ey, PLAN_HUNDUR)}%"})

    # Post nöqtələri: yer sütunundakı zona, yoxdursa zonalar-dakı birinci zona; yuxarı kənarın sağında
    noqteler, say = [], {}
    for p in postlar or []:
        kodlar_p = ZONA_KODU.findall(p.get("yer", "")) or ZONA_KODU.findall(p["zonalar"])
        q = qutular.get(kodlar_p[0]) if kodlar_p else None
        if q is None:
            continue
        i = say[kodlar_p[0]] = say.get(kodlar_p[0], -1) + 1
        noqteler.append({"kod": p["kod"], "ad": p["ad"], "zona": kodlar_p[0],
                         "stil": f"left:{_faiz(q[0] + q[2] - 22 - i * 28, PLAN_EN)}%;top:{_faiz(q[1], PLAN_HUNDUR)}%"})

    cem = sum(int(z["sahe_m2"]) for z in zonalar if z.get("sahe_m2", "").isdigit())
    return {"zonalar": zonalar, "oxlar": oxlar, "etiketler": etiketler, "noqteler": noqteler, "cem": cem,
            "canli": veziyyet is not None}, xeberdarliqlar


def _sehife_var(yol):
    return any(r.rule == yol for r in current_app.url_map.iter_rules())


@bp.route("/plan")
@login_required
def plan():
    gorunus = request.args.get("gorunus", SUSMA_GORUNUS)
    if gorunus not in GORUNUSLER:
        gorunus = SUSMA_GORUNUS
    melumat, xeberdarliqlar = plan_melumati()
    secilmis = None
    if melumat:
        secilmis = next((z for z in melumat["zonalar"] if z["kod"] == request.args.get("zona")), None)
    # Kartdakı keçidlər yalnız səhifə artıq varsa göstərilir (struktur və nasazlıq başqa tapşırıqlardır)
    kecidler = {y: _sehife_var(y) for y in ("/struktur", "/nasazliq")}
    return render_template("plan.html", m=melumat, xeberdarliqlar=xeberdarliqlar, gorunus=gorunus,
                           secilmis=secilmis, kecidler=kecidler, plan_olcusu=(PLAN_EN, PLAN_HUNDUR))
