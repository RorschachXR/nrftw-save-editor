<script lang="ts">
    import { onMount } from "svelte";
    import {
        catalogTarget,
        initBridge,
        onBootStatus,
        parseSaveFile,
        resetPendingChanges,
        type DocMeta,
        type BootStatus,
    } from "./lib/bridge";
    import { readLocalSave, type LocalSaveEntry } from "./lib/local-saves";
    import { t } from "./lib/i18n";
    import LandingPage from "./lib/LandingPage.svelte";
    import MainLayout from "./lib/MainLayout.svelte";
    import LiveGivePanel from "./lib/LiveGivePanel.svelte";

    let bootStatus: BootStatus = { phase: "idle" };
    let docs: DocMeta[] = [];
    let fileName = "";
    let parseError = "";
    let parsing = false;
    let localSave: LocalSaveEntry | null = null;
    let localCustomDir = "";
    let showLiveStandalone = false;

    onMount(() => {
        const unsub = onBootStatus((s) => (bootStatus = s));
        initBridge();
        return unsub;
    });

    async function handleFile(file: File) {
        if (bootStatus.phase !== "ready") {
            parseError = $t("wasmNotReady");
            return;
        }
        parsing = true;
        parseError = "";
        fileName = file.name;
        localSave = null;
        try {
            const buf = await file.arrayBuffer();
            docs = await parseSaveFile(new Uint8Array(buf));
        } catch (e) {
            parseError = `${$t("parseErrorPrefix")} (${e instanceof Error ? e.message : String(e)})`;
            docs = [];
        } finally {
            parsing = false;
        }
    }

    async function handleLocalSaveSelect(
        event: CustomEvent<{ save: LocalSaveEntry; customDir: string }>,
    ) {
        if (bootStatus.phase !== "ready") {
            parseError = $t("wasmNotReady");
            return;
        }
        const { save, customDir } = event.detail;
        parsing = true;
        parseError = "";
        fileName = save.fileName;
        localSave = save;
        localCustomDir = customDir;
        try {
            const bytes = await readLocalSave(save.relativePath, customDir);
            docs = await parseSaveFile(bytes);
        } catch (e) {
            parseError = `${$t("parseErrorPrefix")} (${e instanceof Error ? e.message : String(e)})`;
            docs = [];
            localSave = null;
        } finally {
            parsing = false;
        }
    }

    function handleResetFile() {
        docs = [];
        fileName = "";
        parseError = "";
        localSave = null;
        resetPendingChanges();
        catalogTarget.set(null);
    }
</script>

<!-- Boot status indicator — always present for status feedback & e2e tests -->
<div
    class="boot-status"
    class:ready={bootStatus.phase === "ready"}
    class:error={bootStatus.phase === "error"}
    aria-live="polite"
>
    {#if bootStatus.phase === "error"}
        {$t("bootError")}: {bootStatus.message}
    {:else if bootStatus.phase === "loading_wasm"}
        {$t("bootLoading")}
    {:else if bootStatus.phase === "ready"}
        {$t("bootReady")}
    {/if}
</div>

{#if docs.length > 0}
    <MainLayout
        {docs}
        {fileName}
        {localSave}
        {localCustomDir}
        on:resetfile={handleResetFile}
    />
{:else if showLiveStandalone}
    <LiveGivePanel standalone on:back={() => (showLiveStandalone = false)} />
{:else}
    <LandingPage
        {bootStatus}
        {parsing}
        {parseError}
        on:file={(e) => handleFile(e.detail)}
        on:localselect={handleLocalSaveSelect}
        on:openlive={() => (showLiveStandalone = true)}
    />
{/if}

<style>
    .boot-status {
        position: fixed;
        bottom: 10px;
        right: 14px;
        font-size: 0.72em;
        color: var(--text-muted);
        z-index: 9999;
        pointer-events: none;
        font-family: var(--font-mono);
        padding: 2px 8px;
        border-radius: 999px;
        background: rgba(18, 14, 11, 0.72);
        border: 1px solid var(--border-subtle);
        transition: opacity 0.3s ease;
    }

    .boot-status.ready {
        color: var(--accent-success);
        opacity: 0.55;
    }

    .boot-status.error {
        color: var(--accent-danger);
        border-color: rgba(224, 98, 91, 0.45);
        opacity: 1;
    }
</style>
