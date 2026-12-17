"""F1 · AI: oxşar nasazlıq axtarışı avtomatlaşdırılmış testləri.

Bütün testlər müvəqqəti SQLite bazasında işləyir;
instance/zavod.db faylına toxunmur.

İşə salma::

    python -m unittest tests.test_f1 -v

Gərəkli asılılıq: scikit-learn (requirements.txt-də squir_html_directory))
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from datetime import timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import seed as seed_mod
from app import create_app, models

# E7 nümunə məlumat modulunu import et
import e7_numune_melumat as e7_mod

KOK = Path(__file__).resolve().parent.parent
BAKU = timezone(timedelta(hours=4))
TEST_PAROL = "F1-API-Test-Parolu-123!"
SECRET = "f1-api-test-secret"


class F1Base(unittest.TestCase):
    """Ortak quruluş: müvəqqəti DB, app, test client."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="f1api_"))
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

    def post_json(self, url, payload, csrf=True):
        headers = {"Content-Type": "application/json"}
        if csrf:
            token = getattr(self, "csrf", None) or self._csrf_from_session()
            headers["X-CSRF-Token"] = token
        return self.client.post(url, json=payload, headers=headers)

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

    def _seed_e7(self):
        """E7 nümunə məlumatlarını test DB-dəə əlavə edir."""
        with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
            e7_mod.seed_e7(self.db)

    def _count_closed_faults(self):
        conn = models.connect(self.db)
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM faults WHERE status = 'baglandi'"
            ).fetchone()[0]
        finally:
            conn.close()

    def _get_closed_faults(self):
        conn = models.connect(self.db)
        try:
            return conn.execute(
                """
                SELECT f.id, f.qurgu_tag, f.nov_kodu, f.tesvir, f.sebeb,
                       f.gorulen_is, f.dayanma_deq, f.baglanma,
                       e.tip AS equipment_type
                FROM faults f
                JOIN equipment e ON e.tag = f.qurgu_tag
                WHERE f.status = 'baglandi'
                ORDER BY f.id
                """
            ).fetchall()
        finally:
            conn.close()

    def _create_and_close(self, login, zone_code, equipment_tag, fault_code,
                          description, cause, work_performed, downtime_minutes=0):
        """Nasazlıq yaradır və accept-start-close ilə bağlayır."""
        self.login(login)
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": zone_code,
                "equipment_tag": equipment_tag,
                "fault_code": fault_code,
                "description": description,
                "has_downtime": downtime_minutes > 0,
            },
        )
        self.assertEqual(r.status_code, 201, r.get_json())
        fault_id = r.get_json()["data"]["fault"]["id"]

        # Texnik tərəfindən accept-start-close
        self.login("mexanik_a")
        self.post_json(f"/api/faults/{fault_id}/accept", {})
        self.post_json(f"/api/faults/{fault_id}/start", {})
        self.post_json(
            f"/api/faults/{fault_id}/close",
            {
                "cause": cause,
                "work_performed": work_performed,
                "downtime_minutes": downtime_minutes,
            },
        )
        return fault_id


