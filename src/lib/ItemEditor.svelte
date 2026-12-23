<script lang="ts">
    import { createEventDispatcher } from "svelte";
    import {
        catalogLoaded,
        getAssetByGuid,
        getCatalogEntryMeta,
        getEquipmentTargetForEditing,
        getLocalizedAssetName,
        getLocalizedModifierEffect,
        getLocalizedModifierTitle,
        getModifierDetailByGuid,
        getPreexistingModifiersForAsset,
        getSiteUrl,
        hasCatalogPreexistingModifiers,
        searchCatalog,
        type CatalogRow,
        type CompatibleEnchantmentRow,
        type ModifierDetail,
    } from "./catalog";
    import { computeRolledValue, formatRollText, qualityFromDesiredValue } from "./quality";
    import EnchantmentPicker from "./EnchantmentPicker.svelte";
    import ItemStatsCard from "./ItemStatsCard.svelte";
    import {
        INVENTORY_ASSET_TYPES,
        getAssetPlaceholderIcon,
        getAssetTypeLabel,
        getRarityLabel,
        isEquipmentAssetType,
        isInventoryAssetType,
        isStackableAssetType,
    } from "./inventory-assets";
    import {
        QUICK_ITEM_CATEGORIES,
        getChipLabel,
        matchesItemCategory,
        type ItemCategory,
    } from "./item-filters";
    import { getEnchantTierLabel, locale, t } from "./i18n";
    import Icons from "./Icons.svelte";
    import type { EnchantmentEntry, ItemEditorDraft } from "./types";
    import { isKnownUniqueItem } from "./unique-items";

    export let draft: ItemEditorDraft;
    export let mode: "edit" | "create" = "edit";

    const dispatch = createEventDispatcher<{
        close: void;
        delete: ItemEditorDraft;
        save: ItemEditorDraft;
    }>();

    const GOLD_RARITY = 3;
    const MAX_NON_UNIQUE_RARITY = 2;
    const CREATE_DURABILITY = 100;
    const MAX_EXALT_TOTAL = 4;
    const ENCHANT_CAP_BLUE = 3;   // rarity 1
    const ENCHANT_CAP_PURPLE = 5; // rarity 2

    let assetType = draft.assetType || "";
    let assetGuid = draft.assetGuid;
    let assetName = draft.assetGuid ? draft.displayName : "";
    let assetIcon = draft.assetGuid ? draft.icon : null;
    let level = draft.level;
    let rarity = draft.rarityNum;
    let durability = draft.durability;
    let stackCount = draft.stackCount;
    let runeGuids = [...draft.runeGuids];
    let runeNames = [...draft.runeNames];
    let enchantments: EnchantmentEntry[] = draft.enchantments.map(e => ({ ...e }));
    let traitGuid = draft.traitGuid;
    let traitName = draft.traitName;

    let assetPickerQuery = "";
    let assetPickerCategory: ItemCategory = "all";
    let assetPickerResults: CatalogRow[] = [];
    let showAssetPicker = false;

    let showEnchantSearch = false;

    let saveError = "";
    const isCreateMode = mode === "create";
    $: isEquipmentItem = isEquipmentAssetType(assetType);
    $: isWeaponItem = assetType === "WeaponStaticDataAsset";
    $: isRingItem = assetType === "RingsDataAsset";
    $: isStackableItem = isStackableAssetType(assetType);
    $: catalogEntryMeta = assetGuid ? getCatalogEntryMeta(assetGuid) : null;
    $: equipmentTarget = assetGuid ? getEquipmentTargetForEditing(assetGuid, assetType) : null;
    $: siteUrl = getSiteUrl(catalogEntryMeta?.sitePath);
    $: hasCatalogDefaults = assetGuid ? hasCatalogPreexistingModifiers(assetGuid) : false;
    $: isKnownUnique = assetGuid ? isKnownUniqueItem(assetGuid) : false;
    $: totalExaltStacks = enchantments.reduce((sum, e) => sum + e.exaltStacks, 0);
    $: enchantmentCap = isKnownUnique ? enchantments.length
        : rarity >= 2 ? ENCHANT_CAP_PURPLE
        : rarity >= 1 ? ENCHANT_CAP_BLUE
        : 0;
    $: isFullySlotted = isKnownUnique || enchantments.length >= enchantmentCap;
    $: modifiersLocked = isRingItem || isKnownUnique;
    $: selectedAssetDetail = assetGuid ? getAssetByGuid(assetGuid) : null;
    $: levelLocked = Boolean(selectedAssetDetail?.levelLocked);
    $: rarityLocked = modifiersLocked || Boolean(selectedAssetDetail?.rarityLocked);
    $: goldAllowed = isKnownUnique || (rarityLocked && selectedAssetDetail?.defaultRarity === GOLD_RARITY);
    $: availableRarityIndexes = rarityLocked
        ? [rarity]
        : goldAllowed
            ? [0, 1, 2, 3]
            : [0, 1, 2];
    $: assetTypeLabel = getAssetTypeLabel(assetType, $locale);
    $: traitDetail = traitGuid ? getModifierDetailByGuid(traitGuid) : null;
    $: currentRuneDetails = runeGuids
        .map((guid) => getAssetByGuid(guid))
        .filter((detail): detail is NonNullable<typeof detail> => detail !== null);
    $: minimumRarityForEnchantments = getMinimumRarityForEnchantments(
        enchantments.length,
    );
    $: rarityWasAdjustedForEnchantments =
        enchantments.length > 0 && rarity === minimumRarityForEnchantments;
    $: if (isCreateMode && durability !== CREATE_DURABILITY) {
        durability = CREATE_DURABILITY;
    }
    $: if (modifiersLocked && showEnchantSearch) {
        showEnchantSearch = false;
    }
    $: if (!goldAllowed && rarity === GOLD_RARITY) {
        rarity = normalizeRarityForEnchantments(
            MAX_NON_UNIQUE_RARITY,
            enchantments.length,
        );
    }
    $: if (!isEquipmentItem && enchantments.length > 0) {
        enchantments = [];
    }
    $: if (!isWeaponItem && runeGuids.length > 0) {
        runeGuids = [];
        runeNames = [];
    }
    $: if (!isStackableItem && stackCount !== 1) {
        stackCount = 1;
    }
    $: if (showAssetPicker && $catalogLoaded) {
        searchAssets();
    }

    function searchAssets() {
        if (!isCreateMode) return;
        const rows = searchCatalog(assetPickerQuery, 300, assetType);
        assetPickerResults = rows.filter((row) => {
            if (!isSelectableCreateAsset(row)) return false;
            if (!assetType && assetPickerCategory !== "all") {
                return matchesItemCategory({ scriptType: row.scriptType }, assetPickerCategory);
            }
            return true;
        });
    }

    function isSelectableCreateAsset(row: CatalogRow): boolean {
        if (assetType) {
            return row.scriptType === assetType;
        }
        return isInventoryAssetType(row.scriptType);
    }

    function selectAsset(row: CatalogRow) {
        if (!isCreateMode) return;
        assetGuid = row.guid;
        assetName = getLocalizedAssetName(row, $locale);
        assetIcon = row.icon;
        assetType = row.scriptType ?? assetType;
        level = row.defaultLevel ?? 1;
        applyCatalogDefaults(row.guid, row);
        showAssetPicker = false;
        assetPickerQuery = "";
    }

    function applyCatalogDefaults(nextAssetGuid: string, rowMeta?: CatalogRow) {
        const defaultRunes = getPreexistingModifiersForAsset(nextAssetGuid, "rune");
        const defaultEnchants = getPreexistingModifiersForAsset(nextAssetGuid, "enchantment");
        runeGuids = defaultRunes.map((modifier) => modifier.guid);
        runeNames = defaultRunes.map((modifier) => getLocalizedAssetName(modifier, $locale));
        enchantments = defaultEnchants.map((modifier) => ({
            guid: modifier.guid,
            name: getLocalizedAssetName(modifier, $locale),
            quality: defaultQualityFor(modifier.guid),
            exaltStacks: 0,
        }));
        if (isKnownUniqueItem(nextAssetGuid)) {
            rarity = GOLD_RARITY;
            return;
        }
        if (rowMeta?.rarityLocked) {
            rarity = rowMeta.defaultRarity ?? 0;
            return;
        }

        const baseRarity = rowMeta?.defaultRarity ?? 0;
        rarity = normalizeRarityForEnchantments(baseRarity, defaultEnchants.length);
    }

    function defaultQualityFor(guid: string): string {
        const detail = getModifierDetailByGuid(guid);
        if (detail?.rollKind === "range" && detail.rollMin != null && detail.rollMax != null) {
            return qualityFromDesiredValue(detail.rollMax, detail.rollMin, detail.rollMax, detail.rollIsNegative);
        }
        return "0";
    }

    function addEnchantment(row: CompatibleEnchantmentRow) {
        if (modifiersLocked) return;
        if (enchantments.some(e => e.guid === row.guid)) return;
        const name = getLocalizedModifierTitle(row, $locale);
        enchantments = [...enchantments, {
            guid: row.guid,
            name,
            quality: defaultQualityFor(row.guid),
            exaltStacks: 0,
        }];
        rarity = normalizeRarityForEnchantments(rarity, enchantments.length);
        showEnchantSearch = false;
    }

    function enchantmentDetail(guid: string): ModifierDetail | null {
        return getModifierDetailByGuid(guid);
    }

    function removeEnchantment(index: number) {
        if (modifiersLocked) return;
        enchantments = enchantments.filter((_, i) => i !== index);
        rarity = normalizeRarityForEnchantments(rarity, enchantments.length);
    }

    function moveEnchantment(index: number, direction: -1 | 1) {
        if (modifiersLocked) return;
        const nextIndex = index + direction;
        if (nextIndex < 0 || nextIndex >= enchantments.length) return;
        const next = [...enchantments];
        [next[index], next[nextIndex]] = [next[nextIndex], next[index]];
        enchantments = next;
    }

    function enchantmentRolledText(entry: EnchantmentEntry): string | null {
        const detail = getModifierDetailByGuid(entry.guid);
        if (!detail) return null;
        const result = computeRolledValue(
            entry.quality,
            detail.rollKind,
            detail.rollMin,
            detail.rollMax,
            detail.rollValue,
            detail.rollUnit,
            detail.rollIsNegative,
        );
        if ($locale === "zh" && (detail.effectTextZhTpl || detail.effectTextZh)) {
            if (result && detail.effectTextZhTpl?.includes("{0}")) {
                const formatted = `${result.rolledInt}${result.unit ?? ""}`;
                return detail.effectTextZhTpl.replace("{0}", formatted);
            }
            if (detail.effectTextZh) return detail.effectTextZh;
        }
        return formatRollText(detail.rollText, result) ?? getLocalizedModifierEffect(detail, $locale);
    }

    function setExaltStacks(index: number, value: number) {
        const clamped = Math.max(0, Math.min(4, value));
        const otherTotal = enchantments.reduce((sum, e, i) => i === index ? sum : sum + e.exaltStacks, 0);
        const maxForThis = MAX_EXALT_TOTAL - otherTotal;
        const next = [...enchantments];
        next[index] = { ...next[index], exaltStacks: Math.min(clamped, maxForThis) };
        enchantments = next;
    }

    function setEnchantmentRoll(index: number, desiredInt: number) {
        const entry = enchantments[index];
        const detail = getModifierDetailByGuid(entry.guid);
        if (!detail || detail.rollKind !== "range" || detail.rollMin == null || detail.rollMax == null) return;
        const newQuality = qualityFromDesiredValue(desiredInt, detail.rollMin, detail.rollMax, detail.rollIsNegative);
        const next = [...enchantments];
        next[index] = { ...entry, quality: newQuality };
        enchantments = next;
    }

    function save() {
        if (!assetGuid) {
            saveError = $t("selectAssetError");
            return;
        }

        const asset = getAssetByGuid(assetGuid);
        dispatch("save", {
            ...draft,
            assetGuid: isCreateMode ? assetGuid : draft.assetGuid,
            assetType: isCreateMode ? assetType : draft.assetType,
            displayName: isCreateMode ? assetName || asset?.displayName || asset?.name || assetGuid : draft.displayName,
            icon: isCreateMode ? assetIcon ?? asset?.icon ?? null : draft.icon,
            level,
            rarityNum: rarity,
            durability: isEquipmentItem ? (isCreateMode ? CREATE_DURABILITY : durability) : 0,
            stackCount: isStackableItem ? Math.max(1, Math.floor(stackCount || 1)) : 1,
            runeGuids: isWeaponItem ? runeGuids : [],
            runeNames: isWeaponItem ? runeNames : [],
            enchantments: isEquipmentItem ? enchantments : [],
            traitGuid,
            traitName,
        });
    }

    function close() {
        dispatch("close");
    }

    function removeItem() {
        const confirmed = window.confirm(
            $locale === "zh"
                ? (isCreateMode ? "确定要丢弃这件待添加的物品吗？" : "确定要从物品栏中删除这件物品吗？")
                : (isCreateMode ? "Discard this staged item?" : "Delete this item from the inventory?"),
        );
        if (!confirmed) return;
        dispatch("delete", draft);
    }

    function getMinimumRarityForEnchantments(enchantmentCount: number) {
        if (enchantmentCount === 0) return 0;
        if (enchantmentCount <= 3) return 1;
        return 2;
    }

    function normalizeRarityForEnchantments(currentRarity: number, enchantmentCount: number) {
        if (currentRarity === GOLD_RARITY) return GOLD_RARITY;
        return Math.max(currentRarity, getMinimumRarityForEnchantments(enchantmentCount));
    }
