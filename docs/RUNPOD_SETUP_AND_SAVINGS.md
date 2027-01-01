# RunPod Ephemeral Batch GPU Setup & Wallet-Safety Guide

This guide sets up ClawUpload's ultra-low-budget **RunPod Ephemeral Pod + Cloudflare R2** pipeline on branch `runpod-compute-plane`.

- **Idle compute:** **\$0.00/mo** (Pods always terminate via `DELETE /v2/pods/{id}` — never `stop`!).
- **Idle storage:** **\$0.00/mo** (Container Disk clears on terminate; Cloudflare R2 transit box auto-cleans after local sync to stay in the 10 GB free tier with **\$0 egress**).
- **11-minute all-video movie:** **~\$2–\$6** on `L40S`/`H100` Spot with 4-step `Wan 2.2` LightX2V (vs. **\$62–\$120** on OpenRouter!).

---

## 1. Create Free Cloudflare R2 Bucket (5 min)
1. Cloudflare Dashboard → **R2 Object Storage** → Create bucket `clawupload-transit` (free 10 GB tier, \$0 egress).
2. Create an **R2 API Token** scoped strictly to **Object Read & Write** on `clawupload-transit`.
3. Save either:
   - **Per-channel (recommended):** UI → **Secrets & Channels** → **RunPod & Cloudflare R2** (`output/channels/<CHANNEL>/runpod_r2.json`, `0600`).
   - **Global fallback:** add `R2_ENDPOINT`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` to `.env`.

## 2. Create RunPod API Key & Hard Billing Alert (3 min)
1. RunPod Console → **Settings → API Keys** → Create a scoped API key.
2. **Important:** In **Billing**, set a **\$5–\$10 email spend alert** and keep **Auto-Pay OFF** while testing.
3. Save your `RUNPOD_API_KEY` in UI → **Secrets & Channels** (per-channel) or `.env` (global fallback).

## 3. Build & Push Worker Image (Optional — Fastest Boots)
```bash
docker build -t <your-user>/clawupload-runpod-worker:latest docker/runpod_worker/
docker push <your-user>/clawupload-runpod-worker:latest
```
Install `ComfyUI` + `SageAttention` + `qwen-tts` + `MuseTalk` inside the image before binding `_execute_job()` stage handlers for live GPU execution.

## 4. 1-Page Wallet-Safety Checklist (Every Session)
1. **Never wake the GPU for scripts:** Write scripts, beats, casting, and titles first using OpenRouter free/penny LLMs (`nemotron:free` \$0 / `gemini-3.1-flash-lite` ~\$0.01).
2. **Batch jobs together:** Queue multiple pilots/clips/Shorts into one run so the ~2–3 min weight download happens once.
3. **Preview before booting:** Run `./run.sh runpod plan` (or check **Health & Farmer → RunPod Ephemeral Batch GPU**).
4. **Keep caps tight:** `max_session_usd: 5.0`, `max_session_minutes: 90`, `idle_timeout_sec: 120`, `storage_mode: ephemeral`.
5. **First smoke test (~ \$0.30):** Run a tiny 2-still + 1-voice + 1×5s clip batch with `--max-usd 1.00`. Confirm the pod **terminates itself** and RunPod dashboard shows **0 running Pods AND 0 Volume Disks**.
6. **Emergency stop:** Click **`STOP NOW`** in the topbar pill from any page, or run `./run.sh runpod stop`.