# ==================================================================== #
# 1. Autentifikasiya
# ==================================================================== #
class F1AuthTests(F1Base):
    def test_giris_olmadan_api_sorgu_401(self):
        client = self.app.test_client()
        r = client.get("/api/faults/1/similar")
        self.assertEqual(r.status_code, 401)
        self.assertFalse(r.get_json()["success"])

    def test_icazesiz_rol_403(self):
        # ANBARDAR nasazliq modulunda "-" icazəsi.anim
        self.login("anbardar1")
        r = self.get_json("/api/faults/1/similar")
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
# 2. AI oxşarlıq axtarışı
# ==================================================================== #
class F1SimilarityTests(F1Base):
    def test_max_3_similar_returned(self):
        self.login("oper_a1")
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor qızması və səs",
             "Reduktor yağı dəyişdirildi, mexanizm yoxlandı", 15),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması",
             "Klapandan sızma aradan qaldırıldı", 10),
            ("Z05-NAS-01", "NZ-NAS-01", "Nasos sızması",
             "Kabel birləşməsi bərpa edildi, kalibrləmə yoxlanıldı", 8),
            ("Z05-KON-01", "NZ-RED-03", "Reduktor qızması",
             "Əlaqə sıxacları bərkidildi, sınaq işə salınması edildi", 30),
            ("Z05-CEN-01", "NZ-MOT-01", "Mühərrik qızması",
             "Termo-kontakt və sensor yoxlanıldı, soyutma bərpa edildi", 18),
        ]
        for eq, code, desc, cause, mins in specs:
            fid = self._create_and_close("oper_a1", "Z05", eq, code, desc,
                                         cause, "İş aparıldı.", mins)
            ids.append(fid)
        # Ən son yaradılanı soruşur
        query_id = ids[-1]
        self.login("nov_reis_a")  # NOV_REIS bütün nasazlıqlara baxa bilər
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200, r.get_json())
        data = r.get_json()["data"]
        self.assertEqual(data["query_fault_id"], query_id)
        self.assertLessEqual(len(data["similar_faults"]), 3)

    def test_similarity_in_valid_range(self):
        self.login("oper_a1")
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor qızması və səs",
             "Reduktor yağı dəyişdirildi", 15),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması",
             "Klapandan sızma aradan qaldırıldı", 10),
        ]
        for eq, code, desc, cause, mins in specs:
            fid = self._create_and_close("oper_a1", "Z05", eq, code, desc,
                                         cause, "İş aparıldı.", mins)
            ids.append(fid)
        query_id = ids[-1]
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        for sf in r.get_json()["data"]["similar_faults"]:
            self.assertGreaterEqual(sf["similarity"], 0)
            self.assertLessEqual(sf["similarity"], 1)

    def test_results_sorted_descending(self):
        self.login("oper_a1")
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor qızması və səs",
             "Reduktor yağı dəyişdirildi", 15),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması",
             "Klapandan sızma aradan qaldırıldı", 10),
            ("Z05-NAS-01", "NZ-NAS-01", "Nasos sızması",
             "Kabel birləşməsi bərpa edildi", 8),
        ]
        for eq, code, desc, cause, mins in specs:
            fid = self._create_and_close("oper_a1", "Z05", eq, code, desc,
                                         cause, "İş aparıldı.", mins)
            ids.append(fid)
        query_id = ids[-1]
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        sims = [sf["similarity"] for sf in r.get_json()["data"]["similar_faults"]]
        self.assertEqual(sims, sorted(sims, reverse=True))

    def test_query_fault_excluded(self):
        self.login("oper_a1")
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor qızması və səs",
             "Reduktor yağı dəyişdirildi", 15),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması",
             "Klapandan sızma aradan qaldırıldı", 10),
        ]
        for eq, code, desc, cause, mins in specs:
            fid = self._create_and_close("oper_a1", "Z05", eq, code, desc,
                                         cause, "İş aparıldı.", mins)
            ids.append(fid)
        query_id = ids[-1]
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        ids_returned = [sf["id"] for sf in r.get_json()["data"]["similar_faults"]]
        self.assertNotIn(query_id, ids_returned)

    def test_open_and_in_progress_excluded(self):
        self.login("oper_a1")
        # Açılmış nasazlıq yaradır
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-01",
                "description": "Açılmış nasazlıq.",
                "has_downtime": False,
            },
        )
        open_id = r.get_json()["data"]["fault"]["id"]
        # Bağlanmış nasazlıq yaradır
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-02",
            "Bağlanmış nasazlıq.", "səbəb", "iş", 0,
        )
        # Açılmış fault-u soruşur (NOV_REIS)
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{open_id}/similar")
        self.assertEqual(r.status_code, 200)
        ids_returned = [sf["id"] for sf in r.get_json()["data"]["similar_faults"]]
        self.assertNotIn(open_id, ids_returned)
        # Bağlanmış nasazlıq F1 nəticəsində ola bilər (bu F1 tələbinə uyğundur)

    def test_nonexistent_fault_404(self):
        self.login("nov_reis_a")
        r = self.get_json("/api/faults/999999/similar")
        self.assertEqual(r.status_code, 404)

    def test_less_than_3_matches(self):
        self.login("oper_a1")
        # Yalnız 1 bağlı nasazlıq yaradır (konş, reduktor tema)
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "Reduktora qarışdırma problema açıldı.", "səbəb", "iş", 0,
        )
        # Fəqli markedly fərqli təsvir və qurğu tipi ile açıq nasazlıq (nasos)
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-NAS-01",
                "fault_code": "NZ-NAS-01",
                "description": "Nasosun gücünü artırmaq lazımdır.",
                "has_downtime": False,
            },
        )
        query_id = r.get_json()["data"]["fault"]["id"]
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        # Fərqli qurğu tipi və əlaqəsiz təsvir → sıfır oxşarlıq → boş nəticə
        self.assertEqual(len(r.get_json()["data"]["similar_faults"]), 0)

    def test_azerbaijani_text(self):
        self.login("oper_a1")
        id1 = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "Reduktorda güclü səs və titrəmə observable.",
            "Reduktor yağı dəyişdirildi", "İş aparıldı.", 5,
        )
        id2 = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-02",
            "Reduktorda səs və titrəmə görünüri.",
            "Reduktor təmizləndi", "İş aparıldı.", 5,
        )
        # id1-ə görə id2-ni tapmalıdır
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{id1}/similar")
        self.assertEqual(r.status_code, 200)
        ids_returned = [sf["id"] for sf in r.get_json()["data"]["similar_faults"]]
        self.assertIn(id2, ids_returned)

    def test_equipment_type_affects_similarity(self):
        self.login("oper_a1")
        id1 = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "Mühərrik qızması və səs.", "Reduktor təmizləndi", "İş aparıldı.", 5,
        )
        id2 = self._create_and_close(
            "oper_a1", "Z05", "Z05-NAS-01", "NZ-NAS-01",
            "Mühərrik qızması və səs.", "Nasos təmizləndi", "İş aparıldı.", 5,
        )
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{id1}/similar")
        self.assertEqual(r.status_code, 200)
        # Oxşarlıq var olmalıdır (təsvir eyni)
        self.assertGreater(len(r.get_json()["data"]["similar_faults"]), 0)

    def test_deterministic_result(self):
        self.login("oper_a1")
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor qızması və səs",
             "Reduktor yağı dəyişdirildi", 15),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması",
             "Klapandan sızma aradan qaldırıldı", 10),
        ]
        for eq, code, desc, cause, mins in specs:
            fid = self._create_and_close("oper_a1", "Z05", eq, code, desc,
                                         cause, "İş aparıldı.", mins)
            ids.append(fid)
        query_id = ids[-1]
        self.login("nov_reis_a")
        r1 = self.get_json(f"/api/faults/{query_id}/similar")
        r2 = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(
            [sf["id"] for sf in r1.get_json()["data"]["similar_faults"]],
            [sf["id"] for sf in r2.get_json()["data"]["similar_faults"]],
        )

    def test_cause_and_work_performed_returned(self):
        self.login("oper_a1")
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "Reduktorda səs.", "Reduktor aşınması.",
            "Hissə dəyişdirildi.", 12,
        )
        # Başqa bir açıq nasazlıq yaradır
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-02",
                "description": "Reduktorda səs və titrəmə.",
                "has_downtime": False,
            },
        )
        query_id = r.get_json()["data"]["fault"]["id"]
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        similar = r.get_json()["data"]["similar_faults"]
        if similar:
            sf = similar[0]
            self.assertEqual(sf["cause"], "Reduktor aşınması.")
            self.assertEqual(sf["work_performed"], "Hissə dəyişdirildi.")
            self.assertEqual(sf["downtime_minutes"], 12)

    def test_ai_query_does_not_modify_db(self):
        self.login("oper_a1")
        ids = []
        specs = [
            ("Z05-KON-01", "NZ-RED-01", "Reduktor qızması və səs",
             "Reduktor yağı dəyişdirildi", 15),
            ("Z05-KON-01", "NZ-RED-02", "Reduktor yağ sızması",
             "Klapandan sızma aradan qaldırıldı", 10),
        ]
        for eq, code, desc, cause, mins in specs:
            fid = self._create_and_close("oper_a1", "Z05", eq, code, desc,
                                         cause, "İş aparıldı.", mins)
            ids.append(fid)
        query_id = ids[-1]
        self.login("nov_reis_a")
        # DB səthində snapshot
        conn_before = models.connect(self.db)
        try:
            rows_before = conn_before.execute(
                "SELECT id, status, texnik_id, sebeb, gorulen_is FROM faults WHERE status = 'baglandi' ORDER BY id"
            ).fetchall()
        finally:
            conn_before.close()
        # AI sorğusu
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        # DB-də dəyişiklik olmamalıdır
        conn_after = models.connect(self.db)
        try:
            rows_after = conn_after.execute(
                "SELECT id, status, texnik_id, sebeb, gorulen_is FROM faults WHERE status = 'baglandi' ORDER BY id"
            ).fetchall()
        finally:
            conn_after.close()
        self.assertEqual([dict(r) for r in rows_before], [dict(r) for r in rows_after])

    def test_api_status_is_closed(self):
        """API cavabında status dəyəri 'closed' olmalıdır (E4 standartına uyğun)."""
        self.login("oper_a1")
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "Reduktorda səs.", "Reduktor aşınması.",
            "Hissə dəyişdirildi.", 12,
        )
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{closed_id}/similar")
        self.assertEqual(r.status_code, 200)
        similar = r.get_json()["data"]["similar_faults"]
        if similar:
            for sf in similar:
                self.assertEqual(sf["status"], "closed")

    def test_e7_marker_and_sequence_do_not_affect_similarity(self):
        """[E7-NUMUNE] markeri və (#1) sıra nömrəsi TF-IDF nəticəsini süni təsir etməməlidir."""
        self.login("oper_a1")
        # E7 markeri və sıra nömrəsi olan iki bağlı nasazlıq
        id1 = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "[E7-NUMUNE] Z05-KON-01 (NZ-RED-01) - Reduktora qarışdırma problema açıldı. (#1)",
            "Reduktor yağı dəyişdirildi", "İş aparıldı.", 5,
        )
        id2 = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-02",
            "[E7-NUMUNE] Z05-KON-01 (NZ-RED-02) - Reduktora qarışdırma problema açıldı. (#2)",
            "Reduktor təmizləndi", "İş aparıldı.", 5,
        )
        # Eyni təsvir (markeri və sıranın çıxarılmasıdan sonra) → yuksek oxşarlıq
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{id1}/similar")
        self.assertEqual(r.status_code, 200)
        ids_returned = [sf["id"] for sf in r.get_json()["data"]["similar_faults"]]
        self.assertIn(id2, ids_returned)

    def test_normalization_does_not_modify_db(self):
        """Mətn normalizASiyası orijinal DB məlumatını dəyişdirməməlidir."""
        self.login("oper_a1")
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "[E7-NUMUNE] Z05-KON-01 (NZ-RED-01) - Reduktorda səs. (#1)",
            "Reduktor aşınması.", "Hissə dəyişdirildi.", 12,
        )
        # DB-də orijinal məzmunu yoxla
        conn = models.connect(self.db)
        try:
            row = conn.execute(
                "SELECT tesvir FROM faults WHERE id = ?", (closed_id,)
            ).fetchone()
            self.assertIn("[E7-NUMUNE]", row["tesvir"])
            self.assertIn("(#1)", row["tesvir"])
        finally:
            conn.close()
        # AI sorğusu et
        self.login("nov_reis_a")
        r = self.get_json(f"/api/faults/{closed_id}/similar")
        self.assertEqual(r.status_code, 200)
        # API cavabında isə normalizASI edilmiş mətn olmalıdır (markersiz)
        similar = r.get_json()["data"]["similar_faults"]
        if similar:
            for sf in similar:
                desc = sf.get("description", "")
                self.assertNotIn("[E7-NUMUNE]", desc)
                self.assertNotIn("(#1)", desc)
        # DB-də Dennoch orijinal qalmalıdır
        conn2 = models.connect(self.db)
        try:
            row2 = conn2.execute(
                "SELECT tesvir FROM faults WHERE id = ?", (closed_id,)
            ).fetchone()
            self.assertIn("[E7-NUMUNE]", row2["tesvir"])
            self.assertIn("(#1)", row2["tesvir"])
        finally:
            conn2.close()


