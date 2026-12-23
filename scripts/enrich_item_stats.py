# -*- coding: utf-8 -*-
"""
Enrich public/catalog.db:
1. Fill {0}/{1}/{2} placeholders in assets.description_zh by matching the game's
   original English template from qdb_assets_all against raw_site_json.
2. Parse structured item stats & effects from raw_site_json and
   item_modifier_loadout into assets.stats_json.

Usage:
    python scripts/enrich_item_stats.py
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import UnityPy

DEFAULT_GAME_DIR = Path(r"D:\Steam\steamapps\common\NoRestForTheWicked")
DEFAULT_DB = Path(__file__).resolve().parent.parent / "public" / "catalog.db"

GEM_SLOTS = ("Weapons", "Shields", "Off-Hands", "Body", "Helmets", "Pants", "Gloves")
ARMOR_TYPES = {"HelmDataAsset", "BodyDataAsset", "PantsDataAsset", "GlovesDataAsset"}
DAMAGE_TYPES = {"Physical", "Fire", "Heat", "Ice", "Cold", "Lightning", "Shock", "Plague", "Bleed", "True"}


def strip_rich_text(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"\[/?[!A-Za-z0-9_]+\]", "", text)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    return s.strip()


def site_card_lines(raw_site_json: str | None) -> list[str]:
    if not raw_site_json:
        return []
    try:
        d = json.loads(raw_site_json)
    except Exception:
        return []
    lines = [str(x).strip() for x in (d.get("text_lines") or [])]
    idx = lines.index("House Items") + 1 if "House Items" in lines else 0
    out: list[str] = []
    for l in lines[idx:]:
        if l.startswith("2026 Created"):
            break
        out.append(l)
    return out


def join_tokens(tokens: list[str]) -> str:
    s = " ".join(t for t in tokens if t)
    s = re.sub(r"\s+([.,!?;:%\)])", r"\1", s)
    s = re.sub(r"([\(])\s+", r"\1", s)
    s = re.sub(r"\s+-\s+", " - ", s)
    return s.strip()


def build_template_regex(en_template: str) -> re.Pattern[str] | None:
    clean = strip_rich_text(en_template)
    if not re.search(r"\{\d+\}", clean):
        return None
    parts = re.split(r"(\{\d+\})", clean)
    rx = []
    seen_groups: set[str] = set()
    for p in parts:
        m = re.fullmatch(r"\{(\d+)\}", p)
        if m:
            idx = m.group(1)
            gname = f"p{idx}"
            if gname in seen_groups:
                rx.append(r"([+\-]?\d+(?:\.\d+)?%?)")
            else:
                seen_groups.add(gname)
                rx.append(rf"(?P<{gname}>[+\-]?\d+(?:\.\d+)?%?)")
        else:
            esc = re.escape(p)
            esc = re.sub(r"\\ ", r"\\s+", esc)
            esc = esc.replace(r"\n", r"\s+")
            rx.append(esc)
    pattern = "".join(rx)
    try:
        return re.compile(pattern, re.IGNORECASE | re.DOTALL)
    except re.error:
        return None


def load_en_templates_for_guids(game_dir: Path, target_guids: set[int]) -> dict[int, tuple[str, str]]:
    """Return {asset_guid: (en_clean, zh_clean)} for the requested guids."""
    if not target_guids:
        return {}
    bundle_dir = game_dir / "NoRestForTheWicked_Data" / "StreamingAssets" / "aa" / "StandaloneWindows64"
    qdb_path = sorted(bundle_dir.glob("qdb_assets_all_*.bundle"))[0]
    mono_path = sorted(bundle_dir.glob("96f91f0ffa73a2e48b992373b0be129e_monoscripts_*.bundle"))[0]
    env = UnityPy.load(str(qdb_path), str(mono_path))

    msgs_by_pid: dict[int, tuple[str, str]] = {}
    asset_desc_pid: dict[int, int] = {}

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
            msgs_by_pid[obj.path_id] = (strip_rich_text(str(en)), strip_rich_text(str(zh)))
            continue
        guid_obj = getattr(d, "AssetGuid", None)
        if guid_obj is None:
            continue
        gval = getattr(guid_obj, "Value", None)
        if gval is None or int(gval) not in target_guids:
            continue
        desc_data = getattr(d, "DescriptionData", None)
        if desc_data is not None:
            dp = getattr(desc_data, "Description", None)
            if dp is not None and getattr(dp, "m_FileID", 0) == 0 and getattr(dp, "m_PathID", 0) != 0:
                asset_desc_pid[int(gval)] = int(dp.m_PathID)

    out: dict[int, tuple[str, str]] = {}
    for g, pid in asset_desc_pid.items():
        if pid in msgs_by_pid:
            out[g] = msgs_by_pid[pid]
    return out


def find_value_after(lines: list[str], label: str) -> str | None:
    for i, l in enumerate(lines):
        if l == label and i + 1 < len(lines):
            return lines[i + 1]
    return None


def parse_effects_section(lines: list[str]) -> list[str]:
    if "Effects" not in lines:
        return []
    start = lines.index("Effects") + 1
    end_markers = {"Sell Value", "Source", "Used In", "Sources", "Drop Level"}
    tokens: list[str] = []
    for l in lines[start:]:
        if l in end_markers:
            break
        tokens.append(l)
    # Split into individual effect phrases (each starts with '+' or '-')
    effects: list[str] = []
    cur: list[str] = []
    for t in tokens:
        if t in ("+", "-") and cur:
            effects.append(join_tokens(cur))
            cur = [t]
        else:
            cur.append(t)
    if cur:
        effects.append(join_tokens(cur))
    # Merge standalone '+' / '-' with following number nicely
    cleaned = [re.sub(r"^([+\-])\s+", r"\1", e) for e in effects if e.strip()]
    return cleaned


def parse_weapon_stats(lines: list[str], equip_meta: tuple | None, runes: list[dict[str, str]]) -> dict[str, Any]:
    stats: dict[str, Any] = {"kind": "weapon"}
    # Find header position after optional 'Exalted'
    idx = 0
    if idx < len(lines) and ">" in lines[idx]:
        idx += 1
    if idx < len(lines) and lines[idx] == "Exalted":
        idx += 1
    if idx + 1 < len(lines):
        stats["subtype"] = lines[idx + 1]
        idx += 2

    # Next numeric tokens: upgradeLevel, damage, poiseDamage
    nums: list[str] = []
    while idx < len(lines) and re.fullmatch(r"\d+(?:\.\d+)?", lines[idx]) and len(nums) < 3:
        nums.append(lines[idx])
        idx += 1
    if len(nums) >= 1:
        stats["upgradeLevel"] = int(float(nums[0]))
    if len(nums) >= 2:
        stats["damage"] = int(float(nums[1]))
    if len(nums) >= 3:
        stats["poiseDamage"] = int(float(nums[2]))

    # Crit pattern: '20%', 'Chance to Deal', '150%', 'Damage'
    for i in range(len(lines) - 3):
        if lines[i + 1] == "Chance to Deal" and lines[i + 3] == "Damage":
            stats["critChance"] = lines[i]
            stats["critDamage"] = lines[i + 2]
            break

    dmg_type = find_value_after(lines, "Damage Type:") or find_value_after(lines, "Damage Type")
    if dmg_type:
        stats["damageType"] = dmg_type
    cost = find_value_after(lines, "Cost")
    if cost and cost.isdigit():
        stats["focusCost"] = int(cost)
    gain = find_value_after(lines, "Gain")
    if gain and gain.isdigit():
        stats["focusGain"] = int(gain)
    handling = find_value_after(lines, "Handling") or (equip_meta[0] if equip_meta else None)
    if handling:
        stats["handling"] = handling
    upg = find_value_after(lines, "Upgrade Level")
    if upg and upg.isdigit():
        stats["upgradeLevel"] = int(upg)
    drop_lv = find_value_after(lines, "Drop Level")
    if drop_lv and drop_lv.isdigit():
        stats["dropLevel"] = int(drop_lv)

    # Gems count
    for l in lines:
        m = re.fullmatch(r"Empty\s*[×x]\s*(\d+)", l)
        if m:
            stats["gemSlots"] = int(m.group(1))
            break
    if "gemSlots" not in stats and equip_meta and equip_meta[1] is not None:
        stats["gemSlots"] = int(equip_meta[1])

    # Requirements block: typically [reqLv, durability, weight] right before Sell Value
    if "Requirements" in lines:
        ri = lines.index("Requirements") + 1
        req_nums = []
        while ri < len(lines) and lines[ri] != "Sell Value" and len(req_nums) < 4:
            if re.fullmatch(r"\d+(?:\.\d+)?", lines[ri]):
                req_nums.append(lines[ri])
            ri += 1
        if len(req_nums) >= 2:
            stats["durability"] = int(float(req_nums[-2]))
            stats["weight"] = float(req_nums[-1])
        if len(req_nums) >= 3:
            stats["requiredLevel"] = int(float(req_nums[0]))

    if runes:
        stats["builtInRunes"] = runes
    return stats


def parse_armor_stats(lines: list[str], equip_meta: tuple | None) -> dict[str, Any]:
    stats: dict[str, Any] = {"kind": "armor"}
    idx = 0
    if idx < len(lines) and ">" in lines[idx]:
        idx += 1
    if idx < len(lines) and lines[idx] == "Exalted":
        idx += 1
    if idx + 1 < len(lines):
        stats["subtype"] = lines[idx + 1]
        idx += 2

    nums: list[str] = []
    while idx < len(lines) and re.fullmatch(r"\d+(?:\.\d+)?", lines[idx]) and len(nums) < 3:
        nums.append(lines[idx])
        idx += 1
    if len(nums) >= 1:
        stats["upgradeLevel"] = int(float(nums[0]))
    if len(nums) >= 2:
        stats["armor"] = int(float(nums[1]))
    if len(nums) >= 3:
        stats["poiseDefense"] = int(float(nums[2]))

    regen = find_value_after(lines, "Regen")
    if regen and "%" in regen:
        stats["staminaRegen"] = regen
    gain = find_value_after(lines, "Gain")
    if gain and "%" in gain:
        stats["focusGain"] = gain
    armor_set = find_value_after(lines, "Armor Set")
    if armor_set:
        stats["armorSet"] = armor_set
    upg = find_value_after(lines, "Upgrade Level")
    if upg and upg.isdigit():
        stats["upgradeLevel"] = int(upg)
    drop_lv = find_value_after(lines, "Drop Level")
    if drop_lv and drop_lv.isdigit():
        stats["dropLevel"] = int(drop_lv)

    for l in lines:
        m = re.fullmatch(r"Empty\s*[×x]\s*(\d+)", l)
        if m:
            stats["gemSlots"] = int(m.group(1))
            break
    if "gemSlots" not in stats and equip_meta and equip_meta[1] is not None:
        stats["gemSlots"] = int(equip_meta[1])

    if "Required Level:" in lines:
        ri = lines.index("Required Level:") + 1
        req_nums = []
        while ri < len(lines) and lines[ri] != "Sell Value" and len(req_nums) < 3:
            if re.fullmatch(r"\d+(?:\.\d+)?", lines[ri]):
                req_nums.append(lines[ri])
            ri += 1
        if len(req_nums) >= 1:
            stats["requiredLevel"] = int(float(req_nums[0]))
        if len(req_nums) >= 2:
            stats["durability"] = int(float(req_nums[1]))
        if len(req_nums) >= 3:
            stats["weight"] = float(req_nums[2])
    return stats


def parse_ring_stats(lines: list[str]) -> dict[str, Any]:
    stats: dict[str, Any] = {"kind": "ring"}
    idx = 0
    if idx < len(lines) and ">" in lines[idx]:
        idx += 1
    if idx < len(lines) and lines[idx] == "Exalted":
        idx += 1
    if idx + 2 < len(lines) and lines[idx + 2].isdigit():
        stats["upgradeLevel"] = int(lines[idx + 2])
        idx += 3

    # Resistances before 'Number of Active Stats' or 'Enchantments'
    resistances: list[str] = []
    enchants: list[str] = []
    in_ench = False
    cur: list[str] = []
    for l in lines[idx:]:
        if l.startswith("Number of Active Stats"):
            if cur:
                resistances.append(join_tokens(cur))
                cur = []
            stats["activeStatsNote"] = l
            continue
        if l == "Enchantments":
            if cur:
                resistances.append(join_tokens(cur))
                cur = []
            in_ench = True
            continue
        if l.startswith('"') or l in ("Required Level:", "Sell Value", "Source"):
            if cur:
                (enchants if in_ench else resistances).append(join_tokens(cur))
                cur = []
            break
        if l in ("Fire Resistance", "Ice Resistance", "Lightning Resistance", "Plague Resistance") and cur and not in_ench:
            resistances.append(join_tokens(cur))
            cur = [l]
        else:
            cur.append(l)

    # Split enchantments if multiple lines ended with ')'
    if enchants:
        split_e: list[str] = []
        for e in enchants:
            parts = [p.strip() for p in re.split(r"(?<=\))\s+(?=[A-Z])", e) if p.strip()]
            split_e.extend(parts)
        stats["enchantments"] = split_e
    if resistances:
        stats["resistances"] = resistances

    req_lv = find_value_after(lines, "Required Level:")
    if req_lv and req_lv.isdigit():
        stats["requiredLevel"] = int(req_lv)
    return stats


def parse_gem_stats(lines: list[str]) -> dict[str, Any]:
    stats: dict[str, Any] = {"kind": "gem"}
    effects: list[dict[str, str]] = []
    cur_slot: str | None = None
    cur_tokens: list[str] = []
    for l in lines:
        if l in ("Sell Value", "Source", "Sources"):
            if cur_slot and cur_tokens:
                txt = join_tokens(cur_tokens)
                if txt and txt not in ("–", "-"):
                    effects.append({"slot": cur_slot, "text": txt})
            break
        if l in GEM_SLOTS:
            if cur_slot and cur_tokens:
                txt = join_tokens(cur_tokens)
                if txt and txt not in ("–", "-"):
                    effects.append({"slot": cur_slot, "text": txt})
            cur_slot = l
            cur_tokens = []
        elif cur_slot is not None:
            cur_tokens.append(l)
    if effects:
        stats["gemEffects"] = effects
    drop_lv = find_value_after(lines, "Drop Level")
    if drop_lv and drop_lv.isdigit():
        stats["dropLevel"] = int(drop_lv)
    return stats


def parse_rune_stats(lines: list[str]) -> dict[str, Any]:
    stats: dict[str, Any] = {"kind": "rune"}
    rune_type = find_value_after(lines, "Type")
    if rune_type:
        stats["runeType"] = rune_type
    cost = find_value_after(lines, "Cost")
    if cost and cost.isdigit():
        stats["focusCost"] = int(cost)
    applies = find_value_after(lines, "Applies To")
    if applies:
        stats["appliesTo"] = applies

    if "Attack" in lines:
        ai = lines.index("Attack") + 1
        end = len(lines)
        for marker in ("Applies To", "Sell Value", "Source", "Sources"):
            if marker in lines[ai:]:
                end = min(end, ai + lines[ai:].index(marker))
        atk_lines = lines[ai:end]
        attacks: list[dict[str, str]] = []
        cur: dict[str, str] = {}
        i = 0
        while i < len(atk_lines):
            tok = atk_lines[i]
            if tok in DAMAGE_TYPES and "damageType" in cur:
                attacks.append(cur)
                cur = {"damageType": tok}
                i += 1
                continue
            if tok in DAMAGE_TYPES and "damageType" not in cur:
                cur["damageType"] = tok
                i += 1
                continue
            if tok == "Damage" and i + 2 < len(atk_lines) and atk_lines[i + 2] == "More":
                cur["damageMultiplier"] = atk_lines[i + 1]
                i += 3
                continue
            if tok == "Poise Damage" and i >= 1:
                cur["poiseDamage"] = (atk_lines[i - 2] + atk_lines[i - 1]) if (i >= 2 and atk_lines[i - 2] in ("+", "-")) else atk_lines[i - 1]
                i += 1
                continue
            if tok == "Kickback Multiplier" and i + 1 < len(atk_lines):
                cur["kickback"] = atk_lines[i + 1]
                i += 2
                continue
            i += 1
        if cur:
            attacks.append(cur)
        if attacks:
            stats["attacks"] = attacks
    return stats


def parse_consumable_stats(lines: list[str], st: str) -> dict[str, Any]:
    stats: dict[str, Any] = {"kind": "tool" if st == "GenericToolItemDataAsset" else "consumable"}
    if len(lines) >= 4:
        stats["subtype"] = lines[2] if lines[1] != "Exalted" else lines[3]
    effects = parse_effects_section(lines)
    if effects:
        stats["effects"] = effects
    drop_lv = find_value_after(lines, "Drop Level")
    if drop_lv and drop_lv.isdigit():
        stats["dropLevel"] = int(drop_lv)
    return stats


def main() -> int:
    con = sqlite3.connect(DEFAULT_DB)
    existing_cols = {r[1] for r in con.execute("PRAGMA table_info(assets)")}
    if "stats_json" not in existing_cols:
        con.execute("ALTER TABLE assets ADD COLUMN stats_json TEXT")

    # ── Phase A: Fill {0}/{1}/{2} placeholders in description_zh ──────────────
    placeholder_rows = list(
        con.execute(
            """
            SELECT asset_guid, name, display_name, description_zh, raw_site_json
            FROM assets
            WHERE description_zh LIKE '%{0}%'
               OR description_zh LIKE '%{1}%'
               OR description_zh LIKE '%{2}%'
            """
        )
    )
    target_guids = {int(r[0]) for r in placeholder_rows}
    en_templates = load_en_templates_for_guids(DEFAULT_GAME_DIR, target_guids)

    filled_desc = 0
    unresolved: list[str] = []
    for guid, name, display_name, desc_zh, raw_site_json in placeholder_rows:
        lines = site_card_lines(raw_site_json)
        joined_site = join_tokens(lines)
        tpl = en_templates.get(int(guid))
        new_desc = desc_zh

        if tpl and joined_site:
            en_tpl, zh_tpl = tpl
            rx = build_template_regex(en_tpl)
            if rx:
                m = rx.search(joined_site)
                if m:
                    temp = zh_tpl
                    for gname, gval in m.groupdict().items():
                        if gval is not None:
                            idx = gname[1:]
                            temp = temp.replace(f"{{{idx}}}", gval)
                    new_desc = temp

        # Fallback: replace remaining {N} if we still couldn't match EN template
        if re.search(r"\{\d+\}", new_desc):
            effects = parse_effects_section(lines)
            if effects:
                new_desc = "；".join(effects)
            else:
                unresolved.append(f"{name} ({display_name}): {desc_zh}")

        if new_desc != desc_zh:
            con.execute(
                "UPDATE assets SET description_zh = ? WHERE asset_guid = ?",
                (new_desc, guid),
            )
            filled_desc += 1

    con.commit()
    print(f"[A] Filled placeholders in description_zh: {filled_desc}/{len(placeholder_rows)} (unresolved={len(unresolved)})")
    for u in unresolved[:10]:
        print("    UNRESOLVED:", u)

    # ── Phase B: Build structured stats_json ──────────────────────────────────
    equip_meta_map: dict[int, tuple] = {}
    for g, handling, gem_slots in con.execute(
        "SELECT asset_guid, handling, gem_slots FROM equipment_details"
    ):
        equip_meta_map[int(g)] = (handling, gem_slots)

    runes_map: dict[int, list[dict[str, str]]] = {}
    for g, r_guid, r_name, r_zh, r_en in con.execute(
        """
        SELECT iml.asset_guid, a.asset_guid, a.name, a.display_name_zh, a.display_name
        FROM item_modifier_loadout iml
        JOIN assets a ON a.asset_guid = iml.modifier_guid
        WHERE iml.modifier_kind = 'rune'
        ORDER BY iml.ordinal
        """
    ):
        runes_map.setdefault(int(g), []).append(
            {"guid": str(r_guid), "name": r_en or r_name, "nameZh": r_zh or r_en or r_name}
        )

    rows = list(
        con.execute("SELECT asset_guid, script_type, raw_site_json FROM assets WHERE raw_site_json IS NOT NULL")
    )
    stats_counts: dict[str, int] = {}
    for guid, st, raw_site_json in rows:
        lines = site_card_lines(raw_site_json)
        if not lines:
            continue
        g_int = int(guid)
        stats: dict[str, Any] | None = None
        if st == "WeaponStaticDataAsset":
            stats = parse_weapon_stats(lines, equip_meta_map.get(g_int), runes_map.get(g_int, []))
        elif st in ARMOR_TYPES:
            stats = parse_armor_stats(lines, equip_meta_map.get(g_int))
        elif st == "RingsDataAsset":
            stats = parse_ring_stats(lines)
        elif st == "EnchantGemItemDataAsset":
            stats = parse_gem_stats(lines)
        elif st == "HeroRuneDataAsset":
            stats = parse_rune_stats(lines)
        elif st in ("FoodItemDataAsset", "QuickItemDataAsset", "ThrowableItemDataAsset", "GenericToolItemDataAsset"):
            stats = parse_consumable_stats(lines, st)

        if stats and len(stats) > 1:
            con.execute(
                "UPDATE assets SET stats_json = ? WHERE asset_guid = ?",
                (json.dumps(stats, ensure_ascii=False), guid),
            )
            stats_counts[st] = stats_counts.get(st, 0) + 1

    con.commit()
    print("[B] Populated stats_json by type:")
    for st, cnt in sorted(stats_counts.items(), key=lambda x: -x[1]):
        print(f"    {st:36s}: {cnt}")

    # Sample checks
    print("\n=== SAMPLE VERIFICATION ===")
    for nm in ("vegetableCake", "blueberries", "blacksmithsFolly", "ceremonialNithTunic", "featherRing", "tinyFang", "busterRift"):
        r = con.execute("SELECT display_name_zh, description_zh, stats_json FROM assets WHERE name=?", (nm,)).fetchone()
        if r:
            print(f"  [{nm}] {r[0]}")
            print(f"    desc_zh: {r[1]}")
            print(f"    stats:   {r[2]}")

    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
