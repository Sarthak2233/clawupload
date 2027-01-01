import "@fontsource/space-grotesk/latin-500.css";
import "@fontsource/space-grotesk/latin-600.css";
import "@fontsource/space-grotesk/latin-700.css";
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "./landing.css";

type PresetKey = "runpod" | "colab" | "openrouter";

const PRESETS: Record<
  PresetKey,
  { cost: string; note: string; rows: [string, string][] }
> = {
  runpod: {
    cost: "~$0.55 / 11m 480p",
    note:
      "Default preset: scripts and critics stay on OpenRouter, heavy media batches on ephemeral RTX 4090 Spot (~$0.34/hr) or RTX 5090 Spot (~$0.69/hr, ~$2.95 at 720p).",
    rows: [
      ["LLM & Director Critic", "openrouter"],
      ["Image Stills", "runpod (FLUX / ComfyUI)"],
      ["Video Clips (I2V)", "runpod (Wan 2.2 14B FP8)"],
      ["Voice / TTS", "runpod (Qwen3-TTS Apache 2.0)"],
      ["Lip-Sync", "runpod (MuseTalk)"],
      ["Transcription", "runpod (faster-whisper)"],
      ["Dirty-Shot Repair", "runpod (selective queue)"],
      ["Assembly & CPU Patch", "local (FFmpeg $0)"],
    ],
  },
  colab: {
    cost: "$0 GPU · API failover",
    note:
      "Zero-tunnel Google Drive mailbox for Colab Free T4 or TPU v5e-1. TPU runs llm_batch only; offline hub fails over immediately to OpenRouter and gTTS.",
    rows: [
      ["LLM & Director Critic", "colab_hub (or openrouter)"],
      ["Image Stills", "colab_hub T4 (or openrouter)"],
      ["Video Clips (I2V)", "openrouter failover"],
      ["Voice / TTS", "colab_hub:qwen3_tts (or gTTS)"],
      ["Lip-Sync", "colab_hub T4 (when online)"],
      ["Transcription", "colab_hub T4"],
      ["Dirty-Shot Repair", "colab_hub or openrouter"],
      ["Assembly & CPU Patch", "local (FFmpeg $0)"],
    ],
  },
  openrouter: {
    cost: "Pay-per-clip API",
    note:
      "Zero GPU setup required. Defaults to bytedance/seedance-2.5-flash at 480p draft resolution with provider-aware spend gates and instant gTTS floor.",
    rows: [
      ["LLM & Director Critic", "openrouter"],
      ["Image Stills", "openrouter"],
      ["Video Clips (I2V)", "openrouter (seedance-2.5-flash)"],
      ["Voice / TTS", "openrouter TTS (or gTTS)"],
      ["Lip-Sync", "deferred / optional"],
      ["Transcription", "openrouter / local"],
      ["Dirty-Shot Repair", "openrouter (gated)"],
      ["Assembly & CPU Patch", "local (FFmpeg $0)"],
    ],
  },
};

const CHAPTERS = [
  {
    badge: "Act 1 of 4",
    title: "Story & Casting",
    desc:
      "CinemaCrewGraph plans beats, reconciles cast authority, audits continuity, and pauses at Gate A inside SQLite before touching a GPU.",
  },
  {
    badge: "Act 2 of 4",
    title: "Spot Batch Render",
    desc:
      "Jobs travel through Cloudflare R2 with zero secrets in manifests. Ephemeral RunPod pods boot with volumeInGb: 0, run 11 staged passes, and delete on drain.",
  },
  {
    badge: "Act 3 of 4",
    title: "Critic & Patch",
    desc:
      "CinemaReviewLoop inspects frames on CPU and applies $0 FFmpeg edits to scene_XXX_patched.mp4 before asking to re-render only dirty_shots.",
  },
  {
    badge: "Act 4 of 4",
    title: "Isolated Delivery",
    desc:
      "Every YouTube channel keeps credentials strictly inside output/channels/<CH>/ at mode 0600, with secret-free JSONL execution traces.",
  },
];

