<script lang="ts">
    import { catalogTarget } from "./bridge";
    import {
        loadCatalog,
        searchCatalog,
        getScriptTypes,
        getAssetByGuid,
        getEquipmentTargetByGuid,
        getLocalizedAssetName,
        getLocalizedModifierEffect,
        getLocalizedModifierTitle,
        getModifierDetailByGuid,
        getPreexistingModifiersForAsset,
        getSiteUrl,
        type CatalogRow,
        type AssetDetail,
    } from "./catalog";
    import { getAssetPlaceholderIcon, getAssetTypeLabel, getRarityLabel } from "./inventory-assets";
    import {
        ARMOR_WEIGHT_FILTERS,
        SUB_FILTERS,
        getChipLabel,
        matchesItemSubFilter,
        type ItemCategory,
    } from "./item-filters";
    import { getEnchantTierLabel, locale, t, type MessageKey } from "./i18n";
    import ItemStatsCard from "./ItemStatsCard.svelte";
    import Icons from "./Icons.svelte";

    type CatalogCategory = Exclude<ItemCategory, "equipped">;

    const CATEGORY_CHIPS: Array<{ id: CatalogCategory; labelKey: MessageKey }> = [
        { id: "all", labelKey: "filterAll" },
        { id: "weapon", labelKey: "filterWeapon" },
        { id: "armor", labelKey: "filterArmor" },
        { id: "ring", labelKey: "filterRing" },
        { id: "rune", labelKey: "filterRune" },
        { id: "gem", labelKey: "filterGem" },
        { id: "consumable", labelKey: "filterConsumable" },
        { id: "material", labelKey: "filterMaterial" },
        { id: "house", labelKey: "filterHouse" },
        { id: "recipe", labelKey: "filterRecipe" },
        { id: "enchantment", labelKey: "filterEnchantment" },
    ];

    let query = "";
    let selectedType = "";
    let activeCategory: CatalogCategory = "all";
    let activeSubFilter = "all";
    let activeArmorWeight = "all";
    let rarityFilter = -1;
    let scriptTypes: string[] = [];
    let results: CatalogRow[] = [];
    let currentPage = 0;
    const pageSize = 30;
    let catalogLoading = false;
    let catalogReady = false;
    let searching = false;
    let error = "";
    let debounceTimer: ReturnType<typeof setTimeout>;

    $: pagedResults = results.slice(currentPage * pageSize, (currentPage + 1) * pageSize);
    $: totalPages = Math.ceil(results.length / pageSize);
    $: activeSubOptions = selectedType ? [] : (SUB_FILTERS[activeCategory] ?? []);
    $: hasActiveFilters =
        query.trim() !== "" ||
        selectedType !== "" ||
        activeCategory !== "all" ||
        activeSubFilter !== "all" ||
        activeArmorWeight !== "all" ||
        rarityFilter !== -1;

    let selectedAsset: AssetDetail | null = null;
    let assetLoading = false;
    let selectedEquipment: ReturnType<typeof getEquipmentTargetByGuid> = null;
    let selectedModifier: ReturnType<typeof getModifierDetailByGuid> = null;
    let selectedLoadout: ReturnType<typeof getPreexistingModifiersForAsset> = [];

    let _catalogPromise: Promise<void> | null = null;

    function ensureCatalog(): Promise<void> {
        if (!_catalogPromise) {
            _catalogPromise = (async () => {
                if (catalogReady) return;
                catalogLoading = true;
                error = "";
                try {
                    await loadCatalog();
                    catalogReady = true;
                    scriptTypes = getScriptTypes();
                } catch (e) {
                    error = String(e);
                } finally {
                    catalogLoading = false;
                }
            })();
        }
        return _catalogPromise;
    }

    void ensureCatalog();

    async function openDetail(guid: string) {
        if (!catalogReady) {
            await ensureCatalog();
        }
        selectedAsset = null;
        assetLoading = true;
        try {
            selectedAsset = getAssetByGuid(guid);
            selectedEquipment = getEquipmentTargetByGuid(guid);
            selectedModifier = getModifierDetailByGuid(guid);
            selectedLoadout = getPreexistingModifiersForAsset(guid, "", 20);
        } catch {
            selectedAsset = null;
            selectedEquipment = null;
            selectedModifier = null;
            selectedLoadout = [];
        } finally {
            assetLoading = false;
        }
    }

    $: if ($catalogTarget !== null) {
        void openDetail($catalogTarget);
        catalogTarget.set(null);
    }

    function doSearch(q: string, type: string) {
        if (!catalogReady) return;
        const hasAnyFilter =
            Boolean(q.trim()) ||
            Boolean(type) ||
            activeCategory !== "all" ||
            rarityFilter !== -1;
        if (!hasAnyFilter) {
            results = [];
            currentPage = 0;
            return;
        }
        searching = true;
        error = "";
        try {
            const raw = searchCatalog(q.trim(), 2600, type);
            results = raw.filter((row) => {
                if (rarityFilter !== -1 && row.defaultRarity !== rarityFilter) return false;
                if (type) return true;
                return matchesItemSubFilter(
                    { scriptType: row.scriptType, subtype: row.subtype, handling: row.handling },
                    activeCategory,
                    activeSubFilter,
                    activeArmorWeight,
                );
            });
            currentPage = 0;
        } catch (e) {
            error = String(e);
        } finally {
            searching = false;
        }
    }

    function onInput() {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => doSearch(query, selectedType), 220);
    }

    function onTypeChange() {
        clearTimeout(debounceTimer);
        if (selectedType) {
            activeCategory = "all";
            activeSubFilter = "all";
            activeArmorWeight = "all";
        }
        doSearch(query, selectedType);
    }

    function selectCategory(cat: CatalogCategory) {
        selectedType = "";
        activeCategory = cat;
        activeSubFilter = "all";
        activeArmorWeight = "all";
        doSearch(query, "");
    }

    function clearFilters() {
        query = "";
        selectedType = "";
        activeCategory = "all";
        activeSubFilter = "all";
        activeArmorWeight = "all";
        rarityFilter = -1;
        doSearch("", "");
    }

    function isObject(v: unknown): v is Record<string, unknown> {
        return typeof v === "object" && v !== null && !Array.isArray(v);
    }
