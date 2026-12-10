"""F3 · LLM müştərisi: Claude API (Anthropic) və ya OpenAI, SDK-sız (urllib).

Açar və model mühit dəyişənlərindən oxunur (repo kökündəki .env faylı Git-ə düşmür):

    ANTHROPIC_API_KEY=...   → Claude API; model defolt claude-haiku-5-5 (ən sürətli və ucuz)
    OPENAI_API_KEY=...      → OpenAI; LLM_MODEL mütləq yazılmalıdır (məs. müəllimin dediyi model)
    LLM_PROVIDER=anthropic|openai   hər iki açar varsa hansının işlədiləcəyi (könüllü)
    LLM_MODEL=...           modeli dəyişmək üçün (könüllü)

Açar yoxdursa konfiqurasiya() None qaytarır və F3 düyməsi görünmür. Açar heç yerdə loglanmır.
"""

from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSIYA = "2026-10-21"   # bu versiyada temperature/top_p/top_k göndərilmir
ANTHROPIC_MODEL = "claude-haiku-5-5"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
VAXT_LIMITI = 60  # saniyə


class LLMXetasi(Exception):
    """AI xidməti cavab vermədi və ya cavab oxunmadı; mesaj istifadəçiyə göstərilə bilər."""


def konfiqurasiya() -> dict | None:
    """{"provider", "model"} və ya None (açar yoxdur, ya da OpenAI üçün model yazılmayıb)."""
    secim = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    anthropic = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    openai = (os.environ.get("OPENAI_API_KEY") or "").strip()
    model = (os.environ.get("LLM_MODEL") or "").strip()
    if secim not in ("", "anthropic", "openai"):
        return None
    if anthropic and secim in ("", "anthropic"):
        return {"provider": "anthropic", "model": model or ANTHROPIC_MODEL}
    if openai and secim in ("", "openai") and model:
        return {"provider": "openai", "model": model}
    return None


def _post(url: str, basliqlar: dict, govde: dict) -> dict:
    sorgu = urllib.request.Request(url, data=json.dumps(govde).encode("utf-8"), method="POST",
                                   headers={"content-type": "application/json", **basliqlar})
    try:
        with urllib.request.urlopen(sorgu, timeout=VAXT_LIMITI) as cavab:
            return json.loads(cavab.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            xeta = json.loads(exc.read().decode("utf-8")).get("error") or {}
            metn = xeta.get("message") if isinstance(xeta, dict) else str(xeta)
        except (ValueError, AttributeError):
            metn = ""
        raise LLMXetasi(f"AI xidməti xəta qaytardı ({exc.code}): {metn or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if isinstance(getattr(exc, "reason", exc), ssl.SSLError):
            # macOS-da python.org Python-u sertifikatsız gəlir: internet var, amma HTTPS yoxlanmır
            raise LLMXetasi("AI xidmətinə təhlükəsiz qoşulmaq olmadı (SSL sertifikatı yoxlanmadı). macOS-da "
                            "Python qovluğundakı “Install Certificates.command” faylını bir dəfə işə salın.") from exc
        raise LLMXetasi("AI xidmətinə qoşulmaq olmadı: internet bağlantısını yoxlayın.") from exc
    except ValueError as exc:
        raise LLMXetasi("AI xidmətinin cavabı oxunmadı.") from exc


def cavab_al(sistem: str, mesaj: str, *, max_tokens: int = 4096) -> str:
    """Modelə bir sorğu göndərir, cavabın mətnini qaytarır."""
    konf = konfiqurasiya()
    if konf is None:
        raise LLMXetasi("AI açarı təyin edilməyib.")
    if konf["provider"] == "anthropic":
        cavab = _post(ANTHROPIC_URL,
                      {"x-api-key": os.environ["ANTHROPIC_API_KEY"].strip(), "anthropic-version": ANTHROPIC_VERSIYA},
                      {"model": konf["model"], "max_tokens": max_tokens, "system": sistem,
                       "messages": [{"role": "user", "content": mesaj}]})
        # Cavabda düşünmə (thinking) blokları da ola bilər: yalnız mətn blokları götürülür
        metn = "".join(b.get("text", "") for b in cavab.get("content") or [] if b.get("type") == "text")
    else:
        cavab = _post(OPENAI_URL, {"authorization": "Bearer " + os.environ["OPENAI_API_KEY"].strip()},
                      {"model": konf["model"], "max_completion_tokens": max_tokens,
                       "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": mesaj}]})
        try:
            metn = cavab["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            metn = ""
    if not metn.strip():
        raise LLMXetasi("AI boş cavab qaytardı.")
    return metn