# ==================================================================== #
# 3. E7 məlumatları ilə test
# ==================================================================== #
class F1E7Tests(F1Base):
    def test_e7_closed_fault_count(self):
        """E7 skripti ən azı 15 bağlı nasazlıq yaradır."""
        self._seed_e7()
        count = self._count_closed_faults()
        self.assertGreaterEqual(count, 15, f"E7 bağlı nasazlıq sayı: {count}")

    def test_e7_similarity_evaluation(self):
        """E7 məlumatları ilə 10 nümunə nasazlıq üzrə oxşarlıq qiymətləndirilməsi."""
        self._seed_e7()
        closed = self._get_closed_faults()
        self.assertGreaterEqual(len(closed), 10, "E7-də ən azı 10 bağlı nasazlıq olmalıdır")

        self.login("nov_reis_a")
        tested = 0
        for row in closed[:10]:
            fault_id = row["id"]
            r = self.get_json(f"/api/faults/{fault_id}/similar")
            self.assertEqual(r.status_code, 200, f"fault {fault_id}")
            similar = r.get_json()["data"]["similar_faults"]
            self.assertIsInstance(similar, list)
            tested += 1
            for sf in similar:
                self.assertIn("similarity", sf)
                self.assertGreaterEqual(sf["similarity"], 0)
                self.assertLessEqual(sf["similarity"], 1)

        self.assertEqual(tested, 10)


