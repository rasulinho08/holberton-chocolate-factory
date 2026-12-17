"""D4 · Səlahiyyət matrisi və rol yoxlama dekoratoru.

Mənbə: ``docs/09_selahiyyet.csv`` və ``docs/10_is_axinlari.md``.
İşarələr:

- ``-`` modulu görmür (icazə yoxdur);
- ``O`` yalnız oxuyur;
- ``Y`` oxuyur və yazır;
- ``T`` oxuyur, təsdiqləyir və öz iş axınına aid qeydləri yazır.

Vacib qeyd: bu dekorator yalnız **modul səviyyəsində** qapıdır. Obyekt
səviyyəsindəki biznes qaydaları (məsələn, OPER yalnız öz postunun çeklistini
görür, texnik yalnız öz ixtisasına ötürüləni qəbul edir, LABORANT yalnız
allergen təsdiqini yazır) E/F modullarında ayrıca yoxlanmalıdır. ``T``-nin
``yaz`` hüququ bu səbəbdən geniş görünə bilər; onu məhdudlaşdırmaq
dekoratorun deyil, çağıran marşrutun vəzifəsidir.
"""

from __future__ import annotations

from functools import wraps

from flask import abort, current_app
from flask_login import current_user

MODULLAR = (
    "novbe",
    "nasazliq",
    "is_jurnali",
    "anbar",
    "struktur",
    "istifadeciler",
    "directory",
)

# Əməliyyat → icazə verən işarələr. Naməlum əməl heç bir icazə vermir.
EMELLER = {
    "oxu": frozenset({"O", "Y", "T"}),
    "yaz": frozenset({"Y", "T"}),
    "tesdiq": frozenset({"T"}),
}

# 09_selahiyyet.csv ilə eyni matris (9 rol × 6 modul).
SELAHIYYET = {
    "BAS_MUH": {
        "novbe": "O",
        "nasazliq": "O",
        "is_jurnali": "O",
        "anbar": "O",
        "struktur": "O",
        "istifadeciler": "O",
        "directory": "O",
    },
    "NOV_REIS": {
        "novbe": "T",
        "nasazliq": "Y",
        "is_jurnali": "O",
        "anbar": "O",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "OPER": {
        "novbe": "Y",
        "nasazliq": "Y",
        "is_jurnali": "Y",
        "anbar": "-",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "ELEKTRIK": {
        "novbe": "-",
        "nasazliq": "Y",
        "is_jurnali": "Y",
        "anbar": "Y",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "AVTOMAT": {
        "novbe": "-",
        "nasazliq": "Y",
        "is_jurnali": "Y",
        "anbar": "Y",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "MEXANIK": {
        "novbe": "-",
        "nasazliq": "Y",
        "is_jurnali": "Y",
        "anbar": "Y",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "ANBARDAR": {
        "novbe": "-",
        "nasazliq": "-",
        "is_jurnali": "-",
        "anbar": "Y",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "LABORANT": {
        "novbe": "-",
        "nasazliq": "Y",
        "is_jurnali": "T",
        "anbar": "-",
        "struktur": "O",
        "istifadeciler": "-",
    },
    "ADMIN": {
        "novbe": "-",
        "nasazliq": "-",
        "is_jurnali": "-",
        "anbar": "-",
        "struktur": "O",
        "istifadeciler": "Y",
    },
}

# Matris modulu → C7 menyu açarı. ``sablon.MENYU`` ilə uyğunluq testi üçün.
MODUL_MENYU = {
    "novbe": "novbe",
    "nasazliq": "nasazliq",
    "is_jurnali": "jurnal",
    "anbar": "anbar",
    "struktur": "struktur",
    "istifadeciler": "istifadeciler",
}


def icaze_var(rol: str | None, modul: str, emel: str = "oxu") -> bool:
    """Rolun modulda verilmiş əməliyyata icazəsi varmı?

    Naməlum rol, modul və ya əməl üçün **həmişə** ``False`` qaytarır.
    ADMIN-a sənədlərdə olmayan avtomatik tam səlahiyyət verilmir.
    """
    if emel not in EMELLER or modul not in MODULLAR:
        return False
    rol_matrisi = SELAHIYYET.get(rol)
    if rol_matrisi is None:
        return False
    isare = rol_matrisi.get(modul)
    if isare is None:
        return False
    return isare in EMELLER[emel]


def selahiyyet_lazim(modul: str, emel: str = "oxu"):
    """Marşrutu modul səviyyəsində səlahiyyət yoxlaması ilə bağlayır.

    - autentifikasiya olunmayan istifadəçi ``login_manager`` vasitəsilə
      login səhifəsinə yönləndirilir;
    - icazəsiz autentifikasiya olunmuş istifadəçi HTTP 403 alır;
    - naməlum modul/əməl default olaraq icazə vermir.
    """

    def dekorator(view):
        @wraps(view)
        def sarici(*args, **kwargs):
            if not current_user.is_authenticated:
                return current_app.login_manager.unauthorized()
            if not icaze_var(
                getattr(current_user, "vezife_kodu", None), modul, emel
            ):
                abort(403)
            return view(*args, **kwargs)

        return sarici

    return dekorator
