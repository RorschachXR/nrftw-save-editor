<script lang="ts">
    import { importAppearanceFromBytes, type DocMeta } from "./bridge";
    import { t } from "./i18n";
    import Icons from "./Icons.svelte";

    export let docs: DocMeta[];

    $: metaDoc = docs.find((d) => d.rootType === "Quantum.CharacterMetadata");
    $: metaDocIdx = metaDoc?.index ?? 0;

    let fileInput: HTMLInputElement;
    let status: string | null = null;
    let statusError = false;
    let busy = false;

    async function onFileChange(e: Event) {
        const file = (e.target as HTMLInputElement).files?.[0];
        if (!file) return;
        busy = true;
        status = null;
        statusError = false;
        try {
            const bytes = new Uint8Array(await file.arrayBuffer());
            const count = await importAppearanceFromBytes(bytes, metaDocIdx);
            status =
                count > 0
                    ? $t("appearanceImported", { n: count, file: file.name })
                    : $t("appearanceNone", { file: file.name });
        } catch (err) {
            statusError = true;
            status = err instanceof Error ? err.message : String(err);
        } finally {
            busy = false;
            fileInput.value = "";
        }
    }
</script>

<section class="appearance-card">
    <h3 class="section-label">{$t("sectionAppearance")}</h3>
    <input
        bind:this={fileInput}
        type="file"
        accept=".cerimal"
        class="file-input"
        on:change={onFileChange}
    />
    <button
        class="import-btn"
        disabled={busy}
        on:click={() => fileInput.click()}
    >
        <Icons name="upload" size={14} />
        <span>{busy ? $t("importingAppearance") : $t("importAppearance")}</span>
    </button>
    {#if status}
        <div class="appearance-status" class:error={statusError}>{status}</div>
    {/if}
</section>

<style>
    .appearance-card {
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

    .file-input {
        display: none;
    }

    .import-btn {
        width: 100%;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        padding: 8px 10px;
        font-size: 0.8em;
        background: var(--bg-base);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-sm);
        color: var(--text-primary);
        transition: border-color 0.15s, background 0.15s;
    }

    .import-btn:hover:not(:disabled) {
        border-color: var(--accent-gold);
        background: var(--bg-elevated);
    }

    .import-btn:disabled {
        opacity: 0.55;
        cursor: wait;
    }

    .appearance-status {
        margin-top: 8px;
        font-size: 0.78em;
        color: var(--accent-success);
        word-break: break-word;
    }

    .appearance-status.error {
        color: var(--accent-danger);
    }
</style>
