from __future__ import annotations

from typing import Any


def beat_sheet_to_screenplay_md(beat_sheet: dict[str, Any], *, title: str = "Screenplay") -> str:
    """Human-readable export; beat_sheet.json remains source of truth."""
    lines = [f"# {title}", ""]
    premise = beat_sheet.get("premise") or beat_sheet.get("logline") or ""
    if premise:
        lines.extend([premise.strip(), ""])
    acts = beat_sheet.get("acts") or beat_sheet.get("beats") or []
    for act in acts:
        act_name = act.get("name") or act.get("act") or "Act"
        lines.append(f"## {act_name}")
        for beat in act.get("beats", []) or [act]:
            if not isinstance(beat, dict):
                continue
            summary = beat.get("summary") or beat.get("description") or beat.get("beat") or ""
            location = beat.get("location") or ""
            header = f"### {beat.get('id', '')}".strip()
            if header != "###":
                lines.append(header)
            if location:
                lines.append(f"*{location}*")
            if summary:
                lines.append(summary)
            lines.append("")
    return "\n".join(lines).strip() + "\n"