"""E4 · Nasazlıq backend API avtomatlaşdırılmış testləri.

Bütün testlər müvəqqəti SQLite bazasında işləyir;
instance/zavod.db faylına toxunmur.

İşə salma::

    python -m unittest tests.test_e4_api -v

Yaradıldı: E4 FINALIZATION mərhələsi.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import seed as seed_mod
from app import create_app, models

KOK = Path(__file__).resolve().parent.parent
BAKU = timezone(timedelta(hours=4))
TEST_PAROL = "E4-API-Test-Parolu-123!"
SECRET = "e4-api-test-secret"


class E4Base(unittest.TestCase):
    """Ortak quruluş: müvəqqəti DB, app, test client."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="e4api_"))
        cls.db = cls.tmp / "zavod.db"
        with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
            seed_mod.seed_database(cls.db, reset=False)
        cls.app = create_app(
            {"TESTING": True, "SECRET_KEY": SECRET, "DB_PATH": str(cls.db)}
        )
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        # E1 və E4 runtime cədvällərini test arasında təmizləyir.
        conn = models.connect(self.db)
        try:
            for t in [
                "faults",
                "shift_checks",
                "shifts",
                "handovers",
                "handover_production",
                "handover_stops",
                "work_logs",
                "stock_moves",
            ]:
                try:
                    conn.execute(f"DELETE FROM {t}")
                except Exception:
                    pass
            conn.commit()
        finally:
            conn.close()
        self.client = self.app.test_client()

    # ------------------------------------------------------------------ #
    # Yardımcı metodlar
    # ------------------------------------------------------------------ #
    def _csrf_from_session(self):
        with self.client.session_transaction() as s:
            return s.get("_csrf_token")

    def login(self, login: str, parol: str = TEST_PAROL):
        self.client = self.app.test_client()
        self.client.get("/login")
        token = self._csrf_from_session() or "test-csrf"
        r = self.client.post(
            "/login",
            data={"login": login, "parol": parol, "csrf_token": token},
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 302, (login, r.status_code, r.data[:200]))
        c = self.client.get("/api/faults/csrf")
        if c.status_code == 200:
            self.csrf = c.get_json()["data"]["csrf_token"]
        else:
            self.csrf = self._csrf_from_session() or token
        return r

    def logout(self):
        token = self._csrf_from_session()
        return self.client.post("/logout", data={"csrf_token": token})

    def post_json(self, url, payload, csrf=True):
        headers = {"Content-Type": "application/json"}
        if csrf:
            token = getattr(self, "csrf", None) or self._csrf_from_session()
            headers["X-CSRF-Token"] = token
        return self.client.post(url, json=payload, headers=headers)

    def patch_json(self, url, payload, csrf=True):
        headers = {"Content-Type": "application/json"}
        if csrf:
            token = getattr(self, "csrf", None) or self._csrf_from_session()
            headers["X-CSRF-Token"] = token
        return self.client.patch(url, json=payload, headers=headers)

    def get_json(self, url):
        return self.client.get(url)

    def _user_id(self, login: str) -> int:
        conn = models.connect(self.db)
        try:
            row = conn.execute(
                "SELECT id FROM users WHERE login = ?", (login,)
            ).fetchone()
            return row["id"] if row else None
        finally:
            conn.close()

    def _get_csrf_for_client(self, client):
        """Verilmiş test client üçün CSRF token alır."""
        client.get("/login")
        with client.session_transaction() as s:
            token = s.get("_csrf_token") or "test-csrf"
        r = client.get("/api/faults/csrf")
        if r.status_code == 200:
            return r.get_json()["data"]["csrf_token"]
        return token


# ==================================================================== #
# 1. Autentifikasiya
# ==================================================================== #
class E4AuthTests(E4Base):
    def test_giris_olmadan_api_sorgu_401(self):
        for url in (
            "/api/faults",
            "/api/faults/csrf",
            "/api/faults/options",
            "/api/faults/types",
            "/api/faults/1",
            "/api/faults/my-jobs",
        ):
            with self.subTest(url=url):
                client = self.app.test_client()
                r = client.get(url)
                self.assertEqual(r.status_code, 401, (url, r.status_code))
                self.assertFalse(r.get_json()["success"])

    def test_giris_olmadan_yazma_emeliyyati_401(self):
        client = self.app.test_client()
        r = client.post(
            "/api/faults",
            json={
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "test",
                "has_downtime": False,
            },
        )
        self.assertEqual(r.status_code, 401)

    def test_icazesiz_rol_403(self):
        # ANBARDAR nasazliq modulunda "-" icazəsi.anim
        self.login("anbardar1")
        r = self.get_json("/api/faults")
        self.assertEqual(r.status_code, 403)

        r = self.client.get("/api/faults/csrf")
        self.assertEqual(r.status_code, 403)

    def test_her_rol_csrf_alya_bilir(self):
        # Bütün rollar CSRF token almalıdır (oxu icazəsi olanlar).
        for login in ("oper_a1", "mexanik_a", "elektrik_a", "avtomat_a", "nov_reis_a"):
            with self.subTest(login=login):
                self.login(login)
                r = self.client.get("/api/faults/csrf")
                self.assertEqual(r.status_code, 200, login)
                self.assertIn("csrf_token", r.get_json()["data"])


