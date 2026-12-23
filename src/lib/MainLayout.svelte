<script lang="ts">
    import { createEventDispatcher } from "svelte";
    import {
        applyPendingChanges,
        catalogTarget,
        editStash,
        pendingItems,
        resetPendingChanges,
        type DocMeta,
    } from "./bridge";
    import { writeLocalSave, type LocalSaveEntry } from "./local-saves";
    import { t, toggleLocale } from "./i18n";
    import Editor from "./Editor.svelte";
    import Inspector from "./Inspector.svelte";
    import CatalogSearch from "./CatalogSearch.svelte";
    import LiveGivePanel from "./LiveGivePanel.svelte";
    import Icons from "./Icons.svelte";

    export let docs: DocMeta[];
    export let fileName: string;
    export let localSave: LocalSaveEntry | null = null;
    export let localCustomDir = "";

    const dispatch = createEventDispatcher<{ resetfile: void }>();

    type Tab = "editor" | "catalog" | "live" | "inspector";
    let activeTab: Tab = "editor";

    let inspectorRef: Inspector;
    let applying = false;
    let savingBack = false;
    let downloadError = "";
    let toast: { kind: "success" | "error"; message: string } | null = null;
    let toastTimer: ReturnType<typeof setTimeout> | null = null;

    $: statEditCount = Object.values($editStash).reduce(
        (sum, edits) => sum + Object.keys(edits).length,
        0,
    );
    $: itemEditCount =
        Object.keys($pendingItems.edits).length +
        $pendingItems.creates.length +
        $pendingItems.deletes.length;
    $: editCount = statEditCount + itemEditCount;

    function showToast(kind: "success" | "error", message: string) {
        if (toastTimer) clearTimeout(toastTimer);
        toast = { kind, message };
        toastTimer = setTimeout(() => (toast = null), 4200);
    }

    function handleGuidClick(guid: string) {
        catalogTarget.set(guid);
        activeTab = "catalog";
    }

    async function downloadPatched() {
        if (editCount === 0) return;
        applying = true;
        downloadError = "";
        try {
            const bytes = await applyPendingChanges();
            downloadBlob(bytes, fileName);
            resetEdits(false);
        } catch (e) {
            downloadError = String(e);
            showToast("error", $t("saveFailed", { err: String(e) }));
        } finally {
            applying = false;
        }
    }

    async function saveBackToLocal() {
        if (!localSave || editCount === 0) return;
        savingBack = true;
        downloadError = "";
        try {
            const bytes = await applyPendingChanges();
            const result = await writeLocalSave(
                localSave.relativePath,
                bytes,
                localCustomDir,
            );
            resetEdits(false);
            showToast("success", $t("savedToast", { name: result.backupName }));
        } catch (e) {
            const msg = e instanceof Error ? e.message : String(e);
            downloadError = msg;
            showToast("error", $t("saveFailed", { err: msg }));
        } finally {
            savingBack = false;
        }
    }

    function resetEdits(notify = true) {
        resetPendingChanges();
        inspectorRef?.resetEdits();
        if (notify) {
            showToast("success", $t("resetConfirmToast"));
        }
    }

    function downloadBlob(bytes: Uint8Array, name: string) {
        const blob = new Blob([new Uint8Array(bytes)], {
            type: "application/octet-stream",
        });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = name;
        a.click();
        URL.revokeObjectURL(url);
    }
</script>