</script>

<div class="catalog" class:has-detail={selectedAsset !== null || assetLoading}>
    <div class="main-pane">
        <div class="search-bar">
            <div class="search-input-wrap">
                <Icons name="search" size={14} className="search-ico" />
                <input
                    class="search-input"
                    type="text"
                    bind:value={query}
                    on:input={onInput}
                    placeholder={$t("catalogSearchPlaceholder")}
                    disabled={!catalogReady && !catalogLoading}
                />
            </div>
            <select
                class="type-select"
                bind:value={rarityFilter}
                on:change={() => doSearch(query, selectedType)}
                disabled={!catalogReady}
                aria-label={$t("rarityLabel")}
            >
                <option value={-1}>{$t("rarityAll")}</option>
                <option value={0}>{getRarityLabel(0, $locale)}</option>
                <option value={1}>{getRarityLabel(1, $locale)}</option>
                <option value={2}>{getRarityLabel(2, $locale)}</option>
                <option value={3}>{getRarityLabel(3, $locale)}</option>
            </select>
            <select
                class="type-select"
                bind:value={selectedType}
                on:change={onTypeChange}
                disabled={!catalogReady || scriptTypes.length === 0}
            >
                <option value="">{$t("catalogAllTypes")}</option>
                {#each scriptTypes as st}
                    <option value={st}>{getAssetTypeLabel(st, $locale)}</option>
                {/each}
            </select>
        </div>

        {#if catalogReady}
            <div class="chip-row">
                {#each CATEGORY_CHIPS as chip (chip.id)}
                    <button
                        class="filter-chip"
                        class:active={activeCategory === chip.id && !selectedType}
                        on:click={() => selectCategory(chip.id)}
                    >
                        {$t(chip.labelKey)}
                    </button>
                {/each}
                {#if hasActiveFilters}
                    <button class="clear-chip" on:click={clearFilters}>
                        <Icons name="close" size={11} />
                        <span>{$t("clearFilters")}</span>
                    </button>
                {/if}
                {#if results.length > 0}
                    <span class="match-count tabular">{$t("catalogTotal", { n: results.length })}</span>
                {/if}
            </div>
            {#if activeSubOptions.length > 0}
                <div class="sub-chip-row">
                    {#each activeSubOptions as opt (opt.id)}
                        <button
                            class="sub-chip"
                            class:active={activeSubFilter === opt.id}
                            on:click={() => { activeSubFilter = opt.id; doSearch(query, ""); }}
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
                                on:click={() => { activeArmorWeight = opt.id; doSearch(query, ""); }}
                            >
                                {getChipLabel(opt, $locale)}
                            </button>
                        {/each}
                    {/if}
                </div>
            {/if}
        {/if}

        {#if catalogLoading}
            <div class="status">{$t("catalogLoading")}</div>
        {:else if error}
            <div class="error">{error}</div>
        {:else if !catalogReady}
            <div class="status">{$t("catalogNoResults")}</div>
        {:else if (query || selectedType) && results.length === 0 && !searching}
            <div class="status">{$t("catalogNoResults")}</div>
        {:else if results.length > 0}
            <div class="table-wrap">
                <table class="results">
                    <thead>
                        <tr>
                            <th class="icon-th"></th>
                            <th>{$t("catalogColNameZh")}</th>
                            <th>{$t("catalogColNameEn")}</th>
                            <th>{$t("catalogColType")}</th>
                            <th>{$t("catalogColGuid")}</th>
                        </tr>
                    </thead>
                    <tbody>
                        {#each pagedResults as row (row.guid)}
                            <tr
                                class:selected={selectedAsset?.guid === row.guid}
                                on:click={() => openDetail(row.guid)}
                            >
                                <td class="icon-td">
                                    {#if row.icon}
                                        <img class="item-icon" src={row.icon} alt={row.displayName} loading="lazy" />
                                    {:else}
                                        <span class="placeholder-icon">
                                            <Icons name={getAssetPlaceholderIcon(row.scriptType)} size={20} strokeWidth={1.5} />
                                        </span>
                                    {/if}
                                </td>
                                <td class="zh-col">{row.displayNameZh || "—"}</td>
                                <td class="en-col">{row.displayName || row.name}</td>
                                <td class="type-col">
                                    <span class="type-pill">{getAssetTypeLabel(row.scriptType, $locale)}</span>
                                </td>
                                <td class="mono guid-col tabular">{row.guid}</td>
                            </tr>
                        {/each}
                    </tbody>
                </table>
            </div>

            {#if totalPages > 1}
                <div class="pagination">
                    <button
                        class="page-btn"
                        disabled={currentPage === 0}
                        on:click={() => (currentPage -= 1)}
                    >
                        {$t("catalogPrev")}
                    </button>
                    <span class="page-info tabular">
                        {currentPage + 1} / {totalPages} · {$t("catalogTotal", { n: results.length })}
                    </span>
                    <button
                        class="page-btn"
                        disabled={currentPage >= totalPages - 1}
                        on:click={() => (currentPage += 1)}
                    >
                        {$t("catalogNext")}
                    </button>
                </div>
            {/if}
        {:else}
            <div class="status">{$t("catalogEmptyHint")}</div>
        {/if}
    </div>

    {#if assetLoading}
        <aside class="detail-pane">
            <div class="detail-loading">{$t("bootLoading")}</div>
        </aside>
    {:else if selectedAsset}
        <aside class="detail-pane">
            <div class="detail-header">
                {#if selectedAsset.icon}
                    <img class="detail-icon" src={selectedAsset.icon} alt={selectedAsset.displayName} />
                {:else}
                    <div class="detail-icon-fallback">
                        <Icons name={getAssetPlaceholderIcon(selectedAsset.scriptType)} size={26} />
                    </div>
                {/if}
                <div class="detail-title">
                    <h2 class="detail-name">
                        {getLocalizedAssetName(selectedAsset, $locale)}
                    </h2>
                    {#if selectedAsset.displayNameZh && selectedAsset.displayName}
                        <div class="detail-sub">{selectedAsset.displayName}</div>
                    {/if}
                    {#if selectedAsset.scriptType}
                        <span class="detail-type-badge">
                            {getAssetTypeLabel(selectedAsset.scriptType, $locale)}
                        </span>
                    {/if}
                </div>
                <button class="close-btn" on:click={() => (selectedAsset = null)} aria-label={$t("cancel")}>
                    <Icons name="close" size={16} />
                </button>
            </div>

            {#if selectedAsset.descriptionZh}
                <p class="detail-desc">{selectedAsset.descriptionZh}</p>
            {/if}

            {#if selectedAsset.stats}
                <ItemStatsCard asset={selectedAsset} />
            {/if}

            <div class="detail-fields">
                <table class="field-table">
                    <tbody>
                        <tr><td class="field-key">{$t("catalogColGuid")}</td><td class="field-val mono tabular">{selectedAsset.guid}</td></tr>
                        <tr><td class="field-key">Key</td><td class="field-val mono">{selectedAsset.name}</td></tr>
                        {#if selectedAsset.sitePath}
                            <tr>
                                <td class="field-key">Wiki</td>
                                <td class="field-val">
                                    <a class="detail-link" href={getSiteUrl(selectedAsset.sitePath)} target="_blank" rel="noreferrer">
                                        {$t("catalogOpenSite")}
                                    </a>
                                </td>
                            </tr>
                        {/if}
                    </tbody>
                </table>

                {#if selectedEquipment}
                    <div class="extra-header">{$t("catalogExtraEquip")}</div>
                    <table class="field-table">
                        <tbody>
                            <tr><td class="field-key">{$t("catalogDetailTarget")}</td><td class="field-val">{selectedEquipment.targetKind}{selectedEquipment.targetSubkind ? ` / ${selectedEquipment.targetSubkind}` : ""}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailHandling")}</td><td class="field-val">{selectedEquipment.handling ?? "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailRuneSlots")}</td><td class="field-val tabular">{selectedEquipment.runeSlots ?? "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailGemSlots")}</td><td class="field-val tabular">{selectedEquipment.gemSlots ?? "—"}</td></tr>
                        </tbody>
                    </table>
                {/if}

                {#if selectedModifier}
                    <div class="extra-header">{$t("catalogExtraMod")}</div>
                    <table class="field-table">
                        <tbody>
                            <tr><td class="field-key">{$t("catalogDetailKind")}</td><td class="field-val">{selectedModifier.modifierKind ?? "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailTier")}</td><td class="field-val">{getEnchantTierLabel(selectedModifier.enchantTier, $locale) || "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailTitleZh")}</td><td class="field-val">{selectedModifier.titleZh ?? "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailTitleEn")}</td><td class="field-val">{selectedModifier.title}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailFacet")}</td><td class="field-val">{selectedModifier.isFacet ? $t("yes") : $t("no")}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailEffect")}</td><td class="field-val">{getLocalizedModifierEffect(selectedModifier, $locale) ?? "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailDesc")}</td><td class="field-val">{selectedModifier.descriptionZh ?? selectedModifier.descriptionText ?? "—"}</td></tr>
                            <tr><td class="field-key">{$t("catalogDetailOnlyOn")}</td><td class="field-val">{selectedModifier.onlyOnItems ?? "—"}</td></tr>
                        </tbody>
                    </table>
                {/if}

                {#if selectedLoadout.length > 0}
                    <div class="extra-header">{$t("catalogExtraLoadout")}</div>
                    <table class="field-table">
                        <tbody>
                            {#each selectedLoadout as modifier}
                                <tr>
                                    <td class="field-key">{modifier.modifierKind}</td>
                                    <td class="field-val">{getLocalizedModifierTitle(modifier, $locale)}</td>
                                </tr>
                            {/each}
                        </tbody>
                    </table>
                {/if}

                {#if selectedAsset.data && Object.keys(selectedAsset.data).length > 0}
                    <div class="extra-header">{$t("catalogExtraRaw")}</div>
                    <table class="field-table">
                        <tbody>
                            {#each Object.entries(selectedAsset.data) as [k, v]}
                                <tr>
                                    <td class="field-key">{k}</td>
                                    <td class="field-val">
                                        {#if isObject(v) || Array.isArray(v)}
                                            <pre class="field-pre">{JSON.stringify(v, null, 2)}</pre>
                                        {:else}
                                            <span class="mono">{v}</span>
                                        {/if}
                                    </td>
                                </tr>
                            {/each}
                        </tbody>
                    </table>
                {/if}
            </div>
        </aside>
    {/if}
</div>

<style>
    .catalog {
        height: 100%;
        display: flex;
        overflow: hidden;
        background: var(--bg-base);
    }

    .main-pane {
        flex: 1 1 60%;
        min-width: 0;
        display: flex;
        flex-direction: column;
        padding: 14px 18px;
        gap: 12px;
        overflow: hidden;
    }

    .search-bar {
        display: flex;
        align-items: center;
        gap: 10px;
        flex-shrink: 0;
    }

    .search-input-wrap {
        position: relative;
        flex: 1;
        display: flex;
        align-items: center;
    }

    .search-input-wrap :global(.search-ico) {
        position: absolute;
        left: 10px;
        color: var(--text-muted);
        pointer-events: none;
    }

    .search-input {
        width: 100%;
        padding: 8px 12px 8px 32px;
        background: var(--bg-panel);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-size: 0.85em;
        font-family: inherit;
    }

    .search-input:focus {
        border-color: var(--accent-gold);
        outline: none;
    }

    .type-select {
        padding: 8px 10px;
        background: var(--bg-panel);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-size: 0.83em;
        font-family: inherit;
    }

    .chip-row {
        display: flex;
        align-items: center;
        gap: 6px;
        flex-wrap: wrap;
        flex-shrink: 0;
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
        font-size: 0.74em;
        color: var(--text-muted);
    }

    .sub-chip-row {
        display: flex;
        align-items: center;
        gap: 5px;
        flex-wrap: wrap;
        flex-shrink: 0;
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

    .table-wrap {
        flex: 1;
        overflow: auto;
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-md);
        background: var(--bg-panel);
    }

    .results {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.84em;
    }

    .results thead th {
        position: sticky;
        top: 0;
        background: var(--bg-card);
        color: var(--text-secondary);
        font-weight: 600;
        font-size: 0.78em;
        text-align: left;
        padding: 9px 10px;
        border-bottom: 1px solid var(--border-color);
        z-index: 1;
    }

    .results tbody tr {
        cursor: pointer;
        border-bottom: 1px solid var(--border-subtle);
        transition: background 0.12s;
    }

    .results tbody tr:hover {
        background: var(--bg-card);
    }

    .results tbody tr.selected {
        background: var(--accent-gold-dim);
    }

    .results td {
        padding: 7px 10px;
        vertical-align: middle;
    }

    .icon-th,
    .icon-td {
        width: 44px;
        text-align: center;
    }

    .item-icon {
        width: 30px;
        height: 30px;
        object-fit: contain;
        display: block;
        margin: 0 auto;
    }

    .placeholder-icon {
        color: var(--text-muted);
        display: inline-flex;
    }

    .zh-col {
        color: var(--text-primary);
        font-weight: 500;
    }

    .en-col {
        color: var(--text-secondary);
    }

    .type-pill {
        font-size: 0.76em;
        color: var(--accent-info);
        background: var(--accent-info-dim);
        border: 1px solid rgba(108, 180, 238, 0.25);
        padding: 2px 7px;
        border-radius: 999px;
        white-space: nowrap;
    }

    .guid-col {
        color: var(--text-muted);
        font-size: 0.78em;
    }

    .mono {
        font-family: var(--font-mono);
    }

    .pagination {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        flex-shrink: 0;
    }

    .page-btn {
        padding: 5px 12px;
        font-size: 0.8em;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-primary);
    }

    .page-btn:disabled {
        opacity: 0.45;
        cursor: not-allowed;
    }

    .page-info {
        font-size: 0.8em;
        color: var(--text-secondary);
    }

    .status {
        padding: 40px 20px;
        text-align: center;
        color: var(--text-secondary);
        font-size: 0.88em;
    }

    .error {
        padding: 12px 14px;
        border-radius: var(--radius-sm);
        background: var(--accent-danger-dim);
        color: var(--accent-danger);
        font-size: 0.84em;
    }

    .detail-pane {
        flex: 0 0 38%;
        min-width: 300px;
        max-width: 480px;
        background: var(--bg-panel);
        border-left: 1px solid var(--border-color);
        padding: 16px;
        overflow-y: auto;
        display: flex;
        flex-direction: column;
        gap: 14px;
    }

    .detail-loading {
        color: var(--text-secondary);
        padding: 20px;
    }

    .detail-header {
        display: flex;
        align-items: flex-start;
        gap: 12px;
        padding-bottom: 12px;
        border-bottom: 1px solid var(--border-subtle);
    }

    .detail-icon,
    .detail-icon-fallback {
        width: 52px;
        height: 52px;
        object-fit: contain;
        flex-shrink: 0;
        border-radius: var(--radius-sm);
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        display: flex;
        align-items: center;
        justify-content: center;
        color: var(--text-muted);
    }

    .detail-title {
        flex: 1;
        min-width: 0;
    }

    .detail-name {
        font-family: var(--font-serif);
        font-size: 1.08em;
        font-weight: 600;
        margin: 0;
        color: var(--accent-gold);
        word-break: break-word;
    }

    .detail-sub {
        font-size: 0.8em;
        color: var(--text-secondary);
        margin-top: 2px;
    }

    .detail-type-badge {
        display: inline-block;
        margin-top: 6px;
        font-size: 0.72em;
        color: var(--accent-info);
        background: var(--accent-info-dim);
        padding: 2px 7px;
        border-radius: 999px;
    }

    .detail-desc {
        margin: 0;
        font-size: 0.84em;
        line-height: 1.55;
        color: var(--text-primary);
        padding: 10px 12px;
        border-radius: var(--radius-sm);
        background: var(--bg-card);
        border-left: 2px solid var(--accent-gold);
    }

    .close-btn {
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-secondary);
        padding: 4px;
        border-radius: var(--radius-sm);
    }

    .close-btn:hover {
        color: var(--text-primary);
        background: var(--bg-card);
    }

    .extra-header {
        font-size: 0.76em;
        font-weight: 600;
        color: var(--accent-gold);
        margin-top: 10px;
        padding-bottom: 4px;
        border-bottom: 1px solid var(--border-subtle);
    }

    .field-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.8em;
    }

    .field-table td {
        padding: 5px 6px;
        vertical-align: top;
        border-bottom: 1px solid var(--border-subtle);
    }

    .field-key {
        color: var(--text-secondary);
        white-space: nowrap;
        width: 30%;
    }

    .field-val {
        color: var(--text-primary);
        word-break: break-word;
    }

    .detail-link {
        color: var(--accent-gold);
        text-decoration: none;
    }

    .detail-link:hover {
        text-decoration: underline;
    }

    .field-pre {
        margin: 0;
        white-space: pre-wrap;
        word-break: break-word;
        font-family: var(--font-mono);
        font-size: 0.85em;
        color: var(--accent-info);
        background: var(--bg-base);
        padding: 6px 8px;
        border-radius: var(--radius-sm);
    }
</style>
