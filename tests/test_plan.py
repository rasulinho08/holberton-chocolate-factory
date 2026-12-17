"""D3 qəbul meyarı: “Hər zona kartı CSV ilə üst-üstə düşür”.

Repo qovluğundan işə salın:

    python -m unittest tests.test_plan -v

Yoxlanır:
  1. docs/ qovluğundakı hər zona üçün /plan?zona=Zxx kartında 01_zonalar.csv-nin bütün sütunları var;
     05_qurgular.csv və 06_postlar.csv varsa, kartdakı qurğu və post siyahısı onlarla eynidir.
  2. Hər zona planda bir dəfə çəkilir, 02_plan_axin.csv-dəki hər sətir üçün bir ox var.
  3. 05 və 06 hələ yoxdursa da, kiçik sınaq faylları ilə birləşdirmə düzgün işləyir.
  4. CSV-lər UTF-8-dir, hərflərin yerində “?” yoxdur.
"""
import csv
import html
import io
import os
import re
import shutil
import tempfile
import unittest

from app import create_app

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
ZONA_KODU = re.compile(r"Z\d{2}")


def oxu(qovluq, fayl):
    yol = os.path.join(qovluq, fayl)
    if not os.path.exists(yol):
        return None
    try:
        with open(yol, encoding="utf-8-sig", newline="") as f:
            metn = f.read()
    except UnicodeDecodeError:
        raise AssertionError(f"{fayl} UTF-8 deyil: “CSV UTF-8” kimi yenidən saxlayın") from None
    basliq = metn.split("\n", 1)[0]
    ayirici = ";" if basliq.count(";") > basliq.count(",") else ","
    return [{k.strip(): (v or "").strip() for k, v in s.items() if k}
            for s in csv.DictReader(io.StringIO(metn), delimiter=ayirici)]


def duz(metn):
    return " ".join(metn.split())


def kart(sehife):
    """Zona kartının HTML-i və təmiz mətni."""
    m = re.search(r'<section class="card zona-karti".*?</section>', sehife, re.S)
    hisse = m.group(0) if m else ""
    return hisse, duz(html.unescape(re.sub(r"<[^>]+>", " ", hisse)))


class PlanTesti(unittest.TestCase):
    qovluq = DOCS

    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, LOGIN_DISABLED=True, DOCS_DIR=self.qovluq)
        self.musteri = self.app.test_client()

    def al(self, unvan):
        cavab = self.musteri.get(unvan)
        self.assertEqual(cavab.status_code, 200, unvan)
        return cavab.get_data(as_text=True)

    def test_csv_fayllari_utf8_ve_herfler_yerindedir(self):
        for fayl in ("01_zonalar.csv", "02_plan_duzum.csv", "02_plan_axin.csv", "05_qurgular.csv", "06_postlar.csv"):
            yol = os.path.join(self.qovluq, fayl)
            if not os.path.exists(yol):
                continue
            with self.subTest(fayl=fayl):
                try:
                    with open(yol, encoding="utf-8-sig") as f:
                        metn = f.read()
                except UnicodeDecodeError:
                    self.fail(f"{fayl} UTF-8 deyil: “CSV UTF-8” kimi yenidən saxlayın")
                m = re.search(r"\w+\?\w+", metn)
                if m:
                    self.fail(f"{fayl}: hərflərin yerində “?” var, məs. “{m.group(0)}”")

    def test_her_zona_karti_csv_ile_ust_uste_dusur(self):
        zonalar = oxu(self.qovluq, "01_zonalar.csv")
        self.assertTrue(zonalar, "01_zonalar.csv tapılmadı")
        qurgular = oxu(self.qovluq, "05_qurgular.csv")
        postlar = oxu(self.qovluq, "06_postlar.csv")
        for z in zonalar:
            with self.subTest(zona=z["kod"]):
                hisse, _ = kart(self.al(f"/plan?zona={z['kod']}"))
                self.assertIn(f'data-zona="{z["kod"]}"', hisse)
                kartda = {k: duz(html.unescape(re.sub(r"<[^>]+>", "", v)))
                          for k, v in re.findall(r'data-sutun="(\w+)"[^>]*>(.*?)</(?:span|p|dd)>', hisse, re.S)}
                for sutun, deyer in z.items():
                    if deyer:
                        self.assertEqual(kartda.get(sutun), duz(deyer), f"{z['kod']}: {sutun}")
                    else:
                        self.assertIn(kartda.get(sutun, ""), ("", "yoxdur"), f"{z['kod']}: {sutun}")
                if postlar is not None:
                    gozlenen = [p["kod"] for p in postlar if z["kod"] in ZONA_KODU.findall(p.get("zonalar", ""))]
                    self.assertEqual(re.findall(r'<li data-post="([^"]+)"', hisse), gozlenen, "postlar")
                if qurgular is not None:
                    gozlenen = [q["tag"] for q in qurgular if q.get("zona_kodu") == z["kod"]]
                    self.assertEqual(re.findall(r'<li data-qurgu="([^"]+)"', hisse), gozlenen, "qurğular")

    def test_plan_zonalar_ve_oxlar(self):
        sehife = self.al("/plan")
        duzum = {s["kod"] for s in oxu(self.qovluq, "02_plan_duzum.csv") or []}
        kodlar = [z["kod"] for z in oxu(self.qovluq, "01_zonalar.csv")]
        for kod in kodlar:
            self.assertEqual(sehife.count(f'data-zona="{kod}"'), 1 if kod in duzum else 0, kod)
        axin = oxu(self.qovluq, "02_plan_axin.csv") or []
        self.assertEqual(sehife.count("<polyline"), len(axin))
        yuxari = sehife.split('<div class="plan-duzum">')[0]
        xeberdarliqlar = [html.unescape(x) for x in re.findall(r'bildiris--xeberdarliq" role="status">(.*?)</div>', yuxari)]
        self.assertEqual(xeberdarliqlar, [], "CSV-lərdə problem var (/plan səhifəsinin yuxarısında da görünür)")

    def test_01_ve_06_bir_birine_uygundur(self):
        if oxu(self.qovluq, "06_postlar.csv") is None:
            self.skipTest("06_postlar.csv hələ yoxdur (C1)")
        sehv = []
        for z in oxu(self.qovluq, "01_zonalar.csv"):
            hisse, metn = kart(self.al(f"/plan?zona={z['kod']}"))
            if "Yoxlayın:" in metn:
                sehv.append(f"{z['kod']}: " + metn.split("Yoxlayın:")[1].split(" Sahə ")[0].strip())
        self.assertEqual(sehv, [], "post_var (01) ilə 06_postlar.csv-nin zonalar sütunu uyğun deyil")

    def test_gorunusler(self):
        self.assertIn('class="z g-', self.al("/plan?gorunus=gigiyena"))
        self.assertIn('class="z z', self.al("/plan?gorunus=veziyyet"))
        self.assertIn('class="z g-', self.al("/plan?gorunus=sehv"))


