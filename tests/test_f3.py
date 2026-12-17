"""F3 · Növbə xülasəsi (LLM, seçimli) testləri.

LLM-ə real sorğu göndərilmir: ai.llm.cavab_al əvəz olunur, HTTP sorğusunun forması isə
urllib.request.urlopen əvəz olunaraq yoxlanır. Meyar: hər bənd mənbə qeydə bağlıdır;
təsdiqsiz heç nə yazılmır (endpoint bazaya yazmır). Müvəqqəti SQLite DB.
"""

from __future__ import annotations

import io
import json
import os
import re
import ssl
import urllib.error
from contextlib import contextmanager
from unittest.mock import patch

from ai import llm
from tests.test_e4_ekranlar import E4Base

ACARLAR = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER", "LLM_MODEL")


@contextmanager
def muhit(**deyerler):
    """Yalnız verilən AI dəyişənləri olan mühit (testdən sonra əvvəlki hala qayıdır)."""
    with patch.dict(os.environ, {}, clear=False):
        for a in ACARLAR:
            os.environ.pop(a, None)
        os.environ.update(deyerler)
        yield


class SahteCavab:
    def __init__(self, data):
        self._b = json.dumps(data).encode("utf-8")

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class F3Base(E4Base):
    def novbe_melumat(self, cavab):
        m = re.search(r'<script type="application/json" id="novbe-melumat">(.*?)</script>', cavab.get_data(as_text=True), re.S)
        self.assertIsNotNone(m)
        return json.loads(m.group(1))

    def novbe_ve_qeydler(self):
        """Rəis A növbəni açır; operator P04-də “yox” yazır; konşda nasazlıq, mexanik hissə götürür."""
        self.login("nov_reis_a")
        self.assertEqual(self.api_post("/api/shifts/open", {"brigade": "A"}).status_code, 201)
        self.login("oper_a1")
        bend = self.db_bir("SELECT id FROM checklist WHERE post_kodu = 'P04' AND sira = 2")[0]
        r = self.api_post("/api/shifts/checklists/P04", {"answers": [
            {"item_id": bend, "answer": "no", "note": "Konşun reduktorundan güclü səs gəlir", "action": "reported_to_supervisor"}]})
        self.assertEqual(r.status_code, 200, r.get_json())
        r = self.api_post("/api/faults", {"zone_code": "Z05", "equipment_tag": "Z05-KON-01", "component_tag": "Z05-KON-01-GB01",
                                          "fault_code": "NZ-RED-01", "description": "Reduktordan səs, korpus titrəyir", "has_downtime": True})
        no = r.get_json()["data"]["fault"]["id"]
        self.login("mexanik_a")
        self.api_post(f"/api/faults/{no}/accept", {})
        self.api_post(f"/api/faults/{no}/start", {})
        r = self.api_post("/api/stock/issue", {"fault_id": no, "part_code": "SP-RUL-0003", "quantity": 1})
        self.assertEqual(r.status_code, 201, r.get_json())
        self.login("nov_reis_a")
        return no

    def saylar(self):
        return [self.db_bir(f"SELECT COUNT(*) FROM {c}")[0] for c in ("handovers", "handover_stops", "faults", "stock_moves", "shift_checks")]