# ==================================================================== #
# 2. Seçimlər: zonalar, qurğular, komponentlər, kataloq
# ==================================================================== #
class E4OptionsTests(E4Base):
    def setUp(self):
        super().setUp()
        self.login("oper_a1")

    def test_options_bos(self):
        r = self.get_json("/api/faults/options")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertIsInstance(data["zones"], list)
        self.assertIsInstance(data["equipment"], list)
        self.assertIsInstance(data["components"], list)
        self.assertEqual(data["equipment"], [])
        self.assertEqual(data["components"], [])

    def test_options_zone_ile(self):
        r = self.get_json("/api/faults/options?zone_code=Z05")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertGreater(len(data["zones"]), 0)
        for eq in data["equipment"]:
            self.assertEqual(eq["zone_code"], "Z05")

    def test_options_yanlis_zone(self):
        r = self.get_json("/api/faults/options?zone_code=ZZ99")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"]["code"], "ZONE_NOT_FOUND")

    def test_options_equipment_tag(self):
        r = self.get_json("/api/faults/options?equipment_tag=Z05-KON-01")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(len(data["equipment"]), 5)
        self.assertTrue(any(e["tag"] == "Z05-KON-01" for e in data["equipment"]))
        self.assertGreater(len(data["components"]), 0)

    def test_options_zone_has_multiple_equipment(self):
        # Z05-də 5 qurğu var
        r = self.get_json("/api/faults/options?zone_code=Z05")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(len(data["equipment"]), 5)

    def test_options_yanlis_equipment(self):
        r = self.get_json("/api/faults/options?equipment_tag=ZZ-YY-99")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"]["code"], "EQUIPMENT_NOT_FOUND")

    def test_options_zone_ve_equipment_mismatch(self):
        r = self.get_json("/api/faults/options?zone_code=Z01&equipment_tag=Z05-KON-01")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(
            r.get_json()["error"]["code"], "VALIDATION_ERROR"
        )


class E4TypesTests(E4Base):
    def setUp(self):
        super().setUp()
        self.login("oper_a1")

    def test_types_kataloq(self):
        r = self.get_json("/api/faults/types")
        self.assertEqual(r.status_code, 200)
        types = r.get_json()["data"]["fault_types"]
        self.assertGreater(len(types), 0)
        for ft in types:
            self.assertIn("code", ft)
            self.assertIn("category", ft)
            self.assertIn("name", ft)
            self.assertIn("symptom", ft)
            self.assertIn("target_role", ft)
            self.assertIn(ft["target_role"], ("ELEKTRIK", "AVTOMAT", "MEXANIK"))

    def test_types_category_filter(self):
        r = self.get_json("/api/faults/types?category=Reduktor")
        self.assertEqual(r.status_code, 200)
        types = r.get_json()["data"]["fault_types"]
        for ft in types:
            self.assertEqual(ft["category"], "Reduktor")

    def test_types_target_role_filter(self):
        r = self.get_json("/api/faults/types?target_role=MEXANIK")
        self.assertEqual(r.status_code, 200)
        types = r.get_json()["data"]["fault_types"]
        for ft in types:
            self.assertEqual(ft["target_role"], "MEXANIK")

    def test_types_yanlis_target_role(self):
        r = self.get_json("/api/faults/types?target_role=NOV_REIS")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "VALIDATION_ERROR")


