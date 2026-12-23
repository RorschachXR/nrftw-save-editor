<script lang="ts">
    import {
        editStash,
        getRootPrimitives,
        type DocMeta,
    } from "./bridge";
    import { t, type MessageKey } from "./i18n";
    import Icons from "./Icons.svelte";

    export let docs: DocMeta[];

    const STAT_KEYS: Array<{ key: string; labelKey: MessageKey }> = [
        { key: "Level",   labelKey: "statLevel" },
        { key: "XP",      labelKey: "statXP" },
        { key: "Health",  labelKey: "statHealth" },
        { key: "Stamina", labelKey: "statStamina" },
        { key: "Gold",    labelKey: "statGold" },
    ];

    const ATTR_KEYS: Array<{ key: string; labelKey: MessageKey }> = [
        { key: "Strength",     labelKey: "attrStrength" },
        { key: "Dexterity",    labelKey: "attrDexterity" },
        { key: "Intelligence", labelKey: "attrIntelligence" },
        { key: "Faith",        labelKey: "attrFaith" },
        { key: "Focus",        labelKey: "attrFocus" },
        { key: "Load",         labelKey: "attrLoad" },
    ];

    interface FieldEntry {
        key: string;
        labelKey: MessageKey;
        original: number;
        value: number;
        modified: boolean;
    }

    let originalStats: Record<string, number> = {};
    let originalAttrs: Record<string, number> = {};
    let loading = true;
    let lastLoadedDocIndex: number | undefined;

    $: metaDoc = docs.find((d) => d.rootType === "Quantum.CharacterMetadata");
    $: metaDocIdx = metaDoc?.index ?? -1;

    $: if (metaDoc !== undefined && metaDoc.index !== lastLoadedDocIndex) {
        lastLoadedDocIndex = metaDoc.index;
        void loadStats(metaDoc);
    }

    $: stats = STAT_KEYS.map((item): FieldEntry => {
        const orig = originalStats[item.key] ?? 0;
        const raw = $editStash[metaDocIdx]?.[item.key];
        const value = raw !== undefined ? parseInt(raw, 10) : orig;
        return {
            ...item,
            original: orig,
            value: Number.isNaN(value) ? orig : value,
            modified: raw !== undefined && parseInt(raw, 10) !== orig,
        };
    });

    $: attributes = ATTR_KEYS.map((item): FieldEntry => {
        const orig = originalAttrs[item.key] ?? 0;
        const raw = $editStash[metaDocIdx]?.[item.key];
        const value = raw !== undefined ? parseInt(raw, 10) : orig;
        return {
            ...item,
            original: orig,
            value: Number.isNaN(value) ? orig : value,
            modified: raw !== undefined && parseInt(raw, 10) !== orig,
        };
    });

    async function loadStats(doc: DocMeta) {
        loading = true;
        const primitives = await getRootPrimitives(doc.index);
        const map: Record<string, number> = {};
        for (const p of primitives) map[p.path] = parseFloat(p.value);

        const nextStats: Record<string, number> = {};
        for (const k of STAT_KEYS) nextStats[k.key] = Math.round(map[k.key] ?? 0);
        const nextAttrs: Record<string, number> = {};
        for (const k of ATTR_KEYS) nextAttrs[k.key] = Math.round(map[k.key] ?? 0);

        originalStats = nextStats;
        originalAttrs = nextAttrs;
        loading = false;
    }

    function onFieldChange(key: string, rawValue: string, orig: number) {
        const num = parseInt(rawValue, 10);
        if (Number.isNaN(num) || !metaDoc) return;
        const docIdx = metaDoc.index;

        editStash.update((stash) => {
            const nextDoc = { ...(stash[docIdx] ?? {}) };
            if (num === orig) {
                delete nextDoc[key];
            } else {
                nextDoc[key] = String(num);
            }
            const next = { ...stash };
            if (Object.keys(nextDoc).length === 0) delete next[docIdx];
            else next[docIdx] = nextDoc;
            return next;
        });
    }

    function revertField(key: string) {
        if (!metaDoc) return;
        const docIdx = metaDoc.index;
        editStash.update((stash) => {
            const nextDoc = { ...(stash[docIdx] ?? {}) };
            delete nextDoc[key];
            const next = { ...stash };
            if (Object.keys(nextDoc).length === 0) delete next[docIdx];
            else next[docIdx] = nextDoc;
            return next;
        });
    }
