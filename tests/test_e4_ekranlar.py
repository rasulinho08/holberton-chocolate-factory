"""E4 · Nasazlıq ekranları (T5) testləri.

Səhifə marşrutları, rollara görə giriş, səhifəyə verilən məlumat, E2 ilə əlaqə və JS-in
təhlükəsizlik qaydası yoxlanır. Ekranların özü brauzerdə yoxlanıb (docs/e4_nasazliq_ekranlari.md, bölmə 4).
E4 API-sinin öz testləri T4-ündür; burada yalnız ekranların söykəndiyi əlaqə (çeklist bəndi → nasazlıq) yoxlanır.
Müvəqqəti SQLite DB işlədilir; instance/zavod.db-yə toxunulmur.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import seed as seed_mod
from app import create_app, models

KOK = Path(__file__).resolve().parent.parent
TEST_PAROL = "E4-Test-Parolu-123!"


class E4Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="e4ekran_"))
        cls.db = cls.tmp / "zavod.db"
        with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
            seed_mod.seed_database(cls.db, reset=False)
        cls.app = create_app({"TESTING": True, "SECRET_KEY": "e4-ekran-test", "DB_PATH": str(cls.db)})

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        conn = models.connect(self.db)
        try:
            # İlkin qalıqlar (seed, 15_qaliqlar.csv) qalır; nasazlığa bağlı və sonrakı hərəkətlər silinir
            conn.execute("DELETE FROM stock_moves WHERE nov <> 'ilkin'")
            for cedvel in ("handover_stops", "handover_production", "handovers", "shift_checks", "work_logs", "faults", "shifts"):
                conn.execute(f"DELETE FROM {cedvel}")
            conn.commit()
        finally:
            conn.close()
        self.client = self.app.test_client()

    def login(self, login):
        self.client = self.app.test_client()
        self.client.get("/login")
        with self.client.session_transaction() as s:
            token = s.get("_csrf_token")
        r = self.client.post("/login", data={"login": login, "parol": TEST_PAROL, "csrf_token": token})
        self.assertEqual(r.status_code, 302, (login, r.status_code))

    def api_post(self, url, payload):
        with self.client.session_transaction() as s:
            token = s.get("_csrf_token")
        return self.client.post(url, json=payload, headers={"X-CSRF-Token": token})

    def melumat(self, cavab):
        html = cavab.get_data(as_text=True)
        m = re.search(r'<script type="application/json" id="nasazliq-melumat">(.*?)</script>', html, re.S)
        self.assertIsNotNone(m, "nasazliq-melumat tapılmadı")
        return json.loads(m.group(1))

    def db_bir(self, sql, *params):
        conn = models.connect(self.db)
        try:
            return conn.execute(sql, params).fetchone()
        finally:
            conn.close()

    def novbe_ac_ve_p04_yox(self):
        """Rəis A növbəni açır, operator A1 P04-ün 2-ci bəndinə “yox” + “Nasazlıq açıram” yazır."""
        self.login("nov_reis_a")
        r = self.api_post("/api/shifts/open", {"brigade": "A"})
        self.assertEqual(r.status_code, 201, r.get_json())
        self.login("oper_a1")
        bend = self.db_bir("SELECT id FROM checklist WHERE post_kodu = 'P04' AND sira = 2")[0]
        r = self.api_post("/api/shifts/checklists/P04", {"answers": [
            {"item_id": bend, "answer": "no", "note": "Konşun reduktorundan güclü səs gəlir", "action": "fault_reported"},
        ]})
        self.assertEqual(r.status_code, 200, r.get_json())
        return self.db_bir("SELECT id FROM shift_checks WHERE bend_id = ?", bend)[0]


class E4MarsrutTestleri(E4Base):
    def test_girissiz_login_sehifesine(self):
        r = self.client.get("/nasazliq")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login?next=%2Fnasazliq", r.headers["Location"])

    def test_huququ_olmayan_rollar_403(self):
        for login in ("anbardar1", "admin1"):
            self.login(login)
            for url in ("/nasazliq", "/nasazliq/yeni", "/nasazliq/1"):
                self.assertEqual(self.client.get(url).status_code, 403, (login, url))

    def test_bas_muhendis_oxuyur_bildirmir(self):
        self.login("bas_muh1")
        r = self.client.get("/nasazliq")
        m = self.melumat(r)
        self.assertEqual(m["ekran"], "siyahi")
        self.assertFalse(m["yaza_biler"])
        self.assertNotIn("+ Yeni nasazlıq", r.get_data(as_text=True))
        self.assertEqual(self.client.get("/nasazliq/yeni").status_code, 403)
        m = self.melumat(self.client.get("/nasazliq/7"))
        self.assertEqual((m["ekran"], m["fault_id"]), ("kart", 7))

    def test_operator_siyahi_ve_yeni(self):
        self.login("oper_a1")
        r = self.client.get("/nasazliq")
        self.assertIn('href="/nasazliq/yeni">+ Yeni nasazlıq', r.get_data(as_text=True))
        self.assertTrue(self.melumat(r)["yaza_biler"])
        self.assertEqual(self.melumat(self.client.get("/nasazliq/yeni"))["ekran"], "yeni")

    def test_menyuda_nasazliqlar(self):
        for login in ("oper_a1", "mexanik_a", "laborant1", "nov_reis_a"):
            self.login(login)
            html = self.client.get("/nasazliq").get_data(as_text=True)
            self.assertRegex(html, r'<a href="/nasazliq" class="on" aria-current="page">Nasazlıqlar</a>', login)

    def test_statik_fayllar(self):
        self.login("mexanik_a")
        html = self.client.get("/nasazliq").get_data(as_text=True)
        self.assertLess(html.index("/static/js/ortaq.js"), html.index("/static/js/nasazliq.js"))
        self.assertIn("/static/css/nasazliq.css", html)
        for url in ("/static/js/ortaq.js", "/static/js/nasazliq.js", "/static/css/nasazliq.css"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()


class E4MelumatTestleri(E4Base):
    def test_struktur_adlari_ve_kritiklik(self):
        self.login("mexanik_a")
        s = self.melumat(self.client.get("/nasazliq"))["struktur"]
        self.assertEqual(s["qurgular"]["Z05-KON-01"], ["Konş", "Z05", "A"])
        self.assertEqual(s["komponentler"]["Z05-KON-01-GB01"], ["Reduktor", "Reduktor"])
        self.assertTrue(s["zonalar"]["Z05"])

    def test_forma_komponentden_dolu_acilir(self):
        self.login("oper_a1")
        m = self.melumat(self.client.get("/nasazliq/yeni?komponent=Z05-KON-01-GB01"))
        self.assertEqual(m["ilkin"], {"komponent": "Z05-KON-01-GB01", "qurgu": "Z05-KON-01", "zona": "Z05"})
        m = self.melumat(self.client.get("/nasazliq/yeni?qurgu=Z05-NAS-01"))
        self.assertEqual(m["ilkin"], {"qurgu": "Z05-NAS-01", "zona": "Z05"})
        for sehv in ("komponent=%3Cb%3E", "qurgu=Z05-YOX-99", "zona=Z99", "cek=abc"):
            m = self.melumat(self.client.get("/nasazliq/yeni?" + sehv))
            self.assertEqual(m["ilkin"], {}, sehv)
            self.assertIsNone(m["cek"], sehv)

    def test_qeyd_html_kimi_dusmur(self):
        self.login("oper_a1")
        html = self.client.get("/nasazliq/yeni?qeyd=%3C/script%3E%3Cb%3Ex").get_data(as_text=True)
        self.assertNotIn("</script><b>x", html)
        self.assertIn("\\u003c/script\\u003e\\u003cb\\u003ex", html)

    def test_cekden_acilan_forma(self):
        cek_id = self.novbe_ac_ve_p04_yox()
        self.login("oper_a1")
        m = self.melumat(self.client.get(f"/nasazliq/yeni?cek={cek_id}&post=P04&qebul=P04"))
        cek = m["cek"]
        self.assertEqual((cek["id"], cek["sira"], cek["post"]["kod"]), (cek_id, 2, "P04"))
        self.assertIn("Konş", cek["bend"])
        self.assertEqual(cek["qeyd"], "Konşun reduktorundan güclü səs gəlir")
        self.assertIn("Z05-KON-01", cek["post"]["qurgular"])
        self.assertIsNone(cek["nasazliq_id"])
        self.assertEqual(m["ilkin"]["qebul"], "P04")
        self.assertEqual([p["kod"] for p in m["postlar"]], ["P04"])
        # bəndi başqa operator görmür, rəis görür (E4 API-si kimi)
        self.login("oper_a2")
        self.assertIsNone(self.melumat(self.client.get(f"/nasazliq/yeni?cek={cek_id}"))["cek"])
        self.login("nov_reis_a")
        self.assertEqual(self.melumat(self.client.get(f"/nasazliq/yeni?cek={cek_id}"))["cek"]["id"], cek_id)

    def test_texnikler_yalniz_reisin_kartinda(self):
        self.login("nov_reis_a")
        texnikler = self.melumat(self.client.get("/nasazliq/1"))["texnikler"]
        self.assertIn(("Cavid A.", "MEXANIK", "A"), [(t["ad"], t["rol"], t["briqada"]) for t in texnikler])
        self.assertEqual({t["rol"] for t in texnikler}, {"ELEKTRIK", "AVTOMAT", "MEXANIK"})
        self.login("mexanik_a")
        self.assertEqual(self.melumat(self.client.get("/nasazliq/1"))["texnikler"], [])

    def test_cari_novbe(self):
        self.login("mexanik_a")
        self.assertIsNone(self.melumat(self.client.get("/nasazliq"))["novbe"])
        self.login("nov_reis_a")
        self.api_post("/api/shifts/open", {"brigade": "A", "started_at": "2026-11-29T06:58:00+04:00"})
        self.login("mexanik_a")
        self.assertEqual(self.melumat(self.client.get("/nasazliq"))["novbe"],
                         {"briqada": "A", "baslama": "2026-11-29T06:58:00+04:00"})


class E4E2ElaqeTestleri(E4Base):
    def test_e2_nasazliq_kecidlerini_alir(self):
        self.login("oper_a1")
        html = self.client.get("/novbe/qebul").get_data(as_text=True)
        m = json.loads(re.search(r'id="novbe-melumat">(.*?)</script>', html, re.S).group(1))
        self.assertEqual((m["nasazliq_url"], m["nasazliq_kart_url"]), ("/nasazliq/yeni", "/nasazliq/"))
        self.assertLess(html.index("/static/js/ortaq.js"), html.index("/static/js/novbe.js"))

    def test_cek_bendi_nasazliga_baglanir(self):
        """Ekranların söykəndiyi əlaqə: forma shift_check_id göndərir, E1 çeklistdə fault_id qaytarır."""
        cek_id = self.novbe_ac_ve_p04_yox()
        self.login("oper_a1")
        r = self.api_post("/api/faults", {
            "zone_code": "Z05", "equipment_tag": "Z05-KON-01", "component_tag": "Z05-KON-01-GB01",
            "fault_code": "NZ-RED-01", "description": "Konşun reduktorundan güclü səs gəlir",
            "has_downtime": True, "shift_check_id": cek_id,
        })
        self.assertEqual(r.status_code, 201, r.get_json())
        fault_id = r.get_json()["data"]["fault"]["id"]
        cavablar = self.client.get("/api/shifts/checklists/P04").get_json()["data"]["items"]
        cavab = next(i["existing_answer"] for i in cavablar if i["existing_answer"] and i["existing_answer"]["id"] == cek_id)
        self.assertEqual(cavab["fault_id"], fault_id)
        # forma ikinci dəfə açılanda bəndin nasazlığını göstərir
        m = self.melumat(self.client.get(f"/nasazliq/yeni?cek={cek_id}"))
        self.assertEqual(m["cek"]["nasazliq_id"], fault_id)
        self.assertEqual(self.client.get(f"/nasazliq/{fault_id}").status_code, 200)


class E4JsTestleri(unittest.TestCase):
    def test_js_html_yazmir(self):
        for ad in ("ortaq.js", "nasazliq.js", "novbe.js"):
            js = (KOK / "app" / "static" / "js" / ad).read_text(encoding="utf-8")
            for qadagan in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
                self.assertNotIn(qadagan, js, ad)


if __name__ == "__main__":
    unittest.main()
