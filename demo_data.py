#!/usr/bin/env python
"""Pitch demo datası: mövcud instance/zavod.db bazasına real istehsalat təhvilləri,
aktiv növbə heyəti (shift_checks) və aşağı anbar qalıqları əlavə edir (idempotent)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import DB_YOLU, connect

BAKU_TZ = timezone(timedelta(hours=4))


def populate_pitch_demo(db_path=DB_YOLU) -> dict[str, int]:
    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        now = datetime.now(BAKU_TZ).replace(microsecond=0)

        # 1. Bağlı növbələr üçün handovers + handover_production əlavə et
        closed_shifts = conn.execute(
            """
            SELECT id, novbe_reisi_id, baslama, bitme
            FROM shifts
            WHERE status = 'bagli'
            ORDER BY id ASC
            """
        ).fetchall()

        reises = [
            r["id"]
            for r in conn.execute(
                "SELECT id FROM users WHERE vezife_kodu = 'NOV_REIS' AND active = 1 ORDER BY id"
            ).fetchall()
        ]

        # Realistik gündəlik şokolad istehsalı (tünd, südlü, ağ - kq)
        prod_patterns = [
            (420, 680, 210),
            (485, 740, 235),
            (390, 620, 195),
            (510, 790, 260),
            (460, 710, 225),
            (540, 820, 275),
            (495, 760, 240),
            (525, 805, 255),
            (445, 695, 215),
            (560, 850, 290),
            (515, 780, 245),
            (580, 870, 305),
            (535, 815, 265),
            (610, 910, 320),
        ]
        last_products = ["sudlu", "tund", "ag"]
        handovers_added = 0

        for idx, sh in enumerate(closed_shifts):
            exists = conn.execute(
                "SELECT id FROM handovers WHERE shift_id = ?", (sh["id"],)
            ).fetchone()
            if exists:
                continue
            qebul_id = reises[(idx + 1) % len(reises)] if reises else sh["novbe_reisi_id"]
            vaxt = sh["bitme"] or sh["baslama"]
            son_mehsul = last_products[idx % len(last_products)]
            cur = conn.execute(
                """
                INSERT INTO handovers (shift_id, veren_id, qebul_eden_id, son_mehsul, qeyd, vaxt)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    sh["id"],
                    sh["novbe_reisi_id"],
                    qebul_id,
                    son_mehsul,
                    "Plan üzrə istehsal tamamlandı, avadanlıqlar yoxlanıldı.",
                    vaxt,
                ),
            )
            hid = cur.lastrowid
            tund_kg, sudlu_kg, ag_kg = prod_patterns[idx % len(prod_patterns)]
            for code, kg in (("tund", tund_kg), ("sudlu", sudlu_kg), ("ag", ag_kg)):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO handover_production (handover_id, mehsul, miqdar_kq)
                    VALUES (?, ?, ?)
                    """,
                    (hid, code, kg),
                )
            handovers_added += 1

        # 2. Aktiv növbə yoxdursa aç, varsa onun üçün faktiki heyət (shift_checks) əlavə et
        active = conn.execute(
            "SELECT id, briqada, novbe_reisi_id FROM shifts WHERE status = 'aciq' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if active is None and reises:
            cur = conn.execute(
                """
                INSERT INTO shifts (briqada, novbe_reisi_id, baslama, bitme, status)
                VALUES ('A', ?, ?, NULL, 'aciq')
                """,
                (reises[0], (now - timedelta(hours=3)).isoformat()),
            )
            active_id = cur.lastrowid
            active_brigade = "A"
        else:
            active_id = active["id"] if active else None
            active_brigade = active["briqada"] if active else "A"

        checks_added = 0
        if active_id is not None:
            existing_checks = conn.execute(
                "SELECT COUNT(*) FROM shift_checks WHERE shift_id = ?", (active_id,)
            ).fetchone()[0]
            if existing_checks == 0:
                staff_rows = conn.execute(
                    """
                    SELECT id FROM users
                    WHERE active = 1 AND (briqada = ? OR vezife_kodu = 'OPER')
                    ORDER BY CASE WHEN briqada = ? THEN 0 ELSE 1 END, id
                    LIMIT 5
                    """,
                    (active_brigade, active_brigade),
                ).fetchall()
                checklist_rows = conn.execute(
                    "SELECT id, post_kodu FROM checklist ORDER BY post_kodu, sira LIMIT 10"
                ).fetchall()
                for i, chk in enumerate(checklist_rows):
                    if not staff_rows:
                        break
                    uid = staff_rows[i % len(staff_rows)]["id"]
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO shift_checks
                            (shift_id, user_id, post_kodu, bend_id, cavab, qeyd, vaxt, tedbir)
                        VALUES (?, ?, ?, ?, 'he', NULL, ?, NULL)
                        """,
                        (
                            active_id,
                            uid,
                            chk["post_kodu"],
                            chk["id"],
                            (now - timedelta(hours=2, minutes=30 - i)).isoformat(),
                        ),
                    )
                    checks_added += 1

        # 3. Minimum həddən aşağı düşən 2 ehtiyat hissəsi (anbar xəbərdarlıqları görünsün)
        low_cnt = conn.execute(
            "SELECT COUNT(*) FROM stock_balances WHERE qaliq < min_qaliq"
        ).fetchone()[0]
        stock_adj = 0
        if low_cnt < 2:
            candidates = conn.execute(
                "SELECT kod, qaliq, min_qaliq FROM stock_balances WHERE min_qaliq > 1 AND qaliq >= min_qaliq ORDER BY kod LIMIT 2"
            ).fetchall()
            admin_user = conn.execute(
                "SELECT id FROM users WHERE vezife_kodu = 'ANBARDAR' LIMIT 1"
            ).fetchone()
            uid = admin_user["id"] if admin_user else 1
            for part in candidates:
                drop = int(part["qaliq"]) - max(0, int(part["min_qaliq"]) - 1)
                if drop > 0:
                    conn.execute(
                        """
                        INSERT INTO stock_moves (ehtiyat_hisse_kodu, miqdar, nov, nasazliq_id, user_id, vaxt, qeyd)
                        VALUES (?, ?, 'mexaric', NULL, ?, ?, 'Planlı texniki xidmət sərfiyyatı')
                        """,
                        (part["kod"], -drop, uid, (now - timedelta(hours=1)).isoformat()),
                    )
                    stock_adj += 1

        # 4. Son 24 saatda bağlanan 2 nasazlıq olsun ki, zonalar üzrə 24s dayanma qrafiki canlı görünsün
        recent_closed = conn.execute(
            """
            SELECT COUNT(*) FROM faults
            WHERE status = 'baglandi' AND baglanma >= ? AND COALESCE(dayanma_deq, 0) > 0
            """,
            ((now - timedelta(hours=24)).isoformat(),),
        ).fetchone()[0]
        if recent_closed == 0:
            rows_to_refresh = conn.execute(
                """
                SELECT id FROM faults
                WHERE status = 'baglandi' AND COALESCE(dayanma_deq, 0) > 0
                ORDER BY id DESC LIMIT 3
                """
            ).fetchall()
            for idx, r in enumerate(rows_to_refresh):
                conn.execute(
                    "UPDATE faults SET baglanma = ? WHERE id = ?",
                    ((now - timedelta(hours=3 + idx * 4)).isoformat(), r["id"]),
                )

        conn.commit()
        return {
            "handovers_added": handovers_added,
            "checks_added": checks_added,
            "stock_adjustments": stock_adj,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    print("Pitch demo data hazırdır:", populate_pitch_demo())
