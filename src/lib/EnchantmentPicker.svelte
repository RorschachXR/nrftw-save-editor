<script lang="ts">
    import { createEventDispatcher } from "svelte";
    import {
        getLocalizedModifierEffect,
        getLocalizedModifierTitle,
        searchAllEnchantments,
        searchCompatibleEnchantmentsForAsset,
        type AllEnchantmentRow,
        type CompatibleEnchantmentRow,
        type EnchantmentCompatibility,
    } from "./catalog";
    import { getEnchantTierLabel, locale, t } from "./i18n";
    import Icons from "./Icons.svelte";

    export let assetGuid: string;
    export let excludeGuids: string[] = [];

    const dispatch = createEventDispatcher<{
        close: void;
        select: CompatibleEnchantmentRow;
    }>();

    type TierFilter = "all" | "magical" | "plagued" | "plaguedTradeoff" | "facets";
    type PickerRow = CompatibleEnchantmentRow & { compatibility?: EnchantmentCompatibility };

    let query = "";
    let tierFilter: TierFilter = "all";
    let showAllMode = false;
    let results: PickerRow[] = [];

    $: if (assetGuid || showAllMode || tierFilter) {
        search();
    }

    function search() {
        const raw: PickerRow[] = showAllMode
            ? searchAllEnchantments(query, assetGuid, 700)
            : searchCompatibleEnchantmentsForAsset(assetGuid, query, 300).map((r) => ({
                  ...r,
                  compatibility: "compatible" as EnchantmentCompatibility,
              }));

        results = raw.filter((row) => {
            if (excludeGuids.includes(row.guid)) return false;
            if (tierFilter === "magical" && row.enchantTier !== "magical") return false;
            if (tierFilter === "plagued" && row.enchantTier !== "plagued") return false;
            if (
                tierFilter === "plaguedTradeoff" &&
                !(row.enchantTier === "plaguedTradeoff" || row.rollIsNegative)
            )
                return false;
            if (tierFilter === "facets" && row.enchantTier !== "facets") return false;
            return true;
        });
    }

    function select(row: PickerRow) {
        dispatch("select", row);
    }

    function close() {
        dispatch("close");
    }
</script>

