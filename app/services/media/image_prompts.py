"""Build image prompts grounded in spoken script chunks."""

from __future__ import annotations

import re


def chunk_script_for_images(script: str, num_images: int) -> list[str]:
    """Split narration into num_images chunks by sentence boundaries."""
    n = max(int(num_images), 1)
    text = (script or "").strip()
    if not text:
        return [""] * n

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if not sentences:
        sentences = [text]

    if len(sentences) <= n:
        # Pad by repeating last / cycling so we always have n prompts
        padded_chunks = list(sentences)
        while len(padded_chunks) < n:
            padded_chunks.append(sentences[len(padded_chunks) % len(sentences)])
        return padded_chunks[:n]

    per = max(1, len(sentences) // n)
    chunks: list[str] = []
    for i in range(n):
        start = i * per
        end = start + per if i < n - 1 else len(sentences)
        chunks.append(" ".join(sentences[start:end]))
    return chunks


def build_scene_image_prompt(
    scene_text: str,
    *,
    topic: str = "",
    index: int = 0,
    total: int = 1,
) -> str:
    """
    Prompt for a still that illustrates this narration excerpt.
    Topic is secondary context only.
    """
    narration = (scene_text or "").strip() or (topic or "news scene").strip()
    # Keep prompts bounded for the image API
    if len(narration) > 280:
        narration = narration[:277].rsplit(" ", 1)[0] + "..."

    parts = [
        f'Vertical 9:16 cinematic still that literally illustrates this narration: "{narration}".',
        "Depict only what this line is about; no unrelated characters, places, or invented subplots.",
        "No text, logos, watermarks, or subtitles in the image. Photoreal, high quality.",
        f"Scene {index + 1} of {max(total, 1)}.",
    ]
    topic = (topic or "").strip()
    if topic and topic.lower() not in narration.lower():
        parts.append(f"Secondary context (do not ignore the narration): {topic}.")
    return " ".join(parts)
