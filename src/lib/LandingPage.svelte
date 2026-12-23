<script lang="ts">
    import { createEventDispatcher, onMount } from "svelte";
    import type { BootStatus } from "./bridge";
    import { locale, t, toggleLocale } from "./i18n";
    import {
        fetchLocalSaves,
        type LocalSaveEntry,
        type LocalSavesResponse,
    } from "./local-saves";
    import { liveStatus, startLiveStatusPolling } from "./live-bridge";
    import Icons from "./Icons.svelte";

    export let bootStatus: BootStatus;
    export let parsing = false;
    export let parseError = "";

    const dispatch = createEventDispatcher<{
        file: File;
        localselect: { save: LocalSaveEntry; customDir: string };
        openlive: void;
    }>();

    let dragging = false;
    let scanning = false;
    let localAvailable = false;
    let localData: LocalSavesResponse | null = null;
    let customDirInput = "";
    let appliedCustomDir = "";
    let showDirInput = false;
    let includeBackups = false;

    onMount(() => {
        void scanLocalSaves();
        return startLiveStatusPolling(3000);
    });

    async function scanLocalSaves() {
        scanning = true;
        try {
            const res = await fetchLocalSaves(appliedCustomDir, includeBackups);
            if (res) {
                localAvailable = true;
                localData = res;
                if (!customDirInput) {
                    customDirInput = res.baseDir;
                }
            } else {
                localAvailable = false;
                localData = null;
            }
        } finally {
            scanning = false;
        }
    }

    function applyCustomDir() {
        appliedCustomDir = customDirInput.trim();
        void scanLocalSaves();
    }

    function resetDefaultDir() {
        appliedCustomDir = "";
        customDirInput = localData?.defaultDir ?? "";
        void scanLocalSaves();
    }

    function toggleBackups() {
        includeBackups = !includeBackups;
        void scanLocalSaves();
    }

    function onFileInput(e: Event) {
        const input = e.target as HTMLInputElement;
        if (input.files?.[0]) dispatch("file", input.files[0]);
        input.value = "";
    }

    function onDrop(e: DragEvent) {
        e.preventDefault();
        dragging = false;
        const file = e.dataTransfer?.files?.[0];
        if (file) dispatch("file", file);
    }

    function onDragOver(e: DragEvent) {
        e.preventDefault();
        dragging = true;
    }

    function onDragLeave() {
        dragging = false;
    }

    function selectLocalSave(save: LocalSaveEntry) {
        if (bootStatus.phase !== "ready" || parsing) return;
        dispatch("localselect", { save, customDir: appliedCustomDir });
    }

    function formatSize(bytes: number): string {
        if (bytes < 1024) return `${bytes} B`;
        return `${(bytes / 1024).toFixed(1)} KB`;
    }

    function formatDate(ms: number, loc: "zh" | "en"): string {
        try {
            return new Date(ms).toLocaleString(loc === "zh" ? "zh-CN" : "en-US", {
                month: "2-digit",
                day: "2-digit",
                hour: "2-digit",
                minute: "2-digit",
            });
        } catch {
            return "";
        }
    }

    function kindLabel(kind: LocalSaveEntry["kind"]): string {
        if (kind === "character") return $t("kindCharacter");
        if (kind === "realm") return $t("kindRealm");
        return $t("kindOther");
    }

    function shortId(fileName: string): string {
        const match = /([0-9a-f]{8})-[0-9a-f-]+/i.exec(fileName);
        return match ? match[1] : fileName;
    }

    $: characterSaves = (localData?.saves ?? []).filter((s) => s.kind === "character");
    $: otherSaves = (localData?.saves ?? []).filter((s) => s.kind !== "character");
</script>

