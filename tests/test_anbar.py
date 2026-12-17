"""E5, E6, F5 · Anbar API-si və ekranları testləri.

E5: qalıq yalnız hərəkətlərin cəmidir; filtrlər; inventarizasiya düzəlişi.
E6: məxaric yalnız icradakı işin texnikindən, nasazlığa bağlanır; mədaxil; minimumdan aşağı xəbərdarlığı (🔔).
F5: sifariş siyahısı qalıqlarla üst-üstə düşür; sərfiyyat hissə → qurğu.
Ekranlar brauzerdə yoxlanıb (docs/anbar_e5_e6_f5.md). Müvəqqəti SQLite DB; instance/zavod.db-yə toxunulmur.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

from app import models
from tests.test_e4_ekranlar import E4Base

KOK = Path(__file__).resolve().parent.parent
RULMAN = "SP-RUL-0003"  # 15_qaliqlar.csv: qalıq 2, min 2, max 6 (eskizdəki nümunə)


class AnbarBase(E4Base):
    def anbar_melumat(self, cavab):
        m = re.search(r'<script type="application/json" id="anbar-melumat">(.*?)</script>', cavab.get_data(as_text=True), re.S)
        self.assertIsNotNone(m, "anbar-melumat tapılmadı")
        return json.loads(m.group(1))

    def sql_qaliq(self, kod):
        return self.db_bir("SELECT COALESCE(SUM(miqdar), 0) FROM stock_moves WHERE ehtiyat_hisse_kodu = ?", kod)[0]

    def hisse(self, kod):
        r = self.client.get(f"/api/stock/parts?code={kod}")
        self.assertEqual(r.status_code, 200, r.get_json())
        return r.get_json()["data"]["parts"][0]

    def hereket_sayi(self):
        return self.db_bir("SELECT COUNT(*) FROM stock_moves")[0]

    def icradaki_nasazliq(self, texnik="mexanik_a", basla=True):
        """Operator konşun reduktorunda nasazlıq açır, texnik qəbul edir (və işə başlayır)."""
        self.login("oper_a1")
        r = self.api_post("/api/faults", {
            "zone_code": "Z05", "equipment_tag": "Z05-KON-01", "component_tag": "Z05-KON-01-GB01",
            "fault_code": "NZ-RED-01", "description": "Reduktordan səs gəlir", "has_downtime": True,
        })
        self.assertEqual(r.status_code, 201, r.get_json())
        no = r.get_json()["data"]["fault"]["id"]
        self.login(texnik)
        self.assertEqual(self.api_post(f"/api/faults/{no}/accept", {}).status_code, 200)
        if basla:
            self.assertEqual(self.api_post(f"/api/faults/{no}/start", {}).status_code, 200)
        return no

    def mexaric(self, no, miqdar=1, kod=RULMAN):
        return self.api_post("/api/stock/issue", {"fault_id": no, "part_code": kod, "quantity": miqdar})


class GirisTestleri(AnbarBase):
    def test_girissiz_401(self):
        for url in ("/api/stock/parts", "/api/stock/moves", "/api/stock/orders", "/api/stock/consumption", "/api/stock/csrf"):
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 401)
                self.assertFalse(r.get_json()["success"])

    def test_anbar_huququ_olmayanlar_403(self):
        for login in ("oper_a1", "laborant1", "admin1"):
            with self.subTest(login=login):
                self.login(login)
                self.assertEqual(self.client.get("/api/stock/parts").status_code, 403)
                for url in ("/anbar", "/anbar/hereket", "/anbar/hesabat"):
                    self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_oxuyanlar_ve_menyu(self):
        for login in ("bas_muh1", "nov_reis_a", "mexanik_a", "anbardar1"):
            with self.subTest(login=login):
                self.login(login)
                self.assertEqual(self.client.get("/api/stock/parts").status_code, 200)
                for url in ("/anbar", "/anbar/hereket", "/anbar/hesabat"):
                    r = self.client.get(url)
                    self.assertEqual(r.status_code, 200, url)
                    self.assertIn('href="/anbar"', r.get_data(as_text=True))  # menyuda “Anbar”


class QaliqTestleri(AnbarBase):
    def test_qaliq_hereketlerin_cemidir(self):
        self.login("anbardar1")
        d = self.client.get("/api/stock/parts").get_json()["data"]
        self.assertEqual(d["summary"]["total"], self.db_bir("SELECT COUNT(*) FROM spare_parts")[0])
        for h in d["parts"]:
            self.assertEqual(h["balance"], self.sql_qaliq(h["code"]), h["code"])
            gozlenen = "below_min" if h["balance"] < h["min"] else "at_min" if h["balance"] == h["min"] else "normal"
            self.assertEqual(h["state"], gozlenen, h["code"])
        sira = [{"below_min": 0, "at_min": 1, "normal": 2}[h["state"]] for h in d["parts"]]
        self.assertEqual(sira, sorted(sira))

    def test_filtrler(self):
        self.login("mexanik_a")
        r = self.client.get("/api/stock/parts?q=firlanan").get_json()["data"]["parts"]  # “fırlanan”
        self.assertIn("SP-AKT-0001", [h["code"] for h in r])
        r = self.client.get("/api/stock/parts?category=Rulman").get_json()["data"]["parts"]
        self.assertTrue(r and all(h["category"] == "Rulman" for h in r))
        r = self.client.get("/api/stock/parts?state=at_min").get_json()["data"]["parts"]
        self.assertTrue(r and all(h["balance"] == h["min"] for h in r))
        self.assertEqual(self.client.get("/api/stock/parts?state=bos").status_code, 400)


class MexaricTestleri(AnbarBase):
    def test_texnik_oz_icradaki_isinden_goturur(self):
        no = self.icradaki_nasazliq()
        evvel = self.hisse(RULMAN)["balance"]
        r = self.mexaric(no)
        self.assertEqual(r.status_code, 201, r.get_json())
        d = r.get_json()["data"]
        self.assertEqual(d["part"]["balance"], evvel - 1)
        self.assertEqual(d["part"]["balance"], self.sql_qaliq(RULMAN))
        self.assertTrue(d["below_min"])
        self.assertIn("anbardar və baş mühəndis", r.get_json()["message"])
        self.assertEqual((d["move"]["type"], d["move"]["quantity"], d["move"]["fault"]["id"]), ("issue", -1, no))
        self.assertEqual(d["move"]["fault"]["component_tag"], "Z05-KON-01-GB01")
        self.assertEqual(d["move"]["user"]["login"], "mexanik_a")
        siyahi = self.client.get(f"/api/stock/moves?fault_id={no}").get_json()["data"]["moves"]
        self.assertEqual([m["id"] for m in siyahi], [d["move"]["id"]])

    def test_qaydalar(self):
        no = self.icradaki_nasazliq(basla=False)  # qəbul edilib, icrada deyil
        r = self.mexaric(no)
        self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (409, "FAULT_NOT_IN_PROGRESS"))
        self.assertEqual(self.api_post(f"/api/faults/{no}/start", {}).status_code, 200)
        sayi = self.hereket_sayi()
        r = self.mexaric(no, miqdar=3)  # qalıq 2
        self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (409, "INSUFFICIENT_STOCK"))
        for pis in (0, -1, "1", 1.5, True, None):
            with self.subTest(miqdar=pis):
                self.assertEqual(self.mexaric(no, miqdar=pis).status_code, 400)
        self.assertEqual(self.mexaric(no, kod="SP-YOX-0000").status_code, 404)
        self.assertEqual(self.mexaric(999999).status_code, 404)
        r = self.client.post("/api/stock/issue", json={"fault_id": no, "part_code": RULMAN, "quantity": 1})
        self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (400, "CSRF_INVALID"))
        self.assertEqual(self.hereket_sayi(), sayi)  # heç biri yazılmayıb

    def test_basqasi_goture_bilmez(self):
        no = self.icradaki_nasazliq()
        for login in ("mexanik_b", "anbardar1", "nov_reis_a", "bas_muh1"):
            with self.subTest(login=login):
                self.login(login)
                self.assertEqual(self.mexaric(no).status_code, 403)


class MedaxilDuzelisTestleri(AnbarBase):
    def test_medaxil(self):
        self.login("anbardar1")
        evvel = self.hisse(RULMAN)["balance"]
        r = self.api_post("/api/stock/receipt", {"part_code": RULMAN, "quantity": 4, "note": "qaimə № 1245"})
        self.assertEqual(r.status_code, 201, r.get_json())
        d = r.get_json()["data"]
        self.assertEqual((d["move"]["type"], d["move"]["quantity"], d["part"]["balance"]), ("receipt", 4, evvel + 4))
        self.assertEqual(self.api_post("/api/stock/receipt", {"part_code": RULMAN, "quantity": 1, "note": "x"}).status_code, 400)
        self.assertEqual(self.api_post("/api/stock/receipt", {"part_code": RULMAN, "quantity": 0, "note": "qaimə"}).status_code, 400)
        self.login("mexanik_a")
        self.assertEqual(self.api_post("/api/stock/receipt", {"part_code": RULMAN, "quantity": 1, "note": "qaimə"}).status_code, 403)

    def test_duzelis(self):
        self.login("anbardar1")
        kod = "SP-FLT-0001"
        qaliq = self.hisse(kod)["balance"]
        r = self.api_post("/api/stock/adjustment", {"part_code": kod, "actual_quantity": qaliq - 1,
                                                    "system_quantity": qaliq, "reason": "sayımda 1 ədəd az çıxdı"})
        self.assertEqual(r.status_code, 201, r.get_json())
        d = r.get_json()["data"]
        self.assertEqual((d["difference"], d["move"]["type"], d["part"]["balance"]), (-1, "adjustment", qaliq - 1))
        self.assertEqual(d["move"]["note"], "sayımda 1 ədəd az çıxdı")
        hallar = [
            ({"actual_quantity": qaliq - 1, "reason": "yenə sayım"}, 400, "NO_DIFFERENCE"),
            ({"actual_quantity": qaliq, "system_quantity": qaliq, "reason": "köhnə rəqəm"}, 409, "STOCK_CHANGED"),
            ({"actual_quantity": qaliq, "reason": "az"}, 400, "VALIDATION_ERROR"),
            ({"actual_quantity": -1, "reason": "mənfi say"}, 400, "VALIDATION_ERROR"),
        ]
        for elave, status, kodu in hallar:
            with self.subTest(elave=elave):
                r = self.api_post("/api/stock/adjustment", {"part_code": kod, **elave})
                self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (status, kodu))
        self.login("mexanik_a")
        self.assertEqual(self.api_post("/api/stock/adjustment", {"part_code": kod, "actual_quantity": 0, "reason": "sayım fərqi"}).status_code, 403)

    def test_hereket_deyisdirilmir_ve_silinmir(self):
        self.login("anbardar1")
        for metod in ("put", "patch", "delete"):
            with self.subTest(metod=metod):
                self.assertEqual(getattr(self.client, metod)("/api/stock/moves").status_code, 405)

    def test_tarixce_filtrleri(self):
        no = self.icradaki_nasazliq()
        self.mexaric(no)
        self.login("anbardar1")
        self.api_post("/api/stock/receipt", {"part_code": RULMAN, "quantity": 4, "note": "qaimə № 7"})
        d = self.client.get(f"/api/stock/moves?part_code={RULMAN}").get_json()["data"]
        self.assertEqual([m["type"] for m in d["moves"]], ["receipt", "issue", "initial"])  # yenidən köhnəyə
        d = self.client.get("/api/stock/moves?type=issue").get_json()["data"]
        self.assertEqual(d["total"], 1)
        self.assertEqual(d["moves"][0]["fault"]["component_tag"], "Z05-KON-01-GB01")  # anbardarın səhər yoxlaması
        dunen = (date.today() - timedelta(days=3)).isoformat()
        self.assertEqual(self.client.get(f"/api/stock/moves?type=issue&until={dunen}").get_json()["data"]["total"], 0)
        self.assertEqual(self.client.get("/api/stock/moves?since=dunen").status_code, 400)
        self.assertEqual(self.client.get("/api/stock/moves?type=hamisi").status_code, 400)


class HesabatTestleri(AnbarBase):
    def test_sifaris_siyahisi_qaliqlarla_ust_uste_dusur(self):
        no = self.icradaki_nasazliq()
        self.mexaric(no)  # 2 → 1, min 2
        self.login("bas_muh1")
        d = self.client.get("/api/stock/orders").get_json()["data"]
        asagi = self.client.get("/api/stock/parts?state=below_min").get_json()["data"]["parts"]
        self.assertEqual(sorted(s["code"] for s in d["orders"]), sorted(h["code"] for h in asagi))
        for s in d["orders"]:
            self.assertEqual(s["order_quantity"], s["max"] - s["balance"])
            self.assertEqual(s["balance"], self.sql_qaliq(s["code"]))
        rulman = next(s for s in d["orders"] if s["code"] == RULMAN)
        self.assertEqual((rulman["balance"], rulman["order_quantity"]), (1, 5))
        self.assertEqual(d["count"], len(d["orders"]))

    def test_serfiyyat(self):
        no = self.icradaki_nasazliq()
        self.mexaric(no)
        self.mexaric(no)
        self.login("anbardar1")
        d = self.client.get("/api/stock/consumption").get_json()["data"]
        setir = next(r for r in d["rows"] if r["part"]["code"] == RULMAN)
        self.assertEqual((setir["equipment"]["tag"], setir["quantity"], setir["issues"]), ("Z05-KON-01", 2, 2))
        self.assertEqual(d["total_issues"], 2)
        kohne = (date.today() - timedelta(days=60)).isoformat()
        d = self.client.get(f"/api/stock/consumption?since={kohne}&until={kohne}").get_json()["data"]
        self.assertEqual(d["rows"], [])
        self.assertEqual(self.client.get("/api/stock/consumption?since=2026-13-01").status_code, 400)


class XeberdarliqTestleri(AnbarBase):
    def zeng(self, login):
        self.login(login)
        html = self.client.get("/anbar/hereket").get_data(as_text=True)
        m = re.search(r'<a class="hd-zeng" href="([^"]*)"[^>]*>.*?(?:<span class="hd-say">(\d+)</span>)?\s*</a>', html, re.S)
        self.assertIsNotNone(m)
        return m.group(1), int(m.group(2) or 0)

    def test_minimumdan_asagi_dusende_anbardar_ve_bas_muhendis_gorur(self):
        self.assertEqual(self.zeng("anbardar1")[1], 0)
        no = self.icradaki_nasazliq()
        self.mexaric(no)
        for login in ("anbardar1", "bas_muh1"):
            with self.subTest(login=login):
                self.assertEqual(self.zeng(login), ("/anbar?asagi=1", 1))
        self.assertEqual(self.zeng("mexanik_a")[1], 0)
        self.login("anbardar1")
        self.api_post("/api/stock/receipt", {"part_code": RULMAN, "quantity": 5, "note": "qaimə № 8"})
        self.assertEqual(self.zeng("anbardar1")[1], 0)  # mədaxildən sonra xəbərdarlıq getdi


class EkranTestleri(AnbarBase):
    def test_kartdan_mexaric_sehifesi(self):
        no = self.icradaki_nasazliq()
        m = self.anbar_melumat(self.client.get(f"/anbar/hereket?nasazliq={no}"))
        self.assertEqual((m["sekme"], m["sekmeler"]), ("mexaric", ["mexaric", "tarixce"]))
        f = m["nasazliq"]
        self.assertNotIn("xeta", f)
        self.assertEqual((f["komponent_tag"], f["esas_hisse"], f["status"]), ("Z05-KON-01-GB01", "SP-RED-0001", "in_progress"))
        self.login("mexanik_b")
        f = self.anbar_melumat(self.client.get(f"/anbar/hereket?nasazliq={no}"))["nasazliq"]
        self.assertIn("xeta", f)
        self.assertNotIn("komponent_tag", f)  # başqa texnikə təfərrüat verilmir
        self.login("anbardar1")
        m = self.anbar_melumat(self.client.get(f"/anbar/hereket?nasazliq={no}"))
        self.assertIsNone(m["nasazliq"])
        self.assertEqual(m["sekmeler"], ["medaxil", "duzelis", "tarixce"])
        self.assertEqual(m["nasazliq_url"], "")  # anbardar üçün nasazlıq nömrəsi adi mətndir

    def test_icrada_olmayan_is(self):
        no = self.icradaki_nasazliq(basla=False)
        f = self.anbar_melumat(self.client.get(f"/anbar/hereket?nasazliq={no}"))["nasazliq"]
        self.assertIn("İşə başla", f["xeta"])

    def test_nasazliq_kartinda_anbar_bayragi(self):
        no = self.icradaki_nasazliq()
        self.assertTrue(self.melumat(self.client.get(f"/nasazliq/{no}"))["anbar_oxu"])
        self.assertEqual(self.melumat(self.client.get(f"/nasazliq/{no}"))["ehtiyat_url"], "/anbar/hereket")
        self.login("oper_a1")
        self.assertFalse(self.melumat(self.client.get(f"/nasazliq/{no}"))["anbar_oxu"])

    def test_js_ve_openapi(self):
        js = (KOK / "app/static/js/anbar.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", js)
        self.login("anbardar1")
        html = self.client.get("/anbar").get_data(as_text=True)
        self.assertLess(html.index("js/ortaq.js"), html.index("js/anbar.js"))
        self.assertIn("+ Mədaxil", html)
        r = self.client.get("/openapi/anbar.yaml")
        self.assertEqual(r.status_code, 200)
        r.close()
        self.login("mexanik_a")
        self.assertNotIn("+ Mədaxil", self.client.get("/anbar").get_data(as_text=True))


if __name__ == "__main__":
    import unittest
    unittest.main()
