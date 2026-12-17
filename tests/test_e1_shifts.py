import os
import tempfile
import unittest

from app import create_app
from app.models import connect, init_db
from werkzeug.security import generate_password_hash


class TestE1Shifts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "zavod_test.db")
        conn = connect(self.db_path)
        init_db(conn)

        pw_hash = generate_password_hash("test-parol")
        users = [
            (1, "reis_a", "Elvin Reis", "NOV_REIS", "A", pw_hash, 1),
            (2, "reis_b", "Kamran Reis", "NOV_REIS", "B", pw_hash, 1),
            (3, "oper_a1", "Tural Oper", "OPER", "A", pw_hash, 1),
            (4, "anbar1", "Sevda Anbar", "ANBARDAR", "gunduz", pw_hash, 1),
        ]
        conn.executemany(
            """
            INSERT INTO users (id, login, ad, vezife_kodu, briqada, parol_hash, active)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            users,
        )

        conn.execute(
            """
            INSERT INTO posts (kod, ad, zonalar, qurgular, yer, novbede_nefer, vezife_kodu, sebeb)
            VALUES ('P01', 'Qovurma postu', 'Z02', 'QOV-01', 'Z02', 2, 'OPER', NULL)
            """
        )
        conn.executemany(
            """
            INSERT INTO checklist (id, post_kodu, sira, bend, cavab_tipi, vahid)
            VALUES (?, 'P01', ?, ?, ?, ?)
            """,
            [
                (101, 1, "Temperatur normadadirmi?", "he_yox", None),
                (102, 2, "Cixis temperaturu (C)", "reqem", "C"),
            ],
        )
        conn.commit()
        conn.close()

        self.app = create_app({"TESTING": True, "DB_PATH": self.db_path, "SECRET_KEY": "test-secret"})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def login_and_csrf(self, login: str, parol: str = "test-parol"):
        res = self.client.post(
            "/login",
            data={"login": login, "parol": parol},
            follow_redirects=False,
        )
        self.assertIn(res.status_code, (302, 303))
        csrf_res = self.client.get("/api/shifts/csrf")
        self.assertEqual(csrf_res.status_code, 200)
        return csrf_res.get_json()["data"]["csrf_token"]

    def test_01_open_shift_and_block_duplicate_active_shift(self):
        token = self.login_and_csrf("reis_a")
        headers = {"X-CSRF-Token": token}

        r1 = self.client.post("/api/shifts/open", json={"brigade": "A"}, headers=headers)
        self.assertEqual(r1.status_code, 201)

        r2 = self.client.post("/api/shifts/open", json={"brigade": "A"}, headers=headers)
        self.assertEqual(r2.status_code, 409)

    def test_02_negative_checklist_requires_note_and_action(self):
        token = self.login_and_csrf("reis_a")
        self.client.post("/api/shifts/open", json={"brigade": "A"}, headers={"X-CSRF-Token": token})
        self.client.post("/logout", data={"csrf_token": token})

        op_token = self.login_and_csrf("oper_a1")
        bad = self.client.post(
            "/api/shifts/checklists/P01",
            json={"answers": [{"item_id": 101, "answer": "no", "note": "qisa", "action": "self_resolved"}]},
            headers={"X-CSRF-Token": op_token},
        )
        self.assertEqual(bad.status_code, 400)

        good = self.client.post(
            "/api/shifts/checklists/P01",
            json={
                "answers": [
                    {
                        "item_id": 101,
                        "answer": "no",
                        "note": "Qovurma barabaninda temperatur 10C asagi dusdu",
                        "action": "reported_to_supervisor",
                    },
                    {"item_id": 102, "answer": 135},
                ]
            },
            headers={"X-CSRF-Token": op_token},
        )
        self.assertEqual(good.status_code, 200)

    def test_03_handover_submit_blocks_new_shift_until_accepted(self):
        token = self.login_and_csrf("reis_a")
        headers = {"X-CSRF-Token": token}
        self.client.post("/api/shifts/open", json={"brigade": "A"}, headers=headers)

        draft = self.client.post(
            "/api/shifts/handover/draft",
            json={"last_product": "dark", "note": "Qaralama qeyd"},
            headers=headers,
        )
        self.assertEqual(draft.status_code, 200)

        submit = self.client.post(
            "/api/shifts/handover/submit",
            json={
                "last_product": "dark",
                "note": "Novbe normal kecdi",
                "production": [
                    {"product": "dark", "quantity_kg": 420},
                    {"product": "milk", "quantity_kg": 310},
                    {"product": "white", "quantity_kg": 150},
                ],
                "downtime_records": [],
            },
            headers=headers,
        )
        self.assertEqual(submit.status_code, 200)
        self.assertEqual(submit.get_json()["data"]["shift"]["status"], "handover_pending")

        blocked_open = self.client.post("/api/shifts/open", json={"brigade": "A"}, headers=headers)
        self.assertEqual(blocked_open.status_code, 409)

        self.client.post("/logout", data={"csrf_token": token})
        b_token = self.login_and_csrf("reis_b")
        accept = self.client.post("/api/shifts/handover/accept", json={}, headers={"X-CSRF-Token": b_token})
        self.assertEqual(accept.status_code, 200)
        self.assertEqual(accept.get_json()["data"]["closed_shift"]["status"], "closed")

    def test_04_role_permission_denied_for_warehouse_user(self):
        anbar_token = self.login_and_csrf("anbar1")
        res = self.client.get("/api/shifts/current", headers={"X-CSRF-Token": anbar_token})
        self.assertEqual(res.status_code, 403)


if __name__ == "__main__":
    unittest.main()
