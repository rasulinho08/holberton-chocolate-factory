"""F1 · AI paneli (T5) testləri.

1. AI keyfiyyəti (ai/oxsar.py): Azərbaycan hərfləri, şəkilçilər və əlaqəsiz mətn.
2. Panelin söykəndiyi əlaqə: E7 nümunə məlumatında operator nasazlıq açır, kart üçün
   GET /api/faults/<id>/similar mənalı təklif və panelin işlətdiyi sahələri qaytarır.
F1 API-sinin öz testləri T4-ündür (tests/test_f1.py). Panelin özü brauzerdə yoxlanıb
(docs/f1_ai_paneli.md). Müvəqqəti SQLite DB işlədilir; instance/zavod.db-yə toxunulmur.
"""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

import e7_numune_melumat as e7_mod
from ai.oxsar import MIN_OXSARLIQ, find_similar_faults
from tests.test_e4_ekranlar import TEST_PAROL, E4Base

# Kartdakı “Oxşar keçmiş nasazlıqlar” paneli bu sahələri göstərir (nasazliq.js, aiSetir)
PANEL_SAHELERI = {"id", "equipment_tag", "category", "description", "cause", "work_performed",
                  "downtime_minutes", "closed_at", "similarity"}


def _nasazliq(no, tesvir, tip):
    return {"id": no, "description": tesvir, "equipment_type": tip}


class F1KeyfiyyetTestleri(unittest.TestCase):
    """Operator Azərbaycan hərfləri ilə yazır, keçmiş qeydlər (E7) latın hərfləri ilədir."""

    def test_azerbaycan_herfleri_latin_yazilisla_tutusur(self):
        sorgu = _nasazliq(100, "Qəbul konveyerinin lenti yük altında sürüşür", "konveyer")
        netice = find_similar_faults(sorgu, [
            _nasazliq(1, "Paxla qebul konveyerinin lenti yuk altinda surusur, mehsul axini lengiyir.", "konveyer"),
            _nasazliq(2, "Qovurma barabani muherrikinin korpusunda qizma qeyde alindi.", "qovurma aparatı"),
        ])
        self.assertEqual([n["id"] for n in netice], [1])
        self.assertGreaterEqual(netice[0]["similarity"], 0.5)

    def test_sekilcili_sozler_tutusur(self):
        # “reduktordan” ~ “reduktorundan”, “titrəyir” ~ “titreme”: eyni qurğu tipindəki nasos sızmasından üstündür
        sorgu = _nasazliq(100, "Konş işləyəndə reduktordan güclü səs gəlir, korpus titrəyir", "konş")
        netice = find_similar_faults(sorgu, [
            _nasazliq(13, "Rulonlu rafinator reduktorundan kukunltulu ses ve titreme geldi.", "rafinator"),
            _nasazliq(14, "Konse bagli kitle sirkulyasiya nasosunun salnikinden sizma bas verdi.", "konş"),
        ])
        self.assertEqual(netice[0]["id"], 13)

    def test_elaqesiz_metn_qaytarilmir(self):
        sorgu = _nasazliq(100, "Nasosun gücünü artırmaq lazımdır.", "nasos")
        self.assertEqual(find_similar_faults(sorgu, [_nasazliq(1, "Reduktora qarışdırma problema açıldı.", "konş")]), [])

    def test_hedd_ve_sira(self):
        sorgu = _nasazliq(100, "Kütlə nasosunun salnikindən sızma var", "nasos")
        netice = find_similar_faults(sorgu, [
            _nasazliq(5, "Kutle ceninin verilis nasosunda mehsuldarliq asagi dusdu.", "çən"),
            _nasazliq(4, "Konse bagli kitle sirkulyasiya nasosunun salnikinden sizma bas verdi.", "konş"),
            _nasazliq(3, "Siralama xettinin lenti qirildi ve xett dayandirildi.", "sıralama xətti"),
        ])
        self.assertEqual(netice[0]["id"], 4)
        oxsarliqlar = [n["similarity"] for n in netice]
        self.assertEqual(oxsarliqlar, sorted(oxsarliqlar, reverse=True))
        self.assertTrue(all(MIN_OXSARLIQ <= x <= 1 for x in oxsarliqlar))


class F1PanelTestleri(E4Base):
    """Demo, addım 2–3: operator konşda nasazlıq açır, kartda oxşar keçmiş nasazlıqlar görünür."""

    def setUp(self):
        super().setUp()
        with patch.dict(os.environ, {"SEED_PASSWORD": TEST_PAROL}):
            e7_mod.seed_e7(self.db)

    def _demo_nasazligi(self):
        self.login("oper_a1")
        r = self.api_post("/api/faults", {
            "zone_code": "Z05", "equipment_tag": "Z05-KON-01", "component_tag": "Z05-KON-01-GB01",
            "fault_code": "NZ-RED-01", "description": "Konş işləyəndə reduktordan güclü səs gəlir, korpus titrəyir",
            "has_downtime": True,
        })
        self.assertEqual(r.status_code, 201, r.get_json())
        return r.get_json()["data"]["fault"]["id"]

    def test_operator_oz_nasazliginda_oxsarlari_gorur(self):
        no = self._demo_nasazligi()
        r = self.client.get(f"/api/faults/{no}/similar")
        self.assertEqual(r.status_code, 200, r.get_json())
        oxsarlar = r.get_json()["data"]["similar_faults"]
        self.assertTrue(1 <= len(oxsarlar) <= 3, oxsarlar)
        self.assertEqual(oxsarlar[0]["category"], "Reduktor")
        for o in oxsarlar:
            self.assertLessEqual(PANEL_SAHELERI, set(o), o)
            self.assertEqual(o["status"], "closed")
            self.assertNotEqual(o["id"], no)

    def test_kart_sehifesi_mexanike_acilir(self):
        no = self._demo_nasazligi()
        self.login("mexanik_a")
        self.assertEqual(self.client.get(f"/nasazliq/{no}").status_code, 200)
        r = self.client.get(f"/api/faults/{no}/similar")
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertTrue(r.get_json()["data"]["similar_faults"])

    def test_anbardar_panel_api_sine_girmir(self):
        no = self._demo_nasazligi()
        self.login("anbardar1")
        self.assertEqual(self.client.get(f"/api/faults/{no}/similar").status_code, 403)


if __name__ == "__main__":
    unittest.main()