</script>

<div class="modal-backdrop" on:click={close} role="presentation">
    <div class="modal" on:click|stopPropagation role="dialog" aria-modal="true" tabindex="-1" on:keydown={e => e.key === "Escape" && close()}>
        <div class="modal-header">
            <h2 class="modal-title">
                {mode === "create" ? $t("createItemTitle") : `${$t("editItemTitle")}: ${draft.displayName}`}
            </h2>
            <button class="close-btn" on:click={close} aria-label={$t("cancel")}>
                <Icons name="close" size={16} />
            </button>
        </div>

        <div class="modal-body">
            <section class="field-section">
                <label class="field-label" for="asset-type">{$t("itemTypeLabel")}</label>
                {#if isCreateMode}
                    <select
                        id="asset-type"
                        class="field-select"
                        bind:value={assetType}
                        on:change={() => {
                            assetGuid = "";
                            assetName = "";
                            assetIcon = null;
                            runeGuids = [];
                            runeNames = [];
                            enchantments = [];
                            traitGuid = "";
                            traitName = "";
                            assetPickerResults = [];
                        }}
                    >
                        <option value="">{$t("allItemTypes")}</option>
                        {#each INVENTORY_ASSET_TYPES as opt}
                            <option value={opt.value}>{$locale === "zh" ? opt.labelZh : opt.label}</option>
                        {/each}
                    </select>
                {:else}
                    <div class="selected-asset">
                        <span class="selected-name">{assetTypeLabel}</span>
                    </div>
                {/if}
            </section>

            <section class="field-section">
                <span class="field-label">{$t("selectItem")}</span>
                {#if assetName}
                    <div class="selected-asset">
                        <div class="selected-meta">
                            {#if assetIcon}
                                <img src={assetIcon} alt="" class="picker-icon" />
                            {:else}
                                <span class="picker-icon-fallback">
                                    <Icons name={getAssetPlaceholderIcon(assetType)} size={20} />
                                </span>
                            {/if}
                            <span class="selected-name">{assetName}</span>
                            {#if siteUrl}
                                (<a class="catalog-link" href={siteUrl} target="_blank" rel="noreferrer">{$t("viewOnSite")}</a>)
                            {/if}
                        </div>
                        {#if isCreateMode}
                            <button class="small-btn" on:click={() => { showAssetPicker = !showAssetPicker; if (showAssetPicker) searchAssets(); }}>
                                {$t("changeItem")}
                            </button>
                        {/if}
                    </div>
                    {#if selectedAssetDetail?.stats}
                        <div style="margin-top: 8px;">
                            <ItemStatsCard asset={selectedAssetDetail} compact />
                        </div>
                    {/if}
                {:else}
                    <button class="small-btn primary" on:click={() => { showAssetPicker = true; searchAssets(); }}>
                        {$t("selectItem")}
                    </button>
                {/if}

                {#if isCreateMode && showAssetPicker}
                    <div class="picker-popup">
                        {#if !assetType}
                            <div class="picker-chips">
                                {#each QUICK_ITEM_CATEGORIES as opt (opt.id)}
                                    <button
                                        type="button"
                                        class="picker-chip"
                                        class:active={assetPickerCategory === opt.id}
                                        on:click={() => {
                                            assetPickerCategory = opt.id;
                                            searchAssets();
                                        }}
                                    >
                                        {getChipLabel(opt, $locale)}
                                    </button>
                                {/each}
                            </div>
                        {/if}
                        <div class="picker-search-row">
                            <input
                                class="picker-input"
                                type="text"
                                placeholder={$t("searchItemPlaceholder")}
                                bind:value={assetPickerQuery}
                                on:input={searchAssets}
                            />
                            <span class="picker-count tabular">{$t("enchantCountSummary", { n: assetPickerResults.length })}</span>
                        </div>
                        <div class="picker-list">
                            {#each assetPickerResults as row (row.guid)}
                                <button class="picker-row" on:click={() => selectAsset(row)}>
                                    <span class="picker-primary">
                                        {#if row.icon}
                                            <img src={row.icon} alt="" class="picker-icon" />
                                        {:else}
                                            <span class="picker-icon-fallback">
                                                <Icons name={getAssetPlaceholderIcon(row.scriptType)} size={18} />
                                            </span>
                                        {/if}
                                        <span>{getLocalizedAssetName(row, $locale)}</span>
                                    </span>
                                    {#if hasCatalogPreexistingModifiers(row.guid)}
                                        <span class="picker-tag">{$t("catalogExtraLoadout")}</span>
                                    {/if}
                                </button>
                            {:else}
                                <div class="picker-empty">{$t("catalogNoResults")}</div>
                            {/each}
                        </div>
                    </div>
                {/if}
            </section>

            <div class="row-fields">
                <section class="field-section">
                    <label class="field-label" for="item-level">
                        {$t("levelLabel")}
                        {#if assetGuid && levelLocked}
                            <span class="fixed-badge">
                                <Icons name="lock" size={10} />
                                {$t("fixedBadge")}
                            </span>
                        {/if}
                    </label>
                    <input
                        id="item-level"
                        class="num-input tabular"
                        type="number"
                        min="1"
                        max="30"
                        bind:value={level}
                        disabled={Boolean(assetGuid) && levelLocked}
                        title={assetGuid && levelLocked ? $t("levelFixedHint") : ""}
                    />
                </section>

                <section class="field-section">
                    <label class="field-label" for="item-quality">
                        {$t("rarityLabel")}
                        {#if assetGuid && rarityLocked}
                            <span class="fixed-badge">
                                <Icons name="lock" size={10} />
                                {$t("fixedBadge")}
                            </span>
                        {/if}
                    </label>
                    <select
                        id="item-quality"
                        class="field-select"
                        bind:value={rarity}
                        disabled={Boolean(assetGuid) && rarityLocked}
                        title={assetGuid && rarityLocked ? $t("rarityFixedHint") : ""}
                    >
                        {#each availableRarityIndexes as index}
                            <option value={index}>{getRarityLabel(index, $locale)}</option>
                        {/each}
                    </select>
                </section>

                {#if isEquipmentItem}
                    <section class="field-section">
                        <label class="field-label" for="item-durability">{$t("durabilityFull")}</label>
                        <input
                            id="item-durability"
                            class="num-input tabular"
                            type="number"
                            bind:value={durability}
                            disabled={isCreateMode}
                        />
                    </section>
                {/if}

                {#if isStackableItem}
                    <section class="field-section">
                        <label class="field-label" for="item-stack">{$t("stackCountLabel")}</label>
                        <input
                            id="item-stack"
                            class="num-input tabular"
                            type="number"
                            min="1"
                            step="1"
                            bind:value={stackCount}
                        />
                    </section>
                {/if}
            </div>

            {#if isEquipmentItem}
                {#if traitName}
                    <section class="field-section">
                        <span class="field-label">{$t("facetLabel")}</span>
                        <div class="modifier-card facet-card">
                            <div class="modifier-header-line">
                                <span class="enchant-name">{traitDetail ? getLocalizedModifierTitle(traitDetail, $locale) : traitName}</span>
                                <span class="picker-tag facet-tag">{$t("facetLabel")}</span>
                            </div>
                            {#if traitDetail}
                                {@const traitEff = getLocalizedModifierEffect(traitDetail, $locale)}
                                {#if traitEff}
                                    <div class="modifier-effect">{traitEff}</div>
                                {/if}
                            {/if}
                        </div>
                    </section>
                {/if}

                {#if runeNames.length > 0}
                    <section class="field-section">
                        <span class="field-label">{$t("runesSection")}</span>
                        <div class="enchant-list">
                            {#each currentRuneDetails as rune}
                                <div class="enchant-row static-row">
                                    <span class="enchant-name">{getLocalizedAssetName(rune, $locale)}</span>
                                </div>
                            {/each}
                        </div>
                    </section>
                {/if}

                <section class="field-section">
                    <span class="field-label">{$t("enchantmentsSection")} ({$t("enchantSlotsLabel", { used: enchantments.length, max: enchantmentCap })})</span>
                    <div class="enchant-list">
                        {#each enchantments as entry, index}
                            {@const detail = enchantmentDetail(entry.guid)}
                            {@const rolledText = enchantmentRolledText(entry)}
                            {@const isRange = detail?.rollKind === "range" && detail.rollMin != null && detail.rollMax != null}
                            {@const rolledInt = isRange ? (computeRolledValue(entry.quality, detail!.rollKind, detail!.rollMin, detail!.rollMax, detail!.rollValue, detail!.rollUnit, detail!.rollIsNegative)?.rolledInt ?? detail!.rollMin!) : null}
                            <div class="enchant-row">
                                <div class="modifier-copy">
                                    <div class="modifier-header-line">
                                        <span class="enchant-name">{detail ? getLocalizedModifierTitle(detail, $locale) : entry.name}</span>
                                        {#if detail?.enchantTier && !(detail.isFacet && detail.enchantTier === "facets")}
                                            <span class="picker-tag tier-{detail.enchantTier}">{getEnchantTierLabel(detail.enchantTier, $locale)}</span>
                                        {/if}
                                        {#if detail?.isFacet}
                                            <span class="picker-tag facet-tag">{$t("facetLabel")}</span>
                                        {/if}
                                    </div>
                                    {#if rolledText}
                                        <div class="modifier-effect">{rolledText}</div>
                                    {/if}
                                    {#if isRange && !modifiersLocked}
                                        <div class="roll-control">
                                            <input
                                                type="range"
                                                class="roll-slider"
                                                min={detail!.rollMin!}
                                                max={detail!.rollMax!}
                                                step={1}
                                                value={rolledInt}
                                                on:input={(e) => setEnchantmentRoll(index, Number(e.currentTarget.value))}
                                            />
                                            <input
                                                type="number"
                                                class="roll-number tabular"
                                                min={detail!.rollMin!}
                                                max={detail!.rollMax!}
                                                value={rolledInt}
                                                on:change={(e) => setEnchantmentRoll(index, Number(e.currentTarget.value))}
                                            />
                                        </div>
                                    {/if}
                                    {#if detail?.onlyOnItems && detail.onlyOnItems !== "Regular Item"}
                                        <div class="modifier-restriction">{$t("onlyOnPrefix")}{detail.onlyOnItems}</div>
                                    {/if}
                                    {#if isFullySlotted && !modifiersLocked}
                                        <div class="exalt-control">
                                            <button
                                                class="exalt-btn"
                                                disabled={entry.exaltStacks <= 0}
                                                on:click={() => setExaltStacks(index, entry.exaltStacks - 1)}
                                                aria-label="-"
                                            >−</button>
                                            <span class="exalt-stars" aria-label="{entry.exaltStacks} {$t('exaltLabel')}">
                                                {#each Array(entry.exaltStacks) as _}★{/each}{#each Array(totalExaltStacks < MAX_EXALT_TOTAL && entry.exaltStacks < MAX_EXALT_TOTAL ? 1 : 0) as _}☆{/each}
                                            </span>
                                            <button
                                                class="exalt-btn"
                                                disabled={totalExaltStacks >= MAX_EXALT_TOTAL || entry.exaltStacks >= MAX_EXALT_TOTAL}
                                                on:click={() => setExaltStacks(index, entry.exaltStacks + 1)}
                                                aria-label="+"
                                            >+</button>
                                        </div>
                                    {/if}
                                </div>
                                {#if !modifiersLocked}
                                    <div class="enchant-actions">
                                        <button class="move-btn" on:click={() => moveEnchantment(index, -1)} aria-label={$t("moveUp")} title={$t("moveUp")}>
                                            <Icons name="chevron-up" size={13} />
                                        </button>
                                        <button class="move-btn" on:click={() => moveEnchantment(index, 1)} aria-label={$t("moveDown")} title={$t("moveDown")}>
                                            <Icons name="chevron-down" size={13} />
                                        </button>
                                        <button class="remove-btn" on:click={() => removeEnchantment(index)} aria-label={$t("remove")} title={$t("remove")}>
                                            <Icons name="close" size={13} />
                                        </button>
                                    </div>
                                {/if}
                            </div>
                        {:else}
                            <div class="enchant-empty">{$t("noEnchantmentsYet")}</div>
                        {/each}
                        <button class="small-btn" on:click={() => showEnchantSearch = true} disabled={modifiersLocked || !assetGuid || !isEquipmentItem}>
                            + {$t("addEnchantment")}
                        </button>
                    </div>
                    {#if isFullySlotted && enchantments.length > 0 && !modifiersLocked}
                        <div class="exalt-total">
                            {$t("exaltTotalLabel", { used: totalExaltStacks, max: MAX_EXALT_TOTAL })}
                        </div>
                    {/if}
                    {#if rarityWasAdjustedForEnchantments}
                        <div class="field-hint">{$t("rarityAdjustedHint")}</div>
                    {/if}
                    {#if isRingItem}
                        <div class="field-hint">{$t("ringLockedHint")}</div>
                    {:else if modifiersLocked}
                        <div class="field-hint">{$t("uniqueLockedHint")}</div>
                    {/if}
                </section>
            {/if}

            {#if saveError}
                <div class="save-error">{saveError}</div>
            {/if}
        </div>

        <div class="modal-footer">
            {#if mode === "edit"}
                <button class="btn delete-btn" on:click={removeItem}>
                    <Icons name="trash" size={14} />
                    <span>{$t("deleteItem")}</span>
                </button>
            {/if}
            <button class="btn cancel-btn" on:click={close}>{$t("cancel")}</button>
            <button class="btn save-btn" on:click={save}>{$t("apply")}</button>
        </div>
    </div>
</div>

{#if showEnchantSearch && isEquipmentItem}
    <EnchantmentPicker
        {assetGuid}
        excludeGuids={enchantments.map(e => e.guid)}
        on:select={(e) => addEnchantment(e.detail)}
        on:close={() => showEnchantSearch = false}
    />
{/if}

<style>
    .modal-backdrop {
        position: fixed;
        inset: 0;
        background: rgba(0, 0, 0, 0.7);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 500;
    }

    .modal {
        background: var(--bg-panel, #231a0e);
        border: 1px solid var(--border-color, #4a3520);
        border-radius: 10px;
        width: 520px;
        max-width: 95vw;
        max-height: 85vh;
        display: flex;
        flex-direction: column;
        box-shadow: 0 8px 40px rgba(0, 0, 0, 0.8);
    }

    .modal-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 14px 16px 12px;
        border-bottom: 1px solid var(--border-color, #4a3520);
        flex-shrink: 0;
    }

    .modal-title {
        font-family: Georgia, serif;
        font-size: 0.95em;
        color: var(--accent-gold, #c8a050);
        margin: 0;
        font-weight: 600;
    }

    .close-btn,
    .remove-btn,
    .move-btn {
        background: none;
        border: none;
        color: var(--text-secondary, #a89070);
        font-size: 0.9em;
        padding: 2px 6px;
        border-radius: 4px;
        font-family: inherit;
    }

    .close-btn:hover,
    .remove-btn:hover,
    .move-btn:hover {
        color: var(--text-primary, #e8d5a3);
    }

    .modal-body {
        flex: 1;
        overflow-y: auto;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 14px;
    }

    .modal-footer {
        display: flex;
        justify-content: flex-end;
        gap: 8px;
        padding: 12px 16px;
        border-top: 1px solid var(--border-color, #4a3520);
    }

    .field-section {
        display: flex;
        flex-direction: column;
        gap: 6px;
    }

    .field-label {
        font-size: 0.72em;
        color: var(--accent-gold, #c8a050);
        text-transform: uppercase;
        letter-spacing: 0.06em;
        font-weight: 600;
        font-family: Georgia, serif;
    }

    .row-fields {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 16px;
    }

    .num-input,
    .field-select,
    .picker-input {
        width: 100%;
        padding: 6px 8px;
        font-size: 0.85em;
        background: var(--bg-card, #2d2010);
        border: 1px solid var(--border-color, #4a3520);
        border-radius: 4px;
        color: var(--text-primary, #e8d5a3);
        font-family: inherit;
    }

    .num-input {
        font-family: var(--font-mono);
        text-align: right;
    }

    .num-input:focus,
    .field-select:focus,
    .picker-input:focus {
        border-color: var(--accent-gold, #c8a050);
        outline: none;
    }

    .selected-asset,
    .enchant-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 6px 8px;
        background: var(--bg-card, #2d2010);
        border: 1px solid var(--border-color, #4a3520);
        border-radius: 4px;
    }

    .selected-meta,
    .enchant-actions {
        display: flex;
        align-items: center;
        gap: 8px;
    }

    .modifier-copy {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
    }

    .selected-name,
    .enchant-name {
        font-size: 0.82em;
        color: var(--text-primary, #e8d5a3);
    }

    .picker-popup {
        display: flex;
        flex-direction: column;
        gap: 8px;
    }

    .picker-list {
        display: flex;
        flex-direction: column;
        gap: 4px;
        max-height: 220px;
        overflow-y: auto;
    }

    .picker-row,
    .small-btn,
    .btn {
        border: 1px solid var(--border-color, #4a3520);
        background: var(--bg-card, #2d2010);
        color: var(--text-primary, #e8d5a3);
        border-radius: 4px;
        padding: 6px 8px;
        font-family: inherit;
    }

    .picker-row:disabled,
    .small-btn:disabled,
    .btn:disabled,
    .field-select:disabled,
    .num-input:disabled {
        opacity: 0.65;
        cursor: not-allowed;
    }

    .picker-row {
        display: flex;
        align-items: center;
        gap: 8px;
        justify-content: space-between;
        text-align: left;
    }

    .picker-primary {
        display: flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
    }

    .picker-tag {
        flex-shrink: 0;
        font-size: 0.72em;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: var(--accent-gold, #c8a050);
    }

    .facet-tag {
        color: #7cc6ff;
    }

    .catalog-link,
    .modifier-effect,
    .modifier-restriction {
        font-size: 0.76em;
        color: var(--text-secondary, #a89070);
    }

    .catalog-link {
        color: var(--accent-gold, #c8a050);
        text-decoration: none;
    }

    .catalog-link:hover {
        text-decoration: underline;
    }

    .modifier-header-line {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
    }

    .static-row,
    .facet-card {
        align-items: flex-start;
    }

    .small-btn.primary,
    .save-btn {
        border-color: var(--accent-gold, #c8a050);
        color: var(--accent-gold, #c8a050);
    }

    .delete-btn {
        margin-right: auto;
        border-color: #9d3d3d;
        color: #ff8e8e;
        background: rgba(157, 61, 61, 0.2);
    }

    .picker-icon {
        width: 28px;
        height: 28px;
        object-fit: contain;
        flex-shrink: 0;
    }

    .enchant-list {
        display: flex;
        flex-direction: column;
        gap: 6px;
    }

    .enchant-empty,
    .picker-empty {
        font-size: 0.78em;
        color: var(--text-secondary, #a89070);
        padding: 6px 2px;
    }

    .roll-control {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 4px;
    }

    .roll-slider {
        flex: 1;
        accent-color: var(--accent-gold, #c8a050);
        cursor: pointer;
    }

    .roll-number {
        width: 54px;
        padding: 3px 6px;
        font-size: 0.82em;
        background: var(--bg-card, #2d2010);
        border: 1px solid var(--border-color, #4a3520);
        border-radius: 4px;
        color: var(--text-primary, #e8d5a3);
        font-family: var(--font-mono);
        text-align: right;
    }

    .roll-number:focus {
        border-color: var(--accent-gold, #c8a050);
        outline: none;
    }

    .field-hint {
        font-size: 0.78em;
        color: var(--text-secondary, #a89070);
        line-height: 1.35;
    }

    .exalt-control {
        display: flex;
        align-items: center;
        gap: 4px;
        margin-top: 4px;
    }

    .exalt-btn {
        background: var(--bg-card, #2d2010);
        border: 1px solid var(--border-color, #4a3520);
        color: var(--accent-gold, #c8a050);
        border-radius: 4px;
        width: 22px;
        height: 22px;
        font-size: 0.8em;
        padding: 0;
        line-height: 1;
        font-family: inherit;
    }

    .exalt-btn:disabled {
        opacity: 0.35;
        cursor: not-allowed;
    }

    .exalt-stars {
        font-size: 0.82em;
        color: var(--accent-gold, #c8a050);
        min-width: 20px;
    }

    .exalt-total {
        font-size: 0.78em;
        color: var(--text-secondary, #a89070);
        margin-top: 4px;
    }

    .save-error {
        font-size: 0.78em;
        color: #ffb0b0;
    }

    .fixed-badge {
        display: inline-flex;
        align-items: center;
        gap: 3px;
        margin-left: 6px;
        padding: 1px 6px;
        border-radius: 999px;
        font-size: 0.85em;
        font-weight: 500;
        color: var(--text-secondary);
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        vertical-align: middle;
    }

    .num-input:disabled,
    .field-select:disabled {
        opacity: 0.65;
        cursor: not-allowed;
    }

    .picker-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
        margin-bottom: 6px;
    }

    .picker-chip {
        padding: 2px 8px;
        font-size: 0.72em;
        border-radius: 999px;
        border: 1px solid var(--border-subtle);
        background: var(--bg-base);
        color: var(--text-secondary);
    }

    .picker-chip.active {
        border-color: var(--accent-gold);
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
    }

    .picker-search-row {
        display: flex;
        align-items: center;
        gap: 8px;
    }

    .picker-count {
        font-size: 0.72em;
        color: var(--text-muted);
        white-space: nowrap;
        flex-shrink: 0;
    }

    .picker-tag.tier-magical {
        color: #8ab8ff;
        border-color: rgba(79, 148, 255, 0.45);
        background: rgba(79, 148, 255, 0.14);
    }

    .picker-tag.tier-plagued {
        color: #d7a6ff;
        border-color: rgba(184, 92, 255, 0.45);
        background: rgba(184, 92, 255, 0.14);
    }

    .picker-tag.tier-plaguedTradeoff {
        color: #ffb0aa;
        border-color: rgba(224, 98, 91, 0.45);
        background: rgba(224, 98, 91, 0.14);
    }

    .picker-tag.tier-facets {
        color: #8ee5d4;
        border-color: rgba(86, 198, 178, 0.45);
        background: rgba(86, 198, 178, 0.13);
    }

    .picker-tag.tier-unique {
        color: #f6cd6d;
        border-color: rgba(240, 180, 41, 0.48);
        background: rgba(240, 180, 41, 0.13);
    }

    .picker-tag.tier-old {
        color: var(--text-muted);
    }
</style>