# ==================================================================== #
# 3. Nasazlıq yaradılması
# ==================================================================== #
class E4CreateTests(E4Base):
    def _payload(self, **overrides):
        base = {
            "zone_code": "Z05",
            "equipment_tag": "Z05-KON-01",
            "fault_code": "NZ-RED-01",
            "description": "Konşun reduktorunda qeyri-adi səs.",
            "has_downtime": True,
        }
        base.update(overrides)
        return base

    def test_create_operator(self):
        self.login("oper_a1")
        r = self.post_json("/api/faults", self._payload())
        self.assertEqual(r.status_code, 201, r.get_json())
        data = r.get_json()["data"]["fault"]
        self.assertEqual(data["status"], "open")
        self.assertEqual(data["zone_code"], "Z05")
        self.assertEqual(data["equipment_tag"], "Z05-KON-01")
        self.assertEqual(data["fault_code"], "NZ-RED-01")
        self.assertTrue(data["has_downtime"])
        self.assertIsNotNone(data["opened_by"])
        self.assertEqual(data["opened_by"]["login"], "oper_a1")

    def test_create_laborant(self):
        self.login("laborant1")
        r = self.post_json("/api/faults", self._payload())
        self.assertEqual(r.status_code, 201, r.get_json())

    def test_create_nov_reis(self):
        self.login("nov_reis_a")
        r = self.post_json("/api/faults", self._payload())
        self.assertEqual(r.status_code, 201, r.get_json())

    def test_create_texnik(self):
        self.login("mexanik_a")
        r = self.post_json("/api/faults", self._payload())
        self.assertEqual(r.status_code, 201, r.get_json())

    def test_create_component_null(self):
        self.login("oper_a1")
        payload = self._payload(component_tag=None)
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 201, r.get_json())
        self.assertIsNone(r.get_json()["data"]["fault"]["component_tag"])

    def test_create_component_tag_valid(self):
        self.login("oper_a1")
        payload = self._payload(component_tag="Z05-KON-01-GB01")
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 201, r.get_json())
        self.assertEqual(
            r.get_json()["data"]["fault"]["component_tag"], "Z05-KON-01-GB01"
        )

    def test_create_component_mismatch(self):
        # Z05-KON-01-GB01 reduktorudur, amma NZ-MOT-01 elektrik mühürkü üçün
        self.login("oper_a1")
        payload = self._payload(
            component_tag="Z05-KON-01-GB01", fault_code="NZ-MOT-01"
        )
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "VALIDATION_ERROR")

    def test_create_yanlis_zone(self):
        self.login("oper_a1")
        payload = self._payload(zone_code="ZZ99")
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"]["code"], "ZONE_NOT_FOUND")

    def test_create_yanlis_equipment(self):
        self.login("oper_a1")
        payload = self._payload(equipment_tag="ZZ-YY-99")
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"]["code"], "EQUIPMENT_NOT_FOUND")

    def test_create_yanlis_fault_code(self):
        self.login("oper_a1")
        payload = self._payload(fault_code="ZZ-YY-99")
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"]["code"], "FAULT_TYPE_NOT_FOUND")

    def test_create_equipment_not_in_zone(self):
        # Z05-KON-01 Z05-dədir, Z01 soruşur
        self.login("oper_a1")
        payload = self._payload(zone_code="Z01", equipment_tag="Z05-KON-01")
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "VALIDATION_ERROR")

    def test_create_bos_tesvir(self):
        self.login("oper_a1")
        payload = self._payload(description="")
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 400)

    def test_create_yashirin_has_downtime(self):
        self.login("oper_a1")
        payload = self._payload(has_downtime=False)
        r = self.post_json("/api/faults", payload)
        self.assertEqual(r.status_code, 201, r.get_json())
        self.assertFalse(r.get_json()["data"]["fault"]["has_downtime"])

    def test_create_csrf_yoxdusa_400(self):
        self.login("oper_a1")
        # CSRF header olmadan
        r = self.client.post(
            "/api/faults",
            json=self._payload(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "CSRF_INVALID")


# ==================================================================== #
# 4. Avtomatik yönləndirmə (target_role)
# ==================================================================== #
class E4RoutingTests(E4Base):
    def _open_and_create(self, login, fault_code="NZ-RED-01", equipment="Z05-KON-01"):
        self.login(login)
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": equipment,
                "fault_code": fault_code,
                "description": "Test səs.",
                "has_downtime": False,
            },
        )
        self.assertEqual(r.status_code, 201, r.get_json())
        return r.get_json()["data"]["fault"]["id"]

    def test_mexanic_redux(self):
        fault_id = self._open_and_create("oper_a1")
        # NZ-RED-01 target_role=MEXANIK
        self.login("mexanik_a")
        r = self.get_json(f"/api/faults/{fault_id}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["fault"]["target_role"], "MEXANIK")

    def test_elektrik_motor(self):
        fault_id = self._open_and_create("oper_a1", fault_code="NZ-MOT-01")
        self.login("elektrik_a")
        r = self.get_json(f"/api/faults/{fault_id}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["fault"]["target_role"], "ELEKTRIK")

    def test_avtomat_klapan(self):
        fault_id = self._open_and_create("oper_a1", fault_code="NZ-VAL-01")
        self.login("avtomat_a")
        r = self.get_json(f"/api/faults/{fault_id}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["fault"]["target_role"], "AVTOMAT")

    def test_yeniden_yaradilan_fault_kecme(self):
        # EIA status axanı: aciq → qebul → icrada → baglandi
        fault_id = self._open_and_create("oper_a1")

        # Başqa texnik qəbul edə bilməz (farklı role)
        self.login("elektrik_a")  # ELEKTRIK, fault MEXANIK
        r = self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.assertEqual(r.status_code, 403)

        # MEXANIK qəbul edir
        self.login("mexanik_a")
        r = self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(r.get_json()["data"]["fault"]["status"], "accepted")

        # Başqa MEXANIK qəbul edə bilməz (parallel qəbul - yalnız biri uğurla)
        self.login("mexanik_b")
        r = self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.assertEqual(r.status_code, 409)

        # MEXANIK başlayır
        self.login("mexanik_a")
        r = self.post_json(f"/api/faults/{fault_id}/start", {})
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(r.get_json()["data"]["fault"]["status"], "in_progress")

        # Başqa texnik başlayara bilməz
        self.login("mexanik_b")
        r = self.post_json(f"/api/faults/{fault_id}/start", {})
        self.assertEqual(r.status_code, 403)

        # MEXANIK bağlayır (has_downtime=False olduğu üçün 0)
        self.login("mexanik_a")
        r = self.post_json(
            f"/api/faults/{fault_id}/close",
            {
                "cause": "Reduktor yağı dəyişdirildi.",
                "work_performed": "Yağlama və sınaq aparıldı.",
                "downtime_minutes": 0,
            },
        )
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(r.get_json()["data"]["fault"]["status"], "closed")
        self.assertEqual(r.get_json()["data"]["fault"]["downtime_minutes"], 0)


# ==================================================================== #
# 5. Status keçidləri və yanlış cəhdlər
# ==================================================================== #
class E4StatusTests(E4Base):
    def _create_and_accept(self, operator="oper_a1", tech="mexanik_a"):
        self.login(operator)
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Status keçidi testi.",
                "has_downtime": False,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]
        self.login(tech)
        r = self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.assertEqual(r.status_code, 200)
        return fault_id

    def test_close_before_start_409(self):
        fault_id = self._create_and_accept()
        self.login("mexanik_a")
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c", "work_performed": "w", "downtime_minutes": 0,
        })
        self.assertEqual(r.status_code, 409)

    def test_close_after_start_success(self):
        fault_id = self._create_and_accept()
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/start", {})
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "Korpus sızması.",
            "work_performed": "Klapandan sızma aradan qaldırıldı.",
            "downtime_minutes": 0,
        })
        self.assertEqual(r.status_code, 200, r.get_json())
        fault = r.get_json()["data"]["fault"]
        self.assertEqual(fault["status"], "closed")
        self.assertEqual(fault["cause"], "Korpus sızması.")
        self.assertEqual(fault["work_performed"], "Klapandan sızma aradan qaldırıldı.")
        self.assertEqual(fault["downtime_minutes"], 0)

    def test_closed_fault_cannot_be_closed_again(self):
        fault_id = self._create_and_accept()
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/start", {})
        self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c", "work_performed": "w", "downtime_minutes": 0,
        })
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c2", "work_performed": "w2", "downtime_minutes": 0,
        })
        self.assertEqual(r.status_code, 409)

    def test_close_missing_cause_400(self):
        fault_id = self._create_and_accept()
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/start", {})
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "work_performed": "sadece iş"
        })
        self.assertEqual(r.status_code, 400)

    def test_close_missing_work_performed_400(self):
        fault_id = self._create_and_accept()
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/start", {})
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "sadece səbəb"
        })
        self.assertEqual(r.status_code, 400)

    def test_close_negative_downtime_400(self):
        fault_id = self._create_and_accept()
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/start", {})
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c", "work_performed": "w", "downtime_minutes": -1,
        })
        self.assertEqual(r.status_code, 400)

    def test_close_dayanma_yoxdursa_downtime_sifir_400(self):
        # has_downtime=False olan fault, close-də downtime_minutes=5 verilir → 400
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Yox dayanma.",
                "has_downtime": False,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.post_json(f"/api/faults/{fault_id}/start", {})
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c", "work_performed": "w", "downtime_minutes": 5,
        })
        self.assertEqual(r.status_code, 400)

    def test_baska_texnik_idare_403(self):
        fault_id = self._create_and_accept("oper_a1", "mexanik_a")
        # mexanik_b accept cəhd edər (409 çünki artıq mexanik_a tərəfindən qəbul edildi)
        self.login("mexanik_b")
        r = self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.assertEqual(r.status_code, 409)

        # İndi mexanik_a start edər
        self.login("mexanik_a")
        r = self.post_json(f"/api/faults/{fault_id}/start", {})
        self.assertEqual(r.status_code, 200)

        # mexanik_b close cəhd edir → 403 (cari texnik mexanik_a)
        self.login("mexanik_b")
        r = self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c", "work_performed": "w", "downtime_minutes": 5,
        })
        self.assertEqual(r.status_code, 403)

    def test_sequential_accept_yeksan_uchi_ugurlu(self):
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Yan accepter.",
                "has_downtime": False,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]

        # İki MEXANIK ardıcıl qəbul cəhd edər (tek test client)
        self.login("mexanik_a")
        r1 = self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.login("mexanik_b")
        r2 = self.post_json(f"/api/faults/{fault_id}/accept", {})

        statuses = sorted([r1.status_code, r2.status_code])
        self.assertEqual(statuses, [200, 409])
        # Uğurlu olanın texnik_id-i fault-a yazılıb
        conn = models.connect(self.db)
        try:
            row = conn.execute(
                "SELECT texnik_id FROM faults WHERE id = ?", (fault_id,)
            ).fetchone()
            self.assertIsNotNone(row["texnik_id"])
        finally:
            conn.close()

    def test_parallel_accept_real_concurrency(self):
        """Həqiqi concurrency: iki müstəqil client eyni anda qəbul cəhd edir."""
        # Nasazlıq yaradır
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Həqiqi parallel qəbul testi.",
                "has_downtime": False,
            },
        )
        self.assertEqual(r.status_code, 201)
        fault_id = r.get_json()["data"]["fault"]["id"]

        # İki müstəqil Flask test client (her biri öz sessiyaya malikdir)
        client_a = self.app.test_client()
        client_b = self.app.test_client()

        # MEXANIK_A üçün login + CSRF
        client_a.get("/login")
        csrf_a_token = self._get_csrf_for_client(client_a)
        r = client_a.post(
            "/login",
            data={"login": "mexanik_a", "parol": TEST_PAROL, "csrf_token": csrf_a_token},
        )
        self.assertEqual(r.status_code, 302, f"mexanik_a login: {r.status_code}")
        csrf_a = self._get_csrf_for_client(client_a)

        # MEXANIK_B üçün login + CSRF
        client_b.get("/login")
        csrf_b_token = self._get_csrf_for_client(client_b)
        r = client_b.post(
            "/login",
            data={"login": "mexanik_b", "parol": TEST_PAROL, "csrf_token": csrf_b_token},
        )
        self.assertEqual(r.status_code, 302, f"mexanik_b login: {r.status_code}")
        csrf_b = self._get_csrf_for_client(client_b)

        barrier = threading.Barrier(2, timeout=10)
        results = {}

        def _accept(client, csrf_token, name):
            barrier.wait(timeout=10)
            try:
                resp = client.post(
                    f"/api/faults/{fault_id}/accept",
                    json={},
                    headers={
                        "Content-Type": "application/json",
                        "X-CSRF-Token": csrf_token,
                    },
                )
                body = None
                try:
                    body = resp.get_json()
                except Exception:
                    body = None
                return name, resp.status_code, body
            except Exception as exc:
                return name, None, str(exc)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(_accept, client_a, csrf_a, "mexanik_a"),
                executor.submit(_accept, client_b, csrf_b, "mexanik_b"),
            ]
            for future in as_completed(futures, timeout=15):
                name, status, body = future.result()
                results[name] = (status, body)

        # İki cavab da HTTP 500 olmamalıdır
        for name, (status, body) in results.items():
            self.assertIsNotNone(status, f"{name}: cavab yoxdur (timeout)")
            self.assertNotEqual(status, 500, f"{name}: HTTP 500 (server xətası)")

        # Yalnız biri 200, digərini 409 qaytarmalıdır
        statuses = sorted([v[0] for v in results.values() if v[0] is not None])
        self.assertEqual(statuses, [200, 409], f"Cavab statusları: {results}")

        # Bazada yalnız bir texnik təyin edilib
        conn = models.connect(self.db)
        try:
            row = conn.execute(
                "SELECT texnik_id, status FROM faults WHERE id = ?", (fault_id,)
            ).fetchone()
            self.assertIsNotNone(row, "Nasazlıq bazada tapılmadı")
            self.assertEqual(row["status"], "qebul")
            self.assertIsNotNone(row["texnik_id"], "Heç bir texnik təyin edilməyib")
        finally:
            conn.close()


