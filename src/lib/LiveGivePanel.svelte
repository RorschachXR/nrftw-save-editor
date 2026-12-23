<script lang="ts">
    import { createEventDispatcher, onMount } from "svelte";
    import {
        catalogLoaded,
        getAssetByGuid,
        getLocalizedAssetName,
        getLocalizedModifierTitle,
        loadCatalog,
        searchCatalog,
        type AssetDetail,
        type CatalogRow,
        type CompatibleEnchantmentRow,
    } from "./catalog";
    import {
        getAssetPlaceholderIcon,
        getAssetTypeLabel,
        getRarityLabel,
        isEquipmentAssetType,
        isInventoryAssetType,
        isStackableAssetType,
        RARITY_COLORS,
        RARITY_NAMES,
    } from "./inventory-assets";
    import {
        liveStatus,
        refreshLiveStatus,
        sendGiveItem,
        startLiveStatusPolling,
    } from "./live-bridge";
    import { isKnownUniqueItem } from "./unique-items";
    import {
        ARMOR_WEIGHT_FILTERS,
        SUB_FILTERS,
        getChipLabel,
        matchesItemSubFilter,
        type ItemCategory,
    } from "./item-filters";
    import { locale, t, toggleLocale, type MessageKey } from "./i18n";
    import EnchantmentPicker from "./EnchantmentPicker.svelte";
    import ItemStatsCard from "./ItemStatsCard.svelte";
    import Icons from "./Icons.svelte";

    export let standalone = false;

    const dispatch = createEventDispatcher<{ back: void }>();

    type LiveCategory = Exclude<ItemCategory, "equipped" | "enchantment">;

    const CATEGORY_CHIPS: Array<{ id: LiveCategory; labelKey: MessageKey }> = [
        { id: "all", labelKey: "filterAll" },
        { id: "weapon", labelKey: "filterWeapon" },
        { id: "armor", labelKey: "filterArmor" },
        { id: "ring", labelKey: "filterRing" },
        { id: "house", labelKey: "filterHouse" },
        { id: "recipe", labelKey: "filterRecipe" },
        { id: "rune", labelKey: "filterRune" },
        { id: "gem", labelKey: "filterGem" },
        { id: "consumable", labelKey: "filterConsumable" },
        { id: "material", labelKey: "filterMaterial" },
    ];

    const QUICK_QTYS = [1, 5, 10, 50, 99];

    interface SendHistoryItem {
        id: number;
        guid: string;
        name: string;
        icon: string | null;
        scriptType: string | null;
        level: number;
        rarity: number;
        stackCount: number;
        enchantmentGuids: string[];
        droppedAsBag: boolean;
        time: string;
    }

    let query = "";
    let activeCategory: LiveCategory = "all";
    let activeSubFilter = "all";
    let activeArmorWeight = "all";
    let rarityFilter = -1;
    let totalMatched = 0;
    let allResults: CatalogRow[] = [];
    let catalogReady = false;
    let catalogLoading = false;

    let selected: AssetDetail | null = null;
    let level = 1;
    let rarity = 0;
    let stackCount = 1;
    let durability = 100;
    let enchantments: Array<{ guid: string; name: string }> = [];
    let showEnchantPicker = false;

    let sending = false;
    let toast: { kind: "success" | "error"; text: string } | null = null;
    let toastTimer: ReturnType<typeof setTimeout> | null = null;
    let history: SendHistoryItem[] = [];
    let nextHistId = 1;
    let debounceTimer: ReturnType<typeof setTimeout>;

    onMount(() => {
        const stopPolling = startLiveStatusPolling(2000);
        void ensureCatalog();
        return stopPolling;
    });

    async function ensureCatalog() {
        if ($catalogLoaded) {
            catalogReady = true;
            runSearch();
            return;
        }
        catalogLoading = true;
        try {
            await loadCatalog();
            catalogReady = true;
            runSearch();
        } finally {
            catalogLoading = false;
        }
    }

    $: activeSubOptions = SUB_FILTERS[activeCategory] ?? [];
    $: hasActiveFilters =
        query.trim() !== "" ||
        activeCategory !== "all" ||
        activeSubFilter !== "all" ||
        activeArmorWeight !== "all" ||
        rarityFilter !== -1;

    function runSearch() {
        if (!catalogReady) return;
        const rows = searchCatalog(query.trim(), 2500);
        const matched = rows.filter((r) => {
            if (!isInventoryAssetType(r.scriptType)) return false;
            if (rarityFilter !== -1 && r.defaultRarity !== rarityFilter) return false;
            return matchesItemSubFilter(
                { scriptType: r.scriptType, subtype: r.subtype, handling: r.handling },
                activeCategory,
                activeSubFilter,
                activeArmorWeight,
            );
        });
        totalMatched = matched.length;
        allResults = matched.slice(0, 300);
    }

    function onQueryInput() {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(runSearch, 160);
    }

    function selectCategory(cat: LiveCategory) {
        activeCategory = cat;
        activeSubFilter = "all";
        activeArmorWeight = "all";
        runSearch();
    }

    function resetFilters() {
        query = "";
        activeCategory = "all";
        activeSubFilter = "all";
        activeArmorWeight = "all";
        rarityFilter = -1;
        runSearch();
    }

    function pickItem(row: CatalogRow) {
        const detail = getAssetByGuid(row.guid);
        if (!detail) return;
        selected = detail;
        level = detail.defaultLevel ?? 1;
        rarity = detail.defaultRarity ?? 0;
        stackCount = 1;
        durability = 100;
        enchantments = [];
        showEnchantPicker = false;
    }

    $: isEquipment = isEquipmentAssetType(selected?.scriptType);
    $: isStackable = isStackableAssetType(selected?.scriptType);
    $: isRing = selected?.scriptType === "RingsDataAsset";
    $: isUnique = selected ? isKnownUniqueItem(selected.guid) : false;
    $: levelLocked = Boolean(selected?.levelLocked);
    $: rarityLocked = Boolean(selected?.rarityLocked) || isRing || isUnique;
    $: canAddEnchants = isEquipment && !isRing && !isUnique;
    $: availableRarityIndexes = rarityLocked ? [rarity] : [0, 1, 2];

    function showToast(kind: "success" | "error", text: string) {
        if (toastTimer) clearTimeout(toastTimer);
        toast = { kind, text };
        toastTimer = setTimeout(() => (toast = null), 4200);
    }

    function onAddEnchant(row: CompatibleEnchantmentRow) {
        if (enchantments.some((e) => e.guid === row.guid)) return;
        enchantments = [...enchantments, { guid: row.guid, name: getLocalizedModifierTitle(row, $locale) }];
        if (!rarityLocked) {
            rarity = Math.max(rarity, enchantments.length <= 3 ? 1 : 2);
        }
        showEnchantPicker = false;
    }

    function removeEnchant(idx: number) {
        enchantments = enchantments.filter((_, i) => i !== idx);
    }

    async function handleSend() {
        if (!selected || sending) return;
        sending = true;
        const item = selected;
        const count = isStackable ? Math.max(1, Math.floor(stackCount || 1)) : 1;
        const res = await sendGiveItem({
            assetGuid: item.guid,
            level: Math.max(1, Math.floor(level || 1)),
            rarity,
            stackCount: count,
            durability: isEquipment ? durability : -1,
            enchantmentGuids: enchantments.map((e) => e.guid),
        });
        sending = false;

        const name = getLocalizedAssetName(item, $locale);
        if (res.ok) {
            const extra = res.droppedAsBag ? $t("liveDroppedBag") : "";
            showToast("success", $t("liveSendOk", { name, count }) + extra);
            history = [
                {
                    id: nextHistId++,
                    guid: item.guid,
                    name,
                    icon: item.icon,
                    scriptType: item.scriptType,
                    level,
                    rarity,
                    stackCount: count,
                    enchantmentGuids: enchantments.map((e) => e.guid),
                    droppedAsBag: Boolean(res.droppedAsBag),
                    time: new Date().toLocaleTimeString($locale === "zh" ? "zh-CN" : "en-US", {
                        hour: "2-digit",
                        minute: "2-digit",
                        second: "2-digit",
                    }),
                },
                ...history.slice(0, 14),
            ];
        } else {
            showToast("error", $t("liveSendFail", { err: res.message || "unknown" }));
        }
    }

    async function resend(entry: SendHistoryItem) {
        if (sending) return;
        sending = true;
        const res = await sendGiveItem({
            assetGuid: entry.guid,
            level: entry.level,
            rarity: entry.rarity,
            stackCount: entry.stackCount,
            durability: isEquipmentAssetType(entry.scriptType) ? 100 : -1,
            enchantmentGuids: entry.enchantmentGuids,
        });
        sending = false;
        if (res.ok) {
            showToast(
                "success",
                $t("liveSendOk", { name: entry.name, count: entry.stackCount }) +
                    (res.droppedAsBag ? $t("liveDroppedBag") : ""),
            );
        } else {
            showToast("error", $t("liveSendFail", { err: res.message || "unknown" }));
        }
    }

    function onKeydown(e: KeyboardEvent) {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && selected && $liveStatus.canGiveItem) {
            e.preventDefault();
            void handleSend();
        }
    }

    $: statusKind = !$liveStatus.connected
        ? "offline"
        : $liveStatus.isMultiplayer
            ? "danger"
            : $liveStatus.canGiveItem
                ? "ready"
                : "waiting";

    $: statusText = !$liveStatus.connected
        ? $t("liveOffline")
        : $liveStatus.isMultiplayer
            ? $t("liveConnectedMp")
            : $liveStatus.canGiveItem
                ? $t("liveConnectedReady")
                : $t("liveConnectedMenu");
