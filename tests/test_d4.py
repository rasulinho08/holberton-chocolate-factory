"""D4 · Giriş və rollar üçün avtomatlaşdırılmış testlər.

Bütün testlər ayrıca müvəqqəti SQLite bazasında işləyir; əsas
``instance/zavod.db`` faylına toxunulmur.

İşə salma::

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from werkzeug.security import check_password_hash, generate_password_hash

import manage
import seed as seed_mod
from app import create_app, models
from app import sablon
from app import selahiyyet as sel

KOK = Path(__file__).resolve().parent.parent
DOCS = KOK / "docs"
CSV_TEST_USERS = DOCS / "13_istifadeciler.csv"
CSV_SELAHIYYET = DOCS / "09_selahiyyet.csv"

TEST_PAROL = "D4-Test-Parolu-123!"
TEST_SECRET = "d4-test-secret-key"
CSRF = "d4-test-csrf-token"

_MODUL_TMP: Path | None = None
_MODUL_DB: Path | None = None


def setUpModule():
    """Bütün testlər üçün bir dəfə müvəqqəti baza hazırlayır."""
    global _MODUL_TMP, _MODUL_DB
    _MODUL_TMP = Path(tempfile.mkdtemp(prefix="d4_test_"))
    _MODUL_DB = _MODUL_TMP / "zavod_test.db"
    with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
        seed_mod.seed_database(_MODUL_DB, reset=False)


def tearDownModule():
    if _MODUL_TMP is not None:
        shutil.rmtree(_MODUL_TMP, ignore_errors=True)


def _app(**elave):
    config = {
        "TESTING": True,
        "SECRET_KEY": TEST_SECRET,
        "DB_PATH": str(_MODUL_DB),
    }
    config.update(elave)
    return create_app(config)


def _csv_oxu(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        setirler = [
            setir
            for setir in f.read().splitlines()
            if setir.strip() and not setir.lstrip().startswith("#")
        ]
    return list(csv.DictReader(io.StringIO("\n".join(setirler))))


def _test_istifadecileri() -> list[dict]:
    return _csv_oxu(CSV_TEST_USERS)


def _csrf_qur(client, token: str = CSRF) -> str:
    with client.session_transaction() as sessiya:
        sessiya["_csrf_token"] = token
    return token


def _giris(client, login: str, parol: str = TEST_PAROL, next_url: str | None = None):
    token = _csrf_qur(client)
    unvan = "/login"
    if next_url is not None:
        unvan += "?next=" + quote(next_url, safe="")
    return client.post(
        unvan,
        data={"login": login, "parol": parol, "csrf_token": token},
        follow_redirects=False,
    )


def _cixis(client, token: str = CSRF):
    return client.post(
        "/logout", data={"csrf_token": token}, follow_redirects=False
    )


def _menyu(html: str) -> list[tuple[str, str]]:
    nav = re.search(r'<nav class="hd-menyu"[^>]*>(.*?)</nav>', html, re.S)
    if nav is None:
        return []
    return [
        (re.sub(r"\s+", " ", metn).strip(), href)
        for href, metn in re.findall(
            r'<a href="([^"]+)"[^>]*>(.*?)</a>', nav.group(1), re.S
        )
    ]


def _gozlenen_ana(rol: str, app) -> str:
    for acar in sablon.MENYU.get(rol, []):
        url = sablon.BENDLER[acar][1]
        try:
            app.url_map.bind("localhost").match(url, method="GET")
            return url
        except Exception:
            continue
    return "/"


def _gozlenen_menyu(rol: str, app=None) -> list[tuple[str, str]]:
    netice = []
    for acar in sablon.MENYU[rol]:
        ad, url, _prefiks = sablon.BENDLER[acar]
        if app is not None:
            try:
                app.url_map.bind("localhost").match(url, method="GET")
            except Exception:
                continue
        netice.append((ad, url))
    return netice


def _hash(db: Path, login: str) -> str:
    conn = models.connect(db)
    try:
        return conn.execute(
            "SELECT parol_hash FROM users WHERE login = ?", (login,)
        ).fetchone()["parol_hash"]
    finally:
        conn.close()


def _user_id(db: Path, login: str) -> int:
    conn = models.connect(db)
    try:
        return conn.execute(
            "SELECT id FROM users WHERE login = ?", (login,)
        ).fetchone()["id"]
    finally:
        conn.close()


def _users_snapshot(db: Path):
    conn = models.connect(db)
    try:
        rows = [
            dict(row)
            for row in conn.execute(
                "SELECT id, login, ad, vezife_kodu, briqada, active "
                "FROM users ORDER BY id"
            )
        ]
        counts = {
            cedvel: conn.execute(
                f'SELECT COUNT(*) FROM "{cedvel}"'
            ).fetchone()[0]
            for cedvel in models.TABLES
        }
    finally:
        conn.close()
    return rows, counts


class GirisTesti(unittest.TestCase):
    def setUp(self):
        self.app = _app()
        self.client = self.app.test_client()

    # 1. Düzgün login və parol
    def test_duzgun_giris(self):
        cavab = _giris(self.client, "oper_a1")
        self.assertEqual(cavab.status_code, 302)
        self.assertEqual(cavab.headers["Location"], "/")
        sehife = self.client.get("/")
        self.assertEqual(sehife.status_code, 200)
        self.assertIn("Tural Kerimov", sehife.get_data(as_text=True))

    # 2. Səhv parol
    def test_sehv_parol(self):
        cavab = _giris(self.client, "oper_a1", parol="sehv-parol")
        self.assertEqual(cavab.status_code, 200)
        self.assertIn(
            "Login və ya parol səhvdir.", cavab.get_data(as_text=True)
        )
        self.assertEqual(self.client.get("/").status_code, 302)

    # 3. Mövcud olmayan login
    def test_movcud_olmayan_login(self):
        cavab = _giris(self.client, "movcud_deyil")
        self.assertEqual(cavab.status_code, 200)
        self.assertIn(
            "Login və ya parol səhvdir.", cavab.get_data(as_text=True)
        )

    # 4. Deaktiv istifadəçi
    def test_deaktiv_istifadeci(self):
        uid = _user_id(_MODUL_DB, "oper_a1")
        conn = models.connect(_MODUL_DB)
        try:
            conn.execute("UPDATE users SET active = 0 WHERE id = ?", (uid,))
            conn.commit()
        finally:
            conn.close()
        try:
            cavab = _giris(self.client, "oper_a1")
            self.assertEqual(cavab.status_code, 200)
            self.assertIn(
                "Login və ya parol səhvdir.", cavab.get_data(as_text=True)
            )
            from app.auth import load_user

            with self.app.test_request_context():
                self.assertIsNone(load_user(str(uid)))
        finally:
            conn = models.connect(_MODUL_DB)
            try:
                conn.execute(
                    "UPDATE users SET active = 1 WHERE id = ?", (uid,)
                )
                conn.commit()
            finally:
                conn.close()

    # 5. Sessiyanın bərpa edilməsi
    def test_sessiya_berpa_olunur(self):
        _giris(self.client, "oper_a1")
        self.assertEqual(self.client.get("/plan").status_code, 200)
        # Girişli sessiya sonrakı sorğuda current_user-i bərpa edir.
        sehife = self.client.get("/").get_data(as_text=True)
        self.assertIn("Tural Kerimov", sehife)
        self.assertIn("Proses operatoru", sehife)

    def test_sessiya_deaktiv_olandan_sonra_berpa_edilmir(self):
        _giris(self.client, "oper_a1")
        uid = _user_id(_MODUL_DB, "oper_a1")
        conn = models.connect(_MODUL_DB)
        try:
            conn.execute("UPDATE users SET active = 0 WHERE id = ?", (uid,))
            conn.commit()
        finally:
            conn.close()
        try:
            self.assertEqual(self.client.get("/").status_code, 302)
        finally:
            conn = models.connect(_MODUL_DB)
            try:
                conn.execute(
                    "UPDATE users SET active = 1 WHERE id = ?", (uid,)
                )
                conn.commit()
            finally:
                conn.close()

    # 6. Girişsiz / və /plan
    def test_girissiz_qorunan_sehifeler(self):
        for unvan, next_deyeri in (("/", "%2F"), ("/plan", "%2Fplan")):
            with self.subTest(unvan=unvan):
                cavab = self.client.get(unvan)
                self.assertEqual(cavab.status_code, 302)
                self.assertEqual(
                    cavab.headers["Location"], f"/login?next={next_deyeri}"
                )

    # 7. Girişdən sonra /plan
    def test_girisden_sonra_plan(self):
        _giris(self.client, "oper_a1")
        self.assertEqual(self.client.get("/plan").status_code, 200)

    # 8. Logout
    def test_logout(self):
        _giris(self.client, "oper_a1")
        cavab = _cixis(self.client)
        self.assertEqual(cavab.status_code, 302)
        self.assertEqual(cavab.headers["Location"], "/login")

    # 9. Logout-dan sonra qorunan səhifələr
    def test_logoutdan_sonra_qorunan_sehifeler(self):
        _giris(self.client, "oper_a1")
        _cixis(self.client)
        for unvan in ("/", "/plan"):
            with self.subTest(unvan=unvan):
                cavab = self.client.get(unvan)
                self.assertEqual(cavab.status_code, 302)
                self.assertIn("/login?next=", cavab.headers["Location"])

    # 10. Təhlükəsiz next parametri
    def test_tehlukesiz_next(self):
        for hedef in ("/plan", "/plan?zona=Z01"):
            with self.subTest(hedef=hedef):
                client = self.app.test_client()
                cavab = _giris(client, "oper_a1", next_url=hedef)
                self.assertEqual(cavab.status_code, 302)
                self.assertEqual(cavab.headers["Location"], hedef)

    # 11. Xarici və təhlükəli next parametrləri
    def test_tehlukesiz_olmayan_next(self):
        tehlukeli = [
            "http://evil.example/",
            "https://evil.example/plan",
            "//evil.example/plan",
            "///evil.example/plan",
            "/\\evil.example",
            "\\\\evil.example",
            "javascript:alert(1)",
            "ftp://evil.example",
            " /plan",
        ]
        for hedef in tehlukeli:
            with self.subTest(hedef=hedef):
                client = self.app.test_client()
                cavab = _giris(client, "oper_a1", next_url=hedef)
                self.assertEqual(cavab.status_code, 302)
                self.assertEqual(cavab.headers["Location"], "/")

    # 12. Bütün 9 rol üzrə menyu
    def test_9_rol_menyusu(self):
        login_uzre = {}
        for row in _test_istifadecileri():
            login_uzre.setdefault(row["vezife_kodu"], row["login"])

        self.assertEqual(set(login_uzre), set(sel.SELAHIYYET))
        for rol, login in login_uzre.items():
            with self.subTest(rol=rol):
                client = self.app.test_client()
                _giris(client, login)
                html = client.get("/").get_data(as_text=True)
                self.assertEqual(_menyu(html), _gozlenen_menyu(rol, self.app))
                self.assertIn(sablon.ROL_ADLARI[rol], html)

    # 13. Bütün CSV test istifadəçiləri ilə giriş
    def test_csvdeki_butun_test_istifadecileri_ile_giris(self):
        rows = _test_istifadecileri()
        self.assertGreater(len(rows), 0)
        seen_logins = set()
        for row in rows:
            with self.subTest(login=row["login"]):
                self.assertNotIn(row["login"], seen_logins)
                seen_logins.add(row["login"])
                gozlenen_yonlendirme = _gozlenen_ana(row["vezife_kodu"], self.app)
                client = self.app.test_client()
                cavab = _giris(client, row["login"])
                self.assertEqual(cavab.status_code, 302)
                self.assertEqual(cavab.headers["Location"], gozlenen_yonlendirme)
                sehife = client.get(gozlenen_yonlendirme)
                self.assertEqual(sehife.status_code, 200)
                self.assertIn(row["ad"], sehife.get_data(as_text=True))

    # 14. Hər istifadəçi yalnız öz rolunun menyusunu görür
    def test_her_istifadeci_oz_menyusu(self):
        for row in _test_istifadecileri():
            with self.subTest(login=row["login"]):
                client = self.app.test_client()
                _giris(client, row["login"])
                html = client.get("/").get_data(as_text=True)
                self.assertEqual(
                    _menyu(html), _gozlenen_menyu(row["vezife_kodu"], self.app)
                )

    # 15. Oxuma, yazma və təsdiq icazələri
    def test_matris_icazeleri(self):
        for rol, setir in sel.SELAHIYYET.items():
            for modul in sel.MODULLAR:
                isare = setir[modul]
                with self.subTest(rol=rol, modul=modul):
                    self.assertEqual(
                        sel.icaze_var(rol, modul, "oxu"),
                        isare in {"O", "Y", "T"},
                    )
                    self.assertEqual(
                        sel.icaze_var(rol, modul, "yaz"),
                        isare in {"Y", "T"},
                    )
                    self.assertEqual(
                        sel.icaze_var(rol, modul, "tesdiq"), isare == "T"
                    )

    # 17. Naməlum rol, modul və əməl
    def test_namelum_deyerler_icaze_vermir(self):
        self.assertFalse(sel.icaze_var("NAMELUM_ROL", "anbar", "oxu"))
        self.assertFalse(sel.icaze_var("OPER", "namelum_modul", "oxu"))
        self.assertFalse(sel.icaze_var("OPER", "novbe", "namelum_emel"))
        self.assertIsNone(sel.SELAHIYYET.get("NAMELUM_ROL"))
        # ADMIN sənədlərdə olmayan avtomatik tam səlahiyyət almır.
        self.assertTrue(sel.icaze_var("ADMIN", "istifadeciler", "yaz"))
        self.assertFalse(sel.icaze_var("ADMIN", "anbar", "yaz"))
        self.assertFalse(sel.icaze_var("ADMIN", "novbe", "oxu"))

    # 18. CSV, DB və Python matrisi
    def test_csv_db_python_matrisi(self):
        csv_matris = {
            row["rol"]: {modul: row[modul] for modul in sel.MODULLAR}
            for row in _csv_oxu(CSV_SELAHIYYET)
        }
        self.assertEqual(csv_matris, sel.SELAHIYYET)

        conn = models.connect(_MODUL_DB)
        try:
            db_matris = {
                row["rol"]: {modul: row[modul] for modul in sel.MODULLAR}
                for row in conn.execute("SELECT * FROM selahiyyet")
            }
        finally:
            conn.close()
        self.assertEqual(db_matris, sel.SELAHIYYET)

        # Menyu ilə matris uyğunluğu.
        for rol, setir in sel.SELAHIYYET.items():
            for modul, menyu_acari in sel.MODUL_MENYU.items():
                with self.subTest(rol=rol, modul=modul):
                    self.assertEqual(
                        menyu_acari in sablon.MENYU.get(rol, []),
                        setir[modul] != "-",
                    )

    # 19. CSRF
    def test_csrf_token_yoxlamasi(self):
        clientsiz = self.app.test_client()
        cavab = clientsiz.post(
            "/login", data={"login": "oper_a1", "parol": TEST_PAROL}
        )
        self.assertEqual(cavab.status_code, 400)

        clientsiz = self.app.test_client()
        _csrf_qur(clientsiz, "dogru-token")
        cavab = clientsiz.post(
            "/login",
            data={
                "login": "oper_a1",
                "parol": TEST_PAROL,
                "csrf_token": "yanlis-token",
            },
        )
        self.assertEqual(cavab.status_code, 400)

        client = self.app.test_client()
        self.assertEqual(_giris(client, "oper_a1").status_code, 302)

        # Login zamanı sessiyadakı token logout üçün də istifadə olunur.
        cavab = client.post("/logout", data={})
        self.assertEqual(cavab.status_code, 400)
        self.assertEqual(_cixis(client).status_code, 302)

    def test_autentifikasiya_olunmus_sessiya_no_store(self):
        _giris(self.client, "oper_a1")
        cavab = self.client.get("/")
        self.assertEqual(cavab.status_code, 200)
        self.assertIn("no-store", cavab.headers.get("Cache-Control", ""))

    def test_login_sehifesi_public(self):
        cavab = self.client.get("/login")
        self.assertEqual(cavab.status_code, 200)
        self.assertIn('name="login"', cavab.get_data(as_text=True))
        self.assertIn('name="parol"', cavab.get_data(as_text=True))


class DekoratorTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        for modul in sel.MODULLAR:
            for emel in ("oxu", "yaz", "tesdiq"):
                def gorunus(m=modul, e=emel):
                    return f"{m}:{e}"

                gorunus.__name__ = f"test_{modul}_{emel}"
                cls.app.add_url_rule(
                    f"/_test/{modul}/{emel}",
                    f"test_{modul}_{emel}",
                    sel.selahiyyet_lazim(modul, emel)(gorunus),
                )

    def _girisli(self, login: str):
        client = self.app.test_client()
        self.assertEqual(_giris(client, login).status_code, 302)
        return client

    def test_girissiz_dekorator_login_e_yonlendirir(self):
        client = self.app.test_client()
        cavab = client.get("/_test/anbar/oxu")
        self.assertEqual(cavab.status_code, 302)
        self.assertIn("/login?next=", cavab.headers["Location"])

    def test_icazesiz_403(self):
        oper = self._girisli("oper_a1")
        self.assertEqual(oper.get("/_test/anbar/oxu").status_code, 403)
        self.assertEqual(oper.get("/_test/anbar/yaz").status_code, 403)
        self.assertEqual(oper.get("/_test/novbe/tesdiq").status_code, 403)
        self.assertEqual(oper.get("/_test/is_jurnali/tesdiq").status_code, 403)

        anbardar = self._girisli("anbardar1")
        self.assertEqual(anbardar.get("/_test/novbe/oxu").status_code, 403)
        self.assertEqual(anbardar.get("/_test/nasazliq/yaz").status_code, 403)

    def test_icazeli_emeliyyatlar(self):
        oper = self._girisli("oper_a1")
        self.assertEqual(oper.get("/_test/novbe/oxu").status_code, 200)
        self.assertEqual(oper.get("/_test/novbe/yaz").status_code, 200)
        self.assertEqual(oper.get("/_test/struktur/oxu").status_code, 200)

        anbardar = self._girisli("anbardar1")
        self.assertEqual(anbardar.get("/_test/anbar/oxu").status_code, 200)
        self.assertEqual(anbardar.get("/_test/anbar/yaz").status_code, 200)

        bas_muh = self._girisli("bas_muh1")
        self.assertEqual(bas_muh.get("/_test/anbar/oxu").status_code, 200)
        self.assertEqual(bas_muh.get("/_test/anbar/yaz").status_code, 403)

        nov_reis = self._girisli("nov_reis_a")
        self.assertEqual(nov_reis.get("/_test/novbe/tesdiq").status_code, 200)

        laborant = self._girisli("laborant1")
        self.assertEqual(
            laborant.get("/_test/is_jurnali/tesdiq").status_code, 200
        )
        self.assertEqual(
            laborant.get("/_test/is_jurnali/yaz").status_code, 200
        )

        admin = self._girisli("admin1")
        self.assertEqual(
            admin.get("/_test/istifadeciler/yaz").status_code, 200
        )
        self.assertEqual(admin.get("/_test/anbar/yaz").status_code, 403)

    def test_wraps_istifade_olunur(self):
        def numune():
            return "ok"

        sarilmis = sel.selahiyyet_lazim("novbe", "oxu")(numune)
        self.assertEqual(sarilmis.__name__, "numune")


class ManageTesti(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="d4_manage_"))
        self.db = self.tmp / "test.db"
        shutil.copy2(_MODUL_DB, self.db)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_test_logins_csv_ile_uygundur(self):
        rows = _test_istifadecileri()
        logins = manage.test_logins(CSV_TEST_USERS)
        self.assertEqual(len(logins), len(rows))
        self.assertEqual(logins, [row["login"] for row in rows])
        self.assertEqual(len(logins), len(set(logins)))

    # 20. Parol dəyişdirmə alətinin işləməsi
    def test_set_password(self):
        kohne = _hash(self.db, "oper_a1")
        diger_kohne = _hash(self.db, "oper_a2")
        evvel_users, evvel_saylar = _users_snapshot(self.db)

        backup, say = manage.set_password(self.db, "oper_a1", "YeniParol-1")
        self.assertEqual(say, 1)
        self.assertIsNotNone(backup)
        self.assertTrue(Path(backup).is_file())

        yeni = _hash(self.db, "oper_a1")
        self.assertNotEqual(kohne, yeni)
        self.assertTrue(check_password_hash(yeni, "YeniParol-1"))
        self.assertFalse(check_password_hash(yeni, TEST_PAROL))
        self.assertEqual(_hash(self.db, "oper_a2"), diger_kohne)

        sonra_users, sonra_saylar = _users_snapshot(self.db)
        self.assertEqual(evvel_saylar, sonra_saylar)
        for evvel, sonra in zip(evvel_users, sonra_users):
            if evvel["login"] == "oper_a1":
                self.assertEqual(
                    {k: v for k, v in evvel.items() if k != "parol_hash"},
                    {k: v for k, v in sonra.items() if k != "parol_hash"},
                )
            else:
                self.assertEqual(evvel, sonra)

        conn = models.connect(self.db)
        try:
            self.assertEqual(
                conn.execute("PRAGMA integrity_check").fetchone()[0], "ok"
            )
            self.assertEqual(
                len(conn.execute("PRAGMA foreign_key_check").fetchall()), 0
            )
        finally:
            conn.close()

    # 21. Yalnız CSV test hesabları + digər məlumatların qorunması
    def test_reset_test_passwords_yalniz_test_hesablari(self):
        conn = models.connect(self.db)
        try:
            conn.execute(
                "INSERT INTO users (login, ad, vezife_kodu, briqada, "
                "parol_hash, active) VALUES (?, ?, ?, ?, ?, 1)",
                (
                    "kenar_test",
                    "Kənar Test",
                    "ADMIN",
                    "gunduz",
                    generate_password_hash("KenarParol-1"),
                ),
            )
            conn.commit()
        finally:
            conn.close()

        kenar_kohne = _hash(self.db, "kenar_test")
        evvel_users, evvel_saylar = _users_snapshot(self.db)

        backup, say = manage.reset_test_passwords(self.db, "TopluParol-1")
        self.assertEqual(say, len(_test_istifadecileri()))
        self.assertIsNotNone(backup)
        self.assertTrue(Path(backup).is_file())

        for row in _test_istifadecileri():
            with self.subTest(login=row["login"]):
                self.assertTrue(
                    check_password_hash(
                        _hash(self.db, row["login"]), "TopluParol-1"
                    )
                )
        self.assertEqual(_hash(self.db, "kenar_test"), kenar_kohne)

        sonra_users, sonra_saylar = _users_snapshot(self.db)
        self.assertEqual(evvel_saylar, sonra_saylar)
        for evvel, sonra in zip(evvel_users, sonra_users):
            if evvel["login"] == "kenar_test":
                self.assertEqual(evvel, sonra)
            else:
                self.assertEqual(
                    {k: v for k, v in evvel.items() if k != "parol_hash"},
                    {k: v for k, v in sonra.items() if k != "parol_hash"},
                )

    def test_rollback_ve_drop_yoxdur(self):
        evvel = {row["login"]: _hash(self.db, row["login"])
                 for row in _test_istifadecileri()}
        evvel_saylar = _users_snapshot(self.db)[1]

        with patch.object(manage, "check_password_hash", return_value=False):
            with self.assertRaises(RuntimeError):
                manage.reset_test_passwords(self.db, "RollbackParol-1")

        sonra = {row["login"]: _hash(self.db, row["login"])
                 for row in _test_istifadecileri()}
        self.assertEqual(evvel, sonra)
        self.assertEqual(evvel_saylar, _users_snapshot(self.db)[1])

        conn = models.connect(self.db)
        try:
            cedveller = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
        finally:
            conn.close()
        self.assertTrue(set(models.TABLES).issubset(cedveller))


if __name__ == "__main__":
    unittest.main()