# ==================================================================== #
# 6. Siyahı, filtrlər, pagination, my-jobs
# ==================================================================== #
class E4ListTests(E4Base):
    def _create_several(self, login="oper_a1"):
        self.login(login)
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor səs"),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması"),
            ("Z05-NAS-01", "NZ-NAS-01", "Nasos sızması"),
            ("Z05-KON-01", "NZ-MOT-01", "Mühürkü qızması"),
            ("Z05-KON-01", "NZ-MOT-04", "Mühürkü işləmir"),
            ("Z05-KON-01", "NZ-VAL-01", "Klapan açılmır"),
        ]
        for eq, code, desc in specs:
            r = self.post_json(
                "/api/faults",
                {
                    "zone_code": "Z05",
                    "equipment_tag": eq,
                    "fault_code": code,
                    "description": desc,
                    "has_downtime": True,
                },
            )
            self.assertEqual(r.status_code, 201, r.get_json())
            ids.append(r.get_json()["data"]["fault"]["id"])
        return ids

    def test_list_all(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(data["total"], 6)
        self.assertEqual(len(data["faults"]), 6)
        self.assertEqual(data["limit"], 50)
        self.assertEqual(data["offset"], 0)

    def test_list_pagination(self):
        self._create_several()
        self.login("nov_reis_a")
        r1 = self.get_json("/api/faults?limit=2&offset=0")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(len(r1.get_json()["data"]["faults"]), 2)
        self.assertEqual(r1.get_json()["data"]["total"], 6)

        r2 = self.get_json("/api/faults?limit=2&offset=2")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(len(r2.get_json()["data"]["faults"]), 2)

        r3 = self.get_json("/api/faults?limit=2&offset=4")
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(len(r3.get_json()["data"]["faults"]), 2)

    def test_list_limit_max_200(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults?limit=201")
        self.assertEqual(r.status_code, 400)

    def test_list_limit_min_1(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults?limit=0")
        self.assertEqual(r.status_code, 400)

    def test_list_filter_by_status(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults?status=open")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["total"], 6)

    def test_list_filter_by_equipment(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults?equipment_tag=Z05-KON-01")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["total"], 5)

    def test_list_filter_by_target_role(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults?target_role=ELEKTRIK")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["total"], 2)

    def test_list_filter_by_date_from(self):
        self._create_several()
        self.login("nov_reis_a")
        r = self.get_json("/api/faults?date_from=2020-01-01")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["total"], 6)

    def test_list_operator_sees_own_and_post(self):
        # oper_a1 creates 3, oper_a2 creates 3
        self.login("oper_a1")
        ids_a1 = []
        for i in range(3):
            r = self.post_json(
                "/api/faults",
                {
                    "zone_code": "Z05",
                    "equipment_tag": "Z05-KON-01",
                    "fault_code": "NZ-RED-01",
                    "description": f"op a1 #{i}",
                    "has_downtime": False,
                },
            )
            self.assertEqual(r.status_code, 201)
            ids_a1.append(r.get_json()["data"]["fault"]["id"])

        self.login("oper_a2")
        ids_a2 = []
        for i in range(3):
            r = self.post_json(
                "/api/faults",
                {
                    "zone_code": "Z05",
                    "equipment_tag": "Z05-KON-01",
                    "fault_code": "NZ-RED-02",
                    "description": f"op a2 #{i}",
                    "has_downtime": False,
                },
            )
            self.assertEqual(r.status_code, 201)
            ids_a2.append(r.get_json()["data"]["fault"]["id"])

        # oper_a1 öz bildirdiklərini görür (scoped)
        self.login("oper_a1")
        r = self.get_json("/api/faults")
        self.assertEqual(r.status_code, 200)
        ids = [f["id"] for f in r.get_json()["data"]["faults"]]
        for fid in ids_a1:
            self.assertIn(fid, ids)

    def test_my_jobs_tech(self):
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Texkin işi.",
                "has_downtime": False,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]

        self.login("mexanik_a")
        # Hələ accept edilməyib, my-jobs-da açılmış və target_role=MEXANIK olmalıdır
        r = self.get_json("/api/faults/my-jobs")
        self.assertEqual(r.status_code, 200)
        jobs = r.get_json()["data"]["faults"]
        self.assertTrue(any(j["id"] == fault_id for j in jobs))

        # Accept etdikten sonra my-jobs-da görünür (texnik_id = mexanik_a, status=qebul)
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/accept", {})
        r = self.get_json("/api/faults/my-jobs")
        self.assertEqual(r.status_code, 200)
        jobs = r.get_json()["data"]["faults"]
        self.assertTrue(any(j["id"] == fault_id and j["status"] == "accepted" for j in jobs))

    def test_my_jobs_nov_reis(self):
        self._create_several("oper_a1")
        self.login("nov_reis_a")
        r = self.get_json("/api/faults/my-jobs")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["data"]["total"], 6)


# ==================================================================== #
# 7. Get fault by id + object-level visibility
# ==================================================================== #
class E4GetTests(E4Base):
    def test_get_by_id(self):
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Get by id testi.",
                "has_downtime": True,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]

        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{fault_id}")
        self.assertEqual(r.status_code, 200)
        fault = r.get_json()["data"]["fault"]
        self.assertEqual(fault["id"], fault_id)
        self.assertEqual(fault["description"], "Get by id testi.")
        self.assertEqual(fault["status"], "open")

    def test_get_nonexistent_404(self):
        self.login("nov_reis_a")
        r = self.get_json("/api/faults/999999")
        self.assertEqual(r.status_code, 404)

    def test_object_visibility_oper(self):
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Operator A1 fault.",
                "has_downtime": False,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]

        # oper_a2 aynı postu görmür (OPER scoped)
        self.login("oper_a2")
        r = self.get_json(f"/api/faults/{fault_id}")
        self.assertEqual(r.status_code, 403)

    def test_object_visibility_bas_muh(self):
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "BAS_MUH görür.",
                "has_downtime": False,
            },
        )
        fault_id = r.get_json()["data"]["fault"]["id"]

        self.login("bas_muh1")  # BAS_MUH
        r = self.get_json(f"/api/faults/{fault_id}")
        self.assertEqual(r.status_code, 200)


