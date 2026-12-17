"""F1 · AI: oxşar nasazlıq axtarışı.

scikit-learn TfidfVectorizer + cosine_similarity istifadə edərək
keçmiş bağlı nasazlıqlardan ən oxşar 3-ünü tapır.

Məhdudiyyətlər:
- Yalnız bağlanmış (status='baglandi') nasazlıqlar namizəd ola bilər.
- Sorğulanan nasazlıq özü nəticələrdən çıxarılır.
- Oxşarlıq balı 0–1 arasında olmalıdır.
- Oxşarlığı MIN_OXSARLIQ-dan aşağı olan (əlaqəsiz) nəticələr qaytarılmır.
- Nəticələr oxşarlığa görə azalan, sonra ID artan sıra ilə (deterministik).
- 3-dən az uyğun nasazlıq varsa, mövcud nəticələr qaytarılır.
- Boş məlumat bazasında xəta yaranmasın.
- Azərbaycan dilində Unicode mətn düzgün emal edilir.
- Heç bir xarici AI API, internet və API açarı tələb olunmur.

Mətn necə müqayisə olunur (T5):
- Azərbaycan hərfləri latın qarşılığına salınır (ə→e, ı→i, ö→o, ü→u, ş→s, ç→c, ğ→g)
  və mətn kiçik hərflə yazılır. Operator “sürüşür”, keçmiş qeyd “surusur” yazsa da, eyni sözdür.
- Söz yox, 3–5 simvolluq hissələr (char_wb n-qram) müqayisə olunur. Azərbaycan dilində
  şəkilçi çoxdur: “reduktordan”, “reduktorunun”, “reduktorundan” eyni kökü paylaşır.
- Qurğu tipi mətnə əlavə olunur, amma qısa olduğu üçün təsviri üstələmir.

Qeyd: scikit-learn lazy import edilir. Modul scikit-learn olmadan da
yüklənə bilər; ``find_similar_faults`` çağırılanda scikit-learn tələb olunur.
"""

from __future__ import annotations

import re

# Bundan aşağı oxşarlıq təsadüfi üst-üstə düşmədir (ümumi 3-5 simvolluq hissələr), göstərilmir.
MIN_OXSARLIQ = 0.1

_HERFLER = str.maketrans({
    "ə": "e", "ı": "i", "ö": "o", "ü": "u", "ş": "s", "ç": "c", "ğ": "g",
    "Ə": "e", "I": "i", "İ": "i", "Ö": "o", "Ü": "u", "Ş": "s", "Ç": "c", "Ğ": "g",
})


def _lazy_import_sklearn():
    """scikit-learn modullarını lazy şəkildə yükləyir."""
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        return TfidfVectorizer, cosine_similarity
    except ImportError as exc:
        raise ImportError(
            "scikit-learn tapılmadı. F1 AI modulu üçün scikit-learn>=1.3.0 lazımdır: "
            "python -m pip install -r requirements.txt. Xəta: " + str(exc)
        ) from exc


def _normalize_text(text: str) -> str:
    """TF-IDF-dən əvvəl mətni normallaşdırır.

    - [E7-NUMUNE] markerini təmizlə.
    - (1), (#1) kimi nümunə sıra nömrələrini təmizlə.
    - Azərbaycan hərflərini latın qarşılığına sal, kiçik hərflə yaz.
    - Orijinal DB məlumatını və API cavabını dəyişmir.
    """
    if not text:
        return ""
    text = text.replace("[E7-NUMUNE]", "")
    text = re.sub(r"\(#?\d+\)", "", text)
    text = text.translate(_HERFLER).lower()
    return re.sub(r"\s+", " ", text).strip()


def _build_corpus(faults: list[dict]) -> tuple[list[str], list[int]]:
    """Nasazlıq siyahısından mətn korpusunu və ID siyahısını hazırlayır.

    Hər nasazlıq üçün təsvir və qurğu tipi birləşdirilərək bir mətn yaradılır.
    """
    texts: list[str] = []
    ids: list[int] = []
    for f in faults:
        description = _normalize_text(f.get("description") or "")
        equipment_type = _normalize_text(f.get("equipment_type") or "")
        texts.append((description + " " + equipment_type).strip())
        ids.append(f["id"])
    return texts, ids


def find_similar_faults(
    query_fault: dict,
    candidate_faults: list[dict],
    max_results: int = 3,
) -> list[dict]:
    """query_fault-a ən oxşar candidate_faults-dan max_results qədərini tapır.

    Parametrlər:
        query_fault: Sorğulanan nasazlığın public görünüşü.
        candidate_faults: Namizəd bağlı nasazlıqların siyahısı.
        max_results: Maksimum nəticə sayı (default 3).

    Qaytarır:
        Oxşarlıq sırası ilə sıralanmış lüğət siyahısı. Hər element candidate
        nasazlığın sahələrinə əlavə ``similarity`` (float, 0–1) sahəsini ehtiva edir.
    """
    TfidfVectorizer, cosine_similarity = _lazy_import_sklearn()

    query_id = query_fault["id"]
    candidates = [f for f in candidate_faults if f["id"] != query_id]
    if not candidates:
        return []

    texts, _ids = _build_corpus([query_fault] + candidates)
    if not texts[0] or not any(texts[1:]):
        return []

    try:
        vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        tfidf_matrix = vectorizer.fit_transform(texts)
    except ValueError:
        # Heç bir n-qram tapılmadı (mətnlər 3 simvoldan qısadır)
        return []

    similarities = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])[0]

    results: list[dict] = []
    for candidate, sim in zip(candidates, similarities):
        sim = float(sim)
        if sim >= MIN_OXSARLIQ:
            item = dict(candidate)
            item["similarity"] = round(min(sim, 1.0), 4)
            results.append(item)

    # Sıralama: similarity azalan, sonra ID artan (deterministik)
    results.sort(key=lambda r: (-r["similarity"], r["id"]))
    return results[:max_results]
