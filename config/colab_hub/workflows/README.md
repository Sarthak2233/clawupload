# ComfyUI Workflow Templates (`config/colab_hub/workflows/`)

These files are **documented starter API templates** using the same `{{PROMPT}}` token injection as `app/services/studio_media/comfyui_client.py`.

> **Important:** Exact checkpoint filenames, custom node names, and node IDs depend on the weights you download into `MyDrive/ai-compute-hub/models/comfyui/`. Before relying on a workflow in production, load it in Colab's local ComfyUI, swap checkpoint names to match your Drive files, click **Export (API)**, keep the `{{PROMPT}}` placeholder(s), and copy the verified JSON to `MyDrive/ai-compute-hub/workflows/`.

| Template | Target Runtime | Notes |
|---|---|---|
| `sdxl_lightning_still.json` | `free_t4` (default) | Fast 4-step FP16 stills inside 15 GB VRAM. |
| `flux_schnell_q4_still.json` | `free_t4` (quality) / `pro_l4` | Requires `ComfyUI-GGUF` custom node for `Q4_K_S`. |
| `ltx_video_2b_clip.json` | `free_t4` (opt-in) / `pro_l4` | ~5–15 min per 5s clip on Free T4. |
| `wan_2_1_14b_gguf_clip.json` | `pro_l4` / `pro_a100` | Quantized Q5/Q6 + `umt5_xxl_fp8` (~10–20 min on L4). |