# ==================================================================== #
# 8. NOV_REIS komponent və texnik təyini
# ==================================================================== #
class E4NovReisTests(E4Base):
    def _create_open_fault(self):
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Komponent təyini testi.",
                "has_downtime": False,
            },
        )
        return r.get_json()["data"]["fault"]["id"]

    def test_set_component_nov_reis(self):
        fault_id = self._create_open_fault()
        self.login("nov_reis_a")
        r = self.patch_json(
            f"/api/faults/{fault_id}/component",
            {"component_tag": "Z05-KON-01-GB01"},
        )
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(
            r.get_json()["data"]["fault"]["component_tag"], "Z05-KON-01-GB01"
        )

    def test_set_component_texnik_403(self):
        fault_id = self._create_open_fault()
        self.login("mexanik_a")
        r = self.patch_json(
            f"/api/faults/{fault_id}/component",
            {"component_tag": "Z05-KON-01-GB01"},
        )
        self.assertEqual(r.status_code, 403)

    def test_set_component_closed_fault_409(self):
        # Accept-start-close sonra component təyin edilməyə çalışır
        fault_id = self._create_open_fault()
        self.login("nov_reis_a")
        self.patch_json(f"/api/faults/{fault_id}/component", {
            "component_tag": "Z05-KON-01-GB01",
        })
        # İndi accept-start-close
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.post_json(f"/api/faults/{fault_id}/start", {})
        self.post_json(f"/api/faults/{fault_id}/close", {
            "cause": "c", "work_performed": "w", "downtime_minutes": 0,
        })
        # Yenidən component təyin cəhd (status baglandi)
        self.login("nov_reis_a")
        r = self.patch_json(
            f"/api/faults/{fault_id}/component",
            {"component_tag": "Z05-KON-01-GB01"},
        )
        self.assertEqual(r.status_code, 409)

    def test_set_component_invalid_category_400(self):
        fault_id = self._create_open_fault()
        self.login("nov_reis_a")
        r = self.patch_json(
            f"/api/faults/{fault_id}/component",
            {"component_tag": "Z05-KON-01-M01"},  # motor, fault reduktor
        )
        self.assertEqual(r.status_code, 400)

    def test_assign_technician_nov_reis(self):
        fault_id = self._create_open_fault()
        self.login("nov_reis_a")
        r = self.post_json(
            f"/api/faults/{fault_id}/assign",
            {"technician_id": None},  # texnik sıfırla
        )
        self.assertEqual(r.status_code, 200, r.get_json())

    def test_assign_technician_concrete(self):
        fault_id = self._create_open_fault()
        self.login("nov_reis_a")
        mex_id = self._user_id("mexanik_a")
        r = self.post_json(
            f"/api/faults/{fault_id}/assign",
            {"technician_id": mex_id},
        )
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(
            r.get_json()["data"]["fault"]["assigned_to"]["id"], mex_id
        )

    def test_assign_wrong_role_tech_400(self):
        fault_id = self._create_open_fault()
        # NZ-RED-01 → MEXANIK, amma elektrikçini təyin edək
        elek_id = self._user_id("elektrik_a")
        self.login("nov_reis_a")
        r = self.post_json(
            f"/api/faults/{fault_id}/assign",
            {"technician_id": elek_id},
        )
        self.assertEqual(r.status_code, 400)

    def test_assign_operator_403(self):
        fault_id = self._create_open_fault()
        self.login("oper_a1")
        r = self.post_json(
            f"/api/faults/{fault_id}/assign",
            {"technician_id": 1},
        )
        self.assertEqual(r.status_code, 403)

    def test_assign_fault_code_nov_reis(self):
        fault_id = self._create_open_fault()
        self.login("nov_reis_a")
        r = self.post_json(
            f"/api/faults/{fault_id}/assign",
            {"fault_code": "NZ-RED-02"},
        )
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(
            r.get_json()["data"]["fault"]["fault_code"], "NZ-RED-02"
        )


