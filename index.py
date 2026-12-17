"""Vercel giriş nöqtəsi (zero-config Flask).

Vercel-in fayl sistemi yalnız oxunandır, yazmaq yalnız /tmp-də olur. Buna görə hər yeni
instansiyada vercel/demo.db (bütün demo hesabların parolu: 123456) /tmp-ə köçürülür.
Yeni yazılar (nasazlıq, növbə) həmin instansiya yaşadıqca qalır, sonra demo vəziyyətinə qayıdır.
Daimi baza lazımdırsa, PythonAnywhere istifadə edin (README).
"""

import os
import shutil
from pathlib import Path

_KOK = Path(__file__).resolve().parent
_MENBE = _KOK / "vercel" / "demo.db"
_HEDEF = Path("/tmp/zavod.db")

if not _HEDEF.exists() and _MENBE.exists():
    shutil.copyfile(_MENBE, _HEDEF)

os.environ.setdefault("ZAVOD_DB", str(_HEDEF))
os.environ.setdefault("CHOCOLATE_FACTORY_ENV", "production")
os.environ.setdefault("DEMO_MODE", "1")

from app import app  # noqa: E402  (Vercel `app` WSGI obyektini axtarır)
