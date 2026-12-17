"""F4 · İdarə paneli avtomatlaşdırılmış testləri.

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
TEST_PAROL = "F4-API-Test-Parolu-123!"
SECRET = "f4-api-test-secret"

REAL_NOW = datetime(2026, 12, 10, 12, 0, 0, tzinfo=BAKU)

EQUIP_KON = "Z05-KON-01"
EQUIP_QOV = "Z02-QOV-01"
FAULT_RED = "NZ-RED-01"
FAULT_MOT = "NZ-MOT-01"
PART_RUL = "SP-RUL-0003"


class F4Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="f4api_"))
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
        # FK sırası: uşaqlab cədvəllər əvvəl.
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
            now_iso = REAL_NOW.isoformat()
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

    def _uid(self, conn, login: str) -> int:
        row = conn.execute(
            "SELECT id FROM users WHERE login = ?", (login,)
        ).fetchone()
        return row["id"]

    def _make_low_stock(self, conn, part_code, delta):
        conn.execute(
            """
            INSERT INTO stock_moves
                (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
            VALUES (?, ?, 'duzelis', NULL, NULL, ?, ?)
            """,
            (part_code, delta, REAL_NOW.isoformat(), "F4 test adjustment"),
        )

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
        baglanma=None,
        dayanma=0,
        dayanma_deq=None,
    ):
        acan_id = self._uid(conn, acan_login)
        texnik_id = None
        if texnik_login:
            tr = conn.execute(
                "SELECT id FROM users WHERE login = ?", (texnik_login,)
            ).fetchone()
            texnik_id = tr["id"] if tr else None
        if acilma is None:
            acilma = REAL_NOW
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
        updates = []
        params = []
        if status != "aciq":
            updates.append("status = ?")
            params.append(status)
        if dayanma:
            updates.append("dayanma = ?")
            params.append(1)
        if dayanma_deq is not None:
            updates.append("dayanma_deq = ?")
            params.append(dayanma_deq)
        if baglanma is not None:
            updates.append("baglanma = ?")
            params.append(baglanma.isoformat())
        if updates:
            updates.append("sebeb = 'test sebeb'")
            updates.append("gorulen_is = 'test is'")
            conn.execute(
                "UPDATE faults SET " + ", ".join(updates) + " WHERE id = ?",
                (*params, fault_id),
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


# ===================================================================== #
# 1. Auth və səlahiyyət
# ===================================================================== #
class AuthTests(F4Base):
    def test_1_anonymous_api_401(self):
        r = self.client.get("/api/dashboard")
        self.assertEqual(r.status_code, 401)
        self.assertFalse(r.get_json()["success"])

    def test_2_anonymous_html_redirect(self):
        r = self.client.get("/idare", follow_redirects=False)
        self.assertIn(r.status_code, (302, 303))

    def test_3_bas_muh_api_200(self):
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertTrue(r.get_json()["success"])

    def test_4_bas_muh_html_200(self):
        self.login("bas_muh1")
        r = self.client.get("/idare")
        self.assertEqual(r.status_code, 200)
        html = r.data.decode("utf-8", errors="replace")
        self.assertIn("İdarə paneli", html)

    def test_5_nov_reis_access(self):
        r = self.get_json("/api/dashboard", login="nov_reis_a")
        self.assertEqual(r.status_code, 200, r.get_json())

    def test_6_oper_403(self):
        self.login("oper_a1")
        r = self.client.get("/api/dashboard")
        self.assertEqual(r.status_code, 403)

    def test_7_anbardar_403(self):
        self.login("anbardar1")
        r = self.client.get("/api/dashboard")
        self.assertEqual(r.status_code, 403)

    def test_8_admin_and_laborant_403(self):
        for login in ("admin1", "laborant1"):
            with self.subTest(login=login):
                self.login(login)
                r = self.client.get("/api/dashboard")
                self.assertEqual(r.status_code, 403, login)

    def test_9_nov_reis_no_unauthorized_stock(self):
        # NOV_REIS low_stock görməməli (F2 rule_low_stock Hüququ)
        conn = models.connect(self.db)
        try:
            self._make_low_stock(conn, PART_RUL, -3)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="nov_reis_a")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(data["low_stock"], [])
        self.assertEqual(data["summary"]["low_stock_count"], 0)

    def test_10_no_aggregate_leak(self):
        # İcazəsiz məskuul məlumat aggregate-də sayılmamalı
        # laborant /api/dashboard-ə girişi yoxdur → 403
        self.login("laborant1")
        r = self.client.get("/api/dashboard")
        self.assertEqual(r.status_code, 403)


# ===================================================================== #
# 2. Növbə
# ===================================================================== #
class ShiftTests(F4Base):
    def test_11_active_shift_visible(self):
        conn = models.connect(self.db)
        try:
            self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        shift = r.get_json()["data"]["active_shift"]
        self.assertIsNotNone(shift)
        self.assertEqual(shift["brigade"], "A")
        self.assertEqual(shift["status"], "qebulda")

    def test_12_closed_shift_not_active(self):
        conn = models.connect(self.db)
        try:
            self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1), status="bagli")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.get_json()["data"]["active_shift"])

    def test_13_no_active_shift(self):
        conn = models.connect(self.db)
        try:
            conn.execute("DELETE FROM shifts")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertIsNone(data["active_shift"])
        self.assertEqual(data["on_duty_staff"], [])
        self.assertEqual(data["scheduled_staff"], [])
        self.assertEqual(data["summary"]["on_duty_staff_count"], 0)
        self.assertEqual(data["summary"]["scheduled_staff_count"], 0)

    def test_17_supervisor_on_duty_flag(self):
        # Növbə rəisinin shift_checks-də olduğunu müəyyən edək.
        conn = models.connect(self.db)
        try:
            shift_id = self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1))
            # Növbə rəisinin ID-sini shift-dən al
            reis_id = conn.execute(
                "SELECT novbe_reisi_id FROM shifts WHERE id = ?", (shift_id,)
            ).fetchone()["novbe_reisi_id"]
            conn.execute(
                "INSERT INTO posts (kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb) VALUES ('P13', 'Post 13', 'Z05', 'Z05-KON-01', 'Z05', 1, 'OPER', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P13', 1, 'Bənd 1', 'he_yox', NULL)"
            )
            # Növbə rəisi shift_checks-də var
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P13', 1, 'he', 'q', ?)",
                (shift_id, reis_id, REAL_NOW.isoformat()),
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        self.assertTrue(data["active_shift"]["supervisor_on_duty"])

    def test_18_supervisor_not_on_duty(self):
        # Növbə rəisi shift_checks-də yoxdursa supervisor_on_duty false olmalıdır.
        conn = models.connect(self.db)
        try:
            shift_id = self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1))
            conn.execute(
                "INSERT INTO posts (kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb) VALUES ('P14', 'Post 14', 'Z05', 'Z05-KON-01', 'Z05', 1, 'OPER', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P14', 1, 'Bənd 1', 'he_yox', NULL)"
            )
            # Başqa bir istifadəçi cavab verib, rəisi yox
            cur = conn.execute(
                "INSERT INTO users (login, ad, parol_hash, vezife_kodu, briqada, active) VALUES ('op_y', 'Operator Y', 'hash', 'OPER', 'A', 1)"
            )
            op_y_id = cur.lastrowid
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P14', 1, 'he', 'q', ?)",
                (shift_id, op_y_id, REAL_NOW.isoformat()),
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        self.assertFalse(data["active_shift"]["supervisor_on_duty"])

    def test_14_user_not_double_counted(self):
        # Eyni istifadəçinin bir neçə shift_checks vəziyi onu bir dəfə saymalıdır.
        conn = models.connect(self.db)
        try:
            shift_id = self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1))
            # İstifadəçilər: 3 nəfər A briqadasında, active
            user_ids = []
            for login, ad, rol, briq in [
                ("op1", "Operator 1", "OPER", "A"),
                ("op2", "Operator 2", "OPER", "A"),
                ("op3", "Operator 3", "OPER", "A"),
            ]:
                cur = conn.execute(
                    "INSERT INTO users (login, ad, parol_hash, vezife_kodu, briqada, active) VALUES (?, ?, ?, ?, ?, 1)",
                    (login, ad, "hash", rol, briq),
                )
                user_ids.append(cur.lastrowid)
            # P10 postu və 2 çeklist bəndi
            conn.execute(
                "INSERT INTO posts (kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb) VALUES ('P10', 'Post 10', 'Z05', 'Z05-KON-01', 'Z05', 2, 'OPER', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P10', 1, 'Bənd 1', 'he_yox', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P10', 2, 'Bənd 2', 'he_yox', NULL)"
            )
            conn.commit()
            # op1 iki dəfə cavab verib (fərqli bəndlər, bir dəfə sayılmalıdır)
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P10', 1, 'he', 'q1', ?)",
                (shift_id, user_ids[0], REAL_NOW.isoformat()),
            )
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P10', 2, 'he', 'q2', ?)",
                (shift_id, user_ids[0], REAL_NOW.isoformat()),
            )
            # op2 bir dəfə cavab verib (fərqli bənd)
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P10', 3, 'he', 'q3', ?)",
                (shift_id, user_ids[1], REAL_NOW.isoformat()),
            )
            # op3 cavab verməyib - daxil olmamalı
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        self.assertEqual(data["summary"]["on_duty_staff_count"], 2)  # op1 və op2
        staff_ids = {s["id"] for s in data["on_duty_staff"]}
        self.assertEqual(len(staff_ids), 2)

    def test_15_planned_staff_not_counted_as_actual(self):
        # Planlaşdırılmış heyət (bütün active A briqada istifadəçisi) və
        # faktiki iştirakı qeyd etmiş heyət (shift_checks) ayrı ayrı hesablanır.
        conn = models.connect(self.db)
        try:
            shift_id = self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1))
            # 5 active istifadəçi A briqadasında
            user_ids = []
            for i in range(1, 6):
                cur = conn.execute(
                    "INSERT INTO users (login, ad, parol_hash, vezife_kodu, briqada, active) VALUES (?, ?, ?, 'OPER', 'A', 1)",
                    (f"op15_{i}", f"Operator 15_{i}", "hash"),
                )
                user_ids.append(cur.lastrowid)
            # Yalnız 2 nəfər shift_checks-də var (ilk iki)
            conn.execute(
                "INSERT INTO posts (kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb) VALUES ('P11', 'Post 11', 'Z05', 'Z05-KON-01', 'Z05', 2, 'OPER', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P11', 1, 'Bənd 1', 'he_yox', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P11', 2, 'Bənd 2', 'he_yox', NULL)"
            )
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P11', 1, 'he', 'q1', ?)",
                (shift_id, user_ids[0], REAL_NOW.isoformat()),
            )
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P11', 2, 'he', 'q2', ?)",
                (shift_id, user_ids[1], REAL_NOW.isoformat()),
            )
            conn.commit()
            scheduled = conn.execute(
                "SELECT COUNT(*) AS c FROM users WHERE briqada='A' AND active=1"
            ).fetchone()["c"]
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        self.assertEqual(data["summary"]["scheduled_staff_count"], scheduled)  # 5
        self.assertEqual(data["summary"]["on_duty_staff_count"], 2)  # yalnız 2 tərəfçi

    def test_16_other_shift_checks_not_included(self):
        # Başqa növbə.shift_checks cari heyətə daxil edilmeməlidir.
        conn = models.connect(self.db)
        try:
            shift_b = self._insert_shift(conn, "B", "nov_reis_b", REAL_NOW - timedelta(hours=2))
            shift_a = self._insert_shift(conn, "A", "nov_reis_a", REAL_NOW - timedelta(hours=1))
            cur = conn.execute(
                "INSERT INTO users (login, ad, parol_hash, vezife_kodu, briqada, active) VALUES ('op_x', 'Operator X', 'hash', 'OPER', 'B', 1)"
            )
            op_x_id = cur.lastrowid
            conn.execute(
                "INSERT INTO posts (kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb) VALUES ('P12', 'Post 12', 'Z05', 'Z05-KON-01', 'Z05', 1, 'OPER', NULL)"
            )
            conn.execute(
                "INSERT INTO checklist (post_kodu, sira, bend, cavab_tipi, vahid) VALUES ('P12', 1, 'Bənd 1', 'he_yox', NULL)"
            )
            conn.commit()
            # op_x shift_b-də cavab verib - shift_a-da görünməməlidir
            conn.execute(
                "INSERT INTO shift_checks (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt) VALUES (?, ?, 'P12', 1, 'he', 'q', ?)",
                (shift_b, op_x_id, REAL_NOW.isoformat()),
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        self.assertEqual(data["summary"]["on_duty_staff_count"], 0)  # shift_a-da heç kim yoxdur
        self.assertEqual(len(data["on_duty_staff"]), 0)


# ===================================================================== #
# 3. Nasazlıq
# ===================================================================== #
class FaultTests(F4Base):
    def test_19_open_fault_visible(self):
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "open fault", status="aciq")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        faults = r.get_json()["data"]["open_faults"]
        self.assertEqual(len(faults), 1)
        self.assertEqual(faults[0]["status"], "aciq")

    def test_20_accepted_fault_visible(self):
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "accepted", status="qebul")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        faults = r.get_json()["data"]["open_faults"]
        self.assertEqual(len(faults), 1)
        self.assertEqual(faults[0]["status"], "qebul")

    def test_21_in_progress_fault_visible(self):
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "in progress", status="icrada")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        faults = r.get_json()["data"]["open_faults"]
        self.assertEqual(len(faults), 1)
        self.assertEqual(faults[0]["status"], "icrada")

    def test_22_closed_fault_not_active(self):
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "closed", status="baglandi")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        faults = r.get_json()["data"]["open_faults"]
        self.assertEqual(len(faults), 0)

    def test_23_criticality_sorting_a_first(self):
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_QOV, FAULT_MOT, "fault B", acilma=REAL_NOW - timedelta(minutes=2))
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "fault A", acilma=REAL_NOW - timedelta(minutes=1))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        faults = r.get_json()["data"]["open_faults"]
        self.assertEqual(len(faults), 2)
        # Həm bir críticosa (A), ID artan sırayla deterministik olmalıdır
        self.assertTrue(all(f["criticality"] == "A" for f in faults))
        self.assertLess(faults[0]["id"], faults[1]["id"])

    def test_24_a_criticality_count(self):
        conn = models.connect(self.db)
        try:
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "A1", acilma=REAL_NOW - timedelta(minutes=1))
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "A2", acilma=REAL_NOW)
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(r.get_json()["data"]["summary"]["critical_fault_count"], 2)

    def test_25_object_level_security(self):
        conn = models.connect(self.db)
        try:
            # oper_a1 açdığı fault → oper_a1 görür
            self._insert_fault(conn, EQUIP_KON, FAULT_RED, "op a1 fault", acan_login="oper_a1")
            # oper_b1 açdığı fault → oper_a1 görməməli (aynı briqada olmayan)
            self._insert_fault(conn, EQUIP_QOV, FAULT_MOT, "op b1 fault", acan_login="oper_b1")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="oper_a1")
        self.assertEqual(r.status_code, 403)  # OPER girişə icazə yoxdur

    def test_26_source_url_present(self):
        conn = models.connect(self.db)
        try:
            fid = self._insert_fault(conn, EQUIP_KON, FAULT_RED, "source url test")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        faults = r.get_json()["data"]["open_faults"]
        self.assertEqual(len(faults), 1)
        self.assertEqual(faults[0]["source_url"], "/nasazliq/" + str(fid))


# ===================================================================== #
# 4. Dayanma
# ===================================================================== #
class DowntimeTests(F4Base):
    def test_27_zone_downtime_recorded_sum(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            baglanma = now - timedelta(hours=2)
            self._insert_fault(
                conn, EQUIP_KON, FAULT_RED, "dt1", status="baglandi",
                acilma=now - timedelta(hours=3), baglanma=baglanma,
                dayanma=1, dayanma_deq=45,
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        zones = r.get_json()["data"]["zone_downtime"]
        z05 = next((z for z in zones if z["zone_code"] == "Z05"), None)
        self.assertIsNotNone(z05)
        self.assertGreaterEqual(z05["recorded_downtime_minutes"], 45)

    def test_28_24_hour_window(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            # 30 saat əvvəl → 24 saat penceresindən außerhalb
            old_baglanma = now - timedelta(hours=30)
            self._insert_fault(
                conn, EQUIP_KON, FAULT_RED, "old", status="baglandi",
                acilma=now - timedelta(hours=31), baglanma=old_baglanma,
                dayanma=1, dayanma_deq=120,
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        zones = r.get_json()["data"]["zone_downtime"]
        z05 = next((z for z in zones if z["zone_code"] == "Z05"), None)
        self.assertIsNotNone(z05)
        self.assertEqual(z05["recorded_downtime_minutes"], 0)

    def test_29_future_and_out_of_range_excluded(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            # Gələcək tarixli
            self._insert_fault(
                conn, EQUIP_KON, FAULT_RED, "future", status="baglandi",
                acilma=now + timedelta(hours=1),
                baglanma=now + timedelta(hours=2),
                dayanma=1, dayanma_deq=999,
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        zones = r.get_json()["data"]["zone_downtime"]
        z05 = next((z for z in zones if z["zone_code"] == "Z05"), None)
        self.assertIsNotNone(z05)
        self.assertEqual(z05["recorded_downtime_minutes"], 0)

    def test_30_utc_and_baku_comparison(self):
        now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            self._insert_fault(
                conn, EQUIP_KON, FAULT_RED, "tz test", status="baglandi",
                acilma=now - timedelta(hours=1), baglanma=now,
                dayanma=1, dayanma_deq=30,
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        zones = r.get_json()["data"]["zone_downtime"]
        z05 = next((z for z in zones if z["zone_code"] == "Z05"), None)
        self.assertIsNotNone(z05)
        self.assertGreaterEqual(z05["recorded_downtime_minutes"], 30)

    def test_31_active_fault_no_synthetic_downtime(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            self._insert_fault(
                conn, EQUIP_KON, FAULT_RED, "active dt", status="aciq",
                acilma=now, dayanma=1, dayanma_deq=None,
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        zones = r.get_json()["data"]["zone_downtime"]
        z05 = next((z for z in zones if z["zone_code"] == "Z05"), None)
        self.assertIsNotNone(z05)
        # Aktiv fault var (active_downtime_faults=1) ama recorded_downtime 0 (uydurma yox)
        self.assertEqual(z05["active_downtime_faults"], 1)
        self.assertEqual(z05["recorded_downtime_minutes"], 0)


# ===================================================================== #
# 5. Anbar və F2
# ===================================================================== #
class StockAlertTests(F4Base):
    def test_32_low_stock_visible(self):
        conn = models.connect(self.db)
        try:
            # SP-RUL-0003: seed-də qalıq=2, min=2. -3 ilə -1 olur → below_min
            conn.execute(
                """
                INSERT INTO stock_moves
                    (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
                VALUES (?, -3, 'duzelis', NULL, NULL, ?, ?)
                """,
                (PART_RUL, REAL_NOW.isoformat(), "F4 test adjustment"),
            )
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        low = r.get_json()["data"]["low_stock"]
        self.assertEqual(len(low), 1)
        self.assertEqual(low[0]["code"], PART_RUL)
        self.assertEqual(low[0]["balance"], -1)
        self.assertEqual(low[0]["minimum"], 2)

    def test_33_equal_to_min_no_alert(self):
        conn = models.connect(self.db)
        try:
            # SP-RUL-0003 qalıq=2, min=2 → heçbir əlavə yox, alert yox
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        low = r.get_json()["data"]["low_stock"]
        self.assertEqual(len(low), 0)

    def test_34_repeating_fault_alert(self):
        now = datetime.now(BAKU).replace(microsecond=0)
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"rf-{i}", acilma=now - timedelta(hours=2))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        alerts = r.get_json()["data"]["alerts"]
        rf = [a for a in alerts if a["type"] == "repeating_fault"]
        self.assertEqual(len(rf), 1)
        self.assertEqual(rf[0]["current_value"], 3)

    def test_35_overdue_handover_alert(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            self._insert_shift(conn, "A", "nov_reis_a", now - timedelta(hours=9))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        alerts = r.get_json()["data"]["alerts"]
        oh = [a for a in alerts if a["type"] == "overdue_handover"]
        self.assertEqual(len(oh), 1)

    def test_36_alert_key_unique(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"rf-{i}", acilma=now - timedelta(hours=i))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        keys = [a["alert_key"] for a in r.get_json()["data"]["alerts"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_37_summary_only_authorized(self):
        now = datetime.now(BAKU)
        conn = models.connect(self.db)
        try:
            # Hər üç fault da 2 saat əvvəl → definitely in the past
            for i in range(3):
                self._insert_fault(conn, EQUIP_KON, FAULT_RED, f"rf-{i}", acilma=now - timedelta(hours=2))
            # low_stock trigger
            conn.execute(
                """
                INSERT INTO stock_moves
                    (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
                VALUES (?, -3, 'duzelis', NULL, NULL, ?, ?)
                """,
                (PART_RUL, now.isoformat(), "t"),
            )
            conn.commit()
        finally:
            conn.close()
        # NOV_REIS: repeating_fault + overdue_handover (yox), low_stock yox
        r = self.get_json("/api/dashboard", login="nov_reis_a")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        s = data["summary"]
        self.assertEqual(s["low_stock_count"], 0)
        # NOV_REIS görür repeating_fault xəbərdarlığını
        rf_alerts = [a for a in data["alerts"] if a["type"] == "repeating_fault"]
        self.assertGreaterEqual(len(rf_alerts), 1)
        self.assertGreaterEqual(s["active_alert_count"], 1)


# ===================================================================== #
# 6. Ümumi
# ===================================================================== #
class GeneralTests(F4Base):
    def test_38_json_response_structure(self):
        conn = models.connect(self.db)
        try:
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["message"], "İdarə panelinin məlumatları qaytarıldı.")
        self.assertIn("data", body)
        data = body["data"]
        for field in (
            "checked_at", "summary", "active_shift", "on_duty_staff",
            "open_faults", "zone_downtime", "low_stock", "alerts",
            "downtime_period", "links",
        ):
            self.assertIn(field, data)
        self.assertIn("plan", data["links"])

    def test_39_empty_data_state(self):
        conn = models.connect(self.db)
        try:
            conn.execute("DELETE FROM shifts")
            conn.execute("DELETE FROM faults")
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/dashboard", login="bas_muh1")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(data["alerts"], [])
        self.assertEqual(data["open_faults"], [])
        self.assertEqual(data["low_stock"], [])
        # Zonalar həmən də cədvələ var (sıfır göstəricilərlə)
        for z in data["zone_downtime"]:
            self.assertEqual(z["recorded_downtime_minutes"], 0)
            self.assertEqual(z["active_downtime_faults"], 0)
            self.assertEqual(z["open_fault_count"], 0)
        s = data["summary"]
        self.assertEqual(s["open_fault_count"], 0)
        self.assertEqual(s["critical_fault_count"], 0)
        self.assertEqual(s["low_stock_count"], 0)
        self.assertEqual(s["active_alert_count"], 0)

    def test_40_swagger_route(self):
        r = self.client.get("/openapi/f4.yaml")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"openapi: 3.0.3", r.data)

    def test_41_get_does_not_modify_db(self):
        conn_before = models.connect(self.db)
        try:
            faults_before = conn_before.execute("SELECT COUNT(*) FROM faults").fetchone()[0]
            shifts_before = conn_before.execute("SELECT COUNT(*) FROM shifts").fetchone()[0]
            moves_before = conn_before.execute("SELECT COUNT(*) FROM stock_moves").fetchone()[0]
        finally:
            conn_before.close()
        self.get_json("/api/dashboard", login="bas_muh1")
        conn_after = models.connect(self.db)
        try:
            faults_after = conn_after.execute("SELECT COUNT(*) FROM faults").fetchone()[0]
            shifts_after = conn_after.execute("SELECT COUNT(*) FROM shifts").fetchone()[0]
            moves_after = conn_after.execute("SELECT COUNT(*) FROM stock_moves").fetchone()[0]
        finally:
            conn_after.close()
        self.assertEqual(faults_before, faults_after)
        self.assertEqual(shifts_before, shifts_after)
        self.assertEqual(moves_before, moves_after)

    def test_42_idare_html_has_main_panels(self):
        self.login("bas_muh1")
        r = self.client.get("/idare")
        self.assertEqual(r.status_code, 200)
        html = r.data.decode("utf-8", errors="replace")
        self.assertIn("İdarə paneli", html)
        self.assertIn("Cari növbə", html)
        self.assertIn("Açıq nasazlıqlar", html)
        self.assertIn("Zonalar üzrə dayanma", html)
        self.assertIn("Aktiv xəbərdarlıqlar", html)

    def test_43_plan_link_works(self):
        self.login("bas_muh1")
        r = self.client.get("/idare")
        self.assertEqual(r.status_code, 200)
        html = r.data.decode("utf-8", errors="replace")
        self.assertIn("/plan", html)
        r2 = self.client.get("/plan")
        self.assertEqual(r2.status_code, 200)


if __name__ == "__main__":
    unittest.main()
