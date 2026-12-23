<script lang="ts">
    import type { DocMeta } from "./bridge";
    import AppearancePanel from "./AppearancePanel.svelte";
    import StatsPanel from "./StatsPanel.svelte";
    import InventoryGrid from "./InventoryGrid.svelte";

    export let docs: DocMeta[];
</script>

<div class="editor-layout">
    <aside class="column stats-col">
        <div class="stats-scroll">
            <StatsPanel {docs} />
            <AppearancePanel {docs} />
        </div>
    </aside>
    <section class="column inventory-col">
        <InventoryGrid {docs} />
    </section>
</div>

<style>
    .editor-layout {
        display: grid;
        grid-template-columns: 268px minmax(0, 1fr);
        height: 100%;
        overflow: hidden;
    }

    @media (max-width: 768px) {
        .editor-layout {
            grid-template-columns: 1fr;
            grid-template-rows: auto 1fr;
        }
        .stats-col {
            border-right: none;
            border-bottom: 1px solid var(--border-color);
            max-height: 36vh;
        }
    }

    .column {
        overflow: hidden;
        height: 100%;
        display: flex;
        flex-direction: column;
    }

    .stats-col {
        background: var(--bg-panel);
        border-right: 1px solid var(--border-color);
    }

    .stats-scroll {
        flex: 1;
        overflow-y: auto;
        min-height: 0;
        padding: 14px;
        display: flex;
        flex-direction: column;
        gap: 14px;
    }
</style>
