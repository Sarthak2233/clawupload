"""Unified live cost estimator across Shorts, Long-form, and Cinema (Movie) pipelines.

Uses live OpenRouter pricing from ``utils.openrouter_pricing`` (YAML strictly as offline
fallback) and charges $0.00 for tasks currently routed to Colab Hub (online) or gTTS.
Also calculates ``if_colab_offline_usd`` so operators see API failover spend upfront.
"""

from __future__ import annotations

from typing import Any

from core.config import resolve_model_setting
from services.cinema.cost_estimator import (
    estimate_movie_cost,
    get_deposit_fee_multiplier,
    resolve_lipsync_failover_model,
    resolve_max_movie_cost_usd,
)
from services.control_plane.effective_config import (
    resolve_effective_voice,
    resolve_setting_with_source,
)
from utils.openrouter_pricing import (
    resolve_image_pricing,
    resolve_llm_pricing,
    resolve_tts_pricing,
    resolve_video_pricing,
)


def _tts_cost_usd(model_slug: str, chars: int, *, force_refresh: bool = False) -> tuple[float, str, str]:
    tp = resolve_tts_pricing(model_slug, force_refresh=force_refresh)
    est_chars = max(0, int(chars))
    if tp.usd_per_million_chars is not None:
        return round((est_chars / 1_000_000.0) * tp.usd_per_million_chars, 6), tp.source, tp.label
    in_tok = max(1, est_chars // 4)
    # Typical TTS output generates ~100 audio tokens per second (~15 chars/sec => ~6.7 tok/char).
    out_tok = int(round(est_chars * 6.7))
    if tp.input_per_token is not None or tp.output_per_token is not None:
        usd = in_tok * (tp.input_per_token or 0.0) + out_tok * (tp.output_per_token or 0.0)
        return round(usd, 6), tp.source, tp.label
    return 0.0, tp.source, tp.label


def _llm_cost_usd(model_slug: str, in_tokens: int, out_tokens: int, *, force_refresh: bool = False) -> tuple[float, str, str]:
    lp = resolve_llm_pricing(model_slug, force_refresh=force_refresh)
    usd = max(0, in_tokens) * lp.prompt_per_token + max(0, out_tokens) * lp.completion_per_token
    return round(usd, 6), lp.source, lp.label


def estimate_vertical_cost(
    pipeline: str,
    *,
    channel: str | None = None,
    num_scenes: int | None = None,
    num_images: int | None = None,
    duration_sec: float | None = None,
    render_mode: str = "hybrid",
    resolution: str = "720p",
    prompt_chars: int | None = None,
    retake_multiplier: float = 1.5,
    max_movie_cost_usd: float | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Compute itemized USD estimate for ``shorts``, ``long``, or ``movie``."""
    from services.compute_hub.client import ComputeHubClient, should_route_to_hub

    pipe = (pipeline or "shorts").strip().lower()
    if pipe not in ("shorts", "long", "movie"):
        pipe = "shorts"

    fee_mult = get_deposit_fee_multiplier()
    fee_pct = round((fee_mult - 1.0) * 100.0, 2)

    try:
        hb = ComputeHubClient().read_heartbeat()
        hub_online = bool(hb.online)
        hub_profile = str(hb.profile or "")
        caps = set(hb.capabilities or [])
    except Exception:
        hub_online = False
        hub_profile = ""
        caps = set()

    is_tpu = hub_profile == "free_tpu_v5e1"
    hub_llm = hub_online and should_route_to_hub("llm_batch") and (not caps or "llm_batch" in caps)
    hub_img = hub_online and not is_tpu and should_route_to_hub("comfy_still") and (not caps or "comfy_still" in caps)
    hub_vid = hub_online and not is_tpu and should_route_to_hub("comfy_clip") and (not caps or "comfy_clip" in caps)
    hub_ls = hub_online and not is_tpu and should_route_to_hub("musetalk_lipsync") and (not caps or "musetalk_lipsync" in caps)

    script_model = resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "google/gemini-3.1-flash-lite" if pipe == "movie" else "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        prefer_budget=(pipe == "movie"),
    )
    image_model = resolve_model_setting(
        "OPENROUTER_IMAGE_MODEL",
        "cinema.image_model",
        "image_model",
        "google/gemini-3.1-flash-lite-image",
    )
    video_model = resolve_model_setting(
        "OPENROUTER_VIDEO_MODEL",
        "cinema.video_model",
        "video_model",
        "bytedance/seedance-2.5-flash",
    )
    voice_info = resolve_effective_voice(channel)
    v_backend = str(voice_info["effective_backend"])
    v_model = str(voice_info["effective_model"])
    or_fb_model = str(voice_info["openrouter_tts_model"] or "inworld/tts-2-flash")

    if pipe == "shorts":
        def_s, _ = resolve_setting_with_source("active_configurations.shorts.default_num_scenes", channel)
        def_i, _ = resolve_setting_with_source("active_configurations.shorts.default_num_images", channel)
        scenes = max(1, int(num_scenes if num_scenes is not None else (def_s or 6)))
        stills = max(0, min(scenes, int(num_images if num_images is not None else (def_i or 4))))
        video_clips = max(0, scenes - stills)
        video_secs = video_clips * 5.0
        in_tok, out_tok = 1500, 660
        tts_chars = max(0, int(prompt_chars)) if (prompt_chars and prompt_chars > 0) else scenes * 140
        res = "720p"
        retake = 1.0
    elif pipe == "long":
        def_s, _ = resolve_setting_with_source("active_configurations.long.num_scenes", channel)
        def_i, _ = resolve_setting_with_source("active_configurations.long.num_images", channel)
        scenes = max(1, int(num_scenes if num_scenes is not None else (def_s or 22)))
        stills = max(0, min(scenes, int(num_images if num_images is not None else (def_i or 15))))
        video_clips = max(0, scenes - stills)
        video_secs = video_clips * 5.0
        in_tok, out_tok = 4400, 2580
        tts_chars = max(0, int(prompt_chars)) if (prompt_chars and prompt_chars > 0) else scenes * 280
        res = "720p"
        retake = 1.0
    else:
        dur = max(10.0, float(duration_sec if duration_sec is not None else 90.0))
        mode = "all_video" if str(render_mode).strip().lower() == "all_video" else "hybrid"
        res = "480p" if str(resolution).strip().lower() == "480p" else "720p"
        scenes = max(1, int(num_scenes if num_scenes is not None else max(4, round(dur / 8.0))))
        stills = scenes
        video_secs = dur if mode == "all_video" else dur * 0.45
        video_clips = max(1, int(round(video_secs / 5.0)))
        in_tok, out_tok = 8000, 4000
        tts_chars = max(0, int(prompt_chars)) if (prompt_chars and prompt_chars > 0) else int(round(dur * 13.0))
        retake = max(1.0, float(retake_multiplier))

    llm_api_usd, llm_src, llm_label = _llm_cost_usd(script_model, in_tok, out_tok, force_refresh=force_refresh)
    img_p = resolve_image_pricing(image_model, force_refresh=force_refresh)
    img_api_usd = round(stills * img_p.usd_per_image, 6)
    vid_p = resolve_video_pricing(video_model, res, force_refresh=force_refresh)
    vid_api_usd = round(video_secs * vid_p.usd_per_sec, 6)

    tts_ref_model = v_model if v_backend == "openrouter" else or_fb_model
    tts_api_usd, tts_src, tts_label = _tts_cost_usd(tts_ref_model, tts_chars, force_refresh=force_refresh)

    items: list[dict[str, Any]] = [
        {
            "task": "script",
            "label": "Script & Title LLM" if pipe != "movie" else "Script, Beats & Casting LLM",
            "backend": "colab_hub" if hub_llm else "openrouter",
            "model": script_model,
            "quantity": 1,
            "unit_label": f"~{in_tok // 1000}k in / {out_tok} out tok",
            "unit_price_label": "Free GPU" if hub_llm else llm_label,
            "cost_usd": 0.0 if hub_llm else round(llm_api_usd, 4),
            "source": "colab_hub" if hub_llm else llm_src,
        },
        {
            "task": "image",
            "label": "Still Images",
            "backend": "colab_hub" if hub_img else "openrouter",
            "model": image_model,
            "quantity": stills,
            "unit_label": f"{stills} stills",
            "unit_price_label": "Free GPU" if hub_img else img_p.label,
            "cost_usd": 0.0 if hub_img else round(img_api_usd, 4),
            "source": "colab_hub" if hub_img else img_p.source,
        },
        {
            "task": "video",
            "label": "Video Clips",
            "backend": "colab_hub" if hub_vid else "openrouter",
            "model": video_model,
            "quantity": int(round(video_secs)),
            "unit_label": f"{video_clips} clips · {int(round(video_secs))}s" if video_secs > 0 else "0 clips",
            "unit_price_label": "Free GPU" if hub_vid else vid_p.label,
            "cost_usd": 0.0 if (hub_vid or video_secs == 0) else round(vid_api_usd, 4),
            "source": "colab_hub" if hub_vid else vid_p.source,
        },
        {
            "task": "voice",
            "label": "Voice / TTS",
            "backend": v_backend,
            "model": v_model,
            "quantity": tts_chars,
            "unit_label": f"~{tts_chars:,} chars",
            "unit_price_label": (
                "Free GPU"
                if v_backend == "colab_hub"
                else "$0 CPU"
                if v_backend == "gtts"
                else tts_label
            ),
            "cost_usd": round(tts_api_usd, 4) if v_backend == "openrouter" else 0.0,
            "source": "colab_hub" if v_backend == "colab_hub" else ("free" if v_backend == "gtts" else tts_src),
        },
    ]

    ls_api_usd = 0.0
    ls_src = "colab_hub" if hub_ls else "yaml_fallback"
    ls_model = resolve_lipsync_failover_model(res)
    cap_usd: float | None = None
    within_cap = True
    if pipe == "movie":
        movie_est = estimate_movie_cost(
            duration_sec=float(duration_sec if duration_sec is not None else 90.0),
            scene_count=scenes,
            render_mode=render_mode,
            resolution=res,
            hub_online_lipsync=hub_ls,
            video_model=video_model,
            image_model=image_model,
            retake_multiplier=retake,
            max_movie_cost_usd=max_movie_cost_usd,
        )
        ls_p = resolve_video_pricing(movie_est.lipsync_failover_model, res, force_refresh=force_refresh)
        ls_api_usd = round(video_secs * 0.35 * ls_p.usd_per_sec, 6)
        ls_src = "colab_hub" if hub_ls else ls_p.source
        ls_model = movie_est.lipsync_failover_model
        items.append(
            {
                "task": "lipsync",
                "label": "Lip-Sync (Talking Shots)",
                "backend": "colab_hub" if hub_ls else "openrouter",
                "model": "MuseTalk ($0)" if hub_ls else ls_model,
                "quantity": int(round(video_secs * 0.35)),
                "unit_label": f"~{int(round(video_secs * 0.35))}s talking",
                "unit_price_label": "Free GPU" if hub_ls else ls_p.label,
                "cost_usd": 0.0 if hub_ls else round(movie_est.lipsync_failover_usd, 4),
                "source": ls_src,
            }
        )
        cap_usd = resolve_max_movie_cost_usd(max_movie_cost_usd)

    subtotal = sum(float(i["cost_usd"]) for i in items)
    total_1x = round(subtotal * fee_mult, 4)
    total_retakes = round(total_1x * retake, 4)
    if cap_usd is not None:
        within_cap = total_retakes <= cap_usd

    offline_voice_cost = tts_api_usd if (v_backend == "colab_hub" and voice_info["openrouter_fallback_enabled"]) else (tts_api_usd if v_backend == "openrouter" else 0.0)
    offline_subtotal = llm_api_usd + img_api_usd + vid_api_usd + offline_voice_cost + (ls_api_usd if pipe == "movie" else 0.0)
    if_colab_offline_usd = round(offline_subtotal * fee_mult * retake, 4)

    return {
        "pipeline": pipe,
        "channel": (channel or "").strip().upper() or None,
        "deposit_fee_pct": fee_pct,
        "retake_multiplier": retake,
        "total_1x_usd": total_1x,
        "total_with_retakes_usd": total_retakes,
        "if_colab_offline_usd": if_colab_offline_usd,
        "runpod_batch_estimate": _estimate_runpod_equiv(
            stills=stills,
            video_clips=video_clips,
            tts_lines=max(1, scenes),
            lipsync_clips=int(round(video_secs * 0.35 / 5.0)) if pipe == "movie" else 0,
            openrouter_usd=if_colab_offline_usd if if_colab_offline_usd > 0 else total_1x,
        ),
        "max_movie_cost_usd": round(cap_usd, 2) if cap_usd is not None else None,
        "within_cap": within_cap,
        "colab_hub_online": hub_online,
        "catalog_sources": {
            "text": llm_src,
            "image": img_p.source,
            "video": vid_p.source,
            "voice": tts_src if v_backend == "openrouter" else ("colab_hub" if v_backend == "colab_hub" else "free"),
        },
        "items": items,
    }


def _estimate_runpod_equiv(
    *,
    stills: int,
    video_clips: int,
    tts_lines: int,
    lipsync_clips: int,
    openrouter_usd: float,
) -> dict[str, Any]:
    try:
        from services.compute_hub.models import HubJob
        from services.runpod.api_client import pick_gpu_candidate
        from services.runpod.batch_planner import build_batch_plan

        pref, _ = resolve_setting_with_source("runpod.gpu_preference")
        spot, _ = resolve_setting_with_source("runpod.prefer_spot")
        mode, _ = resolve_setting_with_source("runpod.storage_mode")
        cap, _ = resolve_setting_with_source("runpod.max_session_usd")
        jobs = (
            [HubJob(job_id=f"s{i}", project="clawupload", task_type="comfy_still") for i in range(max(0, stills))]
            + [HubJob(job_id=f"v{i}", project="clawupload", task_type="tts_batch") for i in range(max(0, tts_lines))]
            + [HubJob(job_id=f"c{i}", project="clawupload", task_type="comfy_clip") for i in range(max(0, video_clips))]
            + [HubJob(job_id=f"l{i}", project="clawupload", task_type="musetalk_lipsync") for i in range(max(0, lipsync_clips))]
        )
        chosen = pick_gpu_candidate(str(pref or "auto_value"), prefer_spot=bool(True if spot is None else spot))
        plan = build_batch_plan(
            jobs,
            gpu_key=str(chosen["key"]),
            spot=bool(True if spot is None else spot),
            storage_mode=str(mode or "ephemeral"),
            max_session_usd=float(cap or 5.0),
        )
        savings = round(((openrouter_usd - plan.estimated_usd) / openrouter_usd) * 100.0, 1) if openrouter_usd > 0 else 0.0
        return {
            "gpu_key": plan.gpu_key,
            "gpu_label": plan.gpu_label,
            "spot": plan.spot,
            "estimated_usd": plan.estimated_usd,
            "total_minutes": plan.total_minutes,
            "savings_pct": max(0.0, savings),
        }
    except Exception:
        return {}