</script>

<svelte:window on:keydown={onKeydown} />

<div class="live-root" class:standalone>
    {#if standalone}
        <header class="standalone-header">
            <button class="ghost-btn" on:click={() => dispatch("back")}>
                <Icons name="arrow-left" size={14} />
                <span>{$t("liveBack")}</span>
            </button>
            <h1 class="standalone-title">
                <Icons name="zap" size={18} />
                <span>{$t("liveTitle")}</span>
            </h1>
            <button class="ghost-btn" on:click={toggleLocale}>
                <Icons name="globe" size={14} />
                <span>{$t("langSwitch")}</span>
            </button>
        </header>
    {/if}

    <!-- Live Status Banner -->
    <div class="status-banner status-{statusKind}" role="status" aria-live="polite">
        <div class="status-left">
            <span class="status-dot"></span>
            <div class="status-copy">
                <span class="status-title">{statusText}</span>
                {#if !$liveStatus.connected}
                    <span class="status-help">{$t("liveOfflineHelp")}</span>
                {:else if $liveStatus.gameVersion}
                    <span class="status-help tabular">
                        v{$liveStatus.gameVersion}
                        {#if $liveStatus.playerEntityId}· Hero {$liveStatus.playerEntityId}{/if}
                        · {$t("liveAutoConnectHint")}
                    </span>
                {/if}
            </div>
        </div>
        <button class="ghost-btn small" on:click={() => refreshLiveStatus()}>
            <Icons name="refresh" size={13} />
            <span>{$t("liveRefreshStatus")}</span>
        </button>
    </div>

    <div class="live-body">
        <!-- Left: Full Bilingual Item Browser -->
        <section class="browser-pane">
            <div class="search-row">
                <div class="search-box">
                    <Icons name="search" size={15} className="search-ico" />
                    <input
                        class="search-input"
                        type="text"
                        bind:value={query}
                        on:input={onQueryInput}
                        placeholder={$t("liveSearchPlaceholder")}
                    />
                    {#if query}
                        <button class="search-clear" on:click={() => { query = ""; runSearch(); }}>
                            <Icons name="close" size={13} />
                        </button>
                    {/if}
                </div>
                <select
                    class="rarity-select"
                    bind:value={rarityFilter}
                    on:change={runSearch}
                    aria-label={$t("rarityLabel")}
                >
                    <option value={-1}>{$t("rarityAll")}</option>
                    <option value={0}>{getRarityLabel(0, $locale)}</option>
                    <option value={1}>{getRarityLabel(1, $locale)}</option>
                    <option value={2}>{getRarityLabel(2, $locale)}</option>
                    <option value={3}>{getRarityLabel(3, $locale)}</option>
                </select>
            </div>

            <div class="chip-row">
                {#each CATEGORY_CHIPS as chip (chip.id)}
                    <button
                        class="filter-chip"
                        class:active={activeCategory === chip.id}
                        on:click={() => selectCategory(chip.id)}
                    >
                        {$t(chip.labelKey)}
                    </button>
                {/each}
                {#if hasActiveFilters}
                    <button class="clear-chip" on:click={resetFilters}>
                        <Icons name="close" size={11} />
                        <span>{$t("clearFilters")}</span>
                    </button>
                {/if}
                <span class="match-count tabular">
                    {$t("showingCount", { shown: allResults.length, total: totalMatched })}
                </span>
            </div>

            {#if activeSubOptions.length > 0}
                <div class="sub-chip-row">
                    {#each activeSubOptions as opt (opt.id)}
                        <button
                            class="sub-chip"
                            class:active={activeSubFilter === opt.id}
                            on:click={() => { activeSubFilter = opt.id; runSearch(); }}
                        >
                            {getChipLabel(opt, $locale)}
                        </button>
                    {/each}
                    {#if activeCategory === "armor"}
                        <span class="sub-sep" aria-hidden="true">|</span>
                        {#each ARMOR_WEIGHT_FILTERS as opt (opt.id)}
                            <button
                                class="sub-chip"
                                class:active={activeArmorWeight === opt.id}
                                on:click={() => { activeArmorWeight = opt.id; runSearch(); }}
                            >
                                {getChipLabel(opt, $locale)}
                            </button>
                        {/each}
                    {/if}
                </div>
            {/if}

            <div class="item-list">
                {#if catalogLoading}
                    <div class="list-empty">{$t("catalogLoading")}</div>
                {:else if allResults.length === 0}
                    <div class="list-empty">{$t("catalogNoResults")}</div>
                {:else}
                    {#each allResults as row (row.guid)}
                        {@const rc = RARITY_COLORS[RARITY_NAMES[row.defaultRarity] ?? "white"]}
                        <button
                            class="item-row"
                            class:selected={selected?.guid === row.guid}
                            style="--rc: {rc}"
                            on:click={() => pickItem(row)}
                        >
                            <div class="row-icon">
                                {#if row.icon}
                                    <img src={row.icon} alt="" loading="lazy" />
                                {:else}
                                    <Icons name={getAssetPlaceholderIcon(row.scriptType)} size={22} />
                                {/if}
                            </div>
                            <div class="row-info">
                                <span class="row-name">{getLocalizedAssetName(row, $locale)}</span>
                                <span class="row-sub">
                                    {getAssetTypeLabel(row.scriptType, $locale)}
                                    {#if row.defaultLevel > 1}· Lv.{row.defaultLevel}{/if}
                                    {#if $locale === "zh" && row.displayName}· {row.displayName}{/if}
                                </span>
                            </div>
                            <span class="row-rarity" style="color: {rc}">
                                {getRarityLabel(row.defaultRarity, $locale)}
                            </span>
                        </button>
                    {/each}
                {/if}
            </div>
        </section>

        <!-- Right: Send Config & Session History -->
        <aside class="config-pane">
            <div class="config-card">
                {#if !selected}
                    <div class="config-empty">
                        <Icons name="zap" size={28} />
                        <p>{$t("liveSelectedEmpty")}</p>
                    </div>
                {:else}
                    {@const selColor = RARITY_COLORS[RARITY_NAMES[rarity] ?? "white"]}
                    <div class="sel-header">
                        <div class="sel-icon" style="border-color: {selColor}66">
                            {#if selected.icon}
                                <img src={selected.icon} alt={selected.displayName} />
                            {:else}
                                <Icons name={getAssetPlaceholderIcon(selected.scriptType)} size={32} />
                            {/if}
                        </div>
                        <div class="sel-meta">
                            <h2 class="sel-name" style="color: {selColor}">
                                {getLocalizedAssetName(selected, $locale)}
                            </h2>
                            <div class="sel-sub">
                                {getAssetTypeLabel(selected.scriptType, $locale)}
                                {#if $locale === "zh" && selected.displayName} · {selected.displayName}{/if}
                            </div>
                            <code class="sel-guid tabular">{selected.guid}</code>
                        </div>
                    </div>

                    {#if selected.descriptionZh}
                        <p class="sel-desc">{selected.descriptionZh}</p>
                    {/if}

                    {#if selected.stats}
                        <ItemStatsCard asset={selected} compact />
                    {/if}

                    <div class="form-grid">
                        <div class="form-field">
                            <label for="live-lv">
                                {$t("levelLabel")}
                                {#if levelLocked}
                                    <span class="fixed-badge"><Icons name="lock" size={10} />{$t("fixedBadge")}</span>
                                {/if}
                            </label>
                            <input
                                id="live-lv"
                                type="number"
                                min="1"
                                max="30"
                                bind:value={level}
                                disabled={levelLocked}
                                class="ctrl tabular"
                            />
                        </div>

                        <div class="form-field">
                            <label for="live-rarity">
                                {$t("rarityLabel")}
                                {#if rarityLocked}
                                    <span class="fixed-badge"><Icons name="lock" size={10} />{$t("fixedBadge")}</span>
                                {/if}
                            </label>
                            <select
                                id="live-rarity"
                                bind:value={rarity}
                                disabled={rarityLocked}
                                class="ctrl"
                            >
                                {#each availableRarityIndexes as idx}
                                    <option value={idx}>{getRarityLabel(idx, $locale)}</option>
                                {/each}
                            </select>
                        </div>

                        {#if isStackable}
                            <div class="form-field full">
                                <label for="live-qty">{$t("liveQtyLabel")}</label>
                                <div class="qty-row">
                                    <input
                                        id="live-qty"
                                        type="number"
                                        min="1"
                                        max="999"
                                        bind:value={stackCount}
                                        class="ctrl tabular"
                                    />
                                    <div class="qty-chips">
                                        {#each QUICK_QTYS as q}
                                            <button
                                                type="button"
                                                class="qty-chip tabular"
                                                class:active={stackCount === q}
                                                on:click={() => (stackCount = q)}
                                            >
                                                ×{q}
                                            </button>
                                        {/each}
                                    </div>
                                </div>
                            </div>
                        {/if}

                        {#if isEquipment}
                            <div class="form-field full">
                                <label for="live-dur">{$t("liveDurabilityLabel")}</label>
                                <input
                                    id="live-dur"
                                    type="number"
                                    min="1"
                                    max="999"
                                    bind:value={durability}
                                    class="ctrl tabular"
                                />
                            </div>
                        {/if}
                    </div>

                    {#if canAddEnchants}
                        <div class="enchant-box">
                            <div class="enchant-head">
                                <span>{$t("liveEnchantsLabel")}</span>
                                <button
                                    class="ghost-btn small"
                                    on:click={() => (showEnchantPicker = true)}
                                >
                                    <Icons name="plus" size={12} />
                                    <span>{$t("addEnchantment")}</span>
                                </button>
                            </div>
                            {#if enchantments.length > 0}
                                <div class="enchant-chips">
                                    {#each enchantments as ench, i (ench.guid)}
                                        <span class="enchant-chip">
                                            <span>{ench.name}</span>
                                            <button on:click={() => removeEnchant(i)} aria-label={$t("remove")}>
                                                <Icons name="close" size={11} />
                                            </button>
                                        </span>
                                    {/each}
                                </div>
                            {/if}
                        </div>
                    {/if}

                    <button
                        class="send-btn"
                        disabled={!$liveStatus.canGiveItem || sending}
                        on:click={handleSend}
                    >
                        <Icons name="zap" size={16} />
                        <span>{sending ? $t("liveSending") : $t("liveSendBtn")}</span>
                    </button>
                    <div class="shortcut-hint">{$t("liveShortcutHint")}</div>
                {/if}
            </div>

            <div class="history-card">
                <h3 class="history-title">{$t("liveHistoryTitle")}</h3>
                {#if history.length === 0}
                    <div class="history-empty">{$t("liveHistoryEmpty")}</div>
                {:else}
                    <div class="history-list">
                        {#each history as h (h.id)}
                            <div class="history-row">
                                <div class="h-icon">
                                    {#if h.icon}
                                        <img src={h.icon} alt="" />
                                    {:else}
                                        <Icons name={getAssetPlaceholderIcon(h.scriptType)} size={16} />
                                    {/if}
                                </div>
                                <div class="h-body">
                                    <span class="h-name">{h.name} ×{h.stackCount}</span>
                                    <span class="h-meta tabular">{h.time}{h.droppedAsBag ? " · 地面" : ""}</span>
                                </div>
                                <button
                                    class="ghost-btn small"
                                    disabled={!$liveStatus.canGiveItem || sending}
                                    on:click={() => resend(h)}
                                >
                                    {$t("liveSendAgain")}
                                </button>
                            </div>
                        {/each}
                    </div>
                {/if}
            </div>
        </aside>
    </div>

    {#if toast}
        <div class="live-toast {toast.kind}" role="status" aria-live="polite">
            <Icons name={toast.kind === "success" ? "check" : "alert"} size={15} />
            <span>{toast.text}</span>
        </div>
    {/if}
</div>

{#if showEnchantPicker && selected}
    <EnchantmentPicker
        assetGuid={selected.guid}
        excludeGuids={enchantments.map((e) => e.guid)}
        on:select={(e) => onAddEnchant(e.detail)}
        on:close={() => (showEnchantPicker = false)}
    />
{/if}

<style>
    .live-root {
        height: 100%;
        display: flex;
        flex-direction: column;
        overflow: hidden;
        background: var(--bg-base);
    }

    .standalone-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        height: 52px;
        padding: 0 16px;
        background: var(--bg-panel);
        border-bottom: 1px solid var(--border-color);
        flex-shrink: 0;
    }

    .standalone-title {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        margin: 0;
        font-family: var(--font-serif);
        font-size: 1.05em;
        color: var(--accent-gold);
    }

    .status-banner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 10px 18px;
        border-bottom: 1px solid var(--border-subtle);
        flex-shrink: 0;
    }

    .status-ready {
        background: rgba(24, 48, 36, 0.72);
        border-bottom-color: rgba(78, 184, 130, 0.4);
    }
    .status-waiting {
        background: rgba(54, 40, 18, 0.72);
        border-bottom-color: rgba(214, 170, 85, 0.4);
    }
    .status-danger {
        background: rgba(54, 22, 20, 0.78);
        border-bottom-color: rgba(224, 98, 91, 0.45);
    }
    .status-offline {
        background: var(--bg-panel);
    }

    .status-left {
        display: flex;
        align-items: center;
        gap: 10px;
        min-width: 0;
    }

    .status-dot {
        width: 9px;
        height: 9px;
        border-radius: 50%;
        flex-shrink: 0;
        background: var(--text-muted);
    }
    .status-ready .status-dot {
        background: var(--accent-success);
        box-shadow: 0 0 8px var(--accent-success);
    }
    .status-waiting .status-dot {
        background: var(--accent-gold);
    }
    .status-danger .status-dot {
        background: var(--accent-danger);
    }

    .status-copy {
        display: flex;
        flex-direction: column;
        gap: 2px;
        min-width: 0;
    }
    .status-title {
        font-size: 0.86em;
        font-weight: 600;
        color: var(--text-primary);
    }
    .status-help {
        font-size: 0.76em;
        color: var(--text-secondary);
    }

    .live-body {
        flex: 1;
        display: grid;
        grid-template-columns: minmax(0, 1.35fr) minmax(320px, 0.9fr);
        gap: 0;
        overflow: hidden;
    }

    @media (max-width: 900px) {
        .live-body {
            grid-template-columns: 1fr;
            overflow-y: auto;
        }
    }

    .browser-pane {
        display: flex;
        flex-direction: column;
        gap: 10px;
        padding: 14px 16px;
        border-right: 1px solid var(--border-color);
        overflow: hidden;
    }

    .search-box {
        position: relative;
        display: flex;
        align-items: center;
    }
    .search-box :global(.search-ico) {
        position: absolute;
        left: 10px;
        color: var(--text-muted);
        pointer-events: none;
    }
    .search-input {
        width: 100%;
        padding: 8px 30px 8px 32px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-panel);
        color: var(--text-primary);
        font-size: 0.86em;
    }
    .search-input:focus {
        border-color: var(--accent-gold);
        outline: none;
    }
    .search-clear {
        position: absolute;
        right: 8px;
        background: none;
        border: none;
        color: var(--text-muted);
        padding: 2px;
    }

    .search-row {
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .search-row .search-box {
        flex: 1;
    }
    .rarity-select {
        padding: 7px 9px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-panel);
        color: var(--text-primary);
        font-size: 0.8em;
        flex-shrink: 0;
    }
    .chip-row {
        display: flex;
        align-items: center;
        gap: 6px;
        flex-wrap: wrap;
    }
    .filter-chip,
    .clear-chip {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.76em;
        border: 1px solid var(--border-subtle);
        background: var(--bg-card);
        color: var(--text-secondary);
    }
    .filter-chip.active {
        background: var(--accent-gold-dim);
        border-color: var(--accent-gold);
        color: var(--accent-gold);
    }
    .clear-chip {
        border-style: dashed;
        color: var(--text-muted);
    }
    .match-count {
        margin-left: auto;
        font-family: var(--font-mono);
        font-size: 0.72em;
        color: var(--text-muted);
    }
    .sub-chip-row {
        display: flex;
        align-items: center;
        gap: 5px;
        flex-wrap: wrap;
    }
    .sub-chip {
        padding: 2px 8px;
        font-size: 0.72em;
        border-radius: 4px;
        border: 1px solid var(--border-subtle);
        background: var(--bg-panel);
        color: var(--text-muted);
    }
    .sub-chip.active {
        color: var(--accent-gold);
        border-color: var(--accent-gold);
        background: var(--accent-gold-dim);
    }
    .sub-sep {
        color: var(--border-color);
        font-size: 0.75em;
        margin: 0 2px;
    }

    .item-list {
        flex: 1;
        overflow-y: auto;
        display: flex;
        flex-direction: column;
        gap: 5px;
        padding-right: 4px;
    }

    .list-empty {
        padding: 32px;
        text-align: center;
        color: var(--text-secondary);
        font-size: 0.86em;
    }

    .item-row {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 7px 10px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-subtle);
        background: var(--bg-panel);
        text-align: left;
        transition: border-color 0.12s, background 0.12s;
    }
    .item-row:hover {
        background: var(--bg-card);
        border-color: var(--border-strong);
    }
    .item-row.selected {
        background: var(--accent-gold-dim);
        border-color: var(--accent-gold);
    }

    .row-icon {
        width: 36px;
        height: 36px;
        border-radius: var(--radius-sm);
        background: var(--bg-card);
        border: 1px solid color-mix(in srgb, var(--rc) 40%, var(--border-subtle));
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        color: var(--text-muted);
    }
    .row-icon img {
        width: 30px;
        height: 30px;
        object-fit: contain;
    }

    .row-info {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 1px;
    }
    .row-name {
        font-size: 0.86em;
        font-weight: 500;
        color: var(--text-primary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .row-sub {
        font-size: 0.74em;
        color: var(--text-secondary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .row-rarity {
        font-size: 0.72em;
        white-space: nowrap;
        flex-shrink: 0;
    }

    .config-pane {
        padding: 14px 16px;
        overflow-y: auto;
        display: flex;
        flex-direction: column;
        gap: 14px;
        background: var(--bg-panel);
    }

    .config-card,
    .history-card {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-md);
        padding: 14px;
        display: flex;
        flex-direction: column;
        gap: 12px;
    }

    .config-empty {
        padding: 36px 16px;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 8px;
        color: var(--text-muted);
        font-size: 0.86em;
    }

    .sel-header {
        display: flex;
        align-items: center;
        gap: 12px;
    }
    .sel-icon {
        width: 60px;
        height: 60px;
        border-radius: var(--radius-sm);
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        color: var(--text-muted);
    }
    .sel-icon img {
        width: 52px;
        height: 52px;
        object-fit: contain;
    }
    .sel-meta {
        min-width: 0;
        flex: 1;
    }
    .sel-name {
        margin: 0;
        font-family: var(--font-serif);
        font-size: 1.08em;
    }
    .sel-sub {
        font-size: 0.78em;
        color: var(--text-secondary);
        margin-top: 2px;
    }
    .sel-guid {
        display: inline-block;
        margin-top: 4px;
        font-family: var(--font-mono);
        font-size: 0.7em;
        color: var(--text-muted);
    }
    .sel-desc {
        margin: 0;
        padding: 8px 10px;
        font-size: 0.8em;
        line-height: 1.5;
        color: var(--text-primary);
        background: var(--bg-panel);
        border-left: 2px solid var(--accent-gold);
        border-radius: 4px;
    }

    .form-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 10px;
    }
    .form-field {
        display: flex;
        flex-direction: column;
        gap: 5px;
    }
    .form-field.full {
        grid-column: 1 / -1;
    }
    .form-field label {
        font-size: 0.78em;
        color: var(--text-secondary);
        display: inline-flex;
        align-items: center;
        gap: 6px;
    }
    .fixed-badge {
        display: inline-flex;
        align-items: center;
        gap: 2px;
        font-size: 0.86em;
        padding: 0 6px;
        border-radius: 999px;
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
        color: var(--text-muted);
    }
    .ctrl {
        padding: 7px 9px;
        font-size: 0.84em;
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
    }
    .ctrl:disabled {
        opacity: 0.6;
        cursor: not-allowed;
    }

    .qty-row {
        display: flex;
        gap: 8px;
        align-items: center;
        flex-wrap: wrap;
    }
    .qty-row .ctrl {
        width: 84px;
    }
    .qty-chips {
        display: flex;
        gap: 5px;
        flex-wrap: wrap;
    }
    .qty-chip {
        padding: 5px 9px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-panel);
        font-size: 0.78em;
        color: var(--text-secondary);
    }
    .qty-chip.active {
        border-color: var(--accent-gold);
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
    }

    .enchant-box {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding-top: 6px;
        border-top: 1px solid var(--border-subtle);
    }
    .enchant-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 0.78em;
        color: var(--text-secondary);
    }
    .enchant-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
    }
    .enchant-chip {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 8px;
        border-radius: 999px;
        font-size: 0.76em;
        background: var(--bg-panel);
        border: 1px solid var(--border-color);
        color: var(--text-primary);
    }
    .enchant-chip button {
        background: none;
        border: none;
        padding: 0;
        color: var(--text-muted);
        display: flex;
    }

    .send-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        width: 100%;
        padding: 11px 16px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--accent-gold);
        background: var(--accent-gold);
        color: #16110d;
        font-size: 0.92em;
        font-weight: 700;
        transition: background 0.15s;
    }
    .send-btn:hover:not(:disabled) {
        background: var(--accent-gold-hover);
    }
    .send-btn:disabled {
        opacity: 0.48;
        cursor: not-allowed;
    }

    .shortcut-hint {
        text-align: center;
        font-size: 0.72em;
        color: var(--text-muted);
        margin-top: -6px;
    }

    .history-title {
        margin: 0;
        font-size: 0.82em;
        font-weight: 600;
        color: var(--accent-gold);
    }
    .history-empty {
        font-size: 0.8em;
        color: var(--text-muted);
        text-align: center;
        padding: 10px;
    }
    .history-list {
        display: flex;
        flex-direction: column;
        gap: 6px;
        max-height: 220px;
        overflow-y: auto;
    }
    .history-row {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 6px 8px;
        border-radius: var(--radius-sm);
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
    }
    .h-icon {
        width: 24px;
        height: 24px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: var(--text-muted);
        flex-shrink: 0;
    }
    .h-icon img {
        width: 22px;
        height: 22px;
        object-fit: contain;
    }
    .h-body {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
    }
    .h-name {
        font-size: 0.8em;
        color: var(--text-primary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .h-meta {
        font-size: 0.7em;
        color: var(--text-muted);
    }

    .ghost-btn {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 6px 11px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-secondary);
        font-size: 0.8em;
        white-space: nowrap;
    }
    .ghost-btn.small {
        padding: 4px 8px;
        font-size: 0.74em;
    }
    .ghost-btn:hover:not(:disabled) {
        color: var(--text-primary);
        border-color: var(--accent-gold);
    }

    .live-toast {
        position: fixed;
        bottom: 22px;
        left: 50%;
        transform: translateX(-50%);
        z-index: 960;
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 10px 16px;
        border-radius: var(--radius-sm);
        font-size: 0.84em;
        box-shadow: var(--shadow-lg);
    }
    .live-toast.success {
        background: #17271e;
        border: 1px solid rgba(78, 184, 130, 0.55);
        color: #c8f2dc;
    }
    .live-toast.error {
        background: #2b1716;
        border: 1px solid rgba(224, 98, 91, 0.55);
        color: #ffd0cd;
    }
</style>