# ==================================================================== #
# 9. E1 shift_checks ilə əlaqə
# ==================================================================== #
class E4ShiftCheckTests(E4Base):
    def _setup_check_with_fault(self):
        """NOV_REIS növbə açır, OPER P04-də "yox" + fault_reported cavab verir."""
        self.login("nov_reis_a")
        r = self.post_json("/api/shifts/open", {"brigade": "A"})
        self.assertEqual(r.status_code, 201)
        self.login("oper_a1")
        conn = models.connect(self.db)
        try:
            bend = conn.execute(
                "SELECT id FROM checklist WHERE post_kodu = 'P04' AND sira = 2"
            ).fetchone()[0]
        finally:
            conn.close()
        r = self.post_json(
            "/api/shifts/checklists/P04",
            {"answers": [
                {"item_id": bend, "answer": "no",
                 "note": "Konş reduktorundan səs gelir",
                 "action": "fault_reported"}
            ]},
        )
        self.assertEqual(r.status_code, 200)
        conn = models.connect(self.db)
        try:
            cid = conn.execute(
                "SELECT id FROM shift_checks WHERE bend_id = ?", (bend,)
            ).fetchone()[0]
        finally:
            conn.close()
        return cid

    def test_create_fault_from_shift_check(self):
        cek_id = self._setup_check_with_fault()
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "component_tag": "Z05-KON-01-GB01",
                "fault_code": "NZ-RED-01",
                "description": "Çeklistdən açılmış nasazlıq.",
                "has_downtime": True,
                "shift_check_id": cek_id,
            },
        )
        self.assertEqual(r.status_code, 201, r.get_json())
        fault_id = r.get_json()["data"]["fault"]["id"]

        # shift_check-də nasazliq_id yazılıb
        conn = models.connect(self.db)
        try:
            row = conn.execute(
                "SELECT nasazliq_id FROM shift_checks WHERE id = ?", (cek_id,)
            ).fetchone()
            self.assertEqual(row["nasazliq_id"], fault_id)
        finally:
            conn.close()

    def test_shift_check_already_used_409(self):
        cek_id = self._setup_check_with_fault()
        # İlk dəfə fault yaradır
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "İlk fault.",
                "has_downtime": False,
                "shift_check_id": cek_id,
            },
        )
        self.assertEqual(r.status_code, 201)
        # İkinci dəfə aynı cek_id ilə → 409
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-02",
                "description": "İkinci fault.",
                "has_downtime": False,
                "shift_check_id": cek_id,
            },
        )
        self.assertEqual(r.status_code, 409)

    def test_shift_check_not_negative_400(self):
        # "he" cavabı olan check → fault açıla bilməz
        self.login("nov_reis_a")
        self.post_json("/api/shifts/open", {"brigade": "A"})
        self.login("oper_a1")
        conn = models.connect(self.db)
        try:
            bend = conn.execute(
                "SELECT id FROM checklist WHERE post_kodu = 'P01' AND sira = 1"
            ).fetchone()[0]
        finally:
            conn.close()
        self.post_json(
            "/api/shifts/checklists/P01",
            {"answers": [{"item_id": bend, "answer": "yes"}]},
        )
        conn = models.connect(self.db)
        try:
            cid = conn.execute(
                "SELECT id FROM shift_checks WHERE bend_id = ?", (bend,)
            ).fetchone()[0]
        finally:
            conn.close()
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Yox cavabı olmayan check.",
                "has_downtime": False,
                "shift_check_id": cid,
            },
        )
        self.assertEqual(r.status_code, 400)