const MOTION_KEY = "clawupload.landing.motionPaused";
const reducedMedia = window.matchMedia("(prefers-reduced-motion: reduce)");
const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
const supportsScrollTimeline = CSS.supports("(animation-timeline: view()) and (animation-range: entry)");
const supportsScrollRoot = CSS.supports("animation-timeline", "scroll()");

let motionPaused = false;
try {
  motionPaused = window.sessionStorage.getItem(MOTION_KEY) === "1";
} catch {
  motionPaused = false;
}

function isMotionAllowed(): boolean {
  return !motionPaused && !reducedMedia.matches;
}

function applyMotionFlag(): void {
  const root = document.documentElement;
  const toggleBtn = document.getElementById("lp-motion-toggle");
  if (motionPaused) {
    root.setAttribute("data-motion", "paused");
    if (toggleBtn) toggleBtn.textContent = "Play motion";
  } else {
    root.removeAttribute("data-motion");
    if (toggleBtn) toggleBtn.textContent = "Pause motion";
  }
}

function initMotionToggle(): void {
  applyMotionFlag();
  const toggleBtn = document.getElementById("lp-motion-toggle");
  toggleBtn?.addEventListener("click", () => {
    motionPaused = !motionPaused;
    try {
      window.sessionStorage.setItem(MOTION_KEY, motionPaused ? "1" : "0");
    } catch {
      // Ignore restricted storage
    }
    applyMotionFlag();
  });
}

function initHeaderAndProgressFallback(): void {
  const header = document.getElementById("lp-header");
  const progress = document.getElementById("lp-progress");
  const onScroll = () => {
    if (header) header.classList.toggle("lp-header--scrolled", window.scrollY > 24);
    if (!supportsScrollRoot && progress && isMotionAllowed()) {
      const scrollable = document.documentElement.scrollHeight - window.innerHeight;
      const pct = scrollable > 0 ? Math.min(1, Math.max(0, window.scrollY / scrollable)) : 0;
      progress.style.transform = `scaleX(${pct})`;
    }
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
}

function initPointerEffects(): void {
  if (!finePointer.matches) return;
  const hero = document.getElementById("lp-hero");
  const stage = document.getElementById("lp-stage");

  if (hero && stage) {
    let targetX = 0;
    let targetY = 0;
    let curX = 0;
    let curY = 0;
    let rafId = 0;

    const tick = () => {
      if (!isMotionAllowed()) {
        stage.style.setProperty("--mx", "0");
        stage.style.setProperty("--my", "0");
        rafId = 0;
        return;
      }
      curX += (targetX - curX) * 0.08;
      curY += (targetY - curY) * 0.08;
      stage.style.setProperty("--mx", curX.toFixed(4));
      stage.style.setProperty("--my", curY.toFixed(4));
      if (Math.abs(targetX - curX) > 0.002 || Math.abs(targetY - curY) > 0.002) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        rafId = 0;
      }
    };

    hero.addEventListener("pointermove", (e) => {
      if (!isMotionAllowed()) return;
      const rect = hero.getBoundingClientRect();
      targetX = ((e.clientX - rect.left) / Math.max(1, rect.width) - 0.5) * 2;
      targetY = ((e.clientY - rect.top) / Math.max(1, rect.height) - 0.5) * 2;
      if (!rafId) rafId = window.requestAnimationFrame(tick);
    });
    hero.addEventListener("pointerleave", () => {
      targetX = 0;
      targetY = 0;
      if (!rafId && isMotionAllowed()) rafId = window.requestAnimationFrame(tick);
    });
  }

  document.querySelectorAll<HTMLElement>("[data-spotlight]").forEach((card) => {
    card.addEventListener("pointermove", (e) => {
      if (!isMotionAllowed()) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--sx", `${e.clientX - rect.left}px`);
      card.style.setProperty("--sy", `${e.clientY - rect.top}px`);
    });
  });
}

function initRevealFallback(): void {
  if (supportsScrollTimeline || !isMotionAllowed() || !("IntersectionObserver" in window)) return;
  const items = document.querySelectorAll<HTMLElement>(".lp-reveal");
  items.forEach((el) => el.classList.add("lp-reveal--fallback-out"));
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.remove("lp-reveal--fallback-out");
          entry.target.classList.add("lp-reveal--fallback-in");
          observer.unobserve(entry.target);
        }
      }
    },
    { threshold: 0.14 },
  );
  items.forEach((el) => observer.observe(el));
}

