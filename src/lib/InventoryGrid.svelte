<script lang="ts">
    import { tick } from "svelte";
    import {
        catalogLoaded,
        getAssetByGuid,
        getLocalizedAssetName,
        getLocalizedModifierEffect,
        getLocalizedModifierTitle,
        getModifierDetailByGuid,
    } from "./catalog";
    import {
        getAssetPlaceholderIcon,
        getAssetTypeLabel,
        getRarityLabel,
        isEquipmentAssetType,
        isStackableAssetType,
        RARITY_COLORS,
        RARITY_NAMES,
    } from "./inventory-assets";
    import { computeRolledValue, formatRollText } from "./quality";
    import {
        ARMOR_WEIGHT_FILTERS,
        SUB_FILTERS,
        getChipLabel,
        matchesItemCategory,
        matchesItemSubFilter,
        type ItemCategory,
    } from "./item-filters";
    import { getSlotLabel, locale, t, type MessageKey } from "./i18n";
    import type { EnchantmentEntry, InventoryViewItem, ItemEditorDraft, PendingItemChanges } from "./types";
    import {
        deleteItemChange,
        getInventorySnapshot,
        parseInventoryIndex,
        pendingItems,
        stageItemChange,
        type DocMeta,
        type InventorySnapshotItem,
    } from "./bridge";
    import ItemEditor from "./ItemEditor.svelte";
    import Icons from "./Icons.svelte";

    export let docs: DocMeta[];

    type FilterCategory = Exclude<ItemCategory, "enchantment">;
    type SortMode = "default" | "rarity" | "level" | "name";

    const CATEGORY_CHIPS: Array<{ id: FilterCategory; labelKey: MessageKey }> = [
        { id: "all", labelKey: "filterAll" },
        { id: "equipped", labelKey: "filterEquipped" },
        { id: "weapon", labelKey: "filterWeapon" },
        { id: "armor", labelKey: "filterArmor" },
        { id: "ring", labelKey: "filterRing" },
        { id: "rune", labelKey: "filterRune" },
        { id: "gem", labelKey: "filterGem" },
        { id: "consumable", labelKey: "filterConsumable" },
        { id: "material", labelKey: "filterMaterial" },
        { id: "house", labelKey: "filterHouse" },
        { id: "recipe", labelKey: "filterRecipe" },
    ];

    let baseSnapshotItems: InventorySnapshotItem[] = [];
    let baseItems: InventoryViewItem[] = [];
    let displayedItems: InventoryViewItem[] = [];
    let loading = true;
    let lastLoadedDocIndex: number | undefined;
    const TOOLTIP_GAP = 14;
    const VIEWPORT_MARGIN = 10;

    let searchQuery = "";
    let activeCategory: FilterCategory = "all";
    let activeSubFilter = "all";
    let activeArmorWeight = "all";
    let pendingOnly = false;
    let rarityFilter = -1;
    let sortMode: SortMode = "default";

    let tooltip: { item: InventoryViewItem; x: number; y: number } | null = null;
    let tooltipElement: HTMLDivElement | null = null;
    let editingItem: ItemEditorDraft | null = null;
    let editorMode: "edit" | "create" = "edit";
    let nextDraftId = 1;

    $: contentDoc = docs.find(
        (d) => d.rootType === "Quantum.CharacterContents",
    );

    $: if (
        contentDoc !== undefined &&
        contentDoc.index !== lastLoadedDocIndex
    ) {
        lastLoadedDocIndex = contentDoc.index;
        void loadInventory(contentDoc);
    }

    $: {
        $catalogLoaded;
        $locale;
        baseItems = contentDoc
            ? baseSnapshotItems.map((item) => toInventoryViewItem(contentDoc.index, item))
            : [];
    }
    $: displayedItems = mergeItems(baseItems, $pendingItems);
    $: pendingCount = displayedItems.filter((item) => isPending(item)).length;
    $: categoryCounts = Object.fromEntries(
        CATEGORY_CHIPS.map((c) => [
            c.id,
            displayedItems.filter((item) =>
                matchesItemCategory({ scriptType: item.assetType, slotNum: item.slotNum }, c.id),
            ).length,
        ]),
    ) as Record<FilterCategory, number>;
    $: activeSubOptions = SUB_FILTERS[activeCategory] ?? [];

    $: filteredItems = applyFiltersAndSort(
        displayedItems,
        searchQuery,
        activeCategory,
        activeSubFilter,
        activeArmorWeight,
        pendingOnly,
        rarityFilter,
        sortMode,
    );
    $: equippedItems = filteredItems.filter((item) => item.slotNum >= 0);
    $: backpackItems = filteredItems.filter((item) => item.slotNum < 0);
    $: hasActiveFilters =
        searchQuery.trim() !== "" ||
        activeCategory !== "all" ||
        activeSubFilter !== "all" ||
        activeArmorWeight !== "all" ||
        pendingOnly ||
        rarityFilter !== -1 ||
        sortMode !== "default";

    async function loadInventory(doc: DocMeta) {
        loading = true;
        baseSnapshotItems = await getInventorySnapshot(doc.index);
        loading = false;
    }

    function selectCategory(cat: FilterCategory) {
        activeCategory = cat;
        activeSubFilter = "all";
        activeArmorWeight = "all";
    }

    function applyFiltersAndSort(
        items: InventoryViewItem[],
        query: string,
        cat: FilterCategory,
        sub: string,
        armorWeight: string,
        onlyPending: boolean,
        rarity: number,
        sort: SortMode,
    ): InventoryViewItem[] {
        const q = query.trim().toLowerCase();
        const filtered = items.filter((item) => {
            if (onlyPending && !isPending(item)) return false;
            const asset = item.assetGuid ? getAssetByGuid(item.assetGuid) : null;
            if (
                !matchesItemSubFilter(
                    {
                        scriptType: item.assetType,
                        subtype: asset?.stats?.subtype ?? null,
                        handling: asset?.stats?.handling ?? null,
                        slotNum: item.slotNum,
                    },
                    cat,
                    sub,
                    armorWeight,
                )
            ) {
                return false;
            }
            if (rarity !== -1 && item.rarityNum !== rarity) return false;
            if (q) {
                const haystack = [
                    item.displayName,
                    asset?.displayNameZh ?? "",
                    asset?.displayName ?? "",
                    asset?.name ?? "",
                    item.assetGuid,
                ]
                    .join(" ")
                    .toLowerCase();
                if (!haystack.includes(q)) return false;
            }
            return true;
        });

        if (sort === "default") return filtered;
        return [...filtered].sort((a, b) => {
            if (sort === "rarity") {
                if (b.rarityNum !== a.rarityNum) return b.rarityNum - a.rarityNum;
                return b.level - a.level;
            }
            if (sort === "level") {
                if (b.level !== a.level) return b.level - a.level;
                return b.rarityNum - a.rarityNum;
            }
            return a.displayName.localeCompare(b.displayName, $locale === "zh" ? "zh-CN" : "en");
        });
    }

    function clearFilters() {
        searchQuery = "";
        activeCategory = "all";
        activeSubFilter = "all";
        activeArmorWeight = "all";
        pendingOnly = false;
        rarityFilter = -1;
        sortMode = "default";
    }

    function toInventoryViewItem(
        docIdx: number,
        snapshot: InventorySnapshotItem,
    ): InventoryViewItem {
        const asset = snapshot.assetGuid
            ? getAssetByGuid(snapshot.assetGuid)
            : null;
        const localizedName = asset
            ? getLocalizedAssetName(asset, $locale)
            : snapshot.assetGuid
                ? snapshot.assetGuid.slice(0, 8) + "…"
                : "?";

        return {
            docIdx,
            itemPath: snapshot.itemPath,
            draftId: snapshot.itemPath,
            assetGuid: snapshot.assetGuid,
            assetType: asset?.scriptType ?? "",
            displayName: localizedName,
            icon: asset?.icon ?? null,
            level: snapshot.level,
            rarityNum: snapshot.rarityNum,
            durability: snapshot.durability,
            stackCount: snapshot.stackCount,
            runeGuids: [...snapshot.runeGuids],
            runeNames: snapshot.runeGuids.map(runeName),
            enchantments: snapshot.enchantmentGuids.map((guid, i) => ({
                guid,
                name: enchantmentName(guid),
                quality: snapshot.enchantmentQualities[i] ?? "0",
                exaltStacks: snapshot.enchantmentExaltStacks[i] ?? 0,
            })),
            traitGuid: snapshot.traitGuid,
            traitName: traitName(snapshot.traitGuid),
            isNew: false,
            index: snapshot.index,
            slotNum: snapshot.slotNum,
            rarityClass: RARITY_NAMES[snapshot.rarityNum] ?? "white",
        };
    }

    function mergeItems(
        items: InventoryViewItem[],
        pending: PendingItemChanges,
    ): InventoryViewItem[] {
        const merged = items.map((item) => ({ ...item }));

        for (const deletion of pending.deletes) {
            const matchIndex = parseInventoryIndex(deletion.itemPath);
            if (matchIndex !== null && matchIndex >= 0 && matchIndex < merged.length) {
                merged.splice(matchIndex, 1);
            }
        }

        const rebased: InventoryViewItem[] = merged.map((item, index) => {
            const itemPath = `Inventory[${index}]`;
            const pendingEdit = pending.edits[itemPath];
            if (!pendingEdit) {
                return { ...item, itemPath, index };
            }
            const asset = pendingEdit.assetGuid ? getAssetByGuid(pendingEdit.assetGuid) : null;
            const displayName = asset ? getLocalizedAssetName(asset, $locale) : pendingEdit.displayName;
            return {
                ...item,
                ...pendingEdit,
                displayName,
                itemPath,
                draftId: pendingEdit.draftId ?? item.draftId,
                index,
                rarityClass: RARITY_NAMES[pendingEdit.rarityNum] ?? "white",
                isNew: false,
            };
        });

        const created: InventoryViewItem[] = pending.creates.map((draft, offset) => {
            const asset = draft.assetGuid ? getAssetByGuid(draft.assetGuid) : null;
            return {
                ...draft,
                displayName: asset ? getLocalizedAssetName(asset, $locale) : draft.displayName,
                index: rebased.length + offset,
                draftId: draft.draftId ?? `new-${offset}`,
                slotNum: -1,
                rarityClass: RARITY_NAMES[draft.rarityNum] ?? "white",
            };
        });

        return [...rebased, ...created];
    }

    function getTooltipPosition(event: MouseEvent): { x: number; y: number } {
        const tooltipRect = tooltipElement?.getBoundingClientRect();
        const tooltipWidth = tooltipRect?.width ?? 290;
        const tooltipHeight = tooltipRect?.height ?? 0;
        const preferredX = event.clientX + TOOLTIP_GAP;
        const fallbackX = event.clientX - tooltipWidth - TOOLTIP_GAP;
        const preferredY = event.clientY + TOOLTIP_GAP;
        const maxX = window.innerWidth - tooltipWidth - VIEWPORT_MARGIN;
        const maxY = window.innerHeight - tooltipHeight - VIEWPORT_MARGIN;
        const x =
            preferredX + tooltipWidth <= window.innerWidth - VIEWPORT_MARGIN
                ? preferredX
                : Math.max(VIEWPORT_MARGIN, Math.min(fallbackX, maxX));
        const y = Math.max(VIEWPORT_MARGIN, Math.min(preferredY, maxY));
        return { x, y };
    }

    async function showTooltip(event: MouseEvent, item: InventoryViewItem) {
        tooltip = { item, ...getTooltipPosition(event) };
        await tick();
        if (tooltip?.item === item) {
            tooltip = { item, ...getTooltipPosition(event) };
        }
    }

    function moveTooltip(event: MouseEvent) {
        if (tooltip) {
            tooltip = { ...tooltip, ...getTooltipPosition(event) };
        }
    }

    function hideTooltip() {
        tooltip = null;
    }

    function openEditItem(item: InventoryViewItem) {
        tooltip = null;
        editingItem = {
            docIdx: item.docIdx,
            itemPath: item.itemPath,
            assetGuid: item.assetGuid,
            assetType: item.assetType,
            displayName: item.displayName,
            icon: item.icon,
            level: item.level,
            rarityNum: item.rarityNum,
            durability: item.durability,
            stackCount: item.stackCount,
            runeGuids: [...item.runeGuids],
            runeNames: [...item.runeNames],
            enchantments: item.enchantments.map((e) => ({ ...e })),
            traitGuid: item.traitGuid,
            traitName: item.traitName,
            isNew: item.isNew,
            draftId: item.draftId,
        };
        editorMode = "edit";
    }

    function openCreateItem() {
        if (!contentDoc) return;
        tooltip = null;
        editingItem = {
            docIdx: contentDoc.index,
            itemPath: null,
            assetGuid: "",
            assetType: "",
            displayName: "",
            icon: null,
            level: 1,
            rarityNum: 0,
            durability: 100,
            stackCount: 1,
            runeGuids: [],
            runeNames: [],
            enchantments: [],
            traitGuid: "",
            traitName: "",
            isNew: true,
            draftId: `draft-${nextDraftId++}`,
        };
        editorMode = "create";
    }

    function enchantmentName(guid: string): string {
        const detail = getModifierDetailByGuid(guid);
        if (detail) return getLocalizedModifierTitle(detail, $locale);
        const asset = getAssetByGuid(guid);
        if (asset) return getLocalizedAssetName(asset, $locale);
        return guid ? guid.slice(0, 6) + "…" : "?";
    }

    function enchantmentDisplayText(entry: EnchantmentEntry): string {
        const detail = getModifierDetailByGuid(entry.guid);
        if (!detail) return entry.name;
        if ($locale === "zh" && (detail.effectTextZhTpl || detail.effectTextZh)) {
            const rolled = computeRolledValue(
                entry.quality,
                detail.rollKind,
                detail.rollMin,
                detail.rollMax,
                detail.rollValue,
                detail.rollUnit,
                detail.rollIsNegative,
            );
            if (rolled && detail.effectTextZhTpl?.includes("{0}")) {
                const formatted = `${rolled.rolledInt}${rolled.unit ?? ""}`;
                return detail.effectTextZhTpl.replace("{0}", formatted);
            }
            if (detail.effectTextZh) return detail.effectTextZh;
        }
        const result = computeRolledValue(
            entry.quality,
            detail.rollKind,
            detail.rollMin,
            detail.rollMax,
            detail.rollValue,
            detail.rollUnit,
            detail.rollIsNegative,
        );
        return (
            formatRollText(detail.rollText, result) ??
            getLocalizedModifierEffect(detail, $locale) ??
            entry.name
        );
    }

    function runeName(guid: string): string {
        const rune = getAssetByGuid(guid);
        return rune ? getLocalizedAssetName(rune, $locale) : guid ? guid.slice(0, 6) + "…" : "?";
    }

    function traitName(guid: string): string {
        if (!guid) return "";
        const detail = getModifierDetailByGuid(guid);
        if (detail) return getLocalizedModifierTitle(detail, $locale);
        const trait = getAssetByGuid(guid);
        return trait ? getLocalizedAssetName(trait, $locale) : guid ? guid.slice(0, 6) + "…" : "?";
    }

    function closeEditor() {
        editingItem = null;
    }

    function handleSave(event: CustomEvent<ItemEditorDraft>) {
        stageItemChange(event.detail);
        editingItem = null;
    }

    function handleDelete(event: CustomEvent<ItemEditorDraft>) {
        deleteItemChange(event.detail);
        editingItem = null;
    }

    function isPending(item: InventoryViewItem): boolean {
        return item.isNew || !!$pendingItems.edits[item.itemPath ?? ""];
    }
