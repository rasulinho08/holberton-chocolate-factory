#!/usr/bin/env python
"""E7 — 1 hefteik numune melumat (novbeler, 18 nasazliq / 16 bagli, anbar hereketleri)."""

from __future__ import annotations

import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.models import DB_YOLU, connect, create_schema

BAKU_TZ = timezone(timedelta(hours=4))
TAG_MARKER = "[E7-NUMUNE]"


def _iso(days_ago: int, hour: int = 8, minute: int = 0) -> str:
    now = datetime.now(BAKU_TZ).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return (now - timedelta(days=days_ago)).isoformat()


def _pick_rows(conn: sqlite3.Connection, sql: str) -> list[sqlite3.Row]:
    return conn.execute(sql).fetchall()


def _resolve_equipment_and_component(
    eq_by_tag: dict[str, sqlite3.Row],
    fallback_eq: list[sqlite3.Row],
    comps_by_eq: dict[str, list[sqlite3.Row]],
    preferred_eq: str,
    comp_category: str | None,
    idx: int,
) -> tuple[str, str | None]:
    eq_row = eq_by_tag.get(preferred_eq) or fallback_eq[idx % len(fallback_eq)]
    eq_tag = eq_row["tag"]
    eq_comps = comps_by_eq.get(eq_tag) or []

    if comp_category:
        matching = [c for c in eq_comps if c["kateqoriya"] == comp_category]
        if matching:
            return eq_tag, matching[idx % len(matching)]["tag"]

    if eq_comps:
        return eq_tag, eq_comps[idx % len(eq_comps)]["tag"]
    return eq_tag, None