function initScrollytelling(): void {
  const chapters = Array.from(document.querySelectorAll<HTMLElement>("[data-chapter]"));
  const dots = Array.from(document.querySelectorAll<HTMLElement>("[data-step-dot]"));
  const badge = document.getElementById("scrolly-badge");
  const title = document.getElementById("scrolly-title");
  const desc = document.getElementById("scrolly-desc");
  if (!chapters.length || !("IntersectionObserver" in window)) return;

  const activate = (idx: number) => {
    const info = CHAPTERS[idx];
    if (!info) return;
    chapters.forEach((c, i) => c.classList.toggle("is-active", i === idx));
    dots.forEach((d, i) => d.classList.toggle("is-active", i === idx));
    if (badge) badge.textContent = info.badge;
    if (title) title.textContent = info.title;
    if (desc) desc.textContent = info.desc;
  };

  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          const idx = Number((entry.target as HTMLElement).dataset.chapter ?? 0);
          activate(idx);
        }
      }
    },
    { rootMargin: "-35% 0px -45% 0px", threshold: 0 },
  );
  chapters.forEach((c) => observer.observe(c));
}

function initComputeSwitcher(): void {
  const buttons = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-preset]"));
  const costEl = document.getElementById("router-cost");
  const noteEl = document.getElementById("router-note");
  const tbody = document.getElementById("router-rows");
  if (!buttons.length || !tbody) return;

  const renderPreset = (key: PresetKey) => {
    const spec = PRESETS[key];
    buttons.forEach((btn) => {
      btn.setAttribute("aria-selected", String(btn.dataset.preset === key));
    });
    if (costEl) costEl.textContent = spec.cost;
    if (noteEl) noteEl.textContent = spec.note;
    tbody.innerHTML = "";
    for (const [task, target] of spec.rows) {
      const tr = document.createElement("tr");
      const td1 = document.createElement("td");
      td1.textContent = task;
      const td2 = document.createElement("td");
      td2.textContent = target;
      tr.append(td1, td2);
      tbody.append(tr);
    }
  };

  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const raw = btn.dataset.preset;
      if (raw === "runpod" || raw === "colab" || raw === "openrouter") {
        renderPreset(raw);
      }
    });
  });
  renderPreset("runpod");
}

function initCopyCli(): void {
  const btn = document.getElementById("lp-copy-btn");
  const cmd = document.getElementById("lp-cli-cmd");
  if (!btn || !cmd) return;
  btn.addEventListener("click", () => {
    const text = cmd.textContent?.trim() ?? "";
    if (!text) return;
    navigator.clipboard
      ?.writeText(text)
      .then(() => {
        btn.textContent = "Copied";
        window.setTimeout(() => {
          btn.textContent = "Copy";
        }, 1600);
      })
      .catch(() => {
        btn.textContent = "Select text";
      });
  });
}

function initHealthAndTokenHint(): void {
  try {
    if (window.localStorage.getItem("clawupload.bearerToken")) {
      document.querySelectorAll<HTMLAnchorElement>("[data-studio-cta]").forEach((link) => {
        link.textContent = "Continue to Studio";
      });
    }
  } catch {
    // Ignore storage access errors
  }

  const badge = document.getElementById("lp-health");
  const label = document.getElementById("lp-health-text");
  if (!badge || !label) return;
  fetch("/v1/health", { cache: "no-store" })
    .then((res) => (res.ok ? res.json() : null))
    .then((data: { status?: string } | null) => {
      if (data?.status === "ok") {
        badge.classList.add("lp-health--ok");
        label.textContent = "Control API online";
      } else {
        label.textContent = "Control API unreachable";
      }
    })
    .catch(() => {
      label.textContent = "Offline preview";
    });
}

initMotionToggle();
initHeaderAndProgressFallback();
initPointerEffects();
initRevealFallback();
initScrollytelling();
initComputeSwitcher();
initCopyCli();
initHealthAndTokenHint();
