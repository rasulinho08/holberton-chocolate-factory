"""C7 · Ümumi şablonun məlumatı (T5).

base.html bu modulun bütün şablonlara verdiyi dəyişənlərlə işləyir:

    menyu             istifadəçinin roluna görə menyu bəndləri
    rol_adi           vəzifənin adı, məs. "Proses operatoru"
    aktiv_novbe       başlıqdakı növbə nişanı üçün açıq növbə, yoxdursa None
    xeberdarliq_sayi  🔔 düyməsindəki say
    xeberdarliq_url   🔔 düyməsinin açdığı yer
    planset           True olanda düymələr və mətn böyüyür (operator)

Qoşmaq (app/__init__.py, tətbiq yaradıldıqdan sonra):

    from . import sablon
    sablon.qos(app)

Flask-Login hələ yoxdursa da (D4-dən əvvəl) səhifələr açılır, yalnız başlıq zolağı görünmür.

Açıq növbə və xəbərdarlıq sayı hazır olanda funksiyaları ötürün:

    sablon.qos(app, aktiv_novbe=aktiv_novbe_tap, xeberdarliq_sayi=xeberdarliq_say, xeberdarliq_url=xeberdarliq_yeri)

    aktiv_novbe_tap()            → {"briqada": "A", "saat": "07:00–15:00", "status": "açıq"} və ya None
    xeberdarliq_say(istifadeci)  → int
    xeberdarliq_yeri(istifadeci) → "/anbar?asagi=1" və ya None (None: rolun ana səhifəsi + #xeberdarliqlar)
"""

from flask import current_app

try:
    from flask_login import current_user
except ImportError:  # Flask-Login hələ quraşdırılmayıb (D4-dən əvvəl)
    current_user = None

# 03_vezifeler.csv: kod → ad
ROL_ADLARI = {
    "BAS_MUH": "Baş mühəndis",
    "NOV_REIS": "Növbə rəisi",
    "OPER": "Proses operatoru",
    "ELEKTRIK": "Elektrik",
    "AVTOMAT": "Avtomatika (KİP) mühəndisi",
    "MEXANIK": "Mexanik",
    "ANBARDAR": "Anbardar",
    "LABORANT": "Laborant",
    "ADMIN": "Sistem administratoru",
}

# Menyu bəndi: açar → (ad, ünvan, bu başlanğıcla açılan səhifələrdə bənd seçilmiş görünür)
# Ünvanlar B5 README, bölmə 1-dəndir; marşrutlar eyni ünvanlarla yazılmalıdır.
BENDLER = {
    "ana": ("Ana panel", "/", "/"),
    "novbe": ("Növbə", "/novbe/qebul", "/novbe"),
    "nasazliq": ("Nasazlıqlar", "/nasazliq", "/nasazliq"),
    "jurnal": ("İş jurnalı", "/jurnal", "/jurnal"),
    "anbar": ("Anbar", "/anbar", "/anbar"),
    "struktur": ("Struktur", "/struktur", "/struktur"),
    "plan": ("Plan", "/plan", "/plan"),
    "idare": ("İdarə paneli", "/idare", "/idare"),
    "istifadeciler": ("İstifadəçilər", "/admin/istifadeciler", "/admin"),
    "directory": ("İşçi heyəti", "/monitor/staff", "/monitor/staff"),
    "shift_monitor": ("Növbə monitorinqi", "/monitor/shifts", "/monitor/shifts"),
    "checklist_monitor": ("Çeklist monitorinqi", "/monitor/checklist", "/monitor/checklist"),
    "production_stats": ("İstehsalat statistikası", "/monitor/production", "/monitor/production"),
    "fault_analytics": ("Nasazlıq analitikası", "/monitor/faults", "/monitor/faults"),
    "stock_analytics": ("Anbar analitikası", "/monitor/stock", "/monitor/stock"),
    "alert_center": ("Xəbərdarlıq mərkəzi", "/monitor/alerts", "/monitor/alerts"),
}

_TEXNIK = ["ana", "nasazliq", "jurnal", "anbar", "struktur", "plan"]