<div class="main-layout">
    <header class="layout-header">
        <div class="title-area">
            <button
                class="ghost-btn"
                on:click={() => dispatch("resetfile")}
                title={$t("loadAnother")}
            >
                <Icons name="arrow-left" size={14} />
                <span>{$t("loadAnother")}</span>
            </button>
            <div class="save-info">
                <span class="save-name" title={localSave?.fullPath ?? fileName}>
                    {fileName}
                </span>
                {#if localSave}
                    <span class="local-badge">
                        <Icons name="hard-drive" size={11} />
                        <span>{$t("localLinked")}</span>
                    </span>
                {/if}
            </div>
        </div>

        <nav class="tab-nav" aria-label="Main navigation">
            <button
                class="tab"
                class:active={activeTab === "editor"}
                on:click={() => (activeTab = "editor")}
            >
                <Icons name="editor" size={15} />
                <span>{$t("tabEditor")}</span>
            </button>
            <button
                class="tab"
                class:active={activeTab === "catalog"}
                on:click={() => (activeTab = "catalog")}
            >
                <Icons name="catalog" size={15} />
                <span>{$t("tabCatalog")}</span>
            </button>
            <button
                class="tab"
                class:active={activeTab === "live"}
                on:click={() => (activeTab = "live")}
            >
                <Icons name="zap" size={15} />
                <span>{$t("liveNavLabel")}</span>
            </button>
            <button
                class="tab"
                class:active={activeTab === "inspector"}
                on:click={() => (activeTab = "inspector")}
            >
                <Icons name="inspector" size={15} />
                <span>{$t("tabInspector")}</span>
            </button>
        </nav>

        <div class="toolbar">
            {#if editCount > 0}
                <span class="edit-badge tabular" aria-live="polite">
                    {$t("editCount", { n: editCount })}
                </span>
                <button class="ghost-btn" on:click={() => resetEdits(true)}>
                    <Icons name="reset" size={13} />
                    <span>{$t("reset")}</span>
                </button>
                <button
                    class="ghost-btn"
                    disabled={applying || savingBack}
                    on:click={downloadPatched}
                >
                    <Icons name="download" size={13} />
                    <span>{applying ? $t("saving") : $t("downloadPatched")}</span>
                </button>
                {#if localSave}
                    <button
                        class="primary-btn"
                        disabled={savingBack || applying}
                        on:click={saveBackToLocal}
                    >
                        <Icons name="save" size={14} />
                        <span>{savingBack ? $t("saving") : $t("saveBack")}</span>
                    </button>
                {/if}
            {:else}
                <span class="idle-hint">{$t("noEditsHint")}</span>
            {/if}

            <button
                class="lang-btn"
                on:click={toggleLocale}
                title="Switch language / 切换语言"
            >
                <Icons name="globe" size={13} />
                <span>{$t("langSwitch")}</span>
            </button>
        </div>
    </header>

    {#if downloadError}
        <div class="download-error" role="alert">
            <Icons name="alert" size={14} />
            <span>{downloadError}</span>
        </div>
    {/if}

    <main class="layout-main">
        {#if activeTab === "editor"}
            <Editor {docs} />
        {:else if activeTab === "catalog"}
            <CatalogSearch />
        {:else if activeTab === "live"}
            <LiveGivePanel />
        {:else if activeTab === "inspector"}
            <Inspector
                bind:this={inspectorRef}
                {docs}
                onGuidClick={handleGuidClick}
            />
        {/if}
    </main>

    {#if toast}
        <div
            class="toast"
            class:success={toast.kind === "success"}
            class:error={toast.kind === "error"}
            role="status"
            aria-live="polite"
        >
            <Icons name={toast.kind === "success" ? "check" : "alert"} size={15} />
            <span>{toast.message}</span>
        </div>
    {/if}
</div>

<style>
    .main-layout {
        height: 100vh;
        display: flex;
        flex-direction: column;
        overflow: hidden;
        background: var(--bg-base);
    }

    .layout-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 0 14px;
        height: 52px;
        background: var(--bg-panel);
        border-bottom: 1px solid var(--border-color);
        flex-shrink: 0;
    }

    .title-area {
        display: flex;
        align-items: center;
        gap: 10px;
        min-width: 0;
        flex: 1;
    }

    .save-info {
        display: flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
    }

    .save-name {
        font-size: 0.8em;
        color: var(--text-secondary);
        font-family: var(--font-mono);
        white-space: nowrap;
        max-width: 210px;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    .local-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-size: 0.7em;
        font-weight: 600;
        color: var(--accent-success);
        background: var(--accent-success-dim);
        border: 1px solid rgba(78, 184, 130, 0.35);
        padding: 2px 7px;
        border-radius: 999px;
        white-space: nowrap;
    }

    .tab-nav {
        display: flex;
        gap: 4px;
        padding: 3px;
        border-radius: var(--radius-sm);
        background: var(--bg-base);
        border: 1px solid var(--border-subtle);
        flex-shrink: 0;
    }

    .tab {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 6px 14px;
        border-radius: 5px;
        font-size: 0.84em;
        font-weight: 500;
        background: transparent;
        border: 1px solid transparent;
        color: var(--text-secondary);
        transition: background 0.15s, color 0.15s, border-color 0.15s;
        white-space: nowrap;
    }

    .tab:hover:not(.active) {
        background: var(--bg-card);
        color: var(--text-primary);
    }

    .tab.active {
        background: var(--bg-card);
        border-color: rgba(214, 170, 85, 0.55);
        color: var(--accent-gold);
    }

    .toolbar {
        display: flex;
        align-items: center;
        justify-content: flex-end;
        gap: 7px;
        flex: 1;
        min-width: 0;
    }

    .edit-badge {
        font-size: 0.76em;
        font-weight: 600;
        color: var(--accent-gold);
        background: var(--accent-gold-dim);
        padding: 3px 9px;
        border-radius: 999px;
        border: 1px solid rgba(214, 170, 85, 0.4);
        white-space: nowrap;
    }

    .idle-hint {
        font-size: 0.78em;
        color: var(--text-muted);
        white-space: nowrap;
        margin-right: 4px;
    }

    .ghost-btn,
    .lang-btn {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        font-size: 0.8em;
        padding: 5px 10px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        color: var(--text-secondary);
        background: var(--bg-card);
        white-space: nowrap;
        transition: color 0.15s, border-color 0.15s, background 0.15s;
    }

    .ghost-btn:hover:not(:disabled),
    .lang-btn:hover {
        color: var(--text-primary);
        border-color: var(--accent-gold);
        background: var(--bg-elevated);
    }

    .ghost-btn:disabled,
    .primary-btn:disabled {
        opacity: 0.55;
        cursor: wait;
    }

    .primary-btn {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 0.82em;
        font-weight: 600;
        padding: 6px 13px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--accent-gold);
        background: var(--accent-gold);
        color: #16110d;
        white-space: nowrap;
        transition: background 0.15s, transform 0.1s;
    }

    .primary-btn:hover:not(:disabled) {
        background: var(--accent-gold-hover);
    }

    .download-error {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 16px;
        font-size: 0.82em;
        color: #ffb3ae;
        background: var(--accent-danger-dim);
        border-bottom: 1px solid rgba(224, 98, 91, 0.35);
    }

    .layout-main {
        flex: 1;
        overflow: hidden;
    }

    .toast {
        position: fixed;
        bottom: 20px;
        left: 50%;
        transform: translateX(-50%);
        z-index: 950;
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 10px 16px;
        border-radius: var(--radius-sm);
        font-size: 0.84em;
        box-shadow: var(--shadow-lg);
        max-width: 90vw;
    }

    .toast.success {
        background: #17271e;
        border: 1px solid rgba(78, 184, 130, 0.55);
        color: #c8f2dc;
    }

    .toast.error {
        background: #2b1716;
        border: 1px solid rgba(224, 98, 91, 0.55);
        color: #ffd0cd;
    }
</style>