# ==================================================================== #
# 10. E1 təhvildə açıq nasazlıqlar
# ==================================================================== #
class E4HandoverTests(E4Base):
    def _prepare_open_shift_with_fault(self):
        self.login("nov_reis_a")
        r = self.post_json("/api/shifts/open", {"brigade": "A"})
        self.assertEqual(r.status_code, 201)
        shift_id = r.get_json()["data"]["shift"]["id"]

        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Təhvil açılmış nasazlıq.",
                "has_downtime": False,
            },
        )
        self.assertEqual(r.status_code, 201)
        return shift_id

    def test_handover_shows_open_faults(self):
        shift_id = self._prepare_open_shift_with_fault()
        self.login("nov_reis_a")
        r = self.get_json(f"/api/shifts/{shift_id}")
        self.assertEqual(r.status_code, 200)
        faults = r.get_json()["data"]["open_faults"]
        self.assertTrue(any(f["status"] == "open" for f in faults))

    def test_handover_current_shows_open_faults(self):
        shift_id = self._prepare_open_shift_with_fault()
        self.login("nov_reis_a")
        r = self.get_json(f"/api/shifts/{shift_id}")
        self.assertEqual(r.status_code, 200)
        faults = r.get_json()["data"]["open_faults"]
        self.assertTrue(any(f["status"] == "open" for f in faults))


if __name__ == "__main__":
    unittest.main()
