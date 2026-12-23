<script lang="ts">
    import { writable } from "svelte/store";
    import { setContext } from "svelte";
    import {
        getNodeChildren,
        type DocMeta,
        type NodeEntry,
    } from "./bridge";
    import { t } from "./i18n";
    import TreeNode from "./TreeNode.svelte";

    export let docs: DocMeta[];
    export let onGuidClick: (guid: string) => void = () => {};

    let selectedDoc = 0;

    const cache = writable<Record<string, NodeEntry[] | null | undefined>>({});
    const expanded = writable<Set<string>>(new Set());
    const noEdits = writable<Record<string, string>>({});

    async function loadChildren(path: string) {
        cache.update((c) => ({ ...c, [path]: null }));
        const children = await getNodeChildren(selectedDoc, path);
        cache.update((c) => ({ ...c, [path]: children }));
    }

    setContext("tree", {
        cache,
        expanded,
        loadChildren,
        onGuidClick,
        edits: noEdits,
        onEditValue: () => {},
        readonly: true,
    });

    $: {
        selectedDoc;
        cache.set({});
        expanded.set(new Set());
        void loadChildren("");
    }

    $: rootChildren = $cache[""];

    export function resetEdits() {}
    export async function applyPatches(): Promise<Uint8Array | null> { return null; }
</script>

<div class="inspector">
    {#if docs.length > 1}
        <div class="doc-tabs">
            {#each docs as doc}
                <button
                    class="doc-tab"
                    class:active={selectedDoc === doc.index}
                    on:click={() => (selectedDoc = doc.index)}
                >
                    {$t("inspectorDocPrefix")} {doc.index}: {doc.rootType}
                </button>
            {/each}
        </div>
    {/if}

    <div class="tree-section">
        <div class="tree">
            {#if rootChildren === undefined || rootChildren === null}
                <div class="tree-msg">{$t("inspectorLoading")}</div>
            {:else if rootChildren.length === 0}
                <div class="tree-msg">{$t("inspectorEmpty")}</div>
            {:else}
                {#each rootChildren as node (node.path + "|" + node.key)}
                    <TreeNode {node} depth={0} />
                {/each}
            {/if}
        </div>
    </div>
</div>

<style>
    .inspector {
        height: 100%;
        display: flex;
        flex-direction: column;
        overflow: hidden;
        background: var(--bg-base);
    }

    .doc-tabs {
        display: flex;
        gap: 6px;
        padding: 10px 16px;
        background: var(--bg-panel);
        border-bottom: 1px solid var(--border-color);
        flex-shrink: 0;
        flex-wrap: wrap;
    }

    .doc-tab {
        padding: 5px 12px;
        font-size: 0.8em;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-secondary);
        font-family: var(--font-mono);
        transition: background 0.15s, border-color 0.15s, color 0.15s;
    }

    .doc-tab:hover {
        color: var(--text-primary);
        border-color: var(--accent-gold);
    }

    .doc-tab.active {
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
        border-color: var(--accent-gold);
    }

    .tree-section {
        flex: 1;
        overflow: hidden;
        display: flex;
        flex-direction: column;
        padding: 12px 16px;
    }

    .tree {
        flex: 1;
        overflow: auto;
        font-family: var(--font-mono);
        font-size: 0.82em;
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-md);
        padding: 10px 12px;
    }

    .tree-msg {
        color: var(--text-secondary);
        font-style: italic;
        padding: 12px;
    }
</style>