class XulaseTestleri(F3Base):
    def test_acar_yoxdursa_503_ve_duyme_yoxdur(self):
        with muhit():
            self.novbe_ve_qeydler()
            r = self.api_post("/api/shifts/summary", {})
            self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (503, "AI_NOT_CONFIGURED"))
            self.assertIsNone(self.novbe_melumat(self.client.get("/novbe/tehvil"))["ai_xulase"])

    def test_her_bend_menbeye_baglidir_ve_bazaya_yazilmir(self):
        sorgular = []

        def sahte(sistem, mesaj, **_):
            sorgular.append((sistem, mesaj))
            idler = re.findall(r"^\[([A-Z]\d+)\]", mesaj, re.M)
            n = next(i for i in idler if i.startswith("N"))
            c = next(i for i in idler if i.startswith("C"))
            a = next(i for i in idler if i.startswith("A"))
            return "```json\n" + json.dumps({"bendler": [
                {"metn": "Konşun reduktoru səs verir, iş icradadır.", "menbeler": [n, f"[{c}]"]},
                {"metn": "Rulman minimumdan aşağı qalıb.", "menbeler": [a.lower(), "N999999"]},
                {"metn": "Mənbəsiz bənd.", "menbeler": []},
                {"metn": "Uydurma mənbə.", "menbeler": ["X1"]},
            ]}, ensure_ascii=False) + "\n```"

        with muhit(ANTHROPIC_API_KEY="test-acari"), patch("ai.llm.cavab_al", side_effect=sahte):
            no = self.novbe_ve_qeydler()
            self.assertEqual(self.novbe_melumat(self.client.get("/novbe/tehvil"))["ai_xulase"],
                             {"provider": "anthropic", "model": "claude-haiku-5-5"})
            evvel = self.saylar()
            r = self.api_post("/api/shifts/summary", {})
            self.assertEqual(r.status_code, 200, r.get_json())
            self.assertEqual(self.saylar(), evvel)  # təsdiqsiz heç nə yazılmır
        d = r.get_json()["data"]
        self.assertEqual(len(d["bullets"]), 2)
        self.assertEqual(d["dropped"], 2)
        for b in d["bullets"]:
            self.assertTrue(b["sources"])
            for k in b["sources"]:
                self.assertIn(k, d["sources"])
        self.assertEqual(d["sources"][f"N{no}"], {"type": "fault", "label": f"Nasazlıq #{no}", "url": f"/nasazliq/{no}"})
        anbar = next(v for k, v in d["sources"].items() if k.startswith("A"))
        self.assertEqual(anbar["url"], "/anbar/hereket?sekme=tarixce&hisse=SP-RUL-0003")
        cek = next(v for k, v in d["sources"].items() if k.startswith("C"))
        self.assertEqual((cek["label"], cek["url"]), ("Çeklist P04/2", None))
        sistem, mesaj = sorgular[0]
        self.assertIn("Yalnız verilən qeydlərə əsaslan", sistem)
        for parca in ("Çeklist P04, bənd 2", "Rəis hələ baxmayıb", f"Nasazlıq #{no}: Z05-KON-01", "Anbardan məxaric: SP-RUL-0003",
                      "minimumdan aşağıdır"):
            self.assertIn(parca, mesaj)

    def test_ai_xetalari(self):
        with muhit(ANTHROPIC_API_KEY="test-acari"):
            self.novbe_ve_qeydler()
            with patch("ai.llm.cavab_al", side_effect=llm.LLMXetasi("AI xidmətinə qoşulmaq olmadı: internet bağlantısını yoxlayın.")):
                r = self.api_post("/api/shifts/summary", {})
                self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (502, "AI_ERROR"))
                self.assertIn("internet", r.get_json()["error"]["message"])
            for cavab in ("salam", '{"bendler": "yox"}', '{"bendler": [{"metn": "x", "menbeler": ["N1234567"]}]}'):
                with self.subTest(cavab=cavab), patch("ai.llm.cavab_al", return_value=cavab):
                    r = self.api_post("/api/shifts/summary", {})
                    self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (502, "AI_BAD_RESPONSE"))

    def test_qeyd_yoxdursa_ai_cagirilmir(self):
        with muhit(ANTHROPIC_API_KEY="test-acari"), patch("ai.llm.cavab_al") as sahte:
            self.login("nov_reis_a")
            self.api_post("/api/shifts/open", {"brigade": "A"})
            r = self.api_post("/api/shifts/summary", {})
            self.assertEqual((r.status_code, r.get_json()["error"]["code"]), (409, "NO_SOURCES"))
            sahte.assert_not_called()

    def test_icazeler(self):
        with muhit(ANTHROPIC_API_KEY="test-acari"), patch("ai.llm.cavab_al") as sahte:
            self.novbe_ve_qeydler()
            self.assertEqual(self.client.post("/api/shifts/summary", json={}).status_code, 400)  # CSRF yoxdur
            for login, status in (("oper_a1", 403), ("bas_muh1", 403), ("mexanik_a", 403), ("nov_reis_b", 404)):
                with self.subTest(login=login):
                    self.login(login)
                    self.assertEqual(self.api_post("/api/shifts/summary", {}).status_code, status)
            self.client = self.app.test_client()
            self.assertEqual(self.client.post("/api/shifts/summary", json={}).status_code, 401)
            sahte.assert_not_called()


