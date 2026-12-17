"""C6 — SQLite baza sxemi və köməkçi funksiyalar.

Layihə qərarı: SQLAlchemy istifadə olunmur, yalnız Python-un standart
``sqlite3`` modulu. Bütün cədvəl və sütun adları ``docs/*.csv`` başlıqlarına,
C6 tapşırığına və B5/T5-in təsdiqlənmiş dəyişikliklərinə uyğundur.

B5/T5-dən gələn əlavələr:
- ``users.active``;
- ``zones.allergen``;
- ``work_logs.status`` və ``work_logs.evvelki_id``;
- ``shift_checks.tedbir``, ``shift_checks.nasazliq_id``, ``shift_checks.reis_qeyd``;
- ``handovers.son_mehsul`` (``istehsal`` və ``dayanmalar`` çıxarılıb);
- ``handover_production`` və ``handover_stops`` cədvəlləri.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


KÖK = Path(__file__).resolve().parent.parent
DB_YOLU = KÖK / "instance" / "zavod.db"
VIEW_ADI = "stock_balances"

# Hesabat və yoxlama üçün 18 cədvəl (istifadəçinin verdiyi sıra ilə).
TABLES = (
    "users",
    "zones",
    "posts",
    "checklist",
    "equipment",
    "components",
    "spare_parts",
    "stock_moves",
    "shifts",
    "shift_checks",
    "handovers",
    "fault_types",
    "faults",
    "work_logs",
    "vezifeler",
    "selahiyyet",
    "handover_production",
    "handover_stops",
)

# Asılılıqlara görə təhlükəsiz silmə sırası (uşaqlar əvvəl).
DROP_ORDER = (
    "stock_moves",
    "shift_checks",
    "handover_stops",
    "handover_production",
    "handovers",
    "work_logs",
    "checklist",
    "posts",
    "shifts",
    "faults",
    "fault_types",
    "components",
    "equipment",
    "zones",
    "selahiyyet",
    "users",
    "spare_parts",
    "vezifeler",
)

# Cədvəllər asılılıq sırası ilə yaradılır. SQLite foreign key hədəfinin
# sonra yaradılmasına icazə verir, amma aydınlıq üçün valideyn əvvəl gəlir.
SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS vezifeler (
        kod TEXT PRIMARY KEY,
        ad TEXT NOT NULL,
        tabedir TEXT NOT NULL,
        novbeli TEXT NOT NULL CHECK (novbeli IN ('növbəli', 'gündüz')),
        vezifeler TEXT NOT NULL,
        platforma_rolu TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        login TEXT NOT NULL UNIQUE,
        ad TEXT NOT NULL,
        parol_hash TEXT NOT NULL,
        vezife_kodu TEXT NOT NULL REFERENCES vezifeler(kod),
        briqada TEXT NOT NULL CHECK (briqada IN ('A', 'B', 'C', 'D', 'E', 'gunduz')),
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS zones (
        kod TEXT PRIMARY KEY,
        ad TEXT NOT NULL,
        sahe_m2 REAL NOT NULL CHECK (sahe_m2 > 0),
        funksiya TEXT NOT NULL,
        daxil_olan TEXT,
        cixan TEXT,
        gigiyena_sinfi TEXT NOT NULL
            CHECK (gigiyena_sinfi IN ('xam', 'təmiz', 'ümumi', 'tullantı')),
        allergen TEXT CHECK (allergen IS NULL OR allergen = 'süd'),
        post_var TEXT NOT NULL CHECK (post_var IN ('bəli', 'xeyr'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS spare_parts (
        kod TEXT PRIMARY KEY,
        ad TEXT NOT NULL,
        kateqoriya TEXT NOT NULL,
        atributlar TEXT,
        vahid TEXT NOT NULL,
        min_qaliq INTEGER NOT NULL CHECK (min_qaliq >= 0),
        max_qaliq INTEGER NOT NULL CHECK (max_qaliq >= min_qaliq),
        ref TEXT,
        sebeb TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS equipment (
        tag TEXT PRIMARY KEY,
        ad TEXT NOT NULL,
        zona_kodu TEXT NOT NULL REFERENCES zones(kod),
        tip TEXT NOT NULL,
        funksiya TEXT,
        kritiklik TEXT NOT NULL CHECK (kritiklik IN ('A', 'B', 'C')),
        menbe TEXT
    )
    """,
    # components.ehtiyat_hisse_kodu qəsdən FK deyil: 15 sətirdə kod yerinə
    # "saxlanmır, səbəb: ..." izahı yazılıb və bu mətn itirilməməlidir.
    """
    CREATE TABLE IF NOT EXISTS components (
        tag TEXT PRIMARY KEY,
        qurgu_tag TEXT NOT NULL REFERENCES equipment(tag),
        kateqoriya TEXT NOT NULL,
        ad TEXT NOT NULL,
        atributlar TEXT,
        ehtiyat_hisse_kodu TEXT,
        menbe TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fault_types (
        kod TEXT PRIMARY KEY,
        kateqoriya TEXT NOT NULL,
        ad TEXT NOT NULL,
        elamet TEXT NOT NULL,
        kime_oturulur TEXT NOT NULL
            CHECK (kime_oturulur IN ('ELEKTRIK', 'MEXANIK', 'AVTOMAT')),
        menbe TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS faults (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        komponent_tag TEXT REFERENCES components(tag),
        qurgu_tag TEXT NOT NULL REFERENCES equipment(tag),
        nov_kodu TEXT NOT NULL REFERENCES fault_types(kod),
        tesvir TEXT NOT NULL,
        acan_id INTEGER NOT NULL REFERENCES users(id),
        texnik_id INTEGER REFERENCES users(id),
        status TEXT NOT NULL DEFAULT 'aciq'
            CHECK (status IN ('aciq', 'qebul', 'icrada', 'baglandi')),
        dayanma INTEGER NOT NULL DEFAULT 0 CHECK (dayanma IN (0, 1)),
        dayanma_deq INTEGER CHECK (dayanma_deq IS NULL OR dayanma_deq >= 0),
        sebeb TEXT,
        gorulen_is TEXT,
        acilma TEXT NOT NULL,
        baglanma TEXT,
        CHECK (status <> 'baglandi' OR (sebeb IS NOT NULL AND gorulen_is IS NOT NULL))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS posts (
        kod TEXT PRIMARY KEY,
        ad TEXT NOT NULL,
        zonalar TEXT NOT NULL,
        qurgular TEXT,
        yer TEXT,
        novbede_nefer INTEGER NOT NULL CHECK (novbede_nefer > 0),
        vezife_kodu TEXT NOT NULL REFERENCES vezifeler(kod),
        sebeb TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS checklist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_kodu TEXT NOT NULL REFERENCES posts(kod),
        sira INTEGER NOT NULL CHECK (sira > 0),
        bend TEXT NOT NULL,
        cavab_tipi TEXT NOT NULL CHECK (cavab_tipi IN ('he_yox', 'reqem')),
        vahid TEXT,
        UNIQUE (post_kodu, sira)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS shifts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        briqada TEXT NOT NULL CHECK (briqada IN ('A', 'B', 'C', 'D', 'E')),
        novbe_reisi_id INTEGER NOT NULL REFERENCES users(id),
        baslama TEXT NOT NULL,
        bitme TEXT,
        status TEXT NOT NULL DEFAULT 'qebulda'
            CHECK (status IN ('qebulda', 'aciq', 'tehvilde', 'bagli'))
    )
    """,
    # Eyni vaxtda yalnız bir "açıq" növbə ola bilər.
    """
    CREATE UNIQUE INDEX IF NOT EXISTS ux_shifts_bir_aciq
        ON shifts(status) WHERE status = 'aciq'
    """,
    """
    CREATE TABLE IF NOT EXISTS shift_checks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shift_id INTEGER NOT NULL REFERENCES shifts(id),
        user_id INTEGER NOT NULL REFERENCES users(id),
        post_kodu TEXT NOT NULL REFERENCES posts(kod),
        bend_id INTEGER NOT NULL REFERENCES checklist(id),
        cavab TEXT NOT NULL CHECK (length(trim(cavab)) > 0),
        qeyd TEXT,
        vaxt TEXT NOT NULL,
        tedbir TEXT CHECK (tedbir IS NULL OR tedbir IN ('ozum', 'reis', 'nasazliq', 'baxildi')),
        nasazliq_id INTEGER REFERENCES faults(id),
        reis_qeyd TEXT,
        UNIQUE (shift_id, bend_id),
        CHECK (cavab <> 'xeyr' OR tedbir IS NOT NULL)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS handovers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shift_id INTEGER NOT NULL UNIQUE REFERENCES shifts(id),
        veren_id INTEGER NOT NULL REFERENCES users(id),
        qebul_eden_id INTEGER REFERENCES users(id),
        son_mehsul TEXT NOT NULL CHECK (son_mehsul IN ('tund', 'sudlu', 'ag')),
        qeyd TEXT,
        vaxt TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS handover_production (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        handover_id INTEGER NOT NULL REFERENCES handovers(id) ON DELETE CASCADE,
        mehsul TEXT NOT NULL CHECK (mehsul IN ('tund', 'sudlu', 'ag')),
        miqdar_kq REAL NOT NULL CHECK (miqdar_kq >= 0),
        UNIQUE (handover_id, mehsul)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS handover_stops (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        handover_id INTEGER NOT NULL REFERENCES handovers(id) ON DELETE CASCADE,
        sebeb TEXT NOT NULL,
        baslama TEXT NOT NULL,
        bitme TEXT NOT NULL,
        CHECK (bitme >= baslama)
    )
    """,
    # "is" SQL açar sözüdür; hər yerdə dırnaqla yazılmalıdır.
    """
    CREATE TABLE IF NOT EXISTS work_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        shift_id INTEGER NOT NULL REFERENCES shifts(id),
        user_id INTEGER NOT NULL REFERENCES users(id),
        qurgu_tag TEXT NOT NULL REFERENCES equipment(tag),
        "is" TEXT NOT NULL,
        baslama TEXT NOT NULL,
        bitme TEXT,
        qeyd TEXT,
        status TEXT NOT NULL DEFAULT 'davam_edir'
            CHECK (status IN ('davam_edir', 'bitdi', 'yarimciq', 'davam_etdirildi')),
        evvelki_id INTEGER REFERENCES work_logs(id),
        CHECK (status = 'davam_edir' OR bitme IS NOT NULL)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_moves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ehtiyat_hisse_kodu TEXT NOT NULL REFERENCES spare_parts(kod),
        miqdar INTEGER NOT NULL CHECK (miqdar <> 0),
        nov TEXT NOT NULL CHECK (nov IN ('ilkin', 'medaxil', 'mexaric', 'duzelis')),
        nasazliq_id INTEGER REFERENCES faults(id),
        user_id INTEGER REFERENCES users(id),
        vaxt TEXT NOT NULL,
        qeyd TEXT,
        CHECK (
            (nov IN ('ilkin', 'medaxil') AND miqdar > 0)
            OR (nov = 'mexaric' AND miqdar < 0)
            OR (nov = 'duzelis' AND miqdar <> 0)
        )
    )
    """,
    # Bir ehtiyat hissə üçün yalnız bir ilkin qalıq sətri.
    """
    CREATE UNIQUE INDEX IF NOT EXISTS ux_stock_moves_ilkin
        ON stock_moves(ehtiyat_hisse_kodu) WHERE nov = 'ilkin'
    """,
    """
    CREATE TABLE IF NOT EXISTS selahiyyet (
        rol TEXT PRIMARY KEY REFERENCES vezifeler(kod),
        novbe TEXT NOT NULL CHECK (novbe IN ('-', 'O', 'Y', 'T')),
        nasazliq TEXT NOT NULL CHECK (nasazliq IN ('-', 'O', 'Y', 'T')),
        is_jurnali TEXT NOT NULL CHECK (is_jurnali IN ('-', 'O', 'Y', 'T')),
        anbar TEXT NOT NULL CHECK (anbar IN ('-', 'O', 'Y', 'T')),
        struktur TEXT NOT NULL CHECK (struktur IN ('-', 'O', 'Y', 'T')),
        istifadeciler TEXT NOT NULL CHECK (istifadeciler IN ('-', 'O', 'Y', 'T'))
    )
    """,
    # Sorğu sürətini artıran adi indekslər.
    "CREATE INDEX IF NOT EXISTS ix_equipment_zona ON equipment(zona_kodu)",
    "CREATE INDEX IF NOT EXISTS ix_components_qurgu ON components(qurgu_tag)",
    "CREATE INDEX IF NOT EXISTS ix_checklist_post ON checklist(post_kodu)",
    "CREATE INDEX IF NOT EXISTS ix_shift_checks_shift ON shift_checks(shift_id)",
    "CREATE INDEX IF NOT EXISTS ix_shift_checks_post ON shift_checks(post_kodu)",
    "CREATE INDEX IF NOT EXISTS ix_faults_qurgu ON faults(qurgu_tag)",
    "CREATE INDEX IF NOT EXISTS ix_faults_status ON faults(status)",
    "CREATE INDEX IF NOT EXISTS ix_stock_moves_hisse ON stock_moves(ehtiyat_hisse_kodu)",
    "CREATE INDEX IF NOT EXISTS ix_work_logs_shift ON work_logs(shift_id)",
    # Qalıq ayrıca sütunda saxlanmır: hərəkətlərin cəmi kimi hesablanır.
    f"""
    CREATE VIEW IF NOT EXISTS {VIEW_ADI} AS
    SELECT
        sp.kod,
        sp.ad,
        sp.kateqoriya,
        sp.atributlar,
        sp.vahid,
        sp.min_qaliq,
        sp.max_qaliq,
        sp.ref,
        COALESCE(SUM(sm.miqdar), 0) AS qaliq
    FROM spare_parts AS sp
    LEFT JOIN stock_moves AS sm
        ON sm.ehtiyat_hisse_kodu = sp.kod
    GROUP BY
        sp.kod,
        sp.ad,
        sp.kateqoriya,
        sp.atributlar,
        sp.vahid,
        sp.min_qaliq,
        sp.max_qaliq,
        sp.ref
    """,
)


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Bazaya qoşulur və foreign key yoxlamasını aktivləşdirir."""
    path = Path(db_path) if db_path is not None else DB_YOLU
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Mövcud olmayan cədvəlləri, indeksləri və view-u yaradır.

    Bütün ifadələr ``IF NOT EXISTS`` ilə yazılıb; standart seed rejimində
    mövcud cədvəllərə toxunmur, heç bir ``DROP`` etmir.
    """
    for statement in SCHEMA_STATEMENTS:
        conn.execute(statement)


def drop_schema(conn: sqlite3.Connection) -> None:
    """Yalnız bu layihənin bildiyi cədvəlləri və view-u silir."""
    conn.execute(f"DROP VIEW IF EXISTS {VIEW_ADI}")
    for table in DROP_ORDER:
        conn.execute(f'DROP TABLE IF EXISTS "{table}"')


def schema_objects(conn: sqlite3.Connection) -> dict[str, str]:
    """Bazadakı cədvəl və view-ları {ad: növ} şəklində qaytarır."""
    rows = conn.execute(
        """
        SELECT name, type
        FROM sqlite_master
        WHERE type IN ('table', 'view')
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()
    return {row["name"]: row["type"] for row in rows}


def init_db(conn: sqlite3.Connection) -> None:
    """Köhnə testlərlə uyğunluq üçün: create_schema-nın ləqəbi."""
    create_schema(conn)