<div class="landing-page">
    <div class="landing-topbar">
        <button class="live-entry-btn" on:click={() => dispatch("openlive")}>
            <span class="live-dot" class:online={$liveStatus.canGiveItem} class:waiting={$liveStatus.connected && !$liveStatus.canGiveItem && !$liveStatus.isMultiplayer}></span>
            <Icons name="zap" size={14} />
            <span>{$t("liveOpenBtn")}</span>
        </button>
        <button class="lang-btn" on:click={toggleLocale} title="Switch language / 切换语言">
            <Icons name="globe" size={14} />
            <span>{$t("langSwitch")}</span>
        </button>
    </div>

    <div class="landing-inner">
        <aside class="landing-brand">
            <div class="landing-logo-frame">
                <img
                    class="landing-logo"
                    src="/logo.png"
                    alt={$t("appTitle")}
                />
            </div>
            <h1 class="title">{$t("appTitle")}</h1>
            <p class="subtitle">{$t("appSubtitle")}</p>

            <div class="disclaimer" role="note">
                <div class="disclaimer-head">
                    <Icons name="shield" size={14} />
                    <span>{$t("privacyLabel")}</span>
                </div>
                <p class="disclaimer-text">{$t("privacyText")}</p>
            </div>
        </aside>

        <main class="landing-content">
            {#if parseError}
                <div class="parse-error" role="alert" aria-live="assertive">
                    <Icons name="alert" size={16} />
                    <span>{parseError}</span>
                </div>
            {/if}

            <!-- Local Saves Quick Picker -->
            <section class="panel local-panel" aria-label={$t("localSavesTitle")}>
                <div class="panel-head">
                    <div class="panel-title-wrap">
                        <Icons name="hard-drive" size={17} />
                        <h2>{$t("localSavesTitle")}</h2>
                    </div>
                    {#if localAvailable}
                        <div class="panel-actions">
                            <button
                                class="chip-btn"
                                class:active={includeBackups}
                                on:click={toggleBackups}
                            >
                                {$t("localSavesIncludeBackups")}
                            </button>
                            <button
                                class="chip-btn"
                                class:active={showDirInput}
                                on:click={() => (showDirInput = !showDirInput)}
                            >
                                <Icons name="folder" size={13} />
                                <span>{$t("localSavesCustomDir")}</span>
                            </button>
                            <button
                                class="icon-btn"
                                on:click={scanLocalSaves}
                                disabled={scanning}
                                aria-label={$t("localSavesRefresh")}
                                title={$t("localSavesRefresh")}
                            >
                                <Icons name="refresh" size={14} className={scanning ? "spin" : ""} />
                            </button>
                        </div>
                    {/if}
                </div>

                {#if localAvailable}
                    <p class="panel-desc">{$t("localSavesDesc")}</p>

                    {#if showDirInput}
                        <form class="dir-row" on:submit|preventDefault={applyCustomDir}>
                            <input
                                class="dir-input"
                                type="text"
                                bind:value={customDirInput}
                                placeholder={localData?.defaultDir ?? ""}
                            />
                            <button class="dir-btn primary" type="submit">
                                {$t("localSavesApplyDir")}
                            </button>
                            <button class="dir-btn" type="button" on:click={resetDefaultDir}>
                                {$t("localSavesResetDir")}
                            </button>
                        </form>
                    {:else if localData?.baseDir}
                        <div class="detected-path" title={localData.baseDir}>
                            <Icons name="folder" size={13} />
                            <span>{localData.baseDir}</span>
                        </div>
                    {/if}

                    {#if scanning && !localData}
                        <div class="local-empty">{$t("localSavesScanning")}</div>
                    {:else if !localData?.exists}
                        <div class="local-empty">{$t("localSavesDirMissing")}</div>
                    {:else if localData.saves.length === 0}
                        <div class="local-empty">{$t("localSavesNotFound")}</div>
                    {:else}
                        <div class="saves-list">
                            {#each [...characterSaves, ...otherSaves] as save (save.id)}
                                <button
                                    class="save-card"
                                    class:character={save.kind === "character" && !save.isBackup}
                                    class:backup={save.isBackup}
                                    disabled={bootStatus.phase !== "ready" || parsing}
                                    on:click={() => selectLocalSave(save)}
                                >
                                    <div class="save-card-icon">
                                        <Icons
                                            name={save.kind === "character" ? "user" : save.kind === "realm" ? "globe" : "box"}
                                            size={18}
                                        />
                                    </div>
                                    <div class="save-card-body">
                                        <div class="save-card-top">
                                            <span class="save-kind-badge kind-{save.kind}">
                                                {kindLabel(save.kind)}
                                            </span>
                                            {#if save.isBackup}
                                                <span class="save-kind-badge kind-backup">
                                                    {$t("badgeBackup")}
                                                </span>
                                            {/if}
                                            <span class="save-short-id tabular">#{shortId(save.fileName)}</span>
                                        </div>
                                        <div class="save-file-name" title={save.fileName}>
                                            {save.fileName}
                                        </div>
                                        <div class="save-meta tabular">
                                            {#if save.folder}
                                                <span>{$t("folderPrefix")}: {save.folder}</span>
                                            {/if}
                                            <span>{formatSize(save.size)}</span>
                                            <span>{formatDate(save.mtimeMs, $locale)}</span>
                                        </div>
                                    </div>
                                    <span class="save-cta">{$t("loadThisSave")}</span>
                                </button>
                            {/each}
                        </div>
                    {/if}
                {:else}
                    <p class="panel-desc">{$t("localSavesOfflineHint")}</p>
                {/if}
            </section>

            <!-- Upload / Drag & Drop Zone -->
            <div
                class="drop-zone"
                class:dragging
                on:drop={onDrop}
                on:dragover={onDragOver}
                on:dragleave={onDragLeave}
                role="region"
                aria-label={$t("browseFiles")}
            >
                <div class="drop-zone-inner">
                    {#if parsing}
                        <p class="drop-hint loading-hint">{$t("parsingSave")}</p>
                    {:else if bootStatus.phase === "loading_wasm"}
                        <p class="drop-hint loading-hint">{$t("bootLoading")}</p>
                    {:else if bootStatus.phase === "error"}
                        <p class="drop-error">{bootStatus.message}</p>
                    {:else}
                        <div class="drop-icon"><Icons name="upload" size={22} /></div>
                        <p class="drop-text">{$t("dropTitle")}</p>
                        <p class="drop-or">{$t("dropOr")}</p>
                        <label class="upload-btn">
                            <Icons name="folder" size={14} />
                            <span>{$t("browseFiles")}</span>
                            <input
                                type="file"
                                accept=".cerimal"
                                on:change={onFileInput}
                                style="display:none"
                            />
                        </label>
                    {/if}
                </div>
            </div>

            <div class="panel instructions">
                <h3 class="instructions-title">{$t("howToTitle")}</h3>
                <ol class="instructions-list">
                    <li>
                        {$t("howTo1")}<code class="path-inline"
                            >%USERPROFILE%\AppData\LocalLow\Moon Studios\NoRestForTheWicked\DataStore</code
                        >
                    </li>
                    <li>{$t("howTo2")}</li>
                    <li>{$t("howTo3")}</li>
                    <li>{$t("howTo4")}</li>
                </ol>
            </div>
        </main>
    </div>
</div>

<style>
    .landing-page {
        height: 100%;
        background:
            linear-gradient(180deg, rgba(14, 10, 7, 0.82), rgba(14, 10, 7, 0.94)),
            radial-gradient(circle at 20% 10%, rgba(168, 108, 42, 0.18), transparent 45%),
            url("/nrftw-bg.jpg") center top / cover no-repeat,
            var(--bg-base);
        display: flex;
        flex-direction: column;
        padding: 18px 24px 32px;
        overflow-y: auto;
    }

    .landing-topbar {
        display: flex;
        justify-content: flex-end;
        align-items: center;
        gap: 8px;
        max-width: 1180px;
        width: 100%;
        margin: 0 auto 12px;
    }

    .live-entry-btn {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 6px 13px;
        border-radius: var(--radius-sm);
        border: 1px solid rgba(214, 170, 85, 0.55);
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
        font-size: 0.82em;
        font-weight: 600;
        transition: background 0.15s, border-color 0.15s;
    }

    .live-entry-btn:hover {
        background: rgba(214, 170, 85, 0.24);
        border-color: var(--accent-gold);
    }

    .live-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--text-muted);
    }

    .live-dot.online {
        background: var(--accent-success);
        box-shadow: 0 0 6px var(--accent-success);
    }

    .live-dot.waiting {
        background: var(--accent-gold);
    }

    .lang-btn {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 6px 12px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: rgba(29, 23, 18, 0.85);
        color: var(--text-primary);
        font-size: 0.82em;
        transition: border-color 0.15s, background 0.15s;
    }

    .lang-btn:hover {
        border-color: var(--accent-gold);
        background: var(--bg-elevated);
    }

    .landing-inner {
        width: 100%;
        max-width: 1180px;
        display: grid;
        grid-template-columns: 1fr;
        gap: 28px;
        margin: auto;
        align-items: start;
    }

    @media (min-width: 960px) {
        .landing-inner {
            grid-template-columns: minmax(280px, 340px) minmax(0, 1fr);
            gap: 44px;
            align-items: center;
        }
    }

    .landing-brand {
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
        gap: 12px;
    }

    .landing-logo-frame {
        width: min(100%, 300px);
        aspect-ratio: 1235 / 815;
        overflow: hidden;
        border-radius: var(--radius-md);
    }

    .landing-logo {
        display: block;
        width: 100%;
        height: 100%;
        object-fit: cover;
    }

    .title {
        font-family: var(--font-serif);
        font-size: 1.9em;
        font-weight: 700;
        color: var(--accent-gold);
        margin: 0;
        letter-spacing: 0.04em;
    }

    .subtitle {
        margin: -6px 0 4px;
        font-size: 0.86em;
        color: var(--text-secondary);
        letter-spacing: 0.06em;
    }

    .disclaimer {
        width: 100%;
        padding: 12px 14px;
        border: 1px solid rgba(108, 180, 238, 0.3);
        border-radius: var(--radius-md);
        background: var(--accent-info-dim);
        color: #d6ebff;
        text-align: left;
    }

    .disclaimer-head {
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 0.78em;
        font-weight: 600;
        color: #9ad1ff;
        margin-bottom: 4px;
    }

    .disclaimer-text {
        margin: 0;
        font-size: 0.82em;
        line-height: 1.5;
        color: #cfe4f7;
    }

    .landing-content {
        display: flex;
        flex-direction: column;
        gap: 18px;
    }

    .parse-error {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 10px 14px;
        background: var(--accent-danger-dim);
        border: 1px solid rgba(224, 98, 91, 0.45);
        border-radius: var(--radius-sm);
        color: #ffb3ae;
        font-size: 0.86em;
    }

    .panel {
        background: rgba(29, 23, 18, 0.92);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-md);
        padding: 16px 18px;
        box-shadow: var(--shadow-md);
    }

    .panel-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        flex-wrap: wrap;
    }

    .panel-title-wrap {
        display: flex;
        align-items: center;
        gap: 8px;
        color: var(--accent-gold);
    }

    .panel-title-wrap h2 {
        margin: 0;
        font-size: 1.02em;
        font-weight: 600;
        font-family: var(--font-serif);
    }

    .panel-actions {
        display: flex;
        align-items: center;
        gap: 6px;
    }

    .chip-btn,
    .icon-btn {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 5px 10px;
        font-size: 0.78em;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-secondary);
        transition: border-color 0.15s, color 0.15s, background 0.15s;
    }

    .chip-btn:hover,
    .icon-btn:hover:not(:disabled) {
        color: var(--text-primary);
        border-color: var(--accent-gold);
    }

    .chip-btn.active {
        color: var(--accent-gold);
        border-color: var(--accent-gold);
        background: var(--accent-gold-dim);
    }

    .panel-desc {
        margin: 6px 0 12px;
        font-size: 0.83em;
        color: var(--text-secondary);
    }

    .detected-path {
        display: flex;
        align-items: center;
        gap: 6px;
        padding: 6px 10px;
        margin-bottom: 12px;
        background: var(--bg-base);
        border: 1px solid var(--border-subtle);
        border-radius: var(--radius-sm);
        font-family: var(--font-mono);
        font-size: 0.76em;
        color: var(--text-secondary);
        overflow: hidden;
    }

    .detected-path span {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .dir-row {
        display: flex;
        gap: 8px;
        margin-bottom: 12px;
        flex-wrap: wrap;
    }

    .dir-input {
        flex: 1;
        min-width: 220px;
        padding: 7px 10px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-base);
        color: var(--text-primary);
        font-family: var(--font-mono);
        font-size: 0.8em;
    }

    .dir-btn {
        padding: 6px 12px;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-color);
        background: var(--bg-card);
        color: var(--text-primary);
        font-size: 0.8em;
    }

    .dir-btn.primary {
        border-color: var(--accent-gold);
        background: var(--accent-gold-dim);
        color: var(--accent-gold);
    }

    .saves-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
        max-height: 290px;
        overflow-y: auto;
        padding-right: 2px;
    }

    .save-card {
        display: flex;
        align-items: center;
        gap: 12px;
        width: 100%;
        padding: 10px 12px;
        text-align: left;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border-subtle);
        background: var(--bg-card);
        transition: border-color 0.15s, background 0.15s, transform 0.12s;
    }

    .save-card.character {
        border-color: rgba(214, 170, 85, 0.4);
    }

    .save-card.backup {
        opacity: 0.72;
    }

    .save-card:hover:not(:disabled) {
        border-color: var(--accent-gold);
        background: var(--bg-elevated);
        transform: translateY(-1px);
    }

    .save-card:disabled {
        opacity: 0.55;
        cursor: not-allowed;
    }

    .save-card-icon {
        width: 36px;
        height: 36px;
        border-radius: var(--radius-sm);
        background: var(--bg-panel);
        border: 1px solid var(--border-subtle);
        color: var(--accent-gold);
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }

    .save-card-body {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 3px;
    }

    .save-card-top {
        display: flex;
        align-items: center;
        gap: 6px;
        flex-wrap: wrap;
    }

    .save-kind-badge {
        font-size: 0.72em;
        padding: 1px 7px;
        border-radius: 999px;
        border: 1px solid var(--border-color);
        font-weight: 600;
    }

    .kind-character {
        color: var(--accent-gold);
        border-color: rgba(214, 170, 85, 0.45);
        background: var(--accent-gold-dim);
    }

    .kind-realm {
        color: var(--accent-info);
        border-color: rgba(108, 180, 238, 0.4);
        background: var(--accent-info-dim);
    }

    .kind-other,
    .kind-backup {
        color: var(--text-secondary);
        background: var(--bg-panel);
    }

    .save-short-id {
        font-family: var(--font-mono);
        font-size: 0.74em;
        color: var(--text-muted);
    }

    .save-file-name {
        font-family: var(--font-mono);
        font-size: 0.8em;
        color: var(--text-primary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .save-meta {
        display: flex;
        gap: 12px;
        font-size: 0.75em;
        color: var(--text-secondary);
        flex-wrap: wrap;
    }

    .save-cta {
        font-size: 0.78em;
        color: var(--accent-gold);
        padding: 5px 10px;
        border: 1px solid rgba(214, 170, 85, 0.4);
        border-radius: var(--radius-sm);
        white-space: nowrap;
        flex-shrink: 0;
    }

    .local-empty {
        padding: 16px;
        text-align: center;
        color: var(--text-secondary);
        font-size: 0.85em;
        border: 1px dashed var(--border-subtle);
        border-radius: var(--radius-sm);
    }

    .drop-zone {
        border: 2px dashed var(--border-color);
        border-radius: var(--radius-md);
        background: rgba(29, 23, 18, 0.8);
        transition: border-color 0.2s, background 0.2s;
    }

    .drop-zone.dragging {
        border-color: var(--accent-gold);
        background: var(--bg-card);
    }

    .drop-zone-inner {
        padding: 26px 24px;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 8px;
    }

    .drop-icon {
        color: var(--accent-gold);
        opacity: 0.85;
    }

    .drop-text {
        font-size: 0.96em;
        font-weight: 500;
        color: var(--text-primary);
        margin: 0;
    }

    .drop-or {
        font-size: 0.78em;
        color: var(--text-muted);
        margin: 0;
    }

    .drop-hint {
        font-size: 0.88em;
        color: var(--text-secondary);
        margin: 0;
    }

    .loading-hint {
        animation: pulse 1.4s ease-in-out infinite;
    }

    @keyframes pulse {
        0%, 100% { opacity: 0.55; }
        50% { opacity: 1; }
    }

    :global(.spin) {
        animation: spin 0.9s linear infinite;
    }

    @keyframes spin {
        from { transform: rotate(0deg); }
        to { transform: rotate(360deg); }
    }

    .drop-error {
        font-size: 0.86em;
        color: var(--accent-danger);
        margin: 0;
    }

    .upload-btn {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 8px 18px;
        background: var(--accent-gold-dim);
        border: 1px solid var(--accent-gold);
        border-radius: var(--radius-sm);
        color: var(--accent-gold);
        font-size: 0.85em;
        font-weight: 500;
        cursor: pointer;
        transition: background 0.15s, color 0.15s;
    }

    .upload-btn:hover {
        background: var(--accent-gold);
        color: #16110d;
    }

    .instructions-title {
        font-family: var(--font-serif);
        font-size: 0.84em;
        color: var(--text-secondary);
        letter-spacing: 0.06em;
        margin: 0 0 10px;
    }

    .instructions-list {
        margin: 0;
        padding: 0 0 0 18px;
        display: flex;
        flex-direction: column;
        gap: 5px;
    }

    .instructions-list li {
        font-size: 0.82em;
        color: var(--text-secondary);
        line-height: 1.5;
    }

    code {
        background: var(--bg-base);
        border: 1px solid var(--border-subtle);
        padding: 1px 6px;
        border-radius: 4px;
        font-family: var(--font-mono);
        font-size: 0.88em;
        color: var(--text-primary);
    }

    .path-inline {
        display: inline-block;
        max-width: 100%;
        overflow-x: auto;
        vertical-align: bottom;
        white-space: nowrap;
    }
</style>