</script>

<div class="stats-panel">
    {#if loading}
        <div class="loading">{$t("bootLoading")}</div>
    {:else}
        <section class="stat-card">
            <h3 class="section-label">{$t("sectionStats")}</h3>
            <div class="field-list">
                {#each stats as field (field.key)}
                    <div class="field-row" class:modified={field.modified}>
                        <label class="field-label" for="stat-{field.key}">
                            <span>{$t(field.labelKey)}</span>
                            {#if field.modified}
                                <button
                                    class="revert-btn"
                                    type="button"
                                    title="{$t('restoreField')} ({field.original})"
                                    aria-label={$t("restoreField")}
                                    on:click={() => revertField(field.key)}
                                >
                                    <Icons name="undo" size={11} />
                                </button>
                            {/if}
                        </label>
                        <input
                            id="stat-{field.key}"
                            class="field-input tabular"
                            type="number"
                            data-field={field.key}
                            value={field.value}
                            on:change={(e) =>
                                onFieldChange(field.key, e.currentTarget.value, field.original)}
                        />
                    </div>
                {/each}
            </div>
        </section>

        <section class="stat-card">
            <h3 class="section-label">{$t("sectionAttributes")}</h3>
            <div class="field-list">
                {#each attributes as field (field.key)}
                    <div class="field-row" class:modified={field.modified}>
                        <label class="field-label" for="attr-{field.key}">
                            <span>{$t(field.labelKey)}</span>
                            {#if field.modified}
                                <button
                                    class="revert-btn"
                                    type="button"
                                    title="{$t('restoreField')} ({field.original})"
                                    aria-label={$t("restoreField")}
                                    on:click={() => revertField(field.key)}
                                >
                                    <Icons name="undo" size={11} />
                                </button>
                            {/if}
                        </label>
                        <input
                            id="attr-{field.key}"
                            class="field-input tabular"
                            type="number"
                            data-field={field.key}
                            value={field.value}
                            on:change={(e) =>
                                onFieldChange(field.key, e.currentTarget.value, field.original)}
                        />
                    </div>
                {/each}
            </div>
        </section>
    {/if}
</div>

<style>
    .stats-panel {
        display: flex;
        flex-direction: column;
        gap: 14px;
    }

    .loading {
        color: var(--text-secondary);
        font-size: 0.85em;
        padding: 12px;
        text-align: center;
    }

    .stat-card {
        background: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-md);
        padding: 12px;
    }

    .section-label {
        font-family: var(--font-serif);
        font-size: 0.82em;
        font-weight: 600;
        color: var(--accent-gold);
        letter-spacing: 0.06em;
        margin: 0 0 10px;
        padding-bottom: 6px;
        border-bottom: 1px solid var(--border-subtle);
    }

    .field-list {
        display: flex;
        flex-direction: column;
        gap: 6px;
    }

    .field-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 3px 6px;
        border-radius: var(--radius-sm);
        transition: background 0.15s;
    }

    .field-row.modified {
        background: var(--accent-gold-dim);
    }

    .field-label {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 0.84em;
        color: var(--text-secondary);
        flex: 1;
        min-width: 0;
    }

    .field-row.modified .field-label {
        color: var(--accent-gold);
        font-weight: 500;
    }

    .revert-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        padding: 2px;
        border-radius: 4px;
        border: 1px solid rgba(214, 170, 85, 0.35);
        background: transparent;
        color: var(--accent-gold);
    }

    .revert-btn:hover {
        background: rgba(214, 170, 85, 0.2);
    }

    .field-input {
        width: 82px;
        padding: 5px 8px;
        font-size: 0.84em;
        text-align: right;
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        font-family: var(--font-mono);
        flex-shrink: 0;
        transition: border-color 0.15s;
    }

    .field-row.modified .field-input {
        border-color: var(--accent-gold);
    }

    .field-input:focus {
        border-color: var(--accent-gold);
        outline: none;
    }
</style>
