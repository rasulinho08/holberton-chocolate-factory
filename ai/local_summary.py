"""F3 · Lokal xarici API açarı olmadan qayda əsaslı avtomatik növbə xülasəsi.

Python standart kitabxanasından istifadə eder. Heç bir xarici HTTP sorğusu göndərmir.
Mövcud app/xulase.py tərəfindən toplanan strukturlaşdırılmış növbə məlumatlarından istifadə eder.
"""

from __future__ import annotations

import re
from typing import Any

MAKS_BEND = 8


def _qisa(metn: str, n: int = 300) -> str:
    metn = " ".join(str(metn or "").split())
    return metn if len(metn) <= n else metn[: n - 1] + "…"


def _daxil_et(siyahı: list[tuple[str, dict]], used: set[str], text: str, source_id: str) -> None:
    """Bənd əlavə etmək və mənbə işarəsi qoyaq."""
    siyahı.append({"text": text, "sources": [source_id]})
    used.add(source_id)


def generate_local_summary(
    sources: dict[str, dict[str, Any]],
    shift_info: dict[str, Any],
) -> dict[str, Any]:
    """Qayda əsaslı yerli xülasə hazırlar.

    Parametrlər:
        sources: xulase.py-dəki menbeker() nəticəsi — {id: {"type", "text", "label", "url"}}
        shift_info: növbə haqqında məlumat — {"briqada", "baslama", "status"}

    Qaytarır:
        {"bullets": [...], "sources": {...}, "dropped": N, "model": "local-rule-based"}
    """
    bullets: list[dict[str, Any]] = []
    used: set[str] = set()
    dropped = 0

    # Categorize sources
    checklist_issues: list[tuple[str, dict]] = []
    faults_open: list[tuple[str, dict]] = []
    faults_accepted: list[tuple[str, dict]] = []
    faults_in_progress: list[tuple[str, dict]] = []
    faults_closed: list[tuple[str, dict]] = []
    work_logs: list[tuple[str, dict]] = []
    stops: list[tuple[str, dict]] = []
    stock_out: list[tuple[str, dict]] = []

    for source_id, data in sources.items():
        dtype = data.get("type")
        if dtype == "checklist":
            checklist_issues.append((source_id, data))
        elif dtype == "fault":
            status = str(data.get("status", "")).lower()
            if status == "aciq":
                faults_open.append((source_id, data))
            elif status == "qebul":
                faults_accepted.append((source_id, data))
            elif status == "icrada":
                faults_in_progress.append((source_id, data))
            elif status == "baglandi":
                faults_closed.append((source_id, data))
        elif dtype == "work_log":
            work_logs.append((source_id, data))
        elif dtype == "stop":
            stops.append((source_id, data))
        elif dtype == "stock":
            stock_out.append((source_id, data))

    # 1. Critical open faults
    for source_id, data in faults_open[:3]:
        label = data.get("label", "Nasazlıq")
        text = _qisa(data.get("text", ""), 200)
        _daxil_et(bullets, used, f"{label}: {text}", source_id)

    # 2. Checklist problems
    for source_id, data in checklist_issues[:3]:
        label = data.get("label", "Çeklist")
        text = _qisa(data.get("text", ""), 200)
        _daxil_et(bullets, used, f"{label}: {text}", source_id)

    # 3. In-progress faults
    for source_id, data in faults_in_progress[:3]:
        label = data.get("label", "Nasazlıq")
        text = _qisa(data.get("text", ""), 200)
        _daxil_et(bullets, used, f"{label} (icrada): {text}", source_id)

    # 4. Accepted faults
    for source_id, data in faults_accepted[:2]:
        label = data.get("label", "Nasazlıq")
        text = _qisa(data.get("text", ""), 200)
        _daxil_et(bullets, used, f"{label} (qəbul edilib): {text}", source_id)

    # 5. Total downtime from stops (each counted once)
    total_downtime = 0
    stop_source_ids: list[str] = []
    for source_id, data in stops:
        text = data.get("text", "")
        match = re.search(r"\((\d+) dəq\)", text)
        if match:
            total_downtime += int(match.group(1))
        stop_source_ids.append(source_id)
        used.add(source_id)

    if total_downtime > 0:
        bullets.append({
            "text": f"Cəmi dayanma müddəti: {total_downtime} dəqiqə.",
            "sources": stop_source_ids,
        })

    # 6. Technical work logs
    for source_id, data in work_logs[:3]:
        label = data.get("label", "İş")
        text = _qisa(data.get("text", ""), 200)
        _daxil_et(bullets, used, f"{label}: {text}", source_id)

    # 7. Stock movements (issues)
    for source_id, data in stock_out[:3]:
        label = data.get("label", "Anbar")
        text = _qisa(data.get("text", ""), 200)
        _daxil_et(bullets, used, f"{label}: {text}", source_id)

    # 8. Closed faults summary (count only)
    if faults_closed:
        closed_ids = [sid for sid, _ in faults_closed]
        bullets.append({
            "text": f"Bağlanmış nasazlıq sayı: {len(faults_closed)}.",
            "sources": closed_ids,
        })
        used.update(closed_ids)

    # Limit bullets
    if len(bullets) > MAKS_BEND:
        dropped = len(bullets) - MAKS_BEND
        bullets = bullets[:MAKS_BEND]

    # Build sources output (only used ones)
    sources_output = {}
    for sid in used:
        if sid in sources:
            sources_output[sid] = {
                "type": sources[sid].get("type"),
                "label": sources[sid].get("label"),
                "url": sources[sid].get("url"),
            }

    empty = len(bullets) == 0

    return {
        "bullets": bullets,
        "sources": sources_output,
        "dropped": dropped,
        "model": "local-rule-based",
        "empty": empty,
    }
