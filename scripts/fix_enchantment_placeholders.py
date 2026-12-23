#!/usr/bin/env python3
"""Eliminate all remaining {0}/{1}/{2}/{0:0} format placeholders in public/catalog.db.

- Ensures modifier_details.effect_text_zh_tpl exists for dynamic rolled-value rendering.
- Fixes the 10 remaining {0:0} descriptions in assets.description_zh.
- Resolves {0}/{1}/{2} in modifier_details.title_zh & effect_text_zh using roll_* and effect_text.
- Syncs assets.display_name_zh for EnchantmentDataAsset rows (and cleans the 255 unindexed ones).
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "public" / "catalog.db"


def fmt_num(val: float | int | None) -> str:
    if val is None:
        return ""
    f = float(val)
    if f.is_integer():
        return str(int(f))
    return f"{f:g}"


def format_roll_display(
    roll_kind: str | None,
    roll_min: float | None,
    roll_max: float | None,
    roll_value: float | None,
    roll_unit: str | None,
    effect_text: str | None,
) -> str | None:
    suffix = "%" if roll_unit == "%" else ""
    if roll_kind == "range" and roll_min is not None and roll_max is not None:
        a, b = fmt_num(roll_min), fmt_num(roll_max)
        if a == b:
            return f"{a}{suffix}"
        return f"{a}{suffix}–{b}{suffix}"
    if roll_kind == "fixed" and roll_value is not None:
        return f"{fmt_num(roll_value)}{suffix}"

    if effect_text:
        m = re.search(r"\(\s*(\d+(?:\.\d+)?)\s*(%?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*(%?)\s*\)", effect_text)
        if m:
            u = m.group(2) or m.group(4)
            return f"{m.group(1)}{u}–{m.group(3)}{u}"
        m = re.search(r"(\d+(?:\.\d+)?%)", effect_text)
        if m:
            return m.group(1)
        m = re.search(r"(?:Gain|by|for)\s+(\d+(?:\.\d+)?)\b", effect_text, re.I)
        if m:
            return m.group(1)
        m = re.search(r"(\d+(?:\.\d+)?)", effect_text)
        if m:
            return m.group(1)
    return None


def extract_secondary_values(effect_text: str | None) -> tuple[str | None, str | None]:
    """Extract {1} (duration/stacks/sprint seconds) and optional {2} from EN effect_text."""
    if not effect_text:
        return None, None

    sec1: str | None = None
    # Duration: "for 10 seconds" / "after Sprinting for 2 seconds"
    m = re.search(r"\bfor\s+(\d+(?:\.\d+)?)\s+seconds?\b", effect_text, re.I)
    if m:
        sec1 = m.group(1)
    if sec1 is None:
        m = re.search(r"\bevery\s+(\d+(?:\.\d+)?)\s+stacks?\b", effect_text, re.I)
        if m:
            sec1 = m.group(1)

    # Strip the primary range/percentage/value to look for remaining numbers
    stripped = re.sub(r"\(\s*\d+(?:\.\d+)?\s*%?\s*[-–]\s*\d+(?:\.\d+)?\s*%?\s*\)", " ", effect_text, count=1)
    if stripped == effect_text:
        stripped = re.sub(r"\d+(?:\.\d+)?%?", " ", effect_text, count=1)
    rest = re.findall(r"\d+(?:\.\d+)?%?", stripped)

    if sec1 is None and rest:
        sec1 = rest[0]
    sec2 = rest[1] if len(rest) >= 2 else None
    return sec1, sec2


def has_swapped_zh_slots(text: str) -> bool:
    """Detect Chinese templates where {0} is duration (秒) and {1} is the rolled amount."""
    return bool(re.search(r"持续\s*\{0\}\s*秒|持續\s*\{0\}\s*秒|\{0\}\s*秒", text)) and "{1}" in text


def resolve_modifier_text(
    text: str | None,
    primary: str | None,
    sec1: str | None,
    sec2: str | None,
    keep_primary_tpl: bool = False,
) -> tuple[str | None, str | None]:
    """Return (resolved_display_text, dynamic_tpl_with_zero_or_none)."""
    if not text:
        return text, None
    if "{" not in text:
        return text, None

    tpl = text
    # Fix swapped {0} / {1} in Chinese templates so {0} always represents the rolled value
    if has_swapped_zh_slots(tpl):
        tpl = tpl.replace("{0}", "\x00TMP\x00").replace("{1}", "{0}").replace("\x00TMP\x00", "{1}")

    # Substitute secondary tokens {1}, {2}
    if "{1}" in tpl:
        if sec1 is not None:
            tpl = tpl.replace("{1}", sec1)
        else:
            tpl = re.sub(r"持续\s*\{1\}\s*秒", "持续数秒", tpl)
            tpl = re.sub(r"每\s*\{1\}\s*层", "每数层", tpl)
            tpl = tpl.replace("{1}", "")
    if "{2}" in tpl:
        tpl = tpl.replace("{2}", sec2 if sec2 is not None else "")

    has_primary_slot = "{0}" in tpl
    saved_tpl = tpl if (keep_primary_tpl and has_primary_slot) else None

    if has_primary_slot:
        if primary:
            resolved = tpl.replace("{0}", primary)
        else:
            resolved = clean_unindexed_zh(tpl)
    else:
        resolved = tpl

    # Final safety sweep for any leftover format token
    if "{" in resolved:
        resolved = re.sub(r"\{[^}]*\}", "", resolved)
    resolved = re.sub(r"\s{2,}", " ", resolved).strip()
    return resolved, saved_tpl


def clean_unindexed_zh(text: str | None) -> str | None:
    if not text or "{" not in text:
        return text
    s = text
    # Specific natural Chinese replacements before generic token removal
    s = re.sub(r"造成\s*\{0(?::[^}]*)?\}\s*", "造成额外", s)
    s = re.sub(r"恢复\s*\{0(?::[^}]*)?\}\s*", "恢复一定", s)
    s = re.sub(r"获得\s*\{0(?::[^}]*)?\}\s*", "获得额外", s)
    s = s.replace("额外额外", "额外").replace("一定一定", "一定")
    s = re.sub(r"有\s*\{1\}\s*几率", "有几率", s)
    s = re.sub(r"有\s*\{0\}\s*几率", "有几率", s)
    s = re.sub(r"[，,]\s*持续\s*\{[01]\}\s*秒", "（持续生效）", s)
    s = re.sub(r"持续\s*\{[01]\}\s*秒", "短暂时间", s)
    s = re.sub(r"增加\s*\{[01]\}", "增加", s)
    s = re.sub(r"减少\s*\{[01]\}", "减少", s)
    s = re.sub(r"提高\s*\{[01]\}", "提高", s)
    s = re.sub(r"降低\s*\{[01]\}", "降低", s)
    s = re.sub(r"每\s*\{[01]\}\s*层", "每若干层", s)
    s = re.sub(r"\{[^}]*\}", "", s)
    s = re.sub(r"\s{2,}", " ", s).strip()
    return s


def fix_asset_desc(desc: str) -> str:
    s = re.sub(r"造成\s*\{0:0\}\s*", "造成一定", desc)
    s = re.sub(r"恢复\s*\{0:0\}\s*", "恢复一定", s)
    s = re.sub(r"\{[^}]*\}", "", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    cols = {r[1] for r in cur.execute("PRAGMA table_info(modifier_details)")}
    if "effect_text_zh_tpl" not in cols:
        cur.execute("ALTER TABLE modifier_details ADD COLUMN effect_text_zh_tpl TEXT")

    # 1. Fix assets.description_zh ({0:0} in 10 throwables/quick items)
    desc_rows = cur.execute(
        "SELECT asset_guid, description_zh FROM assets WHERE description_zh LIKE '%{%'"
    ).fetchall()
    for guid, desc in desc_rows:
        new_desc = fix_asset_desc(desc)
        cur.execute("UPDATE assets SET description_zh = ? WHERE asset_guid = ?", (new_desc, guid))
    print(f"Updated assets.description_zh: {len(desc_rows)} rows")

    # 2. Resolve modifier_details title_zh, effect_text_zh, effect_text_zh_tpl
    mod_rows = cur.execute(
        """
        SELECT asset_guid, title_zh, effect_text, effect_text_zh,
               roll_kind, roll_min, roll_max, roll_value, roll_unit
        FROM modifier_details
        """
    ).fetchall()

    mod_updated = 0
    tpl_saved = 0
    mod_title_map: dict[int, str] = {}
    for guid, tzh, et, etzh, rk, rmin, rmax, rval, runit in mod_rows:
        primary = format_roll_display(rk, rmin, rmax, rval, runit, et)
        sec1, sec2 = extract_secondary_values(et)

        new_tzh, _ = resolve_modifier_text(tzh, primary, sec1, sec2, keep_primary_tpl=False)
        new_etzh, tpl = resolve_modifier_text(etzh, primary, sec1, sec2, keep_primary_tpl=True)

        if new_tzh != tzh or new_etzh != etzh or tpl is not None:
            cur.execute(
                """
                UPDATE modifier_details
                SET title_zh = ?, effect_text_zh = ?, effect_text_zh_tpl = ?
                WHERE asset_guid = ?
                """,
                (new_tzh, new_etzh, tpl, guid),
            )
            mod_updated += 1
            if tpl:
                tpl_saved += 1

        # Prefer title_zh, fall back to effect_text_zh for assets.display_name_zh sync
        sync_name = (new_tzh or new_etzh or "").strip()
        if sync_name:
            mod_title_map[guid] = sync_name

    print(f"Updated modifier_details: {mod_updated} rows (saved {tpl_saved} dynamic templates)")

    # 3. Sync/clean assets.display_name_zh for EnchantmentDataAsset
    ench_rows = cur.execute(
        "SELECT asset_guid, display_name_zh FROM assets WHERE script_type = 'EnchantmentDataAsset'"
    ).fetchall()
    ench_synced = 0
    ench_cleaned = 0
    for guid, zh in ench_rows:
        if guid in mod_title_map:
            new_zh = mod_title_map[guid]
            if new_zh != zh:
                cur.execute("UPDATE assets SET display_name_zh = ? WHERE asset_guid = ?", (new_zh, guid))
                ench_synced += 1
        elif zh and "{" in zh:
            new_zh = clean_unindexed_zh(zh)
            cur.execute("UPDATE assets SET display_name_zh = ? WHERE asset_guid = ?", (new_zh, guid))
            ench_cleaned += 1

    print(f"EnchantmentDataAsset display_name_zh: synced={ench_synced}, cleaned_unindexed={ench_cleaned}")
    con.commit()

    # 4. Strict verification
    checks = [
        ("assets.display_name_zh", "SELECT count(*) FROM assets WHERE display_name_zh LIKE '%{%'"),
        ("assets.description_zh", "SELECT count(*) FROM assets WHERE description_zh LIKE '%{%'"),
        ("modifier_details.title_zh", "SELECT count(*) FROM modifier_details WHERE title_zh LIKE '%{%'"),
        ("modifier_details.effect_text_zh", "SELECT count(*) FROM modifier_details WHERE effect_text_zh LIKE '%{%'"),
    ]
    print("\n=== Verification (must all be 0) ===")
    for label, sql in checks:
        cnt = cur.execute(sql).fetchone()[0]
        print(f"  {label}: {cnt}")
    tpl_cnt = cur.execute("SELECT count(*) FROM modifier_details WHERE effect_text_zh_tpl IS NOT NULL").fetchone()[0]
    print(f"  modifier_details.effect_text_zh_tpl (dynamic templates): {tpl_cnt}")

    print("\n=== Samples after cleanup ===")
    for r in cur.execute(
        "SELECT asset_guid, title_zh, effect_text_zh, effect_text_zh_tpl FROM modifier_details WHERE effect_text_zh_tpl LIKE '%持续%' LIMIT 8"
    ):
        print(" ", r)
    con.close()


if __name__ == "__main__":
    main()