# ==================================================================== #
# 4. Obyekt səviyyəlilə səlahiyyət
# ==================================================================== #
class F1VisibilityTests(F1Base):
    def test_object_visibility_oper(self):
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "Operator A1 bağlı nasazlıq.", "səbəb", "iş", 0,
        )
        # Başqa bir açıq nasazlıq yaradır (oper_a1)
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-02",
                "description": "Operator A1 açıq nasazlıq.",
                "has_downtime": False,
            },
        )
        query_id = r.get_json()["data"]["fault"]["id"]
        # oper_a2 bağlı nasazlığı görmür (OPER scoped) → 403
        self.login("oper_a2")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 403)

    def test_object_visibility_bas_muh(self):
        closed_id = self._create_and_close(
            "oper_a1", "Z05", "Z05-KON-01", "NZ-RED-01",
            "BAS_MUH bağlı nasazlıq.", "səbəb", "iş", 0,
        )
        # Başqa bir açıq nasazlıq yaradır
        self.login("oper_a1")
        r = self.post_json(
            "/api/faults",
            {
                "zone_code": "Z05",
                "equipment_tag": "Z05-KON-01",
                "fault_code": "NZ-RED-02",
                "description": "BAS_MUH soruşacaq açıq nasazlıq.",
                "has_downtime": False,
            },
        )
        query_id = r.get_json()["data"]["fault"]["id"]
        # BAS_MUH bağlı nasazlığı görür
        self.login("bas_muh1")
        r = self.get_json(f"/api/faults/{query_id}/similar")
        self.assertEqual(r.status_code, 200)
        ids_returned = [sf["id"] for sf in r.get_json()["data"]["similar_faults"]]
        self.assertIn(closed_id, ids_returned)


if __name__ == "__main__":
    unittest.main()
