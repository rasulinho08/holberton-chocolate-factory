"""E2 · Növbə ekranları (T5) testləri.

Səhifə marşrutları, rollara görə giriş, başlıqdakı növbə nişanı, səhifəyə verilən məlumat
və novbe.js-in təhlükəsizlik qaydası yoxlanır. Ekranların özü brauzerdə yoxlanıb
(docs/e2_novbe_ekranlari.md, bölmə 5). Müvəqqəti SQLite DB işlədilir; instance/zavod.db-yə toxunulmur.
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
from app.novbe import novbe_pencere, qisa_ad

KOK = Path(__file__).resolve().parent.parent
TEST_PAROL = "E2-Test-Parolu-123!"


class E2Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="e2test_"))
        cls.db = cls.tmp / "zavod.db"
        with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
            seed_mod.seed_database(cls.db, reset=False)
        cls.app = create_app({"TESTING": True, "SECRET_KEY": "e2-test-acari", "DB_PATH": str(cls.db)})

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        conn = models.connect(self.db)
        try:
            for cedvel in ("handover_stops", "handover_production", "handovers", "shift_checks", "work_logs", "shifts"):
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
        """Səhifəyə verilən #novbe-melumat JSON-u."""
        m = re.search(r'<script type="application/json" id="novbe-melumat">(.*?)</script>', cavab.get_data(as_text=True), re.S)
        self.assertIsNotNone(m, "novbe-melumat tapılmadı")
        return json.loads(m.group(1))


