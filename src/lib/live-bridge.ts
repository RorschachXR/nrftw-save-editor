import { writable } from "svelte/store";

export interface LiveBridgeStatus {
  connected: boolean;
  ok: boolean;
  modVersion?: string;
  gameVersion?: string;
  inWorld?: boolean;
  isMultiplayer?: boolean;
  canGiveItem: boolean;
  playerEntityId?: string | null;
  reason: string;
  apiReady?: boolean;
  apiDiagnostics?: string | null;
}

export interface GiveItemPayload {
  assetGuid: string;
  level: number;
  rarity: number;
  stackCount: number;
  durability: number;
  enchantmentGuids?: string[];
}

export interface GiveItemResult {
  ok: boolean;
  message: string;
  itemGuid?: string;
  stackCount?: number;
  droppedAsBag?: boolean;
}

const OFFLINE_STATUS: LiveBridgeStatus = {
  connected: false,
  ok: false,
  canGiveItem: false,
  reason: "bridge_offline",
};

export const liveStatus = writable<LiveBridgeStatus>(OFFLINE_STATUS);

export async function refreshLiveStatus(): Promise<LiveBridgeStatus> {
  try {
    const res = await fetch("/api/live/status", { cache: "no-store" });
    if (!res.ok) {
      liveStatus.set(OFFLINE_STATUS);
      return OFFLINE_STATUS;
    }
    const data = (await res.json()) as LiveBridgeStatus;
    const normalized: LiveBridgeStatus = {
      connected: Boolean(data.connected),
      ok: Boolean(data.ok),
      modVersion: data.modVersion,
      gameVersion: data.gameVersion,
      inWorld: data.inWorld,
      isMultiplayer: data.isMultiplayer,
      canGiveItem: Boolean(data.canGiveItem),
      playerEntityId: data.playerEntityId ?? null,
      reason: data.reason ?? "unknown",
      apiReady: data.apiReady,
      apiDiagnostics: data.apiDiagnostics ?? null,
    };
    liveStatus.set(normalized);
    return normalized;
  } catch {
    liveStatus.set(OFFLINE_STATUS);
    return OFFLINE_STATUS;
  }
}

export async function sendGiveItem(payload: GiveItemPayload): Promise<GiveItemResult> {
  try {
    const res = await fetch("/api/live/give-item", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = (await res.json()) as GiveItemResult;
    return data;
  } catch (err) {
    return {
      ok: false,
      message: err instanceof Error ? err.message : String(err),
    };
  }
}

let pollTimer: ReturnType<typeof setInterval> | null = null;
let pollRefs = 0;

export function startLiveStatusPolling(intervalMs = 2000): () => void {
  pollRefs += 1;
  if (!pollTimer) {
    void refreshLiveStatus();
    pollTimer = setInterval(() => {
      void refreshLiveStatus();
    }, intervalMs);
  }
  return () => {
    pollRefs = Math.max(0, pollRefs - 1);
    if (pollRefs === 0 && pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  };
}
