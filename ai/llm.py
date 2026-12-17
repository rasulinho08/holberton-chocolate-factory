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
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_MODEL = "gemini-3.8-flash"  # LLM_MODEL ilə dəyişmək olar (məs. gemini-3.5-flash-lite)
VAXT_LIMITI = 60  # saniyə


class LLMXetasi(Exception):
    """AI xidməti cavab vermədi və ya cavab oxunmadı; mesaj istifadəçiyə göstərilə bilər."""


def konfiqurasiya() -> dict | None:
    """{"provider", "model"} və ya None (açar yoxdur, ya da OpenAI/Anthropic/Groq/local üçün model yazılmayıb).

    Heç bir xarici API konfiqurasiya edilməyibsə, lokal xülasə avtomatik aktiv olur.
    """
    secim = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    anthropic = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    openai = (os.environ.get("OPENAI_API_KEY") or "").strip()
    groq = (os.environ.get("GROQ_API_KEY") or "").strip()
    gemini = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    model = (os.environ.get("LLM_MODEL") or "").strip()
    if secim not in ("", "gemini", "anthropic", "openai", "groq", "local"):
        return None
    if secim == "local":
        return {"provider": "local", "model": "local-rule-based"}
    if gemini and secim in ("", "gemini"):
        return {"provider": "gemini", "model": model or GEMINI_MODEL}
    if anthropic and secim in ("", "anthropic"):
        return {"provider": "anthropic", "model": model or ANTHROPIC_MODEL}
    if openai and secim in ("", "openai") and model:
        return {"provider": "openai", "model": model}
    if groq and secim in ("", "groq") and model:
        return {"provider": "groq", "model": model}
    # Heç bir xarici API konfiqurasiya edilməyibsə, lokal xülasəyə düşür.
    return {"provider": "local", "model": "local-rule-based"}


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
        if exc.code == 429:
            raise LLMXetasi("AI xidmətindən quantity limiti (rate limit) aşıldı. Yenidən cəhd edin.") from exc
        if exc.code in (401, 403):
            raise LLMXetasi("AI xidmətinə giriş icazəsi yoxdur. API açarını yoxlayın.") from exc
        if exc.code >= 500:
            raise LLMXetasi(f"AI xidmətində server xətası ({exc.code}). Yenidən cəhd edin.") from exc
        raise LLMXetasi(f"AI xidməti xəta qaytardı ({exc.code}): {metn or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if isinstance(getattr(exc, "reason", exc), ssl.SSLError):
            # macOS-da python.org Python-u sertifikatsız gəlir: internet var, amma HTTPS yoxlanmır
            raise LLMXetasi("AI xidmətinə təhlükəsiz qoşulmaq olmadı (SSL sertifikatı yoxlanmadı). macOS-da "
                            "Python qovluğundakı “Install Certificates.command” faylını bir dəfə işə salın.") from exc
        raise LLMXetasi("AI xidmətinə qoşulmaq olmadı: internet bağlantısını yoxlayın.") from exc
    except ValueError as exc:
        raise LLMXetasi("AI xidmətinin cavabı oxunmadı.") from exc


def _gemini_acari() -> str:
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


def _gemini(model: str, sistem: str, hisseler: list, max_tokens: int, json_rejimi: bool) -> str:
    gen = {"maxOutputTokens": max_tokens}
    if json_rejimi:
        gen["responseMimeType"] = "application/json"
    cavab = _post(GEMINI_URL.format(model=model), {"x-goog-api-key": _gemini_acari()},
                  {"system_instruction": {"parts": [{"text": sistem}]},
                   "contents": [{"role": "user", "parts": hisseler}],
                   "generationConfig": gen})
    try:
        parts = cavab["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return ""
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def cavab_al(sistem: str, mesaj: str, *, max_tokens: int = 4096, sekil: tuple[str, str] | None = None,
             json_rejimi: bool = False) -> str:
    """Modelə bir sorğu göndərir, cavabın mətnini qaytarır.

    sekil=(mime, base64) — yalnız Gemini/Anthropic/OpenAI multimodal modellərində.
    """
    konf = konfiqurasiya()
    if konf is None or konf["provider"] == "local":
        raise LLMXetasi("AI açarı təyin edilməyib.")
    prov = konf["provider"]
    metn = ""
    if prov == "gemini":
        hisseler: list = [{"text": mesaj}]
        if sekil:
            hisseler.insert(0, {"inline_data": {"mime_type": sekil[0], "data": sekil[1]}})
        metn = _gemini(konf["model"], sistem, hisseler, max_tokens, json_rejimi)
    elif prov == "anthropic":
        content: list = [{"type": "text", "text": mesaj}]
        if sekil:
            content.insert(0, {"type": "image", "source": {"type": "base64", "media_type": sekil[0], "data": sekil[1]}})
        cavab = _post(ANTHROPIC_URL,
                      {"x-api-key": os.environ["ANTHROPIC_API_KEY"].strip(), "anthropic-version": ANTHROPIC_VERSIYA},
                      {"model": konf["model"], "max_tokens": max_tokens, "system": sistem,
                       "messages": [{"role": "user", "content": content}]})
        # Cavabda düşünmə (thinking) blokları da ola bilər: yalnız mətn blokları götürülür
        metn = "".join(b.get("text", "") for b in cavab.get("content") or [] if b.get("type") == "text")
    else:
        url, acar = (GROQ_URL, os.environ.get("GROQ_API_KEY", "")) if prov == "groq" else \
                    (OPENAI_URL, os.environ.get("OPENAI_API_KEY", ""))
        user_content: object = mesaj
        if sekil:
            user_content = [{"type": "image_url", "image_url": {"url": f"data:{sekil[0]};base64,{sekil[1]}"}},
                            {"type": "text", "text": mesaj}]
        cavab = _post(url, {"authorization": "Bearer " + acar.strip()},
                      {"model": konf["model"], "max_completion_tokens": max_tokens,
                       "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": user_content}]})
        try:
            metn = cavab["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            metn = ""
    if not metn.strip():
        raise LLMXetasi("AI boş cavab qaytardı.")
    return metn