class E2MarsrutTestleri(E2Base):
    def test_girissiz_login_sehifesine_yonlendirir(self):
        r = self.client.get("/novbe/qebul")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login?next=%2Fnovbe%2Fqebul", r.headers["Location"])

    def test_novbe_huququ_olmayan_rol_403_alir(self):
        self.login("anbardar1")
        for url in ("/novbe/qebul", "/novbe/qebul/P01", "/novbe/tehvil", "/novbe/tarixce", "/novbe/tarixce/1"):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_operator_ceklist_ekranini_gorur(self):
        self.login("oper_a1")
        r = self.client.get("/novbe/qebul")
        self.assertEqual(r.status_code, 200)
        self.assertIn('data-ekran="ceklist"', r.get_data(as_text=True))
        m = self.melumat(r)
        self.assertEqual((m["rol"], m["briqada"], m["post"]), ("OPER", "A", ""))
        self.assertTrue(m["yaza_biler"])
        self.assertFalse(m["tesdiq_ede_biler"])

    def test_post_unvani_postu_secir(self):
        self.login("oper_a1")
        m = self.melumat(self.client.get("/novbe/qebul/P04"))
        self.assertEqual((m["ekran"], m["post"]), ("ceklist", "P04"))
        self.assertEqual(self.client.get("/novbe/qebul/X1").status_code, 404)
        self.assertEqual(self.client.get("/novbe/qebul/p04").status_code, 404)

    def test_novbe_reisi_panel_ve_tehvil_gorur(self):
        self.login("nov_reis_a")
        m = self.melumat(self.client.get("/novbe/qebul"))
        self.assertEqual(m["ekran"], "panel")
        self.assertTrue(m["tesdiq_ede_biler"])
        m = self.melumat(self.client.get("/novbe/tehvil"))
        self.assertEqual(m["ekran"], "tehvil")
        # təhvil ekranı növbəti briqadanın rəisini göstərmək üçün heyəti alır
        self.assertEqual(m["heyet"]["B"]["reis"], "Kamran E.")
        self.assertIn("Samir T. (elektrik)", m["heyet"]["A"]["texnikler"])

    def test_bas_muhendis_oxuyur_yaza_bilmir(self):
        self.login("bas_muh1")
        m = self.melumat(self.client.get("/novbe/qebul"))
        self.assertEqual(m["ekran"], "panel")
        self.assertFalse(m["yaza_biler"])
        self.assertFalse(m["tesdiq_ede_biler"])
        self.assertEqual(self.client.get("/novbe/tehvil").status_code, 200)

    def test_operator_tehvil_ekranina_girmir(self):
        self.login("oper_a1")
        self.assertEqual(self.client.get("/novbe/tehvil").status_code, 403)

    def test_tarixce_ve_detal(self):
        self.login("oper_a1")
        self.assertEqual(self.melumat(self.client.get("/novbe/tarixce"))["ekran"], "tarixce")
        m = self.melumat(self.client.get("/novbe/tarixce/7"))
        self.assertEqual((m["ekran"], m["novbe_id"]), ("detal", 7))

    def test_novbe_qebula_yonlendirir(self):
        self.login("oper_a1")
        r = self.client.get("/novbe")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/novbe/qebul"))

    def test_menyuda_novbe_bendi_gorunur(self):
        self.login("oper_a1")
        html = self.client.get("/novbe/qebul").get_data(as_text=True)
        self.assertRegex(html, r'<a href="/novbe/qebul" class="on" aria-current="page">Növbə</a>')

    def test_tablar_rola_goredir(self):
        self.login("oper_a1")
        html = self.client.get("/novbe/qebul").get_data(as_text=True)
        self.assertNotIn('href="/novbe/tehvil"', html)
        self.login("nov_reis_a")
        html = self.client.get("/novbe/qebul").get_data(as_text=True)
        self.assertIn('href="/novbe/tehvil"', html)

    def test_statik_fayllar(self):
        self.login("oper_a1")
        html = self.client.get("/novbe/qebul").get_data(as_text=True)
        self.assertIn("/static/js/novbe.js", html)
        self.assertIn("/static/css/novbe.css", html)
        for url in ("/static/js/novbe.js", "/static/css/novbe.css"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()


class E2NisanTestleri(E2Base):
    def test_novbe_yoxdursa_nisan_bunu_deyir(self):
        self.login("oper_a1")
        html = self.client.get("/novbe/qebul").get_data(as_text=True)
        self.assertIn("Açıq növbə yoxdur", html)
        self.assertIsNone(self.melumat(self.client.get("/novbe/qebul"))["aktiv"])

    def test_nisan_aktiv_novbeni_gosterir(self):
        self.login("nov_reis_a")
        r = self.api_post("/api/shifts/open", {"brigade": "A", "started_at": "2026-12-08T06:55:00+04:00"})
        self.assertEqual(r.status_code, 201, r.get_json())
        self.login("oper_b1")  # başqa briqada da nişanı görür
        r = self.client.get("/novbe/qebul")
        self.assertIn("Briqada A · 07:00–15:00 · qəbulda", r.get_data(as_text=True))
        self.assertEqual(self.melumat(r)["aktiv"],
                         {"briqada": "A", "status": "receiving", "novbe": "Növbə 1", "saat": "07:00–15:00"})

    def test_nisan_diger_sehifelerde_de_gorunur(self):
        self.login("nov_reis_a")
        self.api_post("/api/shifts/open", {"brigade": "A", "started_at": "2026-12-08T15:02:00+04:00"})
        html = self.client.get("/plan").get_data(as_text=True)
        self.assertIn("Briqada A · 15:00–23:00 · qəbulda", html)


class E2KomekciTestleri(unittest.TestCase):
    def test_novbe_pencere_en_yaxin_deyisme(self):
        hallar = {
            "2026-12-08T07:05:00+04:00": ("Növbə 1", "07:00–15:00"),
            "2026-12-08T06:50:00+04:00": ("Növbə 1", "07:00–15:00"),
            "2026-12-08T14:55:00+04:00": ("Növbə 2", "15:00–23:00"),
            "2026-12-08T23:10:00+04:00": ("Növbə 3", "23:00–07:00"),
            "2026-12-09T00:30:00+04:00": ("Növbə 3", "23:00–07:00"),
            "2026-12-08 15:00": ("Növbə 2", "15:00–23:00"),
        }
        for vaxt, gozlenen in hallar.items():
            self.assertEqual(novbe_pencere(vaxt), gozlenen, vaxt)
        self.assertIsNone(novbe_pencere("vaxt deyil"))

    def test_qisa_ad(self):
        self.assertEqual(qisa_ad("Elvin Memmedov"), "Elvin M.")
        self.assertEqual(qisa_ad("Elvin"), "Elvin")
        self.assertEqual(qisa_ad(None), "")


class E2TehlukesizlikTestleri(E2Base):
    def test_ad_html_kimi_sehifeye_dusmur(self):
        conn = models.connect(self.db)
        try:
            conn.execute(
                "INSERT INTO users (login, ad, parol_hash, vezife_kodu, briqada) VALUES (?,?,?,?,?)",
                ("pis_ad", "</script><img/src=x/onerror=alert(1)>", "-", "MEXANIK", "C"),  # boşluqsuz: ad qısaldılmır
            )
            conn.commit()
            self.login("nov_reis_a")
            html = self.client.get("/novbe/tehvil").get_data(as_text=True)
            self.assertNotIn("</script><img", html)
            self.assertIn("\\u003c/script\\u003e", html)
        finally:
            conn.execute("DELETE FROM users WHERE login = 'pis_ad'")
            conn.commit()
            conn.close()

    def test_js_html_yazmir(self):
        js = (KOK / "app" / "static" / "js" / "novbe.js").read_text(encoding="utf-8")
        for qadagan in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(qadagan, js)


if __name__ == "__main__":
    unittest.main()
