export interface LocalSaveEntry {
  id: string;
  fileName: string;
  relativePath: string;
  fullPath: string;
  folder: string;
  kind: "character" | "realm" | "other";
  steamId: string | null;
  isBackup: boolean;
  size: number;
  mtimeMs: number;
}

export interface LocalSavesResponse {
  available: boolean;
  baseDir: string;
  defaultDir: string;
  exists: boolean;
  saves: LocalSaveEntry[];
}

export interface WriteSaveResult {
  ok: boolean;
  backupName: string;
  backupPath: string;
  savedPath: string;
  size: number;
}

export async function fetchLocalSaves(
  customDir?: string,
  includeBackups = false,
): Promise<LocalSavesResponse | null> {
  try {
    const params = new URLSearchParams();
    if (customDir && customDir.trim()) params.set("dir", customDir.trim());
    if (includeBackups) params.set("includeBackups", "1");
    const qs = params.toString();
    const res = await fetch(`/api/local-saves${qs ? `?${qs}` : ""}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    const data = (await res.json()) as LocalSavesResponse;
    if (!data || data.available !== true) return null;
    return data;
  } catch {
    return null;
  }
}

export async function readLocalSave(
  relativePath: string,
  customDir?: string,
): Promise<Uint8Array> {
  const params = new URLSearchParams({ path: relativePath });
  if (customDir && customDir.trim()) params.set("dir", customDir.trim());
  const res = await fetch(`/api/local-saves/read?${params.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return new Uint8Array(await res.arrayBuffer());
}

export async function writeLocalSave(
  relativePath: string,
  bytes: Uint8Array,
  customDir?: string,
): Promise<WriteSaveResult> {
  const params = new URLSearchParams({ path: relativePath });
  if (customDir && customDir.trim()) params.set("dir", customDir.trim());
  const res = await fetch(`/api/local-saves/write?${params.toString()}`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: new Uint8Array(bytes),
  });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const json = (await res.json()) as { error?: string };
      if (json.error) message = json.error;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return (await res.json()) as WriteSaveResult;
}
