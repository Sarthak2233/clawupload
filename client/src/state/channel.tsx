import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, formatApiError } from "../api/client";
import { useToast } from "../components/Toast";

type ChannelState = {
  channels: string[];
  active: string;
  loading: boolean;
  setActive: (ch: string) => Promise<void>;
  refresh: () => Promise<void>;
};

const Ctx = createContext<ChannelState | null>(null);

export function ChannelProvider({ children }: { children: ReactNode }) {
  const { push } = useToast();
  const [channels, setChannels] = useState<string[]>([]);
  const [active, setActiveState] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const data = await api.channels();
      const list = data.channels;
      setChannels(list);
      const next = (data.active_channel || list[0] || "").toUpperCase();
      setActiveState(next);
    } catch (e) {
      push(`Could not load channels: ${formatApiError(e)}`, "err");
    } finally {
      setLoading(false);
    }
  }, [push]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const setActive = useCallback(
    async (ch: string) => {
      const up = ch.trim().toUpperCase();
      if (!up) return;
      const previous = active;
      setActiveState(up);
      try {
        await api.activateChannel(up);
        push(`Switched active channel to ${up}`, "info");
      } catch (e) {
        setActiveState(previous);
        push(`Could not switch channel: ${formatApiError(e)}`, "err");
      }
    },
    [active, push],
  );

  const value = useMemo(
    () => ({ channels, active, loading, setActive, refresh }),
    [channels, active, loading, setActive, refresh],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useChannel() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("ChannelProvider missing");
  return ctx;
}