<div class="modal-backdrop" on:click={close} role="presentation">
    <div
        class="modal"
        on:click|stopPropagation
        role="dialog"
        aria-modal="true"
        aria-label={$t("selectEnchantTitle")}
        tabindex="-1"
        on:keydown={(e) => e.key === "Escape" && close()}
    >
        <div class="modal-header">
            <div class="title-group">
                <h2 class="modal-title">{$t("selectEnchantTitle")}</h2>
                <span class="count-pill tabular">{$t("enchantCountSummary", { n: results.length })}</span>
            </div>
            <button class="close-btn" on:click={close} aria-label={$t("cancel")}>
                <Icons name="close" size={16} />
            </button>
        </div>
        <div class="modal-body">
            <div class="search-wrap">
                <Icons name="search" size={14} className="search-ico" />
                <input
                    class="picker-input"
                    type="text"
                    placeholder={$t("searchEnchantPlaceholder")}
                    bind:value={query}
                    on:input={search}
                />
                {#if query}
                    <button class="clear-search" on:click={() => { query = ""; search(); }} aria-label={$t("clearFilters")}>
                        <Icons name="close" size={12} />
                    </button>
                {/if}
            </div>

            <div class="filter-bar">
                <div class="chip-group">
                    <button class="chip" class:active={tierFilter === "all"} on:click={() => (tierFilter = "all")}>
                        {$t("enchantTierAll")}
                    </button>
                    <button class="chip blue" class:active={tierFilter === "magical"} on:click={() => (tierFilter = "magical")}>
                        {$t("enchantTierMagical")}
                    </button>
                    <button class="chip purple" class:active={tierFilter === "plagued"} on:click={() => (tierFilter = "plagued")}>
                        {$t("enchantTierPlagued")}
                    </button>
                    <button class="chip neg" class:active={tierFilter === "plaguedTradeoff"} on:click={() => (tierFilter = "plaguedTradeoff")}>
                        {$t("enchantTierTradeoff")}
                    </button>
                    <button class="chip facet" class:active={tierFilter === "facets"} on:click={() => (tierFilter = "facets")}>
                        {$t("enchantTierFacet")}
                    </button>
                </div>

                <div class="chip-group">
                    <button class="chip" class:active={!showAllMode} on:click={() => (showAllMode = false)}>
                        {$t("enchantScopeCompatible")}
                    </button>
                    <button class="chip warn" class:active={showAllMode} on:click={() => (showAllMode = true)}>
                        {$t("enchantScopeAll")}
                    </button>
                </div>
            </div>

            {#if showAllMode}
                <div class="scope-warning" role="note">
                    <Icons name="alert" size={13} />
                    <span>{$t("enchantScopeAllWarn")}</span>
                </div>
            {/if}

            <div class="picker-list">
                {#each results as row (row.guid)}
                    {@const title = getLocalizedModifierTitle(row, $locale)}
                    {@const effect = getLocalizedModifierEffect(row, $locale)}
                    <button class="picker-row" class:negative-row={row.rollIsNegative} on:click={() => select(row)}>
                        <div class="picker-primary">
                            {#if row.icon}
                                <img src={row.icon} alt="" class="picker-icon" />
                            {/if}
                            <div class="picker-text">
                                <span class="picker-name">{title}</span>
                                {#if effect && effect !== title}
                                    <span class="picker-effect">{effect}</span>
                                {/if}
                                {#if $locale === "zh" && row.displayName && row.displayName !== title}
                                    <span class="picker-en">{row.displayName}</span>
                                {/if}
                            </div>
                        </div>
                        <div class="picker-badges">
                            {#if row.enchantTier}
                                <span class="picker-badge tier-{row.enchantTier}">{getEnchantTierLabel(row.enchantTier, $locale)}</span>
                            {/if}
                            {#if row.rollIsNegative && row.enchantTier !== "plaguedTradeoff"}
                                <span class="picker-badge neg">{$t("enchantBadgeNegative")}</span>
                            {/if}
                            {#if showAllMode && row.compatibility === "other_slot"}
                                <span class="picker-badge warn">{$t("enchantBadgeOtherSlot")}</span>
                            {:else if showAllMode && row.compatibility === "unindexed"}
                                <span class="picker-badge muted">{$t("enchantBadgeUnindexed")}</span>
                            {/if}
                            {#if row.onlyOnItems && row.onlyOnItems !== "Regular Item"}
                                <span class="picker-badge">{$t("onlyOnPrefix")}{row.onlyOnItems}</span>
                            {/if}
                        </div>
                    </button>
                {:else}
                    <div class="picker-empty">{$t("noEnchantsFound")}</div>
                {/each}
            </div>
        </div>
    </div>
</div>

<style>
    .modal-backdrop {
        position: fixed;
        inset: 0;
        background: rgba(8, 6, 4, 0.78);
        backdrop-filter: blur(3px);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 600;
        padding: 16px;
    }

    .modal {
        background: var(--bg-panel);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-md);
        width: 560px;
        max-width: 96vw;
        max-height: 86vh;
        display: flex;
        flex-direction: column;
        box-shadow: var(--shadow-lg);
    }

    .modal-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 14px 16px;
        border-bottom: 1px solid var(--border-subtle);
        flex-shrink: 0;
    }

    .title-group {
        display: flex;
        align-items: center;
        gap: 8px;
    }

    .modal-title {
        font-family: var(--font-serif);
        font-size: 1em;
        color: var(--accent-gold);
        margin: 0;
        font-weight: 600;
    }

    .count-pill {
        font-family: var(--font-mono);
        font-size: 0.72em;
        padding: 2px 8px;
        border-radius: 999px;
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        color: var(--text-secondary);
    }

    .close-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-secondary);
        padding: 4px;
        border-radius: var(--radius-sm);
    }

    .close-btn:hover {
        color: var(--text-primary);
        background: var(--bg-card);
        border-color: var(--border-subtle);
    }

    .modal-body {
        flex: 1;
        overflow: hidden;
        padding: 12px 16px 14px;
        display: flex;
        flex-direction: column;
        gap: 10px;
    }

    .search-wrap {
        position: relative;
        display: flex;
        align-items: center;
    }

    .search-wrap :global(.search-ico) {
        position: absolute;
        left: 10px;
        color: var(--text-muted);
        pointer-events: none;
    }

    .picker-input {
        width: 100%;
        padding: 8px 28px 8px 32px;
        font-size: 0.85em;
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-family: inherit;
    }

    .picker-input:focus {
        border-color: var(--accent-gold);
        outline: none;
    }

    .clear-search {
        position: absolute;
        right: 8px;
        background: none;
        border: none;
        color: var(--text-muted);
        padding: 2px;
        display: flex;
    }

    .filter-bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
    }

    .chip-group {
        display: flex;
        align-items: center;
        gap: 5px;
        flex-wrap: wrap;
    }

    .chip {
        padding: 3px 9px;
        border-radius: 999px;
        font-size: 0.74em;
        border: 1px solid var(--border-subtle);
        background: var(--bg-card);
        color: var(--text-secondary);
        transition: border-color 0.14s, background 0.14s, color 0.14s;
    }

    .chip.active {
        border-color: var(--accent-gold);
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
        font-weight: 500;
    }

    .chip.blue.active {
        border-color: rgba(79, 148, 255, 0.72);
        background: rgba(79, 148, 255, 0.16);
        color: #8ab8ff;
    }

    .chip.purple.active {
        border-color: rgba(184, 92, 255, 0.72);
        background: rgba(184, 92, 255, 0.16);
        color: #d7a6ff;
    }

    .chip.neg.active {
        border-color: rgba(224, 98, 91, 0.72);
        background: rgba(224, 98, 91, 0.16);
        color: #ffb0aa;
    }

    .chip.facet.active {
        border-color: rgba(86, 198, 178, 0.72);
        background: rgba(86, 198, 178, 0.15);
        color: #8ee5d4;
    }

    .chip.warn.active {
        border-color: rgba(235, 160, 70, 0.7);
        background: rgba(235, 160, 70, 0.15);
        color: #f4be74;
    }

    .scope-warning {
        display: flex;
        align-items: center;
        gap: 6px;
        padding: 7px 10px;
        font-size: 0.75em;
        line-height: 1.4;
        color: #f4be74;
        background: rgba(235, 160, 70, 0.1);
        border: 1px solid rgba(235, 160, 70, 0.3);
        border-radius: var(--radius-sm);
    }

    .picker-list {
        display: flex;
        flex-direction: column;
        gap: 6px;
        overflow-y: auto;
        flex: 1;
        padding-right: 2px;
    }

    .picker-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        text-align: left;
        border: 1px solid var(--border-subtle);
        background: var(--bg-card);
        color: var(--text-primary);
        border-radius: var(--radius-sm);
        padding: 9px 11px;
        transition: border-color 0.15s, background 0.15s;
    }

    .picker-row:hover {
        border-color: var(--accent-gold);
        background: var(--bg-elevated);
    }

    .picker-row.negative-row {
        border-left: 2px solid rgba(184, 92, 255, 0.55);
    }

    .picker-primary {
        display: flex;
        align-items: flex-start;
        gap: 10px;
        min-width: 0;
        flex: 1;
    }

    .picker-icon {
        width: 28px;
        height: 28px;
        object-fit: contain;
        flex-shrink: 0;
        margin-top: 2px;
    }

    .picker-text {
        display: flex;
        flex-direction: column;
        gap: 2px;
        min-width: 0;
    }

    .picker-name {
        font-size: 0.86em;
        font-weight: 500;
        color: var(--text-primary);
    }

    .picker-effect {
        font-size: 0.78em;
        color: var(--accent-gold);
    }

    .picker-en {
        font-size: 0.73em;
        color: var(--text-muted);
    }

    .picker-badges {
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 4px;
        flex-shrink: 0;
    }

    .picker-badge {
        font-size: 0.69em;
        color: var(--text-secondary);
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
        padding: 1px 6px;
        border-radius: 999px;
        white-space: nowrap;
    }

    .picker-badge.neg,
    .picker-badge.tier-plaguedTradeoff {
        color: #ffb0aa;
        border-color: rgba(224, 98, 91, 0.45);
        background: rgba(224, 98, 91, 0.14);
    }

    .picker-badge.tier-magical {
        color: #8ab8ff;
        border-color: rgba(79, 148, 255, 0.45);
        background: rgba(79, 148, 255, 0.14);
    }

    .picker-badge.tier-plagued {
        color: #d7a6ff;
        border-color: rgba(184, 92, 255, 0.45);
        background: rgba(184, 92, 255, 0.14);
    }

    .picker-badge.tier-facets {
        color: #8ee5d4;
        border-color: rgba(86, 198, 178, 0.45);
        background: rgba(86, 198, 178, 0.13);
    }

    .picker-badge.tier-unique {
        color: #f6cd6d;
        border-color: rgba(240, 180, 41, 0.48);
        background: rgba(240, 180, 41, 0.13);
    }

    .picker-badge.tier-gems,
    .picker-badge.tier-rings {
        color: #9cd4ff;
        border-color: rgba(108, 180, 238, 0.4);
        background: rgba(108, 180, 238, 0.12);
    }

    .picker-badge.tier-old {
        color: var(--text-muted);
    }

    .picker-badge.warn {
        color: #f4be74;
        border-color: rgba(235, 160, 70, 0.45);
        background: rgba(235, 160, 70, 0.12);
    }

    .picker-badge.muted {
        color: var(--text-muted);
    }

    .picker-empty {
        font-size: 0.84em;
        color: var(--text-secondary);
        padding: 20px;
        text-align: center;
    }
</style>