</script>

<div class="inventory-wrapper">
    <!-- Sticky Toolbar -->
    <div class="inv-toolbar">
        <div class="inv-toolbar-top">
            <h2 class="panel-title">
                {$t("inventoryTitle")}
                <span class="count-pill tabular">{filteredItems.length} / {displayedItems.length}</span>
            </h2>

            <div class="controls-right">
                <div class="search-box">
                    <Icons name="search" size={14} className="search-ico" />
                    <input
                        class="search-input"
                        type="text"
                        bind:value={searchQuery}
                        placeholder={$t("searchInventoryPlaceholder")}
                    />
                    {#if searchQuery}
                        <button class="search-clear" on:click={() => (searchQuery = "")} aria-label={$t("clearFilters")}>
                            <Icons name="close" size={12} />
                        </button>
                    {/if}
                </div>

                <select class="select-ctrl" bind:value={rarityFilter} aria-label={$t("rarityLabel")}>
                    <option value={-1}>{$t("rarityAll")}</option>
                    <option value={0}>{getRarityLabel(0, $locale)}</option>
                    <option value={1}>{getRarityLabel(1, $locale)}</option>
                    <option value={2}>{getRarityLabel(2, $locale)}</option>
                    <option value={3}>{getRarityLabel(3, $locale)}</option>
                </select>

                <select class="select-ctrl" bind:value={sortMode}>
                    <option value="default">{$t("sortDefault")}</option>
                    <option value="rarity">{$t("sortRarity")}</option>
                    <option value="level">{$t("sortLevel")}</option>
                    <option value="name">{$t("sortName")}</option>
                </select>

                <button class="add-item-btn" on:click={openCreateItem}>
                    <Icons name="plus" size={15} />
                    <span>{$t("addItem")}</span>
                </button>
            </div>
        </div>

        <div class="chip-row">
            {#each CATEGORY_CHIPS as chip (chip.id)}
                <button
                    class="filter-chip"
                    class:active={activeCategory === chip.id}
                    on:click={() => selectCategory(chip.id)}
                >
                    <span>{$t(chip.labelKey)}</span>
                    <span class="chip-cnt tabular">{categoryCounts[chip.id] ?? 0}</span>
                </button>
            {/each}
            {#if pendingCount > 0}
                <button
                    class="filter-chip pending-chip"
                    class:active={pendingOnly}
                    on:click={() => (pendingOnly = !pendingOnly)}
                >
                    <span>{$t("filterPendingOnly")}</span>
                    <span class="chip-cnt tabular">{pendingCount}</span>
                </button>
            {/if}
            {#if hasActiveFilters}
                <button class="clear-chip" on:click={clearFilters}>
                    <Icons name="close" size={12} />
                    <span>{$t("clearFilters")}</span>
                </button>
            {/if}
        </div>
        {#if activeSubOptions.length > 0}
            <div class="sub-chip-row">
                {#each activeSubOptions as opt (opt.id)}
                    <button
                        class="sub-chip"
                        class:active={activeSubFilter === opt.id}
                        on:click={() => (activeSubFilter = opt.id)}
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
                            on:click={() => (activeArmorWeight = opt.id)}
                        >
                            {getChipLabel(opt, $locale)}
                        </button>
                    {/each}
                {/if}
            </div>
        {/if}
    </div>

    <div class="inv-scroll">
        {#if loading}
            <div class="empty-state">{$t("loadingInventory")}</div>
        {:else if displayedItems.length === 0}
            <div class="empty-state">
                <p>{$t("noItemsFound")}</p>
                <button class="add-item-btn" on:click={openCreateItem}>
                    <Icons name="plus" size={15} />
                    <span>{$t("addItem")}</span>
                </button>
            </div>
        {:else if filteredItems.length === 0}
            <div class="empty-state">
                <p>{$t("noItemsMatch")}</p>
                <button class="clear-chip" on:click={clearFilters}>{$t("clearFilters")}</button>
            </div>
        {:else}
            {#if equippedItems.length > 0}
                <section class="inv-section">
                    <h3 class="section-heading">
                        {$t("equippedSection")}
                        <span class="section-count tabular">{equippedItems.length}</span>
                    </h3>
                    <div class="inventory-grid">
                        {#each equippedItems as item (item.itemPath ?? item.draftId)}
                            {@const rc = RARITY_COLORS[item.rarityClass]}
                            <button
                                class="inventory-card rarity-{item.rarityClass}"
                                class:pending={isPending(item)}
                                style="--rc: {rc}"
                                on:mouseenter={(e) => showTooltip(e, item)}
                                on:mousemove={moveTooltip}
                                on:mouseleave={hideTooltip}
                                on:click={() => openEditItem(item)}
                                aria-label={item.displayName}
                            >
                                {#if isPending(item)}
                                    <span class="pending-dot" title={$t("pendingBadge")}></span>
                                {/if}
                                <span class="slot-tag">{getSlotLabel(item.slotNum, $locale)}</span>
                                <div class="card-icon-box">
                                    {#if item.icon}
                                        <img class="item-icon" src={item.icon} alt={item.displayName} loading="lazy" />
                                    {:else}
                                        <span class="placeholder-icon">
                                            <Icons name={getAssetPlaceholderIcon(item.assetType)} size={28} strokeWidth={1.4} />
                                        </span>
                                    {/if}
                                    {#if item.stackCount > 1}
                                        <span class="item-stack tabular">{item.stackCount}</span>
                                    {/if}
                                    {#if isEquipmentAssetType(item.assetType) && item.level > 0}
                                        <span class="item-lv tabular">{$t("levelShort")}.{item.level}</span>
                                    {/if}
                                </div>
                                <span class="card-name">{item.displayName}</span>
                            </button>
                        {/each}
                    </div>
                </section>
            {/if}

            {#if backpackItems.length > 0}
                <section class="inv-section">
                    <h3 class="section-heading">
                        {$t("backpackSection")}
                        <span class="section-count tabular">{backpackItems.length}</span>
                    </h3>
                    <div class="inventory-grid">
                        {#each backpackItems as item (item.itemPath ?? item.draftId)}
                            {@const rc = RARITY_COLORS[item.rarityClass]}
                            <button
                                class="inventory-card rarity-{item.rarityClass}"
                                class:pending={isPending(item)}
                                style="--rc: {rc}"
                                on:mouseenter={(e) => showTooltip(e, item)}
                                on:mousemove={moveTooltip}
                                on:mouseleave={hideTooltip}
                                on:click={() => openEditItem(item)}
                                aria-label={item.displayName}
                            >
                                {#if isPending(item)}
                                    <span class="pending-dot" title={$t("pendingBadge")}></span>
                                {/if}
                                <div class="card-icon-box">
                                    {#if item.icon}
                                        <img class="item-icon" src={item.icon} alt={item.displayName} loading="lazy" />
                                    {:else}
                                        <span class="placeholder-icon">
                                            <Icons name={getAssetPlaceholderIcon(item.assetType)} size={28} strokeWidth={1.4} />
                                        </span>
                                    {/if}
                                    {#if item.stackCount > 1}
                                        <span class="item-stack tabular">{item.stackCount}</span>
                                    {/if}
                                    {#if isEquipmentAssetType(item.assetType) && item.level > 0}
                                        <span class="item-lv tabular">{$t("levelShort")}.{item.level}</span>
                                    {/if}
                                </div>
                                <span class="card-name">{item.displayName}</span>
                            </button>
                        {/each}
                    </div>
                </section>
            {/if}
        {/if}
    </div>
</div>

{#if tooltip}
    {@const item = tooltip.item}
    {@const rc = RARITY_COLORS[item.rarityClass]}
    {@const slot = item.slotNum >= 0 ? getSlotLabel(item.slotNum, $locale) : ""}
    {@const equipmentItem = isEquipmentAssetType(item.assetType)}
    {@const stackableItem = isStackableAssetType(item.assetType)}
    {@const rawAsset = item.assetGuid ? getAssetByGuid(item.assetGuid) : null}
    <div
        bind:this={tooltipElement}
        class="item-tooltip"
        style="left: {tooltip.x}px; top: {tooltip.y}px; border-color: {rc}66"
    >
        <div class="tooltip-header">
            <strong class="tooltip-name" style="color: {rc}">{item.displayName}</strong>
            <span class="tooltip-rarity" style="color: {rc}; border-color: {rc}55">
                {getRarityLabel(item.rarityNum, $locale)}
            </span>
        </div>
        {#if $locale === "zh" && rawAsset?.displayName && rawAsset.displayName !== item.displayName}
            <div class="tooltip-en">{rawAsset.displayName}</div>
        {/if}
        <div class="tooltip-meta tabular">
            <span>{getAssetTypeLabel(item.assetType, $locale)}</span>
            {#if slot}
                <span>{slot}</span>
            {/if}
            {#if item.level > 0}
                <span>{$t("levelShort")} {item.level}</span>
            {/if}
            {#if stackableItem && item.stackCount > 1}
                <span>×{item.stackCount}</span>
            {/if}
            {#if equipmentItem}
                <span>{$t("durabilityLabel")} {item.durability === -1 ? "∞" : item.durability}</span>
            {/if}
        </div>
        {#if equipmentItem && item.traitName}
            <div class="tooltip-section">
                <div class="tooltip-tag">{$t("facetLabel")}: {item.traitName}</div>
            </div>
        {/if}
        {#if equipmentItem && item.runeNames.length > 0}
            <div class="tooltip-section">
                {#each item.runeNames as name}
                    <div class="tooltip-enchant">{$t("runeLabel")}: {name}</div>
                {/each}
            </div>
        {/if}
        {#if equipmentItem && item.enchantments.length > 0}
            {@const totalExalt = item.enchantments.reduce((s, e) => s + e.exaltStacks, 0)}
            <div class="tooltip-section">
                <div class="tooltip-enchant-header">
                    {$t("enchantmentsLabel")} ({item.enchantments.length})
                    {#if totalExalt > 0}
                        <span class="tooltip-exalt-stars">{"★".repeat(totalExalt)}</span>
                    {/if}
                </div>
                {#each item.enchantments as entry}
                    <div class="tooltip-enchant">
                        {enchantmentDisplayText(entry)}
                        {#if entry.exaltStacks > 0}
                            <span class="tooltip-exalt-stars">{"★".repeat(entry.exaltStacks)}</span>
                        {/if}
                    </div>
                {/each}
            </div>
        {/if}
        <code class="tooltip-guid">{item.assetGuid}</code>
    </div>
{/if}

{#if editingItem}
    <ItemEditor
        draft={editingItem}
        mode={editorMode}
        on:close={closeEditor}
        on:delete={handleDelete}
        on:save={handleSave}
    />
{/if}

<style>
    .inventory-wrapper {
        display: flex;
        flex-direction: column;
        height: 100%;
        overflow: hidden;
        background: var(--bg-base);
    }

    .inv-toolbar {
        padding: 12px 18px 10px;
        background: var(--bg-panel);
        border-bottom: 1px solid var(--border-subtle);
        display: flex;
        flex-direction: column;
        gap: 10px;
        flex-shrink: 0;
    }

    .inv-toolbar-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        flex-wrap: wrap;
    }

    .panel-title {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        font-family: var(--font-serif);
        font-size: 1em;
        font-weight: 600;
        color: var(--accent-gold);
        margin: 0;
    }

    .count-pill {
        font-family: var(--font-mono);
        font-size: 0.72em;
        padding: 2px 8px;
        border-radius: 999px;
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        color: var(--text-secondary);
        font-weight: 500;
    }

    .controls-right {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
    }

    .search-box {
        position: relative;
        display: flex;
        align-items: center;
    }

    .search-box :global(.search-ico) {
        position: absolute;
        left: 9px;
        color: var(--text-muted);
        pointer-events: none;
    }

    .search-input {
        width: 220px;
        padding: 6px 26px 6px 29px;
        font-size: 0.82em;
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-family: inherit;
    }

    .search-input:focus {
        border-color: var(--accent-gold);
        outline: none;
    }

    .search-clear {
        position: absolute;
        right: 6px;
        background: none;
        border: none;
        color: var(--text-muted);
        padding: 2px;
        display: flex;
    }

    .select-ctrl {
        padding: 6px 8px;
        font-size: 0.8em;
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-family: inherit;
    }

    .add-item-btn {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 6px 12px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--accent-gold);
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
        font-size: 0.82em;
        font-weight: 600;
        transition: background 0.15s, color 0.15s;
    }

    .add-item-btn:hover {
        background: var(--accent-gold);
        color: #16110d;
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
        font-size: 0.76em;
        border-radius: 999px;
        border: 1px solid var(--border-subtle);
        background: var(--bg-card);
        color: var(--text-secondary);
        transition: border-color 0.15s, color 0.15s, background 0.15s;
    }

    .filter-chip:hover,
    .clear-chip:hover {
        color: var(--text-primary);
        border-color: var(--border-strong);
    }

    .filter-chip.active {
        background: var(--accent-gold-dim);
        border-color: var(--accent-gold);
        color: var(--accent-gold);
        font-weight: 500;
    }

    .chip-cnt {
        font-family: var(--font-mono);
        font-size: 0.88em;
        opacity: 0.72;
    }

    .pending-chip.active {
        background: rgba(235, 160, 70, 0.16);
        border-color: rgba(235, 160, 70, 0.7);
        color: #f4be74;
    }

    .sub-chip-row {
        display: flex;
        align-items: center;
        gap: 5px;
        flex-wrap: wrap;
        padding-top: 2px;
    }

    .sub-chip {
        padding: 2px 8px;
        font-size: 0.72em;
        border-radius: 4px;
        border: 1px solid var(--border-subtle);
        background: var(--bg-base);
        color: var(--text-muted);
    }

    .sub-chip:hover {
        color: var(--text-primary);
        border-color: var(--border-color);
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

    .clear-chip {
        border-style: dashed;
        color: var(--text-muted);
    }

    .inv-scroll {
        flex: 1;
        overflow-y: auto;
        padding: 16px 18px 28px;
        display: flex;
        flex-direction: column;
        gap: 20px;
    }

    .inv-section {
        display: flex;
        flex-direction: column;
        gap: 10px;
    }

    .section-heading {
        display: flex;
        align-items: center;
        gap: 8px;
        margin: 0;
        font-size: 0.8em;
        font-weight: 600;
        color: var(--text-secondary);
        letter-spacing: 0.04em;
    }

    .section-count {
        font-family: var(--font-mono);
        font-size: 0.88em;
        color: var(--text-muted);
    }

    .inventory-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
        gap: 10px;
    }

    .inventory-card {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 6px;
        padding: 8px 6px;
        border: 1px solid color-mix(in srgb, var(--rc) 48%, #2e241b);
        border-radius: var(--radius-sm);
        background:
            radial-gradient(circle at 50% 35%, color-mix(in srgb, var(--rc) 14%, transparent), transparent 72%),
            var(--bg-card);
        position: relative;
        transition: transform 0.14s ease, border-color 0.14s ease, background 0.14s ease;
    }

    .inventory-card:hover {
        transform: translateY(-2px);
        border-color: var(--rc);
        background:
            radial-gradient(circle at 50% 35%, color-mix(in srgb, var(--rc) 22%, transparent), transparent 72%),
            var(--bg-elevated);
    }

    .inventory-card.pending {
        box-shadow: 0 0 0 1px var(--accent-gold), 0 0 12px rgba(214, 170, 85, 0.2);
    }

    .pending-dot {
        position: absolute;
        top: 5px;
        right: 5px;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--accent-gold);
    }

    .slot-tag {
        position: absolute;
        top: 4px;
        left: 5px;
        font-size: 0.63em;
        color: var(--text-secondary);
        background: rgba(18, 14, 11, 0.8);
        padding: 1px 4px;
        border-radius: 3px;
        max-width: calc(100% - 20px);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .card-icon-box {
        width: 60px;
        height: 60px;
        margin-top: 4px;
        display: flex;
        align-items: center;
        justify-content: center;
        position: relative;
    }

    .item-icon {
        width: 56px;
        height: 56px;
        object-fit: contain;
        filter: drop-shadow(0 2px 6px rgba(0, 0, 0, 0.5));
    }

    .placeholder-icon {
        color: var(--text-muted);
        opacity: 0.7;
    }

    .item-stack {
        position: absolute;
        right: -2px;
        bottom: -2px;
        min-width: 20px;
        padding: 1px 5px;
        border-radius: 999px;
        background: rgba(12, 9, 7, 0.9);
        color: var(--text-primary);
        font-size: 0.7em;
        font-family: var(--font-mono);
        border: 1px solid var(--border-color);
    }

    .item-lv {
        position: absolute;
        left: -4px;
        bottom: -2px;
        padding: 0 4px;
        border-radius: 3px;
        background: rgba(12, 9, 7, 0.86);
        color: var(--accent-gold);
        font-size: 0.65em;
        font-family: var(--font-mono);
    }

    .card-name {
        font-size: 0.74em;
        color: var(--text-primary);
        line-height: 1.25;
        text-align: center;
        width: 100%;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .empty-state {
        padding: 48px 20px;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 12px;
        color: var(--text-secondary);
        font-size: 0.88em;
    }

    .item-tooltip {
        position: fixed;
        z-index: 120;
        min-width: 240px;
        max-width: 310px;
        padding: 12px 14px;
        border-radius: var(--radius-md);
        border: 1px solid var(--border-color);
        background: rgba(20, 15, 11, 0.97);
        box-shadow: var(--shadow-lg);
        pointer-events: none;
    }

    .tooltip-header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 10px;
    }

    .tooltip-name {
        font-size: 0.94em;
        font-weight: 600;
    }

    .tooltip-rarity {
        font-size: 0.7em;
        padding: 1px 7px;
        border-radius: 999px;
        border: 1px solid currentColor;
        white-space: nowrap;
    }

    .tooltip-en {
        font-size: 0.75em;
        color: var(--text-muted);
        margin-top: 2px;
    }

    .tooltip-meta {
        margin-top: 6px;
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        font-size: 0.76em;
        color: var(--text-secondary);
    }

    .tooltip-section {
        margin-top: 8px;
        padding-top: 6px;
        border-top: 1px solid var(--border-subtle);
        display: flex;
        flex-direction: column;
        gap: 3px;
    }

    .tooltip-tag {
        font-size: 0.78em;
        color: var(--accent-info);
    }

    .tooltip-enchant-header {
        font-size: 0.74em;
        font-weight: 600;
        color: var(--accent-gold);
    }

    .tooltip-enchant {
        font-size: 0.78em;
        color: var(--text-primary);
    }

    .tooltip-exalt-stars {
        color: var(--accent-gold);
        margin-left: 4px;
    }

    .tooltip-guid {
        display: block;
        margin-top: 8px;
        padding-top: 6px;
        border-top: 1px solid var(--border-subtle);
        font-family: var(--font-mono);
        font-size: 0.68em;
        color: var(--text-muted);
    }
</style>
