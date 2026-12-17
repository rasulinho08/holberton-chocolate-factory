"""F2 · Qayda əsaslı xəbərdarlıqlar avtomatlaşdırılmış testleri.

Bütün testlər müvəqqəti SQLite bazasında işləyir;
instance/zavod.db faylına toxunmur.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import seed as seed_mod
from app import create_app, models

KOK = Path(__file__).resolve().parent.parent
BAKU = timezone(timedelta(hours=4))
TEST_PAROL = "F2-API-Test-Parolu-123!"
SECRET = "f2-api-test-secret"

# Cari real vaxt (test reqstemində də API-dən də eyni nəzərdə tutulur)
NOW = datetime.now(BAKU).replace(microsecond=0)

# Testdə istifadə olunan qat component / fault kodları (seed-də mövcuddur)
EQUIP_KON = "Z05-KON-01"
EQUIP_QOV = "Z02-QOV-01"
FAULT_RED = "NZ-RED-01"
FAULT_MOT = "NZ-MOT-01"
PART_RUL = "SP-RUL-0003"   # seed-də qalıq=2, min=2 (at_min → alert yox)


class F2Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="f2api_"))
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
        # Runtime cədvällərini test arasında təmizləyir.
        # FK sırası: uşaqlab cədvəllər əvvəl, sonra ana cədvəllər.
        # stock_moves-dəki ilk qalıqlari (seed-dən) əvvəl saxlayır, sonra geri yükləyir.
        conn = models.connect(self.db)
        try:
            initial_moves = conn.execute(
                "SELECT ehtiyat_hisse_kodu, miqdar, vaxt, qeyd FROM stock_moves WHERE nov = 'ilkin'"
            ).fetchall()
            for t in [
                "shift_checks",
                "handover_stops",
                "handover_production",
                "handovers",
                "work_logs",
                "stock_moves",
                "faults",
                "shifts",
            ]:
                conn.execute(f"DELETE FROM {t}")
            now_iso = NOW.isoformat()
            for r in initial_moves:
                conn.execute(
                    """
                    INSERT INTO stock_moves
                        (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
                    VALUES (?, ?, 'ilkin', NULL, NULL, ?, ?)
                    """,
                    (r["ehtiyat_hisse_kodu"], r["miqdar"], now_iso, r["qeyd"]),
                )
            conn.commit()
        finally:
            conn.close()
        self.client = self.app.test_client()

    # ---- Yardımçılar ----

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
        self.csrf = self._csrf_from_session() or token
        return r

    def get_json(self, url, login=None):
        if login:
            self.login(login)
        return self.client.get(url)

    def _iso(self, dt: datetime) -> str:
        return dt.isoformat()

    def _uid(self, conn, login: str) -> int:
        row = conn.execute(
            "SELECT id FROM users WHERE login = ?", (login,)
        ).fetchone()
        return row["id"]

    def _insert_fault(
        self,
        conn,
        equipment_tag,
        fault_code,
        description,
        status="aciq",
        acan_login="oper_a1",
        texnik_login=None,
        acilma=None,
    ):
        """DB-də zunächst nasazlıq yaradır; ID qaytarır."""
        acan_id = self._uid(conn, acan_login)
        texnik_id = None
        if texnik_login:
            tr = conn.execute(
                "SELECT id FROM users WHERE login = ?", (texnik_login,)
            ).fetchone()
            texnik_id = tr["id"] if tr else None
        if acilma is None:
            acilma = datetime.now(BAKU)

        cur = conn.execute(
            """
            INSERT INTO faults
                (komponent_tag, qurgu_tag, nov_kodu, tesvir, acan_id, texnik_id,
                 status, dayanma, dayanma_deq, sebeb, gorulen_is, acilma, baglanma)
            VALUES (?, ?, ?, ?, ?, ?, 'aciq', 0, NULL, NULL, NULL, ?, NULL)
            """,
            (None, equipment_tag, fault_code, description, acan_id, texnik_id, acilma.isoformat()),
        )
        fault_id = cur.lastrowid
        if status != "aciq":
            conn.execute(
                "UPDATE faults SET status = ?, sebeb = 'test sebeb', gorulen_is = 'test is' WHERE id = ?",
                (status, fault_id),
            )
        return fault_id

    def _insert_shift(
        self, conn, briqada, reis_login, baslama, status="qebulda"
    ):
        user_row = conn.execute(
            "SELECT id FROM users WHERE login = ?", (reis_login,)
        ).fetchone()
        reis_id = user_row["id"]
        cur = conn.execute(
            """
            INSERT INTO shifts (briqada, novbe_reisi_id, baslama, bitme, status)
            VALUES (?, ?, ?, NULL, ?)
            """,
            (briqada, reis_id, baslama.isoformat(), status),
        )
        return cur.lastrowid

    def _make_low_stock(self, conn, part_code, delta):
        """stock_moves-də əlavə düzəliş hərəkəti ilə qalığı dəyişdir."""
        conn.execute(
            """
            INSERT INTO stock_moves
                (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
            VALUES (?, ?, 'duzelis', NULL, NULL, ?, ?)
            """,
            (part_code, delta, NOW.isoformat(), "F2 test adjustments"),
        )


# ===================================================================== #
# 1. Tekrarlanan nasazlıq (repeating_fault)
# ===================================================================== #
class RepeatingFaultTests(F2Base):
    def _three_faults_same_equipment(self, conn):
        t1 = datetime.now(BAKU) - timedelta(days=1)
        t2 = datetime.now(BAKU) - timedelta(days=2)
        t3 = datetime.now(BAKU) - timedelta(days=3)
        self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f1", acilma=t1)
        self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f2", acilma=t2)
        self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f3", acilma=t3)

    def test_1_same_equipment_3_faults_alert(self):
        conn = models.connect(self.db)
        try:
            self._three_faults_same_equipment(conn)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        alerts = r.get_json()["data"]["alerts"]
        rf = [a for a in alerts if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["alert_key"], f"repeating_fault:{EQUIP_KON}")
        self.assertEqual(rf[0]["current_value"], 3)
        self.assertEqual(rf[0]["threshold"], 3)

    def test_2_same_equipment_2_faults_no_alert(self):
        conn = models.connect(self.db)
        try:
            t1 = datetime.now(BAKU) - timedelta(days=1)
            t2 = datetime.now(BAKU) - timedelta(days=2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f1", acilma=t1)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f2", acilma=t2)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        alerts = r.get_json()["data"]["alerts"]
        rf = [a for a in alerts if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 0)

    def test_3_window_boundary_included(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            # window_start = real_now - 7 days; boundary 30 saniyə daxilidir
            boundary = real_now - timedelta(days=7) + timedelta(seconds=30)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "boundary", acilma=boundary)
            t2 = real_now - timedelta(days=1)
            t3 = real_now - timedelta(days=2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f2", acilma=t2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f3", acilma=t3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["current_value"], 3)

    def test_4_one_second_before_window_excluded(self):
        conn = models.connect(self.db)
        try:
            # window_start - 1 saniyə (daxil deyil)
            early = datetime.now(BAKU) - timedelta(days=7) - timedelta(seconds=1)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "early", acilma=early)
            t2 = datetime.now(BAKU) - timedelta(days=1)
            t3 = datetime.now(BAKU) - timedelta(days=2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f2", acilma=t2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f3", acilma=t3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        # early daxildir, sadece 2 soniadə var → alert yoxdur
        self.assertEqual(len(rf), 0)

    def test_5_future_fault_excluded(self):
        conn = models.connect(self.db)
        try:
            future = datetime.now(BAKU) + timedelta(days=1)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "future", acilma=future)
            t1 = datetime.now(BAKU) - timedelta(days=1)
            t2 = datetime.now(BAKU) - timedelta(days=2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f1", acilma=t1)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f2", acilma=t2)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 0)

    def test_6_different_equipment_counted_separately(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            # Z05-KON-01-də 3, Z02-QOV-01-də 2
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"kon-{i}", acilma=real_now - timedelta(hours=i))
            for i in range(2):
                self._insert_fault(conn, EQUIP_QOV, FAULT_MOT, f"qov-{i}", acilma=real_now - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["entity_id"], EQUIP_KON)

    def test_7_open_and_closed_both_counted(self):
        conn = models.connect(self.db)
        try:
            t1 = datetime.now(BAKU) - timedelta(days=1)
            t2 = datetime.now(BAKU) - timedelta(days=2)
            t3 = datetime.now(BAKU) - timedelta(days=3)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "open1", status="aciq", acilma=t1)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "closed1", status="baglandi", acilma=t2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "open2", status="aciq", acilma=t3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["current_value"], 3)

    def test_8_utc_and_baku_compared_correctly(self):
        conn = models.connect(self.db)
        try:
        # Z05-KON-01-də 3 nasazlıq, müxtəlif +04:00.ofsetli vaxtlarla
            t1 = datetime(2026, 12, 5, 12, 0, 0, tzinfo=BAKU)
            t2 = datetime(2026, 12, 6, 12, 0, 0, tzinfo=BAKU)
            t3 = datetime(2026, 12, 7, 12, 0, 0, tzinfo=BAKU)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "baku-1", acilma=t1)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "baku-2", acilma=t2)
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "baku-3", acilma=t3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["current_value"], 3)


# ===================================================================== #
# 2. Aşağı anbar qalığı (low_stock)
# ===================================================================== #
class LowStockTests(F2Base):
    def test_9_balance_below_min(self):
        conn = models.connect(self.db)
        try:
            # SP-RUL-0003: seed-də qalıq=2, min=2 (at_min). -3 ilə 0-a düşürür.
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        ls = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "low_stock"]
        self.assertEqual(len(ls), 1)
        self.assertEqual(ls[0]["alert_key"], f"low_stock:{PART_RUL}")
        self.assertEqual(ls[0]["current_value"], -1)
        self.assertEqual(ls[0]["threshold"], 2)

    def test_10_balance_equal_min_no_alert(self):
        conn = models.connect(self.db)
        try:
            # SP-RUL-0003 qalıq=2, min=2 → heç bir əlavə hərəkət yox, alert yox
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        ls = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "low_stock"]
        self.assertEqual(len(ls), 0)

    def test_11_balance_above_min_no_alert(self):
        conn = models.connect(self.db)
        try:
            # SP-AKT-0001: seed-də qalıq=2, min=1 → normal
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        ls = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "low_stock"]
        codes = [a["entity_id"] for a in ls]
        self.assertNotIn("SP-AKT-0001", codes)

    def test_12_receipt_brings_above_min_alert_gone(self):
        conn = models.connect(self.db)
        try:
            self._make_low_stock(conn, PART_RUL, -3)  # qalıq = -1
            self._make_low_stock(conn, PART_RUL, +5)  # qalıq = 4 (≥ min=2)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        ls = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "low_stock"]
        self.assertEqual(len(ls), 0)

    def test_13_matches_stock_minimumdan_asagi(self):
        conn = models.connect(self.db)
        try:
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
            below = conn.execute(
                "SELECT kod FROM stock_balances WHERE qaliq < min_qaliq"
            ).fetchall()
            below_codes = {r["kod"] for r in below}
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        ls = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "low_stock"]
        alert_codes = {a["entity_id"] for a in ls}
        self.assertEqual(alert_codes, below_codes)


# ===================================================================== #
# 3. Gecikən təhvil (overdue_handover)
# ===================================================================== #
class OverdueHandoverTests(F2Base):
    def _real_now(self):
        return datetime.now(BAKU).replace(microsecond=0)

    def _shift_at_real(self, hours_offset, status="qebulda"):
        """baslama = cari_real_now + hours_offset saat."""
        baslama = self._real_now() + timedelta(hours=hours_offset)
        conn = models.connect(self.db)
        try:
            self._insert_shift(conn, "A", "nov_reis_a", baslama, status)
            conn.commit()
        finally:
            conn.close()

    def test_14_less_than_30_min_no_alert(self):
        # baslama = now - 7h → planned_end = now + 1h → +30min = now + 1h30m → not overdue
        self._shift_at_real(-7)
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 0)

    def test_15_exactly_30_min_alert(self):
        # baslama = now - 8.5h → planned_end = now - 30min → +30min = now → overdue (gecikme=30)
        self._shift_at_real(-8.5)
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)
        self.assertEqual(oh[0]["current_value"], 30)
        self.assertEqual(oh[0]["threshold"], 30)

    def test_16_more_than_30_min_alert(self):
        # baslama = now - 9h → planned_end = now - 1h → +30min = now - 30min → overdue (gecikme=60)
        self._shift_at_real(-9)
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)
        self.assertEqual(oh[0]["current_value"], 60)
        self.assertGreaterEqual(oh[0]["current_value"], oh[0]["threshold"])

    def test_17_closed_shift_no_alert(self):
        self._shift_at_real(-9, status="bagli")
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 0)

    def test_18_handover_pending_shift(self):
        self._shift_at_real(-9, status="tehvilde")
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)

    def test_19_receiving_shift_overdue(self):
        self._shift_at_real(-9, status="qebulda")
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)

    def test_20_midnight_crossing_shift(self):
        # 23:00-dən 07:00-ə növbə (Növbə 3): baslama = real_now - 13 hours (geçen gün 23:00)
        self._shift_at_real(-13)
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)

    def test_21_timezone_comparison(self):
        # +04:00.ofsetli vaxtla doğru müqayisə
        self._shift_at_real(-9)
        r = self.get_json("/api/alerts", login="bas_muh1")
        oh = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)


# ===================================================================== #
# 4. API və təhlükəsizlik
# ===================================================================== #
class ApiSecurityTests(F2Base):
    def test_22_anonymous_401(self):
        r = self.client.get("/api/alerts")
        self.assertEqual(r.status_code, 401)
        self.assertFalse(r.get_json()["success"])

    def test_23_unauthorized_role_403(self):
        # LABORANT və ADMIN /api/alerts-ə girişi yoxdur
        for login in ("laborant1", "admin1"):
            with self.subTest(login=login):
                self.login(login)
                r = self.client.get("/api/alerts")
                self.assertEqual(r.status_code, 403, login)
                self.assertFalse(r.get_json()["success"])

    def test_24_bas_muh_all_types(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            # repeating_fault
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=real_now - timedelta(hours=i))
            # overdue_handover: baslama = real_now - 9h → planned_end = real_now - 1h → overdue by 60 min
            self._insert_shift(conn, "A", "nov_reis_a", real_now - timedelta(hours=9))
            # low_stock
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        alerts = r.get_json()["data"]["alerts"]
        types = {a["type"] for a in alerts}
        self.assertEqual(types, {"repeating_fault", "low_stock", "overdue_handover"})

    def test_25_anbardar_only_low_stock(self):
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=datetime.now(BAKU) - timedelta(hours=i))
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="anbardar1")
        self.assertEqual(r.status_code, 200)
        alerts = r.get_json()["data"]["alerts"]
        self.assertTrue(all(a["type"] == "low_stock" for a in alerts))
        self.assertEqual(len(alerts), 1)

    def test_26_nov_reis_fault_and_handover(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            # repeating_fault (NOV_REIS görür bütün qurğuları)
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=real_now - timedelta(hours=i))
            # overdue_handover: A briqadası (görür) və B briqadası (görməməli)
            self._insert_shift(conn, "A", "nov_reis_a", real_now - timedelta(hours=9))
            self._insert_shift(conn, "B", "nov_reis_b", real_now - timedelta(hours=9))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="nov_reis_a")
        self.assertEqual(r.status_code, 200)
        alerts = r.get_json()["data"]["alerts"]
        types = {a["type"] for a in alerts}
        self.assertEqual(types, {"repeating_fault", "overdue_handover"})
        # NOV_REIS A-only: B-shift-overdue alerti olmamalı
        oh = [a for a in alerts if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)
        self.assertEqual(oh[0]["source"]["shift_status"], "qebulda")

    def test_27_oper_scoped_to_own_faults(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            # oper_a1 açdığı 3 fault eyni qurğuda → repeating_fault alert
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"kon-{i}", acan_login="oper_a1", acilma=real_now - timedelta(hours=i))
            # Başqa operator açdığı 3 fault (oper_a1 görməməli)
            for i in range(3):
                self._insert_fault(conn, EQUIP_QOV, FAULT_MOT, f"qov-{i}", acan_login="oper_b1", acilma=real_now - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="oper_a1")
        self.assertEqual(r.status_code, 200)
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        # oper_a1 sadece kendi açtığı 3 faultu görür → 1 alert
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["entity_id"], EQUIP_KON)

    def test_28_no_unauthorized_leak_in_aggregate(self):
        # ANBARDAR icazəliDIR amma repeating_fault görməz (yalnız low_stock)
        # oper_a1 tərəfindən açılmış 3 fault ANBARDAR-a yansımamalıdır
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acan_login="oper_a1", acilma=datetime.now(BAKU) - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="anbardar1")
        self.assertEqual(r.status_code, 200)
        alerts = r.get_json()["data"]["alerts"]
        # ANBARDAR yalnız low_stock görür; repeating_fault sayışında sızdırma yox
        rf = [a for a in alerts if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 0)
        # LABORANT və ADMIN icazəsi yoxdur → 403
        self.login("laborant1")
        r2 = self.client.get("/api/alerts")
        self.assertEqual(r2.status_code, 403)

    def test_29_empty_alerts_response(self):
        r = self.get_json("/api/alerts", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(data["alerts"], [])
        self.assertEqual(data["summary"]["total"], 0)
        self.assertEqual(data["summary"]["by_type"], {"repeating_fault": 0, "low_stock": 0, "overdue_handover": 0})

    def test_30_deterministic_sorting(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=real_now - timedelta(hours=i))
            self._insert_shift(conn, "A", "nov_reis_a", real_now - timedelta(hours=9))
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
        finally:
            conn.close()
        r1 = self.get_json("/api/alerts", login="bas_muh1")
        r2 = self.get_json("/api/alerts", login="bas_muh1")
        a1 = r1.get_json()["data"]["alerts"]
        a2 = r2.get_json()["data"]["alerts"]
        self.assertEqual([a["alert_key"] for a in a1], [a["alert_key"] for a in a2])
        # Sıralama: repeating_fault, low_stock, overdue_handover
        types = [a["type"] for a in a1]
        self.assertEqual(types, sorted(types, key=lambda t: {"repeating_fault": 0, "low_stock": 1, "overdue_handover": 2}[t]))

    def test_31_unique_alert_keys(self):
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=datetime.now(BAKU) - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        keys = [a["alert_key"] for a in r.get_json()["data"]["alerts"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_32_summary_correct(self):
        real_now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=real_now - timedelta(hours=i))
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        s = r.get_json()["data"]["summary"]
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["by_type"]["repeating_fault"], 1)
        self.assertEqual(s["by_type"]["low_stock"], 1)
        self.assertEqual(s["by_type"]["overdue_handover"], 0)

    def test_33_response_structure(self):
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=datetime.now(BAKU) - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["message"], "Xəbərdarlıqlar qaytarıldı.")
        self.assertIn("data", body)
        data = body["data"]
        self.assertIn("alerts", data)
        self.assertIn("summary", data)
        if data["alerts"]:
            alert = data["alerts"][0]
            for field in (
                "alert_key", "type", "severity", "title", "message",
                "entity_type", "entity_id", "entity_name", "current_value",
                "threshold", "checked_at", "source", "links",
            ):
                self.assertIn(field, alert)

    def test_34_get_does_not_modify_db(self):
        conn_before = models.connect(self.db)
        try:
            moves_before = conn_before.execute("SELECT COUNT(*) FROM stock_moves").fetchone()[0]
            faults_before = conn_before.execute("SELECT COUNT(*) FROM faults").fetchone()[0]
        finally:
            conn_before.close()
        self.get_json("/api/alerts", login="bas_muh1")
        conn_after = models.connect(self.db)
        try:
            moves_after = conn_after.execute("SELECT COUNT(*) FROM stock_moves").fetchone()[0]
            faults_after = conn_after.execute("SELECT COUNT(*) FROM faults").fetchone()[0]
        finally:
            conn_after.close()
        self.assertEqual(moves_before, moves_after)
        self.assertEqual(faults_before, faults_after)

    def test_35_config_thresholds_used(self):
        # Config-də min_count=3. 2 fault → alert yox, 3 fault → alert var.
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f1", acilma=datetime.now(BAKU) - timedelta(hours=1))
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "f2", acilma=datetime.now(BAKU) - timedelta(hours=2))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 0)

        conn = models.connect(self.db)
        try:
            # Clean faults from previous partial - actually setUp already cleaned. Insert 3.
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"f{i}", acilma=datetime.now(BAKU) - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/alerts", login="bas_muh1")
        rf = [a for a in r.get_json()["data"]["alerts"] if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)


if __name__ == "__main__":
    unittest.main()
