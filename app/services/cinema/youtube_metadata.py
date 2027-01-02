from __future__ import annotations


def episodic_title(*, universe_id: str, premise: str, episode_number: int | None = None) -> str:
    base = premise.strip()[:80] or universe_id
    if episode_number is not None:
        return f"{universe_id} E{episode_number}: {base}"
    return f"{universe_id}: {base}"