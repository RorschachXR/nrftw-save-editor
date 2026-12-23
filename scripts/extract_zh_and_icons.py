# -*- coding: utf-8 -*-
"""
Extract official Simplified Chinese translations and missing item icons
from the local No Rest for the Wicked installation into public/catalog.db.

Usage:
    python scripts/extract_zh_and_icons.py [--game-dir <path>] [--db <path>]
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from io import BytesIO
from pathlib import Path
from typing import Any

import UnityPy
from PIL import Image

DEFAULT_GAME_DIR = Path(r"D:\Steam\steamapps\common\NoRestForTheWicked")
DEFAULT_DB = Path(__file__).resolve().parent.parent / "public" / "catalog.db"
DEFAULT_TERMS_JSON = Path(__file__).resolve().parent / "official_terms_zh.json"
UNIQUE_ITEMS_JSON = Path(__file__).resolve().parent.parent / "src" / "lib" / "data" / "all_unique_item_enchantments.json"

EXTRA_ITEM_TYPES = {
    "HouseInventoryItemDataAsset",
    "RecipeItemDataAsset",
    "SeedItemDataAsset",
    "ReadableItemDataAsset",
    "WateringCanToolItemDataAsset",
}

EQUIP_VARIABLE_TYPES = {
    "WeaponStaticDataAsset",
    "HelmDataAsset",
    "BodyDataAsset",
    "PantsDataAsset",
    "GlovesDataAsset",
}

CURSED_FIXED_NAMES = {"plagueIchor"}


def camel_to_display(name: str) -> str:
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    spaced = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", spaced)
    return spaced.strip().title()


def parse_default_level(raw_site_json: str | None) -> int:
    if not raw_site_json:
        return 1
    try:
        d = json.loads(raw_site_json)
    except Exception:
        return 1
    lines = d.get("text_lines") or []
    for i, line in enumerate(lines):
        if line == "Upgrade Level" and i + 1 < len(lines):
            val = str(lines[i + 1]).strip()
            if val.isdigit():
                return max(1, min(30, int(val)))
    idx = lines.index("House Items") + 1 if "House Items" in lines else 0
    for token in lines[idx : idx + 8]:
        s = str(token).strip()
        if s.isdigit():
            n = int(s)
            if 1 <= n <= 30:
                return n
    return 1


def load_unique_guids() -> set[int]:
    if not UNIQUE_ITEMS_JSON.exists():
        return set()
    try:
        payload = json.loads(UNIQUE_ITEMS_JSON.read_text(encoding="utf-8"))
        out = set()
        for entry in payload.get("items") or []:
            g = (entry.get("item") or {}).get("guid")
            if g and str(g).isdigit():
                out.add(int(g))
        return out
    except Exception:
        return set()


def strip_rich_text(text: str) -> str:
    """Convert Unity/game markup tags to clean plain text."""
    if not text:
        return ""
    s = text
    # Remove icon/stat markers like [StatPhysicalDamage], [!sLightning], [/s]
    s = re.sub(r"\[/?[!A-Za-z0-9_]+\]", "", s)
    # Remove HTML/TMP tags like <b>, </b>, <color=#...>
    s = re.sub(r"<[^>]+>", "", s)
    # Collapse spaces around punctuation/lines
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


def normalize_key(text: str) -> str:
    """Normalize text for fuzzy matching between English strings."""
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def normalize_template_key(text: str) -> str:
    """Normalize enchantment template text by ignoring placeholders and numbers."""
    s = strip_rich_text(text)
    s = re.sub(r"\{[0-9]+\}", "#", s)
    s = re.sub(r"[0-9]+(?:\.[0-9]+)?%?", "#", s)
    return normalize_key(s)


def ensure_columns(con: sqlite3.Connection) -> None:
    def add_col(table: str, col: str, col_type: str) -> None:
        existing = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if col not in existing:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}")

    add_col("assets", "display_name_zh", "TEXT")
    add_col("assets", "description_zh", "TEXT")
    add_col("assets", "default_level", "INTEGER DEFAULT 1")
    add_col("assets", "default_rarity", "INTEGER DEFAULT 0")
    add_col("assets", "level_locked", "INTEGER DEFAULT 1")
    add_col("assets", "rarity_locked", "INTEGER DEFAULT 1")
    add_col("modifier_details", "title_zh", "TEXT")
    add_col("modifier_details", "effect_text_zh", "TEXT")
    add_col("modifier_details", "description_zh", "TEXT")
    con.execute("CREATE INDEX IF NOT EXISTS idx_assets_display_zh ON assets(display_name_zh)")


def find_bundle(bundle_dir: Path, glob_pat: str) -> Path | None:
    matches = sorted(bundle_dir.glob(glob_pat))
    return matches[0] if matches else None


def save_icon_png(obj_data: Any) -> bytes | None:
    img = None
    if hasattr(obj_data, "image"):
        img = obj_data.image
    if img is None:
        return None
    if img.mode not in ("RGBA", "RGB"):
        img = img.convert("RGBA")
    img.thumbnail((64, 64), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def extract_localized_from_bundle(
    bundle_path: Path, mono_path: Path | None
) -> tuple[dict[int, dict[str, str]], dict[str, tuple[str, str]], dict[str, dict[str, str]]]:
    """
    Returns:
      - msgs_by_path_id: {path_id: {id, en, zh}}
      - msgs_by_id: {msg_id: (en, zh)}
      - asset_data_by_guid: {guid: {name, name_zh, desc_zh, en_name, en_desc, icon_fid, icon_pid}}
    """
    args = [str(bundle_path)]
    if mono_path:
        args.append(str(mono_path))
    env = UnityPy.load(*args)

    msgs_by_path_id: dict[int, dict[str, str]] = {}
    msgs_by_id: dict[str, tuple[str, str]] = {}
    raw_assets: list[dict[str, Any]] = []

    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            d = obj.read()
        except Exception:
            continue

        zh = getattr(d, "SimplifiedChinese", None)
        en = getattr(d, "English", None)
        if zh is not None and en is not None:
            mid = getattr(d, "Id", "") or ""
            zh_s = str(zh).strip()
            en_s = str(en).strip()
            msgs_by_path_id[obj.path_id] = {"id": mid, "en": en_s, "zh": zh_s}
            if mid and zh_s:
                msgs_by_id[mid] = (en_s, zh_s)
            continue

        guid_obj = getattr(d, "AssetGuid", None)
        if guid_obj is None:
            continue
        guid_val = getattr(guid_obj, "Value", None)
        if not guid_val:
            continue

        nm_pptr = getattr(d, "ItemNameMsg", None)
        nm_pid = getattr(nm_pptr, "m_PathID", 0) if nm_pptr is not None else 0
        nm_fid = getattr(nm_pptr, "m_FileID", 0) if nm_pptr is not None else 0

        desc_pid = 0
        desc_fid = 0
        desc_data = getattr(d, "DescriptionData", None)
        if desc_data is not None:
            d_pptr = getattr(desc_data, "Description", None)
            if d_pptr is not None:
                desc_pid = getattr(d_pptr, "m_PathID", 0)
                desc_fid = getattr(d_pptr, "m_FileID", 0)

        ic_pptr = getattr(d, "ItemIcon", None)
        if ic_pptr is None:
            ic_pptr = getattr(d, "Icon", None)
        ic_fid = getattr(ic_pptr, "m_FileID", 0) if ic_pptr is not None else 0
        ic_pid = getattr(ic_pptr, "m_PathID", 0) if ic_pptr is not None else 0

        script_type = None
        script_pptr = getattr(d, "m_Script", None)
        if script_pptr is not None:
            try:
                so = script_pptr.read()
                script_type = getattr(so, "m_ClassName", None) or getattr(so, "m_Name", None)
            except Exception:
                pass

        local_icon_png = None
        if script_type in EXTRA_ITEM_TYPES and ic_pptr is not None and ic_fid == 0 and ic_pid != 0:
            try:
                local_icon_png = save_icon_png(ic_pptr.read())
            except Exception:
                pass

        raw_assets.append(
            {
                "guid": int(guid_val),
                "name": getattr(d, "m_Name", "") or "",
                "script_type": script_type,
                "nm_fid": int(nm_fid),
                "nm_pid": int(nm_pid),
                "desc_fid": int(desc_fid),
                "desc_pid": int(desc_pid),
                "ic_fid": int(ic_fid),
                "ic_pid": int(ic_pid),
                "local_icon_png": local_icon_png,
            }
        )

    asset_info_by_guid: dict[int, dict[str, Any]] = {}
    for a in raw_assets:
        nm_entry = msgs_by_path_id.get(a["nm_pid"]) if a["nm_fid"] == 0 and a["nm_pid"] else None
        desc_entry = msgs_by_path_id.get(a["desc_pid"]) if a["desc_fid"] == 0 and a["desc_pid"] else None
        asset_info_by_guid[a["guid"]] = {
            "name": a["name"],
            "script_type": a["script_type"],
            "name_zh": nm_entry["zh"] if nm_entry and nm_entry["zh"] else None,
            "name_en": nm_entry["en"] if nm_entry and nm_entry["en"] else None,
            "name_id": nm_entry["id"] if nm_entry else None,
            "desc_zh": strip_rich_text(desc_entry["zh"]) if desc_entry and desc_entry["zh"] else None,
            "desc_en": strip_rich_text(desc_entry["en"]) if desc_entry and desc_entry["en"] else None,
            "ic_fid": a["ic_fid"],
            "ic_pid": a["ic_pid"],
            "local_icon_png": a["local_icon_png"],
        }

    return msgs_by_path_id, msgs_by_id, asset_info_by_guid


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--terms-out", type=Path, default=DEFAULT_TERMS_JSON)
    args = parser.parse_args()

    bundle_dir = args.game_dir / "NoRestForTheWicked_Data" / "StreamingAssets" / "aa" / "StandaloneWindows64"
    qdb_path = find_bundle(bundle_dir, "qdb_assets_all_*.bundle")
    mono_path = find_bundle(bundle_dir, "96f91f0ffa73a2e48b992373b0be129e_monoscripts_*.bundle")
    static_path = find_bundle(bundle_dir, "static_assets_all_*.bundle")
    dup_path = find_bundle(bundle_dir, "duplicateassetisolation_assets_all_*.bundle")

    if not qdb_path:
        print(f"ERROR: qdb_assets_all bundle not found in {bundle_dir}", file=sys.stderr)
        return 1

    print(f"[1/4] Reading localization and asset pointers from {qdb_path.name}...", flush=True)
    msgs_by_pid, msgs_by_id, asset_info_by_guid = extract_localized_from_bundle(qdb_path, mono_path)
    print(f"      Found {len(msgs_by_id)} localized messages, {len(asset_info_by_guid)} asset entries.", flush=True)

    if static_path:
        print(f"[2/4] Reading UI localization from {static_path.name}...", flush=True)
        _, static_msgs_by_id, _ = extract_localized_from_bundle(static_path, mono_path)
        print(f"      Found {len(static_msgs_by_id)} static localized messages.", flush=True)
        for k, v in static_msgs_by_id.items():
            msgs_by_id.setdefault(k, v)

    # Save official terms subset for reference and UI alignment
    official_terms: dict[str, dict[str, str]] = {}
    for mid, (en_s, zh_s) in sorted(msgs_by_id.items()):
        if mid.startswith(("ui.", "keywords.", "classes.")) or any(
            x in mid.lower() for x in ("rarity", "strength", "dexterity", "intelligence", "faith", "focus", "stamina", "health", "load", "equip", "exalt")
        ):
            if mid.startswith(("ui.", "keywords.", "classes.")):
                official_terms[mid] = {"en": en_s, "zh": zh_s}
    args.terms_out.write_text(json.dumps(official_terms, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"      Wrote {len(official_terms)} official UI/keyword terms to {args.terms_out}", flush=True)

    # Build lookup indexes for enchantments / modifiers
    ench_by_slug: dict[str, tuple[str, str]] = {}
    ench_by_en_exact: dict[str, tuple[str, str]] = {}
    ench_by_en_tmpl: dict[str, tuple[str, str]] = {}
    facet_by_slug: dict[str, tuple[str, str]] = {}
    facet_by_en: dict[str, tuple[str, str]] = {}
    item_by_en: dict[str, tuple[str, str]] = {}
    item_by_slug: dict[str, tuple[str, str]] = {}

    for mid, (en_s, zh_s) in msgs_by_id.items():
        clean_en = strip_rich_text(en_s)
        clean_zh = strip_rich_text(zh_s)
        if not clean_zh:
            continue
        parts = mid.split(".")
        if mid.startswith("enchantments."):
            slug = parts[-2] if len(parts) >= 2 and parts[-1] in ("Description", "Name") else parts[-1]
            ench_by_slug[slug.lower()] = (clean_en, clean_zh)
            ench_by_en_exact[normalize_key(clean_en)] = (clean_en, clean_zh)
            ench_by_en_tmpl[normalize_template_key(clean_en)] = (clean_en, clean_zh)
        elif mid.startswith("affixes."):
            slug = parts[-2] if len(parts) >= 2 and parts[-1] in ("Description", "Name") else parts[-1]
            ench_by_slug.setdefault(slug.lower(), (clean_en, clean_zh))
            ench_by_en_exact.setdefault(normalize_key(clean_en), (clean_en, clean_zh))
        elif mid.startswith("keywords.facets.") and mid.endswith(".Name"):
            slug = parts[-2]
            facet_by_slug[slug.lower()] = (clean_en, clean_zh)
            facet_by_en[normalize_key(clean_en)] = (clean_en, clean_zh)
        elif mid.startswith("items.") and mid.endswith(".Name"):
            slug = parts[-2]
            item_by_slug.setdefault(slug.lower(), (clean_en, clean_zh))
            item_by_en.setdefault(normalize_key(clean_en), (clean_en, clean_zh))

    print("[3/4] Updating public/catalog.db with official Simplified Chinese & extra item types...", flush=True)
    con = sqlite3.connect(args.db)
    ensure_columns(con)

    # Import missing inventory item types (housing, recipes, seeds, readables, watering can)
    extra_counts: dict[str, int] = {}
    extra_inserted = 0
    for guid, info in asset_info_by_guid.items():
        st = info.get("script_type")
        if st not in EXTRA_ITEM_TYPES:
            continue
        name = info["name"] or str(guid)
        display_name = info["name_en"] or camel_to_display(name)
        name_zh = info["name_zh"]
        desc_zh = info["desc_zh"]
        local_icon = info.get("local_icon_png")
        existing = con.execute("SELECT icon_png FROM assets WHERE asset_guid = ?", (guid,)).fetchone()
        if existing:
            con.execute(
                """
                UPDATE assets
                SET display_name_zh = COALESCE(?, display_name_zh),
                    description_zh = COALESCE(?, description_zh),
                    icon_png = COALESCE(icon_png, ?)
                WHERE asset_guid = ?
                """,
                (name_zh, desc_zh, local_icon, guid),
            )
        else:
            con.execute(
                """
                INSERT INTO assets (
                    asset_guid, name, display_name, bundle, data, script_type, icon_png,
                    entry_version, has_site_match, display_name_zh, description_zh
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'v1', 0, ?, ?)
                """,
                (
                    guid,
                    name,
                    display_name,
                    qdb_path.name,
                    json.dumps({"ItemIcon": {"file_id": info["ic_fid"], "path_id": info["ic_pid"]}}),
                    st,
                    local_icon,
                    name_zh,
                    desc_zh,
                ),
            )
            extra_inserted += 1
        extra_counts[st] = extra_counts.get(st, 0) + 1
    con.commit()
    print(f"      Extra item types synced (newly inserted: {extra_inserted}): {extra_counts}", flush=True)

    rows = list(
        con.execute(
            "SELECT asset_guid, name, display_name, script_type, icon_png, data FROM assets"
        )
    )

    updated_zh = 0
    missing_icon_targets: list[tuple[int, str, str, int, int]] = []
    stats_by_type: dict[str, list[int]] = {}  # [total, zh_ok]

    for guid, name, display_name, script_type, icon_png, data_s in rows:
        st = script_type or "UNKNOWN"
        stats_by_type.setdefault(st, [0, 0])
        stats_by_type[st][0] += 1

        info = asset_info_by_guid.get(int(guid))
        name_zh = None
        desc_zh = None

        if info:
            name_zh = info["name_zh"]
            desc_zh = info["desc_zh"]

        # Fallback for items by normalized name / slug
        if not name_zh and st != "EnchantmentDataAsset":
            hit = item_by_slug.get(name.lower()) or item_by_en.get(normalize_key(display_name))
            if hit:
                name_zh = hit[1]

        # Special fallback for enchantments (matched by slug, facet, or English text)
        if not name_zh and st == "EnchantmentDataAsset":
            hit = (
                ench_by_slug.get(name.lower())
                or facet_by_slug.get(name.lower())
                or ench_by_en_exact.get(normalize_key(display_name))
            )
            if hit:
                name_zh = hit[1]

        if name_zh or desc_zh:
            con.execute(
                "UPDATE assets SET display_name_zh = COALESCE(?, display_name_zh), description_zh = COALESCE(?, description_zh) WHERE asset_guid = ?",
                (name_zh, desc_zh, guid),
            )
            if name_zh:
                updated_zh += 1
                stats_by_type[st][1] += 1

        # Collect missing icon targets (non-enchantment)
        if icon_png is None and st != "EnchantmentDataAsset":
            d = json.loads(data_s) if data_s else {}
            ic = d.get("ItemIcon") or {}
            fid = int(ic.get("file_id", 0) or 0)
            pid = int(ic.get("path_id", 0) or 0)
            if pid == 0 and info and info["ic_pid"]:
                fid = info["ic_fid"]
                pid = info["ic_pid"]
            missing_icon_targets.append((int(guid), name, st, fid, pid))

    # Update modifier_details table
    mod_rows = list(
        con.execute(
            """
            SELECT md.asset_guid, a.name, md.title, md.effect_text, md.description_text, md.roll_text
            FROM modifier_details md
            JOIN assets a ON a.asset_guid = md.asset_guid
            """
        )
    )
    mod_updated = 0
    for guid, name, title, effect_text, description_text, roll_text in mod_rows:
        info = asset_info_by_guid.get(int(guid))
        title_zh = None
        effect_zh = None
        desc_zh = info["desc_zh"] if info else None

        # Direct asset match (mostly gems/runes)
        if info and info["name_zh"]:
            title_zh = info["name_zh"]

        # Match enchantment effect text against official Simplified Chinese
        for candidate in (effect_text, roll_text, title):
            if not candidate:
                continue
            hit = ench_by_en_exact.get(normalize_key(strip_rich_text(candidate))) or ench_by_en_tmpl.get(
                normalize_template_key(candidate)
            )
            if hit:
                effect_zh = hit[1]
                break

        if not effect_zh:
            hit = ench_by_slug.get(name.lower())
            if hit:
                effect_zh = hit[1]

        if not title_zh:
            hit = (
                facet_by_slug.get(name.lower())
                or facet_by_en.get(normalize_key(title or ""))
                or ench_by_slug.get(name.lower())
                or item_by_slug.get(name.lower())
            )
            if hit:
                title_zh = hit[1]

        # Ensure assets.display_name_zh gets populated for enchantments too
        if title_zh or effect_zh:
            con.execute(
                """
                UPDATE modifier_details
                SET title_zh = COALESCE(?, title_zh),
                    effect_text_zh = COALESCE(?, effect_text_zh),
                    description_zh = COALESCE(?, description_zh)
                WHERE asset_guid = ?
                """,
                (title_zh, effect_zh, desc_zh, guid),
            )
            if effect_zh or title_zh:
                con.execute(
                    "UPDATE assets SET display_name_zh = COALESCE(display_name_zh, ?) WHERE asset_guid = ?",
                    (title_zh or effect_zh, guid),
                )
            mod_updated += 1

    # Compute default_level, default_rarity, level_locked, rarity_locked
    unique_guids = load_unique_guids()
    ring_ench_counts: dict[int, int] = {}
    for g, cnt in con.execute(
        "SELECT asset_guid, COUNT(*) FROM item_modifier_loadout WHERE modifier_kind='enchantment' GROUP BY asset_guid"
    ):
        ring_ench_counts[int(g)] = int(cnt)

    meta_rows = list(
        con.execute("SELECT asset_guid, name, script_type, raw_site_json FROM assets")
    )
    for guid, name, script_type, raw_site_json in meta_rows:
        g_int = int(guid)
        st = script_type or ""
        default_level = parse_default_level(raw_site_json)
        is_unique = g_int in unique_guids

        if is_unique:
            default_rarity = 3
        elif st == "EnchantGemItemDataAsset":
            default_rarity = 1
        elif st == "EquipmentManipulationItemDataAsset" or name in CURSED_FIXED_NAMES:
            default_rarity = 2
        elif st == "RingsDataAsset":
            default_rarity = 2 if ring_ench_counts.get(g_int, 0) >= 4 else 1
        else:
            default_rarity = 0

        level_locked = 0 if st in EQUIP_VARIABLE_TYPES else 1
        rarity_locked = 0 if (st in EQUIP_VARIABLE_TYPES and not is_unique) else 1

        con.execute(
            """
            UPDATE assets
            SET default_level = ?, default_rarity = ?, level_locked = ?, rarity_locked = ?
            WHERE asset_guid = ?
            """,
            (default_level, default_rarity, level_locked, rarity_locked, guid),
        )

    con.commit()
    print(f"      Populated default_level/default_rarity/locks for {len(meta_rows)} assets.", flush=True)
    print(f"      Assets with official zh-CN name: {updated_zh}/{len(rows)}", flush=True)
    print(f"      modifier_details updated: {mod_updated}/{len(mod_rows)}", flush=True)
    for st, (tot, ok) in sorted(stats_by_type.items(), key=lambda x: -x[1][0]):
        print(f"        {st:36s}: {ok:4d}/{tot:4d}", flush=True)

    # Phase B: Fill missing item icons from duplicateassetisolation_assets_all_*.bundle
    print(f"\n[4/4] Extracting {len(missing_icon_targets)} missing item icons...", flush=True)
    wanted_pids = {pid for _, _, _, fid, pid in missing_icon_targets if fid == 2 and pid != 0}
    icon_bytes_by_pid: dict[int, bytes] = {}
    still_missing: list[tuple[str, str, str]] = []

    if wanted_pids and dup_path:
        print(f"      Loading {dup_path.name} index for {len(wanted_pids)} path_ids...", flush=True)
        dup_env = UnityPy.load(str(dup_path))
        for obj in dup_env.objects:
            if obj.path_id in wanted_pids:
                try:
                    data = obj.read()
                    png = save_icon_png(data)
                    if png:
                        icon_bytes_by_pid[obj.path_id] = png
                        print(f"        OK pid={obj.path_id} ({obj.type.name}, {len(png)} B)", flush=True)
                except Exception as e:
                    print(f"        FAIL pid={obj.path_id}: {e}", flush=True)

    filled_icons = 0
    for guid, name, st, fid, pid in missing_icon_targets:
        png = icon_bytes_by_pid.get(pid) if fid == 2 and pid else None
        if png:
            con.execute("UPDATE assets SET icon_png = ? WHERE asset_guid = ?", (png, guid))
            filled_icons += 1
        else:
            still_missing.append((st, name, f"fid={fid},pid={pid}"))

    con.commit()
    con.close()

    print(f"\n      Filled missing icons: {filled_icons}/{len(missing_icon_targets)}", flush=True)
    if still_missing:
        print(f"      Still missing ({len(still_missing)}):")
        for st, name, reason in still_missing:
            print(f"        - [{st}] {name} ({reason})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
