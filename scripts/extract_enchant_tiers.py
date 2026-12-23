#!/usr/bin/env python3
"""Extract exact enchantment pool/tier classification from the game's qdb_assets_all bundle.

Writes assets.enchant_tier ('magical', 'plagued', 'plaguedTradeoff', 'facets',
'gems', 'unique', 'rings', 'old') for all EnchantmentDataAsset rows in public/catalog.db.
"""
from __future__ import annotations

import glob
import sqlite3
from collections import Counter
from pathlib import Path

import UnityPy

DB_PATH = Path(__file__).resolve().parent.parent / "public" / "catalog.db"
BUNDLE_GLOB = (
    r"D:\Steam\steamapps\common\NoRestForTheWicked\NoRestForTheWicked_Data"
    r"\StreamingAssets\aa\StandaloneWindows64\qdb_assets_all_*.bundle"
)


def main() -> None:
    bundles = sorted(glob.glob(BUNDLE_GLOB))
    if not bundles:
        raise SystemExit(f"No qdb_assets_all bundle found matching: {BUNDLE_GLOB}")

    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cols = {r[1] for r in cur.execute("PRAGMA table_info(assets)")}
    if "enchant_tier" not in cols:
        cur.execute("ALTER TABLE assets ADD COLUMN enchant_tier TEXT")

    all_ench_guids = {
        r[0] for r in cur.execute("SELECT asset_guid FROM assets WHERE script_type = 'EnchantmentDataAsset'")
    }
    print(f"Target EnchantmentDataAsset rows: {len(all_ench_guids)}")

    env = UnityPy.load(bundles[0])
    pid_to_path: dict[int, str] = {}
    for obj in env.objects:
        if obj.type.name == "AssetBundle":
            ab = obj.read()
            for path, info in ab.m_Container:
                pid_to_path[info.asset.path_id] = path
            break

    tier_counts: Counter[str] = Counter()
    updates: list[tuple[str, int]] = []
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        p = pid_to_path.get(obj.path_id)
        if not p:
            continue
        low = p.lower()
        idx = low.find("enchantments/")
        if idx < 0:
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        ag = tree.get("AssetGuid")
        val = ag.get("Value") if isinstance(ag, dict) else None
        if val not in all_ench_guids:
            continue
        tier = p[idx + len("enchantments/") :].split("/")[0]
        updates.append((tier, val))
        tier_counts[tier] += 1

    cur.executemany("UPDATE assets SET enchant_tier = ? WHERE asset_guid = ?", updates)
    con.commit()

    null_cnt = cur.execute(
        "SELECT count(*) FROM assets WHERE script_type = 'EnchantmentDataAsset' AND enchant_tier IS NULL"
    ).fetchone()[0]
    print(f"Updated {len(updates)} / {len(all_ench_guids)} rows (remaining NULL: {null_cnt})")
    for tier, cnt in tier_counts.most_common():
        print(f"  {tier}: {cnt}")
    con.close()


if __name__ == "__main__":
    main()
