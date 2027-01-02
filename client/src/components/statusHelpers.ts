import { useEffect, useState } from "react";
import { api } from "../api/client";

export type AutoCastPolicy = "confirm_all" | "auto_minor_only" | "auto_all";

export type ToastPush = (msg: string, tone?: "ok" | "err" | "info") => void;

export function runStatusBadge(status: string): string {
  if (status === "completed") return "badge--ok";
  if (status === "failed") return "badge--err";
  return "badge--info";
}

export function formatRelativeTime(ts?: string | number | null): string {
  if (!ts) return "";
  const ms = typeof ts === "number" ? (ts < 1e12 ? ts * 1000 : ts) : Date.parse(ts);
  if (!Number.isFinite(ms)) return "";
  const diffSec = Math.round((ms - Date.now()) / 1000);
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  if (Math.abs(diffSec) < 60) return rtf.format(diffSec, "second");
  const diffMin = Math.round(diffSec / 60);
  if (Math.abs(diffMin) < 60) return rtf.format(diffMin, "minute");
  const diffHr = Math.round(diffMin / 60);
  if (Math.abs(diffHr) < 24) return rtf.format(diffHr, "hour");
  return rtf.format(Math.round(diffHr / 24), "day");
}

export async function copyToClipboard(
  text: string,
  push: ToastPush,
  successMsg = "Copied to clipboard",
): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    push(successMsg, "ok");
    return true;
  } catch {
    push("Clipboard unavailable; select and copy manually", "err");
    return false;
  }
}

export function avatarToneClass(channel: string): string {
  const s = (channel || "C").toUpperCase();
  let sum = 0;
  for (let i = 0; i < s.length; i += 1) sum += s.charCodeAt(i);
  return `shell__avatar--${sum % 4}`;
}

export function useCharacterPreviews(
  universe: string,
  characters: { id: string; reference_images: string[] }[],
): Record<string, string> {
  const [previews, setPreviews] = useState<Record<string, string>>({});
  const refKey = characters
    .map((c) => `${c.id}:${c.reference_images[0] ?? ""}`)
    .join("|");

  useEffect(() => {
    let alive = true;
    const urls: string[] = [];
    if (!universe || !refKey) {
      setPreviews((prev) => (Object.keys(prev).length > 0 ? {} : prev));
      return () => {
        alive = false;
      };
    }
    const fetchAll = async () => {
      const next: Record<string, string> = {};
      const entries = refKey.split("|").map((item) => {
        const idx = item.indexOf(":");
        return { id: item.slice(0, idx), first: item.slice(idx + 1) };
      });
      for (const { id, first } of entries) {
        if (!first) continue;
        const fname = first.split("/").pop() || "";
        if (!fname) continue;
        try {
          const url = await api.fetchCharacterAssetBlob(universe, id, fname);
          if (!alive) {
            URL.revokeObjectURL(url);
            return;
          }
          urls.push(url);
          next[id] = url;
        } catch {
          // Optional preview blob
        }
      }
      if (alive) {
        setPreviews((prev) => {
          const nextKeys = Object.keys(next);
          if (nextKeys.length === 0 && Object.keys(prev).length === 0) return prev;
          return next;
        });
      }
    };
    void fetchAll();
    return () => {
      alive = false;
      for (const u of urls) URL.revokeObjectURL(u);
    };
  }, [universe, refKey]);

  return previews;
}