# Rola görə menyu: B5 README, bölmə 2.
# C2-nin 09_selahiyyet.csv matrisi ilə tutuşdurulub (02.12), uyğundur: rolun modulda hüququ yoxdursa (-), bənd menyuda yoxdur.
# Menyu qrupları: başlıq → [bənd açarlari]. Boş başlıq = catégoriezəmə yoxdur.
MENYU = {
    "OPER": [
        (None, ["ana", "novbe", "nasazliq", "jurnal", "struktur", "plan"]),
    ],
    "NOV_REIS": [
        (None, ["idare", "novbe", "nasazliq", "jurnal", "anbar", "struktur", "plan"]),
    ],
    "ELEKTRIK": [(None, _TEXNIK)],
    "AVTOMAT": [(None, _TEXNIK)],
    "MEXANIK": [(None, _TEXNIK)],
    "ANBARDAR": [(None, ["ana", "anbar", "struktur", "plan"])],
    "LABORANT": [(None, ["ana", "nasazliq", "jurnal", "struktur", "plan"])],
    "BAS_MUH": [
        ("İdarə paneli", ["idare"]),
        ("Monitorinq", ["directory", "shift_monitor", "checklist_monitor"]),
        ("Analitika", ["production_stats", "fault_analytics", "stock_analytics"]),
        ("Zavod", ["novbe", "nasazliq", "anbar", "struktur", "plan"]),
        ("Xəbərdarlıq mərkəzi", ["alert_center"]),
    ],
    "ADMIN": [
    ("Sistem administration", ["ana", "istifadeciler", "struktur", "plan"]),
],
}

# Operator planşetlə işləyir: düymələr ən azı 48 px, mətn 16 px (README, bölmə 2).
PLANSET_ROLLARI = {"OPER"}


def _marsrut_movcuddur(url: str) -> bool:
    """Verilmiş URL cari tətbiqdə GET ilə qeydiyyatdan keçibmi."""
    try:
        current_app.url_map.bind("localhost").match(url, method="GET")
        return True
    except Exception:
        return False


def menyu_ucun(rol):
    """Rolun menyu bəndləri: [{"grup": str|None, "bendler": [{"acar", "ad", "url", "prefiks"}, ...]}, ...].

    Yalnız faktiki qeydiyyatdan keçmiş GET marşrutları göstərilir.
    Bu, hələ implementasiya olunmamış modulların menyuda 404 verməsinin
    qarşısını alır; marşrut əlavə olunduqda menyu avtomatik görünəcək.
    """
    netice = []
    for grup_adi, bendenler in MENYU.get(rol, []):
        bendler = []
        for a in bendenler:
            url = BENDLER[a][1]
            if not _marsrut_movcuddur(url):
                continue
            bendler.append({
                "acar": a,
                "ad": BENDLER[a][0],
                "url": url,
                "prefiks": BENDLER[a][2],
            })
        if bendler:
            # ADMIN rolunda her zaman link kimi render et, həmçinin None qrup adı
            # olduğunda da dropdown olmamasını təmin et (sadə linklər)
            is_admin = grup_adi == "Sistem administration"
            dropdown = not is_admin and grup_adi is not None and len(bendler) > 1
            netice.append({
                "grup": grup_adi,
                "bendler": bendler,
                "dropdown": dropdown,
            })
    return netice


def ana_sehife(rol):
    """Girişdən sonra açılan səhifə: mövcud ilk menyu bəndi, yoxdursa '/'."""
    for grup_adi, bendenler in MENYU.get(rol, []):
        for a in bendenler:
            url = BENDLER[a][1]
            if _marsrut_movcuddur(url):
                return url
    return "/"


def _girisli_istifadeci():
    """Daxil olmuş istifadəçi; Flask-Login qoşulmayıbsa və ya giriş yoxdursa None."""
    if current_user is None or not hasattr(current_app, "login_manager"):
        return None
    return current_user if current_user.is_authenticated else None


def qos(app, aktiv_novbe=None, xeberdarliq_sayi=None, xeberdarliq_url=None):
    """Şablon dəyişənlərini tətbiqə qoşur. LoginManager-dən əvvəl və ya sonra çağırmaq olar."""

    @app.context_processor
    def _sablon_deyisenleri():
        if _girisli_istifadeci() is None:
            return {"menyu": [], "rol_adi": "", "aktiv_novbe": None,
                    "xeberdarliq_sayi": 0, "xeberdarliq_url": "/", "planset": False}
        rol = getattr(current_user, "vezife_kodu", "")
        return {
            "menyu": menyu_ucun(rol),
            "rol_adi": ROL_ADLARI.get(rol, rol),
            "aktiv_novbe": aktiv_novbe() if aktiv_novbe else None,
            "xeberdarliq_sayi": xeberdarliq_sayi(current_user) if xeberdarliq_sayi else 0,
            "xeberdarliq_url": (xeberdarliq_url(current_user) if xeberdarliq_url else None)
            or ana_sehife(rol) + "#xeberdarliqlar",
            "planset": rol in PLANSET_ROLLARI,
        }
