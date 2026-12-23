<p align="center"><img src="./public/logo.png" width="220" height="220" alt="No Rest for the Wicked Save Editor"></p>

# No Rest for the Wicked — Save Editor

English | [简体中文](./README.zh-CN.md)

A local-first save editor and optional single-player live item spawner for *No Rest for the Wicked* (`《恶意不息》`).  
Forked from and built upon [suidpit/nrftw-save-editor](https://github.com/suidpit/nrftw-save-editor).

> [!CAUTION]
> All save parsing and editing run strictly locally in your browser/machine. Even with automatic backups, editing saves can corrupt data — always keep backups, and **do not join co-op sessions with edited characters without consent from other players**.

## Key Features

- **Offline `.cerimal` Save Editing**: Edit character level, XP, gold, attributes, appearance (import from another character save), and inventory (add/edit/delete items, durability, stacks, runes, enchantment rolls & exalt stacks).
- **Auto-Detected Local Saves & Safe Write-Back**: Automatically scans Steam saves under `%USERPROFILE%\AppData\LocalLow\Moon Studios\NoRestForTheWicked\DataStore`. Writing back automatically creates timestamped backups in `editor-backups/` (manual patch download is also supported).
- **Bilingual UI & Complete Catalog (2,502 items)**: Official Simplified Chinese & English names/descriptions, filled missing item icons, structured item stats cards, fixed level/rarity locks, plus previously missing **housing items (199), recipes (256), seeds (11), readables (10), and watering can (1)**.
- **Enchantment Pool Labels & Filtering**: Clear color-coded badges matching game pools (`Magical`, `Plagued`, `Tradeoff`, `Facet`, `Unique`, `Gem`, `Ring`, `Legacy`), clean resolved descriptions (no raw `{0}`/`{1}` placeholders), and an optional advanced all-enchantments mode.
- **Contextual Item Filtering**: Filter by category, weapon handling/type, armor slot & weight, rune type, consumable/material subtype, rarity, and unsaved edits across Inventory, Catalog, Add Item, and Live Give.
- **Optional Live Item Spawner (Single-Player Only)**: Send any item (including housing, recipes, equipment & enchantments) directly to your running game via the bundled MelonLoader bridge (`live-bridge/`). Automatically disabled in multiplayer.

## Quick Start

### Windows (One-Click)

Double-click [`start.bat`](./start.bat) (or run `./start.ps1`; supports `-Dev` and `-Rebuild`). It detects Node (`fnm` included), installs dependencies if needed, and opens `http://127.0.0.1:5173`.

### Manual (Cross-Platform)

```bash
npm install
npm run dev       # Development server (http://127.0.0.1:5173)
npm run build     # Production build -> dist/
npm start         # Preview built app locally
```

> Use `npm` (not `pnpm`) if the repository lives on an exFAT drive. Precompiled WASM files are included under `src/wasm-pkg/`.

### Optional: Live Item Spawner

1. Run [`live-bridge/install-live-bridge.bat`](./live-bridge/install-live-bridge.bat) to install MelonLoader (`v0.7.5`) and `NRFTWLiveBridge.dll` into your game folder.
2. Launch the game and enter a **single-player** world.
3. Open **Live Give** in the editor — status auto-connects every 2 seconds.
4. To remove: run `live-bridge/uninstall.ps1` (add `-RemoveMelonLoader` to also remove MelonLoader).

## Tech Stack & Maintenance

- **Frontend**: Svelte 5, TypeScript, Vite, SQLite WASM (`@sqlite.org/sqlite-wasm`)
- **Save Engine**: Rust WASM (`wasm/` → prebuilt `src/wasm-pkg/`)
- **Live Bridge**: C# / MelonLoader (`live-bridge/`)
- **Data Scripts** (`scripts/`):
  - `extract_zh_and_icons.py` — extract official Simplified Chinese text & icons from local game bundles
  - `enrich_item_stats.py` — extract structured item stats
  - `fix_enchantment_placeholders.py` — resolve `{0}`/`{1}`/`{0:0}` placeholders while preserving dynamic templates
  - `extract_enchant_tiers.py` — tag all 630 enchantments with their game pool (`enchant_tier`)
- **Docs**: [`docs/cerimal_binary.md`](./docs/cerimal_binary.md), [`docs/enchantments.md`](./docs/enchantments.md)

## Credits

Original research, `.cerimal` parser/mutator, and base web editor by **[suidpit](https://github.com/suidpit/nrftw-save-editor)**. Upstream currently does not specify a license; this repository is maintained as a public GitHub fork preserving full commit history and attribution.