class LLMMusterisiTestleri(F3Base):
    def test_claude_sorgusunun_formasi(self):
        tutulan = {}

        def urlopen(sorgu, timeout):
            tutulan.update(url=sorgu.full_url, basliqlar=dict(sorgu.header_items()), govde=json.loads(sorgu.data), timeout=timeout)
            return SahteCavab({"content": [{"type": "thinking", "thinking": "..."}, {"type": "text", "text": '{"bendler": []}'}],
                               "stop_reason": "end_turn"})

        with muhit(ANTHROPIC_API_KEY="sk-test"), patch("urllib.request.urlopen", side_effect=urlopen):
            self.assertEqual(llm.cavab_al("sistem", "mesaj"), '{"bendler": []}')
        self.assertEqual(tutulan["url"], "https://api.anthropic.com/v1/messages")
        basliqlar = {k.lower(): v for k, v in tutulan["basliqlar"].items()}
        self.assertEqual((basliqlar["x-api-key"], basliqlar["anthropic-version"]), ("sk-test", "2026-10-21"))
        g = tutulan["govde"]
        self.assertEqual((g["model"], g["system"], g["messages"]), ("claude-haiku-5-5", "sistem", [{"role": "user", "content": "mesaj"}]))
        self.assertNotIn("temperature", g)  # 2026-10-21 versiyasında göndərilmir

    def test_claude_xetasi(self):
        def urlopen(sorgu, timeout):
            raise urllib.error.HTTPError(sorgu.full_url, 401, "Unauthorized", {}, io.BytesIO(
                json.dumps({"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}).encode()))

        with muhit(ANTHROPIC_API_KEY="sk-pis"), patch("urllib.request.urlopen", side_effect=urlopen):
            with self.assertRaises(llm.LLMXetasi) as x:
                llm.cavab_al("s", "m")
        self.assertIn("401", str(x.exception))
        self.assertIn("invalid x-api-key", str(x.exception))
        self.assertNotIn("sk-pis", str(x.exception))

    def test_qosulma_xetalari(self):
        hallar = [
            (urllib.error.URLError(ssl.SSLCertVerificationError(1, "CERTIFICATE_VERIFY_FAILED")), "Install Certificates"),
            (urllib.error.URLError(OSError("nodename nor servname provided")), "internet bağlantısını"),
            (TimeoutError("timed out"), "internet bağlantısını"),
        ]
        for xeta, gozlenen in hallar:
            with self.subTest(xeta=type(xeta).__name__), muhit(ANTHROPIC_API_KEY="sk-test"), \
                    patch("urllib.request.urlopen", side_effect=xeta):
                with self.assertRaises(llm.LLMXetasi) as x:
                    llm.cavab_al("s", "m")
                self.assertIn(gozlenen, str(x.exception))

    def test_openai(self):
        with muhit(OPENAI_API_KEY="sk-oa"):
            self.assertIsNone(llm.konfiqurasiya())  # model yazılmayıb
        tutulan = {}

        def urlopen(sorgu, timeout):
            tutulan.update(url=sorgu.full_url, basliqlar={k.lower(): v for k, v in sorgu.header_items()}, govde=json.loads(sorgu.data))
            return SahteCavab({"choices": [{"message": {"content": "cavab"}}]})

        with muhit(OPENAI_API_KEY="sk-oa", LLM_MODEL="muellimin-modeli"), patch("urllib.request.urlopen", side_effect=urlopen):
            self.assertEqual(llm.konfiqurasiya(), {"provider": "openai", "model": "muellimin-modeli"})
            self.assertEqual(llm.cavab_al("s", "m"), "cavab")
        self.assertEqual(tutulan["url"], "https://api.openai.com/v1/chat/completions")
        self.assertEqual(tutulan["basliqlar"]["authorization"], "Bearer sk-oa")
        self.assertEqual([m["role"] for m in tutulan["govde"]["messages"]], ["system", "user"])