class SinaqFayllariIlePlanTesti(PlanTesti):
    """05 və 06 hələ yoxdursa da birləşdirməni yoxlamaq üçün: 01 + D3 faylları + 3 sətirlik sınaq faylları."""

    @classmethod
    def setUpClass(cls):
        cls.qovluq = tempfile.mkdtemp()
        for fayl in ("01_zonalar.csv", "02_plan_duzum.csv", "02_plan_axin.csv"):
            shutil.copy(os.path.join(DOCS, fayl), cls.qovluq)
        zonalar = oxu(DOCS, "01_zonalar.csv")
        bagli = [z["kod"] for z in zonalar if z.get("post_var") == "bəli"]
        with open(os.path.join(cls.qovluq, "06_postlar.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["kod", "ad", "zonalar", "qurgular", "yer", "novbede_nefer", "vezife_kodu", "sebeb"])
            yarim = len(bagli) // 2
            w.writerow(["P01", "Sınaq postu 1", ";".join(bagli[:yarim]), "", bagli[0], "1", "OPER", "sınaq"])
            w.writerow(["P02", "Sınaq postu 2", ", ".join(bagli[yarim:]), "", "", "1", "OPER", "sınaq"])
        with open(os.path.join(cls.qovluq, "05_qurgular.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["tag", "ad", "zona_kodu", "tip", "funksiya", "kritiklik", "menbe"])
            w.writerow([f"{bagli[0]}-SNQ-01", "Sınaq qurğusu 1", bagli[0], "sınaq", "", "A", "sınaq"])
            w.writerow([f"{bagli[0]}-SNQ-02", "Sınaq qurğusu 2", bagli[0], "sınaq", "", "B", "sınaq"])
            w.writerow([f"{bagli[-1]}-SNQ-01", "Sınaq qurğusu 3", bagli[-1], "sınaq", "", "C", "sınaq"])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.qovluq, ignore_errors=True)

    def test_post_noqteleri(self):
        sehife = self.al("/plan")
        self.assertEqual(sorted(re.findall(r'class="pd"[^>]*data-post="([^"]+)"', sehife)), ["P01", "P02"])


if __name__ == "__main__":
    unittest.main()
