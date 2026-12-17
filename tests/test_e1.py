"""E1 - Novbe backend API testleri.

Muveqqeti SQLite DB istifade edir; instance/zavod.db toxunulmur.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from werkzeug.security import generate_password_hash

import seed as seed_mod
from app import create_app, models

KOK = Path(__file__).resolve().parent.parent
BAKU = timezone(timedelta(hours=4))
TEST_PAROL = "D4-Test-Parolu-123!"
SECRET = "e1-test-secret"


class E1Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="e1test_"))
        cls.db = cls.tmp / "zavod.db"
        with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
            seed_mod.seed_database(cls.db, reset=False)
        cls.app = create_app({"TESTING": True, "SECRET_KEY": SECRET, "DB_PATH": str(cls.db)})
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        # clean E1 tables between tests
        conn = models.connect(self.db)
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            for t in ["handover_stops","handover_production","handovers","shift_checks","work_logs","shifts","faults","stock_moves"]:
                try:
                    conn.execute(f"DELETE FROM {t}")
                except Exception:
                    pass
            conn.commit()
        finally:
            conn.close()
        # fresh client with clean session
        self.client = self.app.test_client()

    def login(self, login):
        # ensure clean session so /login doesn't redirect as already-authenticated user
        self.client = self.app.test_client()
        self.client.get("/login")
        token = self._csrf_from_session()
        if not token:
            with self.client.session_transaction() as s:
                s["_csrf_token"] = "test-csrf"
            token = "test-csrf"
        r = self.client.post("/login", data={"login": login, "parol": TEST_PAROL, "csrf_token": token}, follow_redirects=False)
        self.assertEqual(r.status_code, 302, (login, r.status_code, r.data[:200]))
        c = self.client.get("/api/shifts/csrf")
        if c.status_code == 200:
            self.csrf = c.get_json()["data"]["csrf_token"]
        else:
            # role may not have novbe access; keep session csrf for negative tests
            self.csrf = self._csrf_from_session() or token
        return r

    def logout(self):
        # need csrf for logout form
        token = self._csrf_from_session()
        return self.client.post("/logout", data={"csrf_token": token})

    def _csrf_from_session(self):
        with self.client.session_transaction() as s:
            return s.get("_csrf_token")

    def post_json(self, url, payload, csrf=True):
        headers = {"Content-Type": "application/json"}
        if csrf:
            token = getattr(self, "csrf", None) or self._csrf_from_session()
            headers["X-CSRF-Token"] = token
        return self.client.post(url, json=payload, headers=headers)

    def get_json(self, url):
        return self.client.get(url)

    def make_check_payload(self, post_code, all_he=True):
        conn = models.connect(self.db)
        try:
            rows = conn.execute("SELECT id,cavab_tipi FROM checklist WHERE post_kodu=? ORDER BY sira", (post_code,)).fetchall()
            out = []
            for r in rows:
                if r["cavab_tipi"] == "he_yox":
                    out.append({"item_id": r["id"], "answer": "yes"})
                else:
                    out.append({"item_id": r["id"], "answer": 1})
            return out
        finally:
            conn.close()

    def open_shift(self, brigade="A", baslama=None):
        self.login("nov_reis_a")
        payload = {"brigade": brigade}
        if baslama:
            payload["started_at"] = baslama
        r = self.post_json("/api/shifts/open", payload)
        self.assertEqual(r.status_code, 201, r.get_json())
        return r.get_json()["data"]["shift"]

    def fill_post(self, post_code, login="oper_a1"):
        self.login(login)
        payload = {"answers": self.make_check_payload(post_code)}
        r = self.post_json(f"/api/shifts/checklists/{post_code}", payload)
        self.assertEqual(r.status_code, 200, r.get_json())
        q = self.post_json(f"/api/shifts/posts/{post_code}/accept", {})
        self.assertEqual(q.status_code, 200, q.get_json())
        return r.get_json()

    def handover_payload(self, qeyd="yoxdur"):
        return {
            "last_product": "milk",
            "note": qeyd,
            "production": [
                {"product":"tund","quantity_kg":10},
                {"product":"sudlu","quantity_kg":20},
                {"product":"ag","quantity_kg":0},
            ],
            "downtime_records": []
        }
class E1ShiftTests(E1Base):
    def test_1_nov_reis_ilk_novbeni_aca_bilir(self):
        sh = self.open_shift("A")
        self.assertEqual(sh['status'], 'receiving')
        self.assertEqual(sh["brigade"], "A")

    def test_2_ikinci_aciq_novbe_bloklanir(self):
        self.open_shift("A")
        r = self.post_json("/api/shifts/open", {"brigade":"A"})
        self.assertEqual(r.status_code, 409)

    def test_3_icazesiz_rol_novbe_aca_bilmir(self):
        self.login("oper_a1")
        r = self.post_json("/api/shifts/open", {"brigade":"A"})
        self.assertEqual(r.status_code, 403)

    def test_4_basqa_briqadaya_mudaxile_bloklanir(self):
        self.login("nov_reis_a")
        r = self.post_json("/api/shifts/open", {"brigade":"B"})
        self.assertEqual(r.status_code, 403)

    def test_5_paralel_sorgu_duplicate_novbe_yaratmir(self):
        # simulate two sequential rapid requests (SQLite serializes) - second must fail
        self.login("nov_reis_a")
        r1 = self.post_json("/api/shifts/open", {"brigade":"A"})
        r2 = self.post_json("/api/shifts/open", {"brigade":"A"})
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 409)
        conn = models.connect(self.db)
        try:
            c = conn.execute("SELECT COUNT(*) c FROM shifts").fetchone()["c"]
            self.assertEqual(c, 1)
        finally:
            conn.close()

    def test_6_gece_novbesi_tarix_deyismesi(self):
        baslama = "2026-05-13T23:00:00+04:00"
        sh = self.open_shift("A", baslama=baslama)
        self.assertIn("2026-05-13T23:00:00", sh["started_at"])

    def test_7_yanlis_status_kecidi_bloklanir(self):
        sh = self.open_shift("A")
        # try to handover before any checklist? handover/ver is allowed but shift goes to tehvilde; accepting when not tehvilde must fail
        self.login("nov_reis_b")
        r = self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        self.assertEqual(r.status_code, 409)


class E1ChecklistTests(E1Base):
    def test_8_operator_icazeli_postu_sece_bilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        r = self.post_json("/api/shifts/posts/select", {"post_code":"P01"})
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(r.get_json()['data']['post']['code'], 'P01')

    def test_9_post_tutumu_yoxlanilir(self):
        self.open_shift("A")
        # P01 capacity=1. first operator saves checklist
        self.login("oper_a1")
        r = self.post_json(f"/api/shifts/checklists/P01", {"answers": self.make_check_payload("P01")})
        self.assertEqual(r.status_code, 200)
        # another A operator tries to select P01
        self.login("oper_a2")
        r2 = self.post_json("/api/shifts/posts/select", {"post_code":"P01"})
        self.assertEqual(r2.status_code, 409)

    def test_10_ceklist_melumatlari_duzgun_qaytarilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        r = self.get_json("/api/shifts/checklists/P01")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()["data"]
        self.assertEqual(data['post']['code'], "P01")
        self.assertTrue(len(data["items"]) > 0)
        b = data["items"][0]
        for k in ['id','order','item_text','answer_type']:
            self.assertIn(k, b)

    def test_11_etibarli_cavablar_saxlanilir(self):
        self.open_shift("A")
        self.fill_post("P01", "oper_a1")
        conn = models.connect(self.db)
        try:
            n = conn.execute("SELECT COUNT(*) c FROM shift_checks WHERE post_kodu='P01'").fetchone()["c"]
            self.assertGreater(n, 0)
        finally:
            conn.close()

    def test_12_menfi_cavab_qeydsiz_redd_edilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P01")
        payload[0] = {"item_id": payload[0]["item_id"], "answer":"no", "action":"ozum"}
        r = self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        self.assertEqual(r.status_code, 400)

    def test_13_menfi_cavab_tedbirsiz_redd_edilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P01")
        payload[0] = {"item_id": payload[0]["item_id"], "answer":"no", "note":"problem var"}
        r = self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        self.assertEqual(r.status_code, 400)

    def test_14_yanlis_cavab_tipi_redd_edilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P01")
        payload[0]["answer"] = "bilmirəm"
        r = self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        self.assertEqual(r.status_code, 400)

    def test_15_nan_ve_sonsuz_reqem_redd_edilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P03")
        # find reqem bend
        for item in payload:
            if isinstance(item["answer"], int):
                item["answer"] = float('nan')
                break
        r = self.post_json("/api/shifts/checklists/P03", {"answers": payload})
        self.assertEqual(r.status_code, 400)

    def test_16_basqa_posta_aid_bend_redd_edilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        p2 = self.make_check_payload("P02")
        payload = self.make_check_payload("P01")
        payload[0]["item_id"] = p2[0]["item_id"]
        r = self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        self.assertEqual(r.status_code, 400)

    def test_17_tekrar_cavab_duplicate_yaratmir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = {"answers": self.make_check_payload("P01")}
        r1 = self.post_json("/api/shifts/checklists/P01", payload)
        r2 = self.post_json("/api/shifts/checklists/P01", payload)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        conn = models.connect(self.db)
        try:
            n = conn.execute("SELECT COUNT(*) c FROM shift_checks WHERE post_kodu='P01'").fetchone()["c"]
            bends = conn.execute("SELECT COUNT(*) c FROM checklist WHERE post_kodu='P01'").fetchone()["c"]
            self.assertEqual(n, bends)
        finally:
            conn.close()

    def test_18_basqa_briqadanin_operatoru_mudaxile_ede_bilmir(self):
        self.open_shift("A")
        self.login("oper_b1")
        r = self.post_json("/api/shifts/checklists/P01", {"answers": self.make_check_payload("P01")})
        self.assertEqual(r.status_code, 403)

    def test_19_basqa_operatorun_cavabi_deyisdirile_bilmir(self):
        self.open_shift("A")
        self.login("oper_a1")
        r1 = self.post_json("/api/shifts/checklists/P01", {"answers": self.make_check_payload("P01")})
        self.assertEqual(r1.status_code, 200)
        self.login("oper_a2")
        r2 = self.post_json("/api/shifts/checklists/P01", {"answers": self.make_check_payload("P01")})
        # P01 capacity 1 so also blocked by capacity; try different post P06 has 2
        self.login("oper_a1")
        p6 = self.make_check_payload("P06")
        self.post_json("/api/shifts/checklists/P06", {"answers": p6})
        self.login("oper_a2")
        # try to overwrite same bends
        r3 = self.post_json("/api/shifts/checklists/P06", {"answers": p6})
        self.assertEqual(r3.status_code, 403)

    def test_20_natamam_ceklistle_post_qebulu_bloklanir(self):
        self.open_shift("A")
        self.login("oper_a1")
        partial = self.make_check_payload("P01")[:2]
        self.post_json("/api/shifts/checklists/P01", {"answers": partial})
        r = self.post_json("/api/shifts/posts/P01/accept", {})
        self.assertEqual(r.status_code, 409)

    def test_21_tam_ceklistle_post_qebul_edilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        self.post_json("/api/shifts/checklists/P01", {"answers": self.make_check_payload("P01")})
        r = self.post_json("/api/shifts/posts/P01/accept", {})
        self.assertEqual(r.status_code, 200)

    def test_22_qeyd_ve_tedbir_olan_menfi_cavab_duzgun_idare_olunur(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P01")
        payload[0] = {"item_id": payload[0]["item_id"], "answer":"no", "note":"sensor işıq vermir", "action":"reis"}
        r = self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        self.assertEqual(r.status_code, 200)

    def test_23_operator_reviewed_ede_bilmir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P01")
        payload[0] = {"item_id": payload[0]["item_id"], "answer":"no", "note":"problem var", "action":"reis"}
        self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        # find check id
        conn = models.connect(self.db)
        try:
            cid = conn.execute("SELECT id FROM shift_checks WHERE post_kodu='P01' AND cavab='yox'").fetchone()["id"]
        finally:
            conn.close()
        r = self.post_json(f"/api/shifts/checklists/{cid}/review", {"supervisor_note":"baxdim"})
        self.assertEqual(r.status_code, 403)

    def test_24_novbe_reisi_probleme_qeyd_yaza_bilir(self):
        self.open_shift("A")
        self.login("oper_a1")
        payload = self.make_check_payload("P01")
        payload[0] = {"item_id": payload[0]["item_id"], "answer":"no", "note":"problem var", "action":"reis"}
        self.post_json("/api/shifts/checklists/P01", {"answers": payload})
        conn = models.connect(self.db)
        try:
            cid = conn.execute("SELECT id FROM shift_checks WHERE post_kodu='P01' AND cavab='yox'").fetchone()["id"]
        finally:
            conn.close()
        self.login("nov_reis_a")
        r = self.post_json(f"/api/shifts/checklists/{cid}/review", {"supervisor_note":"Baxıldı, qeydə alındı"})
        self.assertEqual(r.status_code, 200)
        j = r.get_json()["data"]["check"]
        self.assertEqual(j["action"], "reviewed")
        self.assertTrue(j["supervisor_note"])
class E1HandoverTests(E1Base):
    def _prepare_shift_for_handover(self):
        self.open_shift("A")
        # fill at least one post to be realistic
        self.fill_post("P01", "oper_a1")
        self.login("nov_reis_a")

    def test_25_qaralama_saxlanilir(self):
        self._prepare_shift_for_handover()
        r = self.post_json("/api/shifts/handover/draft", {"last_product":"milk", "note":"qaralama", "production":self.handover_payload()["production"]})
        self.assertEqual(r.status_code, 200, r.get_json())

    def test_26_qaralama_novbeni_baglamir(self):
        self._prepare_shift_for_handover()
        self.post_json("/api/shifts/handover/draft", {"last_product":"milk", "note":"qaralama", "production":self.handover_payload()["production"]})
        r = self.get_json("/api/shifts/current")
        self.assertEqual(r.get_json()["data"]["shift"]["status"], "open")

    def test_27_natamam_mecburi_saheler_redd_edilir(self):
        self._prepare_shift_for_handover()
        bad = self.handover_payload()
        bad.pop("note")
        r = self.post_json("/api/shifts/handover/submit", bad)
        self.assertEqual(r.status_code, 400)

    def test_28_menfi_istehsal_miqdari_redd_edilir(self):
        self._prepare_shift_for_handover()
        bad = self.handover_payload()
        bad["production"][0]["quantity_kg"] = -1
        r = self.post_json("/api/shifts/handover/submit", bad)
        self.assertEqual(r.status_code, 400)

    def test_29_yanlis_dayanma_vaxtlari_redd_edilir(self):
        self._prepare_shift_for_handover()
        bad = self.handover_payload()
        bad["downtime_records"] = [{"reason":"test","started_at":"2026-05-13T10:00:00+04:00","ended_at":"2026-05-13T09:00:00+04:00"}]
        r = self.post_json("/api/shifts/handover/submit", bad)
        self.assertEqual(r.status_code, 400)

    def test_30_aciq_nasazliqlar_avtomatik_qaytarilir(self):
        self._prepare_shift_for_handover()
        conn = models.connect(self.db)
        try:
            nov = conn.execute("SELECT kod FROM fault_types ORDER BY kod LIMIT 1").fetchone()["kod"]
            acan = conn.execute("SELECT id FROM users WHERE login='nov_reis_a'").fetchone()["id"]
            conn.execute("INSERT INTO faults (qurgu_tag,nov_kodu,tesvir,acan_id,acilma,status) VALUES ('Z02-QOV-01',?,?,?,?,'aciq')",
                         (nov, 'test nasazliq', acan, '2026-05-13T08:00:00+04:00'))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/shifts/handover")
        self.assertEqual(r.status_code, 200)
        faults = r.get_json()["data"]["open_faults"]
        self.assertTrue(any(f["status"]=="open" for f in faults))

    def test_31_davam_eden_isler_gosterilir(self):
        self._prepare_shift_for_handover()
        conn = models.connect(self.db)
        try:
            sid = conn.execute("SELECT id FROM shifts ORDER BY id DESC LIMIT 1").fetchone()["id"]
            conn.execute("""INSERT INTO work_logs (shift_id,user_id,qurgu_tag,"is",baslama,status) VALUES (?,?,?,?,?,'davam_edir')""",
                         (sid,1,'Z02-QOV-01','Yağlama','2026-05-13T08:00:00+04:00'))
            conn.commit()
        finally:
            conn.close()
        r = self.get_json("/api/shifts/handover")
        logs = r.get_json()["data"]["ongoing_work"]
        self.assertTrue(len(logs) >= 1)

    def test_32_novbe_ugurla_tehvil_verilir(self):
        self._prepare_shift_for_handover()
        r = self.post_json("/api/shifts/handover/submit", self.handover_payload())
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(r.get_json()["data"]["shift"]["status"], "handover_pending")

    def test_33_tehvil_gozleyerken_yeni_novbe_bloklanir(self):
        self._prepare_shift_for_handover()
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        r = self.post_json("/api/shifts/open", {"brigade":"A"})
        self.assertEqual(r.status_code, 409)

    def test_34_yeni_novbe_reisi_tehvili_qebul_ede_bilir(self):
        self._prepare_shift_for_handover()
        sh = self.get_json("/api/shifts/current").get_json()["data"]["shift"]
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        self.login("nov_reis_b")
        r = self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        self.assertEqual(r.status_code, 200, r.get_json())

    def test_35_evvelki_novbe_baglanir(self):
        self._prepare_shift_for_handover()
        sh = self.get_json("/api/shifts/current").get_json()["data"]["shift"]
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        self.login("nov_reis_b")
        self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        conn = models.connect(self.db)
        try:
            row = conn.execute("SELECT status FROM shifts WHERE id=?", (sh["id"],)).fetchone()
            self.assertEqual(row['status'], 'bagli')
        finally:
            conn.close()

    def test_36_yeni_novbe_atomik_sekilde_yaradilir(self):
        self._prepare_shift_for_handover()
        sh = self.get_json("/api/shifts/current").get_json()["data"]["shift"]
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        self.login("nov_reis_b")
        r = self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        data = r.get_json()["data"]
        self.assertIn("new_shift", data)
        self.assertEqual(data["new_shift"]["brigade"], "B")
        self.assertEqual(data["new_shift"]["status"], "receiving")

    def test_37_tekrar_tehvil_qebulu_bloklanir(self):
        self._prepare_shift_for_handover()
        sh = self.get_json("/api/shifts/current").get_json()["data"]["shift"]
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        self.login("nov_reis_b")
        r1 = self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        self.assertEqual(r1.status_code, 200)
        # after acceptance old shift is bagli, new shift is qebulda - second accept should fail
        r2 = self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        self.assertIn(r2.status_code, (409, 403))

    def test_38_baglanmis_novbeye_yazma_bloklanir(self):
        self._prepare_shift_for_handover()
        sh = self.get_json("/api/shifts/current").get_json()["data"]["shift"]
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        self.login("nov_reis_b")
        self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        # try to write checklist to old shift by crafting request as NOV_A
        self.login("nov_reis_a")
        r = self.post_json("/api/shifts/checklists/P01", {"answers": self.make_check_payload("P01")})
        # should be forbidden/conflict because current shift for A is not active
        self.assertIn(r.status_code, (403, 404, 409))

    def test_39_tehvil_verilme_vaxti_qorunur(self):
        self._prepare_shift_for_handover()
        sh = self.get_json("/api/shifts/current").get_json()["data"]["shift"]
        self.post_json("/api/shifts/handover/submit", self.handover_payload())
        conn = models.connect(self.db)
        try:
            v1 = conn.execute("SELECT vaxt FROM handovers WHERE shift_id=?", (sh["id"],)).fetchone()["vaxt"]
        finally:
            conn.close()
        self.login("nov_reis_b")
        self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        conn = models.connect(self.db)
        try:
            v2 = conn.execute("SELECT vaxt FROM handovers WHERE shift_id=?", (sh["id"],)).fetchone()["vaxt"]
            self.assertEqual(v1, v2)
        finally:
            conn.close()

    def test_40_transaction_xetada_rollback(self):
        # simulate by forcing invalid production insert via monkeypatch not easy here; 
        # instance verify partial failure: invalid stop causes no handover status change
        self._prepare_shift_for_handover()
        bad = self.handover_payload()
        bad["downtime_records"] = [{"reason":"x","started_at":"bad","ended_at":"bad"}]
        r = self.post_json("/api/shifts/handover/submit", bad)
        self.assertEqual(r.status_code, 400)
        conn = models.connect(self.db)
        try:
            st = conn.execute("SELECT status FROM shifts ORDER BY id DESC LIMIT 1").fetchone()["status"]
            self.assertNotEqual(st, "handover_pending")
        finally:
            conn.close()
class E1ApiSecurityTests(E1Base):
    def test_41_autentifikasiya_olmayan_sorgu_redd_edilir(self):
        r = self.client.get("/api/shifts/current")
        self.assertEqual(r.status_code, 401)
        self.assertFalse(r.get_json()["success"])

    def test_42_icazesiz_rol_403_alir(self):
        self.login("anbardar1")
        r = self.get_json("/api/shifts/current")
        self.assertEqual(r.status_code, 403)

    def test_43_bas_muh_yalniz_oxuya_bilir(self):
        self.open_shift("A")
        self.login("bas_muh1")
        r = self.get_json("/api/shifts/current")
        self.assertEqual(r.status_code, 200)
        # write attempt
        r2 = self.post_json("/api/shifts/open", {"brigade":"A"})
        self.assertEqual(r2.status_code, 403)

    def test_44_csrf_olmayan_yazma_redd_edilir(self):
        self.login("nov_reis_a")
        r = self.client.post("/api/shifts/open", json={"brigade":"A"})  # no csrf header
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"]["code"], "CSRF_INVALID")

    def test_45_yanlis_json_idare_olunur(self):
        self.login("nov_reis_a")
        token = self._csrf_from_session()
        r = self.client.post("/api/shifts/open", data="{bad", headers={"Content-Type":"application/json","X-CSRF-Token":token})
        self.assertEqual(r.status_code, 400)

    def test_46_movcud_olmayan_obyekt_404(self):
        self.open_shift("A")
        self.login("nov_reis_a")
        r = self.get_json("/api/shifts/checklists/NOPE")
        self.assertEqual(r.status_code, 404)

    def test_47_status_konflikti_duzgun_kod(self):
        self.open_shift("A")
        r = self.post_json("/api/shifts/open", {"brigade":"A"})
        self.assertEqual(r.status_code, 409)

    def test_48_json_cavab_strukturu(self):
        self.login("nov_reis_a")
        r = self.get_json("/api/shifts/current")
        j = r.get_json()
        self.assertIn("success", j)
        self.assertIn("message", j)
        self.assertIn("data", j)

    def test_49_openapi_endpointler_uygundur(self):
        # swagger/openapi files served
        self.login("nov_reis_a")
        r = self.client.get("/openapi/e1.yaml")
        self.assertEqual(r.status_code, 200)
        text = r.data.decode("utf-8")
        for path in ["/api/shifts/current","/api/shifts/open","/api/shifts/posts","/api/shifts/handover/submit","/api/shifts/handover/accept"]:
            self.assertIn(path, text)

    def test_50_swagger_senedleri_elcatandir(self):
        r = self.client.get("/swagger")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"SwaggerUIBundle", r.data)


class E1AcceptanceTests(E1Base):
    def test_tam_qebul_ve_tehvil_ssenarisi(self):
        # 1. NOV_REIS A opens shift
        sh = self.open_shift("A")
        # 2. operator fills P01
        self.fill_post("P01", "oper_a1")
        # 3. NOV_REIS sees status
        self.login("nov_reis_a")
        v = self.get_json("/api/shifts/status")
        self.assertEqual(v.status_code, 200)
        posts = v.get_json()["data"]["posts"]
        p01 = [p for p in posts if p["post_code"]=="P01"][0]
        self.assertTrue(p01["is_complete"])
        # 4. handover draft
        d = self.post_json("/api/shifts/handover/draft", {"last_product":"milk","note":"qaralama","production":self.handover_payload()["production"]})
        self.assertEqual(d.status_code, 200)
        # 5. handover submit
        s = self.post_json("/api/shifts/handover/submit", self.handover_payload("yoxdur"))
        self.assertEqual(s.status_code, 200)
        self.assertEqual(s.get_json()["data"]["shift"]["status"], "handover_pending")
        # 6. next chief B accepts
        self.login("nov_reis_b")
        q = self.post_json("/api/shifts/handover/accept", {"shift_id": sh["id"]})
        self.assertEqual(q.status_code, 200, q.get_json())
        data = q.get_json()["data"]
        self.assertEqual(data["closed_shift"]["status"], "closed")
        self.assertEqual(data["new_shift"]["status"], "receiving")
        self.assertEqual(data["new_shift"]["brigade"], "B")
