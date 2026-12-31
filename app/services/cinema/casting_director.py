"""Two-way Conversational Casting Director & Plot Mandate Plane (Phase M10).

Chat turns are STRICTLY READ-ONLY and emit structured CastingProposal objects.
Only explicit ``lock_proposal()`` — or ``reconcile_script_cast()`` when the
universe's ``auto_cast_policy`` permits — mutates character YAMLs and appends
to ``casting_ledger.yaml``. Character YAML files are never deleted.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from core.constants import API_URL
from core.logger import get_logger
from services.observability.run_trace import emit_model_io, emit_route_decision
from services.universe.registry import UniverseRegistry

logger = get_logger(__name__)

_SAFE_ID_RE = re.compile(r"[^a-z0-9_-]+")
_JSON_BLOCK_RE = re.compile(r"\{[\s\S]*\}", re.MULTILINE)


def _slug(raw: str, fallback: str = "item") -> str:
    cleaned = _SAFE_ID_RE.sub("_", str(raw or "").strip().lower()).strip("_")
    return cleaned[:48] or fallback


def _session_path(reg: UniverseRegistry, universe_id: str, session_id: str) -> Path:
    safe_sid = _slug(session_id, "default")
    return reg.universe_path(universe_id) / "casting_sessions" / f"{safe_sid}.json"


def list_casting_sessions(universe_id: str, *, registry: UniverseRegistry | None = None) -> list[dict[str, Any]]:
    reg = registry or UniverseRegistry()
    folder = reg.universe_path(universe_id) / "casting_sessions"
    if not folder.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(folder.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            out.append(
                {
                    "session_id": data.get("session_id") or p.stem,
                    "updated_at": data.get("updated_at"),
                    "message_count": len(data.get("messages") or []),
                }
            )
        except Exception:
            continue
    return out


def load_casting_session(
    universe_id: str,
    session_id: str,
    *,
    registry: UniverseRegistry | None = None,
) -> dict[str, Any]:
    reg = registry or UniverseRegistry()
    path = _session_path(reg, universe_id, session_id)
    if not path.is_file():
        return {
            "universe_id": universe_id,
            "session_id": _slug(session_id, "default"),
            "messages": [],
            "updated_at": None,
        }
    return json.loads(path.read_text(encoding="utf-8"))


def _save_casting_session(
    reg: UniverseRegistry,
    universe_id: str,
    session: dict[str, Any],
) -> None:
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    path = _session_path(reg, universe_id, str(session.get("session_id") or "default"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(session, indent=2), encoding="utf-8")


def _universe_context_prompt(reg: UniverseRegistry, universe_id: str) -> str:
    bible = reg.load_bible(universe_id)
    cast_lines: list[str] = []
    for cid in reg.list_characters(universe_id):
        c = reg.load_character(universe_id, cid)
        cast_lines.append(
            f"- {c.id} ({c.display_name}): role={c.role}, status={c.cast_status}, "
            f"authority={c.authority}, pinned={c.pinned}, traits={c.immutable_traits[:120]}, "
            f"voice={c.voice_profile[:80]}"
        )
    locs = ", ".join(reg.list_locations(universe_id)) or "(none)"
    mandates = reg.list_plot_mandates(universe_id, status="active")
    mandate_lines = [f"- [{m.scope}] {m.summary}" for m in mandates]
    return (
        f"Universe: {bible.display_name} ({bible.id})\n"
        f"Style: {bible.style_prefix}\n"
        f"Auto-cast policy: {bible.auto_cast_policy}\n"
        f"Existing cast:\n" + ("\n".join(cast_lines) or "- (none)") + "\n"
        f"Locations: {locs}\n"
        f"Active plot mandates:\n" + ("\n".join(mandate_lines) or "- (none)")
    )


def _call_casting_llm(system_prompt: str, messages: list[dict[str, str]]) -> str:
    """Call Colab Hub LLM first, then budget OpenRouter; never mutates files."""
    user_blob = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages[-12:])
    try:
        from services.compute_hub.llm_hook import try_hub_llm

        hub_raw = try_hub_llm(system_prompt, user_blob, task_label="casting_director", max_tokens=2000)
        if hub_raw:
            return hub_raw
    except Exception:
        pass

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return json.dumps(
            {
                "reply": (
                    "Offline casting draft mode (no OPENROUTER_API_KEY / Colab Hub online). "
                    "Add a key or launch Colab to generate AI proposals."
                ),
                "proposals": [],
            }
        )
    model_id = os.getenv("OPENROUTER_SCRIPT_MODEL", "").strip()
    if not model_id:
        try:
            from core.state import state

            model_id = str(state.get("cinema.script_model") or "").strip()
        except Exception:
            model_id = ""
    model_id = model_id or "google/gemini-2.5-flash"

    emit_route_decision(
        task_type="casting_director",
        scene_index=None,
        chosen_backend="openrouter",
        reason="casting_chat",
        extra={"model": model_id},
    )
    t0 = time.monotonic()
    resp = requests.post(
        API_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model_id,
            "max_tokens": 2000,
            "messages": [{"role": "system", "content": system_prompt}, *messages[-12:]],
        },
        timeout=60,
    )
    data = resp.json()
    raw = str((data.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
    emit_model_io(
        provider="openrouter",
        model=model_id,
        prompt=user_blob,
        response_preview=raw,
        latency_ms=(time.monotonic() - t0) * 1000.0,
        http_status=resp.status_code,
        status="ok" if raw else "error",
    )
    return raw


def _parse_casting_response(raw: str) -> tuple[str, list[dict[str, Any]]]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    parsed: dict[str, Any] | None = None
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            parsed = obj
    except json.JSONDecodeError:
        match = _JSON_BLOCK_RE.search(text)
        if match:
            try:
                obj = json.loads(match.group(0))
                if isinstance(obj, dict):
                    parsed = obj
            except json.JSONDecodeError:
                parsed = None
    if parsed is None:
        return text or "(empty reply)", []
    reply = str(parsed.get("reply") or "").strip()
    raw_props = parsed.get("proposals")
    proposals = [dict(p) for p in raw_props if isinstance(p, dict)] if isinstance(raw_props, list) else []
    return reply, proposals


def send_casting_message(
    universe_id: str,
    *,
    session_id: str,
    user_message: str,
    registry: UniverseRegistry | None = None,
) -> dict[str, Any]:
    """Read-only conversational turn: appends transcript only, NEVER mutates universe YAML."""
    reg = registry or UniverseRegistry()
    reg.load_bible(universe_id)  # Ensure universe exists
    session = load_casting_session(universe_id, session_id, registry=reg)
    session["messages"].append(
        {
            "role": "user",
            "content": user_message.strip(),
            "ts": datetime.now(timezone.utc).isoformat(),
        }
    )

    system_prompt = (
        "You are the Casting Director & Story Architect for a serialized cinematic universe. "
        "Help the creator invent, evolve, pin, or soft-retire characters, locations, and plot mandates. "
        "NEVER claim files are already modified — output structured proposals for explicit creator lock.\n"
        "Respond strictly as JSON: "
        '{"reply": "<concise helpful text>", "proposals": ['
        '{"action": "add_character|add_outfit|update_voice|change_status|add_location|add_plot_mandate", '
        '"target_id": "<slug>", "display_name": "...", "role": "lead|recurring|guest|cameo", '
        '"cast_status": "active|dormant|departed|deceased|flashback_only", '
        '"immutable_traits": "...", "outfits": {"default": "..."}, '
        '"voice_profile": "...", "personality_notes": "...", "relationships": {}, '
        '"summary": "<for add_plot_mandate>", "scope": "next_episode|series_arc|universe", '
        '"episode_ref": "ep02", "arc_note": "..."}]}\n\n'
        + _universe_context_prompt(reg, universe_id)
    )
    llm_msgs = [{"role": m["role"], "content": m["content"]} for m in session["messages"]]
    raw = _call_casting_llm(system_prompt, llm_msgs)
    reply, proposals = _parse_casting_response(raw)

    session["messages"].append(
        {
            "role": "assistant",
            "content": reply,
            "proposals": proposals,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
    )
    _save_casting_session(reg, universe_id, session)
    return {
        "universe_id": universe_id,
        "session_id": session["session_id"],
        "reply": reply,
        "proposals": proposals,
        "messages": session["messages"],
    }


def lock_proposal(
    universe_id: str,
    proposal: dict[str, Any],
    *,
    locked_by: str = "creator",
    generate_assets: bool = False,
    registry: UniverseRegistry | None = None,
) -> dict[str, Any]:
    """Atomically inject a confirmed CastingProposal into universe YAML + ledger."""
    reg = registry or UniverseRegistry()
    reg.load_bible(universe_id)
    action = str(proposal.get("action") or "add_character").strip().lower()
    target_id = _slug(str(proposal.get("target_id") or proposal.get("id") or proposal.get("display_name") or ""), "entry")
    authority = "creator" if locked_by == "creator" else "ai_auto"
    assets_generated: list[str] = []

    if action == "add_character":
        if target_id not in reg.list_characters(universe_id):
            outfits_raw = proposal.get("outfits")
            outfits = (
                {str(k): str(v) for k, v in outfits_raw.items()}
                if isinstance(outfits_raw, dict) and outfits_raw
                else {"default": str(proposal.get("outfit_description") or "signature outfit")}
            )
            reg.add_character(
                universe_id,
                target_id,
                display_name=str(proposal.get("display_name") or target_id),
                immutable_traits=str(proposal.get("immutable_traits") or ""),
                outfits=outfits,
                voice_profile=str(proposal.get("voice_profile") or ""),
                role=str(proposal.get("role") or "recurring"),
                cast_status=str(proposal.get("cast_status") or "active"),
                authority=authority,
                pinned=bool(proposal.get("pinned", False)),
                introduced_in=proposal.get("episode_ref"),
                personality_notes=str(proposal.get("personality_notes") or ""),
                relationships=dict(proposal.get("relationships") or {}),
            )
        if generate_assets:
            try:
                from services.universe.portrait import generate_character_canon_pack

                assets_generated.extend(generate_character_canon_pack(universe_id, target_id))
            except Exception as exc:
                logger.warning("Opt-in canon pack generation skipped for %s: %s", target_id, exc)
            try:
                from services.universe.voice_seed import generate_voice_seed

                assets_generated.append(generate_voice_seed(universe_id, target_id, registry=reg))
            except Exception as exc:
                logger.warning("Opt-in voice seed generation skipped for %s: %s", target_id, exc)
        ledger_entry = reg.append_casting_event(
            universe_id,
            {
                "action": "introduced",
                "target_id": target_id,
                "locked_by": locked_by,
                "episode_ref": proposal.get("episode_ref"),
                "cast_status": str(proposal.get("cast_status") or "active"),
                "role": str(proposal.get("role") or "recurring"),
                "note": str(proposal.get("arc_note") or ""),
            },
        )
    elif action == "add_outfit":
        oid = _slug(str(proposal.get("outfit_id") or "alt"), "alt")
        reg.add_character_outfit(universe_id, target_id, oid, str(proposal.get("outfit_description") or ""))
        ledger_entry = reg.append_casting_event(
            universe_id,
            {"action": "outfit_added", "target_id": target_id, "locked_by": locked_by, "note": oid},
        )
    elif action == "update_voice":
        reg.set_character_voice(
            universe_id,
            target_id,
            voice_profile=str(proposal.get("voice_profile") or ""),
        )
        ledger_entry = reg.append_casting_event(
            universe_id,
            {"action": "voice_updated", "target_id": target_id, "locked_by": locked_by, "note": str(proposal.get("voice_profile") or "")},
        )
    elif action == "change_status":
        new_status = str(proposal.get("cast_status") or "dormant")
        reg.set_character_lifecycle(
            universe_id,
            target_id,
            cast_status=new_status,
            departed_in=proposal.get("episode_ref") if new_status in ("departed", "deceased") else None,
        )
        ledger_entry = reg.append_casting_event(
            universe_id,
            {
                "action": "status_changed",
                "target_id": target_id,
                "locked_by": locked_by,
                "episode_ref": proposal.get("episode_ref"),
                "cast_status": new_status,
                "note": str(proposal.get("arc_note") or ""),
            },
        )
    elif action == "add_location":
        if target_id not in reg.list_locations(universe_id):
            reg.add_location(
                universe_id,
                target_id,
                display_name=str(proposal.get("display_name") or target_id),
                environment_traits=str(proposal.get("environment_traits") or proposal.get("immutable_traits") or ""),
                lighting_default=str(proposal.get("lighting_default") or ""),
            )
        ledger_entry = reg.append_casting_event(
            universe_id,
            {"action": "location_added", "target_id": target_id, "locked_by": locked_by, "note": str(proposal.get("arc_note") or "")},
        )
    elif action == "add_plot_mandate":
        mandate = reg.add_plot_mandate(
            universe_id,
            summary=str(proposal.get("summary") or proposal.get("arc_note") or ""),
            mandate_id=target_id,
            scope=str(proposal.get("scope") or "next_episode"),
            authority=authority,
            episode_ref=proposal.get("episode_ref"),
        )
        ledger_entry = reg.append_casting_event(
            universe_id,
            {
                "action": "plot_mandate_added",
                "target_id": mandate.id,
                "locked_by": locked_by,
                "episode_ref": proposal.get("episode_ref"),
                "note": mandate.summary,
            },
        )
    else:
        raise ValueError(f"unsupported proposal action: {action!r}")

    reg.sync_to_catalog(universe_id)
    return {
        "status": "locked",
        "action": action,
        "target_id": target_id,
        "locked_by": locked_by,
        "ledger_entry": ledger_entry,
        "assets_generated": assets_generated,
    }


def reconcile_script_cast(
    universe_id: str,
    beat_sheet: dict[str, Any],
    *,
    episode_ref: str = "ep",
    registry: UniverseRegistry | None = None,
) -> dict[str, Any]:
    """Reconcile script newcomers and unused ai_auto characters per universe auto_cast_policy.

    - ``confirm_all``: never writes YAML; pauses with pending_proposals.
    - ``auto_minor_only``: auto-injects guest/cameo & soft-benches unused ai_auto to dormant; pauses for lead/recurring.
    - ``auto_all``: auto-injects newcomers & soft-benches unused ai_auto; never deletes YAML or touches creator/pinned cast.
    """
    reg = registry or UniverseRegistry()
    bible = reg.load_bible(universe_id)
    policy = bible.auto_cast_policy
    existing_ids = set(reg.list_characters(universe_id))

    used_in_script: set[str] = set()
    for sc in beat_sheet.get("scenes") or []:
        if sc.get("focus_character"):
            used_in_script.add(str(sc["focus_character"]).strip().lower())
        for turn in sc.get("dialogue") or []:
            if isinstance(turn, dict) and turn.get("speaker"):
                used_in_script.add(str(turn["speaker"]).strip().lower())

    newcomers = beat_sheet.get("new_characters") or []
    auto_injected: list[str] = []
    pending_proposals: list[dict[str, Any]] = []
    soft_benched: list[str] = []

    for item in newcomers:
        if not isinstance(item, dict):
            continue
        cid = _slug(str(item.get("id") or item.get("display_name") or ""), "")
        if not cid or cid in existing_ids:
            continue
        role = str(item.get("role") or "guest").strip().lower()
        proposal = {
            "action": "add_character",
            "target_id": cid,
            "display_name": str(item.get("display_name") or cid),
            "role": role,
            "cast_status": "active",
            "immutable_traits": str(item.get("immutable_traits") or ""),
            "outfits": item.get("outfits") or {"default": str(item.get("outfit_description") or "signature outfit")},
            "voice_profile": str(item.get("voice_profile") or ""),
            "episode_ref": episode_ref,
            "arc_note": f"Auto-proposed by Screenwriter in {episode_ref}",
        }
        allow_auto = (policy == "auto_all") or (policy == "auto_minor_only" and role in ("guest", "cameo"))
        if allow_auto:
            lock_proposal(universe_id, proposal, locked_by="ai_auto", generate_assets=False, registry=reg)
            existing_ids.add(cid)
            auto_injected.append(cid)
        else:
            pending_proposals.append(proposal)

    # Soft-bench unused ai_auto characters (NEVER delete YAML, NEVER touch authority=creator or pinned!)
    if policy in ("auto_minor_only", "auto_all"):
        for cid in list(existing_ids):
            sheet = reg.load_character(universe_id, cid)
            if cid in used_in_script:
                reg.set_character_lifecycle(universe_id, cid, last_seen_in=episode_ref)
                continue
            if sheet.authority == "creator" or sheet.pinned or sheet.cast_status != "active":
                continue
            if policy == "auto_minor_only" and sheet.role not in ("guest", "cameo"):
                continue
            reg.set_character_lifecycle(universe_id, cid, cast_status="dormant", departed_in=episode_ref)
            reg.append_casting_event(
                universe_id,
                {
                    "action": "status_changed",
                    "target_id": cid,
                    "locked_by": "ai_auto",
                    "episode_ref": episode_ref,
                    "cast_status": "dormant",
                    "note": "Not used in current script; soft-benched (YAML retained).",
                },
            )
            soft_benched.append(cid)

    return {
        "policy": policy,
        "auto_injected": auto_injected,
        "soft_benched": soft_benched,
        "pending_proposals": pending_proposals,
        "paused_for_casting": len(pending_proposals) > 0,
    }