def seed_e7(db_path: Path) -> dict[str, int]:
    conn = connect(db_path)
    try:
        create_schema(conn)
        conn.execute("BEGIN IMMEDIATE")

        e7_fault_ids = [
            r["id"]
            for r in conn.execute("SELECT id FROM faults WHERE tesvir LIKE ?", (f"{TAG_MARKER}%",))
        ]
        if e7_fault_ids:
            q = ",".join("?" for _ in e7_fault_ids)
            conn.execute(f"DELETE FROM stock_moves WHERE nasazliq_id IN ({q})", e7_fault_ids)
            conn.execute(f"DELETE FROM faults WHERE id IN ({q})", e7_fault_ids)

        conn.execute("DELETE FROM stock_moves WHERE qeyd LIKE ?", (f"{TAG_MARKER}%",))
        conn.execute(
            "DELETE FROM shifts WHERE id IN (SELECT shift_id FROM work_logs WHERE qeyd LIKE ?)",
            (f"{TAG_MARKER}%",),
        )

        users_by_role: dict[str, list[int]] = {}
        all_user_ids: list[int] = []
        for r in conn.execute("SELECT id, vezife_kodu FROM users WHERE active = 1 ORDER BY id"):
            all_user_ids.append(r["id"])
            users_by_role.setdefault(r["vezife_kodu"], []).append(r["id"])

        if not all_user_ids:
            raise RuntimeError("Bazada aktiv istifadeci yoxdur. Evvelce `py seed.py` isledin.")

        reis_ids = users_by_role.get("NOV_REIS") or all_user_ids
        oper_ids = users_by_role.get("OPER") or all_user_ids
        tech_ids = (
            (users_by_role.get("MEXANIK") or [])
            + (users_by_role.get("ELEKTRIK") or [])
            + (users_by_role.get("AVTOMAT") or [])
            or all_user_ids
        )

        equipment_rows = _pick_rows(conn, "SELECT tag, ad, zona_kodu, tip, kritiklik FROM equipment ORDER BY tag")
        if not equipment_rows:
            raise RuntimeError("Bazada qurgu yoxdur. Evvelce `py seed.py` isledin.")
        eq_by_tag = {r["tag"]: r for r in equipment_rows}

        comp_rows = _pick_rows(conn, "SELECT tag, qurgu_tag, kateqoriya, ad FROM components ORDER BY tag")
        comps_by_eq: dict[str, list[sqlite3.Row]] = {}
        for c in comp_rows:
            comps_by_eq.setdefault(c["qurgu_tag"], []).append(c)

        ft_rows = _pick_rows(conn, "SELECT kod, kateqoriya, ad, kime_oturulur FROM fault_types ORDER BY kod")
        if not ft_rows:
            raise RuntimeError("Bazada nasazliq novu (fault_types) yoxdur.")
        ft_by_code = {r["kod"]: r for r in ft_rows}

        spare_rows = _pick_rows(conn, "SELECT kod FROM spare_parts ORDER BY kod")

        brigades = ["A", "B", "C", "D", "E"]
        shift_ids: list[int] = []
        for idx in range(14):
            day_offset = 6 - (idx // 2)
            slot = idx % 2
            start_h = 7 if slot == 0 else 15
            end_h = 15 if slot == 0 else 23
            briqada = brigades[idx % len(brigades)]
            reis_id = reis_ids[idx % len(reis_ids)]
            cur = conn.execute(
                """
                INSERT INTO shifts (briqada, novbe_reisi_id, baslama, bitme, status)
                VALUES (?, ?, ?, ?, 'bagli')
                """,
                (briqada, reis_id, _iso(day_offset, start_h, 0), _iso(day_offset, end_h, 0)),
            )
            shift_ids.append(cur.lastrowid)

        # Her nasazliq ucun nov_kodu, qurgu, komponent, tesvir, sebeb ve gorulen_is uygundur.
        # Eyni qurguda (Z01-CNV-01 ve Z02-QOV-01) tekrarlanan hadiseler saxlanilir.
        fault_cases = [
            (
                "Z01-CNV-01",
                "NZ-KMR-01",
                "Kəmər / konveyer lenti",
                "baglandi",
                1,
                18,
                "Paxla qebul konveyerinin lenti yuk altinda surusur, mehsul axini lengiyir.",
                "Lent dartilmasinin zeiflemesi ve baraban sethinde yapisqan qaliq",
                "Dartici boltlari tenzimlenildi, lent ve baraban sethi temizlenib yoxlanildi",
            ),
            (
                "Z01-CNV-01",
                "NZ-KMR-01",
                "Kəmər / konveyer lenti",
                "baglandi",
                1,
                14,
                "Qebul konveyerinde lent yeniden surusmeye basladi, xett muveqqeti dayandirildi.",
                "Konveyer lentinin dartma mexanizminin bosalmasi",
                "Dartma tenzimlemesi tekrar sazlandi ve yuk altinda sira sinaq kecirildi",
            ),
            (
                "Z01-CNV-01",
                "NZ-RUL-02",
                "Rulman",
                "baglandi",
                1,
                25,
                "Konveyer bas barabaninin rulman yataginda temperatur normadan yuxari qalxdi.",
                "Rulman daxilinde yaglanmanin azalmasi ve artiq mexaniki surtunme",
                "Rulman yaglandi, temperatur sensoru ile qizma rejimi nezarete goturuldu",
            ),
            (
                "Z02-QOV-01",
                "NZ-MOT-01",
                "Elektrik mühərriki",
                "baglandi",
                1,
                22,
                "Qovurma barabani muherrikinin korpusunda qizma qeyde alindi.",
                "Havalandirma kanallarinda kakao qabigi tozu yigilmasi ve yuk artimi",
                "Muherrikin soyutma qanadlari temizlendi, cereyan ve temperatur olculdu",
            ),
            (
                "Z02-QOV-01",
                "NZ-MOT-01",
                "Elektrik mühərriki",
                "baglandi",
                1,
                20,
                "Qovurma aparatinda muherrik qizması yeniden musahide olundu.",
                "Xett gerginliyindeki dalgalanma ve baraban yukunun normadan artiq olmasi",
                "Elektrik qidalanma elaqeleri sixildi, partiya hecmi normaya salindi",
            ),
            (
                "Z02-QOV-01",
                "NZ-SEN-03",
                "Sensor",
                "baglandi",
                0,
                10,
                "Qovurma temperaturunun gosterici paneldeki reqemleri dalgalanir.",
                "Temperatur sensorunun naqil birlesmesinde bosluq",
                "Sensor klemmalari berkitildi ve gosterici sabitlesdirildi",
            ),
            (
                "Z02-ELK-01",
                "NZ-MOT-02",
                "Elektrik mühərriki",
                "baglandi",
                1,
                16,
                "Elek qurgusunun vibrasiya muherrikinde yad ses ve titreme yarandi.",
                "Muherrik bercaqlarinin bosalmasi ve disbalans",
                "Bercaklar sixildi, muherrik dayagi yoxlanilib islek veziyyete qaytarildi",
            ),
            (
                "Z02-SIR-01",
                "NZ-KMR-02",
                "Kəmər / konveyer lenti",
                "baglandi",
                1,
                35,
                "Siralama xettinin lenti qirildi ve xett dayandirildi.",
                "Lent sethinde uzunmuddetli asınma ve keskin kenarli cismin ilismesi",
                "Zedelenmis lent hissesi berpa olundu/deyisdirildi, xett senedlesdirildi",
            ),
            (
                "Z03-CAT-01",
                "NZ-RED-02",
                "Reduktor",
                "baglandi",
                0,
                12,
                "Catladici reduktorunun govdesinden yag sizmasi askar edildi.",
                "Reduktor kipkacinin asınması ve yag seviyyesinin yuxari olmasi",
                "Kipkac yoxlanildi, sizma yeri temizlenib yag seviyyesi normaya getirildi",
            ),
            (
                "Z03-WIN-01",
                "NZ-VAL-03",
                "Klapan",
                "baglandi",
                1,
                15,
                "Winnower hava xettindeki klapanda pnevmatik hava sizmasi esidildi.",
                "Hava fitinqinin bosalmasi ve sızdırmazliq halqasinin asınması",
                "Hava xetti birlesmeleri berkitildi ve tezyiq itkisi aradan qaldirildi",
            ),
            (
                "Z03-VEL-01",
                "NZ-RUL-03",
                "Rulman",
                "baglandi",
                1,
                19,
                "Vibrasiyali elek rulmaninda bosluq ve artiq vibrasiya yaranib.",
                "Rulman yuvasi oturacaginda bosluq ve is rejiminin vibrasiyasi",
                "Rulman oturacagi yoxlanildi, berkitme elementleri sazlandi",
            ),
            (
                "Z04-UYU-01",
                "NZ-MOT-03",
                "Elektrik mühərriki",
                "baglandi",
                1,
                24,
                "Uyuducu muherrikinin istilik/asiri cereyan qorumasi atdi.",
                "Xammal beslemesinin suretli verilmesi sebebinden muherrikin asiri yuklenmesi",
                "Qoruyucu rele yoxlanildi, besleme sureti tenzimlenib muherrik isedi",
            ),
            (
                "Z04-RAF-01",
                "NZ-RED-01",
                "Reduktor",
                "baglandi",
                1,
                21,
                "Rulonlu rafinator reduktorundan kukunltulu ses ve titreme geldi.",
                "Disli carx ilismesinin pozulmasi ve yag ozluluyunun deyismesi",
                "Reduktor yagi yoxlanildi, bercaqlar berkitildi ve sessiz isleme berpa edildi",
            ),
            (
                "Z05-KON-01",
                "NZ-NAS-01",
                "Nasos",
                "baglandi",
                0,
                11,
                "Konse bagli kitle sirkulyasiya nasosunun salnikinden sizma bas verdi.",
                "Nasos salnikinin asınması ve tezyiqin qisa muddet artmasi",
                "Salnik sixildi, sizma dayandirildi ve nasos is rejimi yoxlanildi",
            ),
            (
                "Z05-CEN-01",
                "NZ-NAS-02",
                "Nasos",
                "baglandi",
                1,
                17,
                "Kutle ceninin verilis nasosunda mehsuldarliq asagi dusdu.",
                "Emme xettinde qati kitle qaliginin yigilmasi",
                "Nasos boslugu ve emme xetti temizlendi, axin normaya qaytarildi",
            ),
            (
                "Z04-TRZ-01",
                "NZ-SEN-02",
                "Sensor",
                "baglandi",
                0,
                9,
                "Dozalama terezisinin ceki sensorundan siqnal daxil olmur.",
                "Sensor kabelinin zedelenmesi ve ya konnektorun aralanmasi",
                "Konnektor berkitildi, kabel xetti yoxlanilib siqnal berpa edildi",
            ),
            (
                "Z02-QOV-01",
                "NZ-FRC-01",
                "Tezlik çeviricisi",
                "icrada",
                1,
                None,
                "Qovurma aparatini idare eden tezlik ceviricisinde xeta kodu gorunur.",
                None,
                None,
            ),
            (
                "Z01-CNV-01",
                "NZ-MOT-04",
                "Elektrik mühərriki",
                "aciq",
                1,
                None,
                "Qebul konveyerinin muherriki start duymesine basildiqda ise dusmur.",
                None,
                None,
            ),
        ]

        created_fault_ids: list[int] = []
        for idx, (
            pref_eq,
            ft_code,
            comp_cat,
            st,
            dt,
            dt_min,
            desc_text,
            cause,
            work,
        ) in enumerate(fault_cases):
            ft_row = ft_by_code.get(ft_code) or ft_rows[idx % len(ft_rows)]
            eq_tag, comp_tag = _resolve_equipment_and_component(
                eq_by_tag=eq_by_tag,
                fallback_eq=equipment_rows,
                comps_by_eq=comps_by_eq,
                preferred_eq=pref_eq,
                comp_category=comp_cat,
                idx=idx,
            )

            acan_id = oper_ids[idx % len(oper_ids)]
            texnik_id = None if st == "aciq" else tech_ids[idx % len(tech_ids)]
            day_ago = 6 - (idx % 7)
            opened_at = _iso(day_ago, 9 + (idx % 8), 10)
            closed_at = _iso(day_ago, 10 + (idx % 8), 45) if st == "baglandi" else None
            tesvir = f"{TAG_MARKER} {desc_text}"

            cur = conn.execute(
                """
                INSERT INTO faults
                    (komponent_tag, qurgu_tag, nov_kodu, tesvir, acan_id, texnik_id,
                     status, dayanma, dayanma_deq, sebeb, gorulen_is, acilma, baglanma)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    comp_tag,
                    eq_tag,
                    ft_row["kod"],
                    tesvir,
                    acan_id,
                    texnik_id,
                    st,
                    dt,
                    dt_min,
                    cause,
                    work,
                    opened_at,
                    closed_at,
                ),
            )
            created_fault_ids.append(cur.lastrowid)

        move_count = 0
        if spare_rows:
            for idx in range(8):
                sp_code = spare_rows[idx % len(spare_rows)]["kod"]
                fault_id = created_fault_ids[idx % len(created_fault_ids)]
                user_id = tech_ids[idx % len(tech_ids)]
                day_ago = 6 - (idx % 7)
                if idx < 5:
                    conn.execute(
                        """
                        INSERT INTO stock_moves
                            (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
                        VALUES (?, ?, 'mexaric', ?, ?, ?, ?)
                        """,
                        (
                            sp_code,
                            -1,
                            fault_id,
                            user_id,
                            _iso(day_ago, 10, 20),
                            f"{TAG_MARKER} Nasazliq #{fault_id} ucun ehtiyat hisse mexarici",
                        ),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO stock_moves
                            (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
                        VALUES (?, ?, 'medaxil', NULL, ?, ?, ?)
                        """,
                        (
                            sp_code,
                            3,
                            user_id,
                            _iso(day_ago, 14, 0),
                            f"{TAG_MARKER} Anbara medaxil",
                        ),
                    )
                move_count += 1

        conn.commit()

        closed_faults = conn.execute(
            "SELECT COUNT(*) FROM faults WHERE status = 'baglandi'"
        ).fetchone()[0]
        total_faults = conn.execute("SELECT COUNT(*) FROM faults").fetchone()[0]

        return {
            "shifts_added": len(shift_ids),
            "faults_added": len(created_fault_ids),
            "total_faults": total_faults,
            "closed_faults": closed_faults,
            "stock_moves_added": move_count,
        }
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


def _stdout_safe() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(errors="replace")
            except Exception:
                continue


def main() -> int:
    _stdout_safe()
    db_path = Path(os.environ.get("ZAVOD_DB") or DB_YOLU)
    stats = seed_e7(db_path)
    print("E7 numune melumat elave edildi:", stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
