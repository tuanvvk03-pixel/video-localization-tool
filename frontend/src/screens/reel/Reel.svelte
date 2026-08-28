<script lang="ts">
  // Reel screen (Phase I) — batch-cut multi-scene app ads.
  //
  // The composite screen's centrepiece is a 9:16 frame, because there the
  // decision is spatial. Here the decision is temporal: where the picture leaves
  // the presenter and where it comes back. So the centrepiece is the timeline,
  // and it is fetched from /api/reel/preview rather than recomputed here - the
  // planner lives in Python and a second copy in TypeScript would drift from it.
  import { post, ApiError, pickLocalFile } from "../../lib/api";
  import type { ScreenCtx } from "../../lib/screen";

  let { ctx }: { ctx: ScreenCtx } = $props();
  const t = (k: string, v?: Record<string, unknown>) => (ctx?.t ?? ((x: string) => x))(k, v);

  interface Segment {
    role: string; source: string; start: number; visible: number;
    source_start: number; transition: string; snapped: boolean;
  }
  interface Preview {
    label: string; output: string; total_sec: number; body_sec: number;
    outro_sec: number; cuts_on_pause: number; segments: Segment[];
    notes: string[]; warnings: string[];
  }
  interface PlannedOutput {
    name: string; presenter: string | null; voice: string | null; folder?: string;
  }
  interface ReelState {
    presentersDir: string; voicesDir: string; brollDir: string;
    backgroundDir: string; originalsDir: string;
    store: string; outro: string; bgm: string; outDir: string;
    outputSize: string; overwrite: boolean; maxWorkers: number;
    settings: Record<string, any>;
  }

  function defaultState(): ReelState {
    return {
      presentersDir: "", voicesDir: "", brollDir: "", backgroundDir: "",
      originalsDir: "",
      store: "", outro: "",
      bgm: "", outDir: "", outputSize: "1080x1920", overwrite: false,
      maxWorkers: 2,
      settings: {
        output_fps: 30,
        hook_sec: 2.2,
        min_presenter_sec: 2.0, max_presenter_sec: 4.8,
        min_broll_sec: 2.8, max_broll_sec: 5.0,
        rhythm_ramp: 0.55,
        background_scope: "hook",
        presenter_anchor: "bottom-left", presenter_scale: 0.45,
        presenter_margin_x: 0, presenter_margin_y: 0,
        presenter_key: "auto", presenter_key_choke: 1, presenter_key_feather: 1.2,
        transition: "auto", transition_sec: 0.25,
        broll_zoom: 1.06, broll_scale: 0.92,
        cut_jitter_sec: 0.6, snap_window_sec: 0.55,
        voice_gain_db: 0, bgm_gain_db: -14, outro_gain_db: 0,
        group_by: "voice", video_encoder: "libx264",
      },
    };
  }

  let s = $state<ReelState>((ctx?.reelState as ReelState) || defaultState());
  if (ctx) ctx.reelState = s;

  let plan = $state<PlannedOutput[]>([]);
  let planTotal = $state(0);
  let skipped = $state<Array<{ output: string; reason: string }>>([]);
  let preview = $state<Preview | null>(null);
  let previewIndex = $state(0);
  let busy = $state("");
  let running = $state<string[]>([]);
  let completed = $state(0);
  let total = $state(0);
  let jobState = $state("");
  let failed = $state<Array<{ label: string; error: string }>>([]);
  let warnings = $state<string[]>([]);
  let errorMsg = $state("");
  let errorCode = $state("UI");
  let startedAt = $state(0);
  let pollTimer: ReturnType<typeof setTimeout> | null = null;

  let machine = $state<any>(null);
  let encoders = $state<Record<string, string>>({});
  let showMachine = $state(false);

  const percent = $derived(total > 0 ? Math.round((completed / total) * 100) : 0);
  const isRunning = $derived(jobState === "running");
  const canPlan = $derived(
    Boolean(s.outDir.trim()) &&
    Boolean(s.presentersDir.trim() || s.brollDir.trim()) && !busy,
  );
  const workingEncoders = $derived(
    Object.entries(encoders).filter(([, v]) => v === "ok").map(([k]) => k),
  );
  const fasterEncoder = $derived(
    s.settings.video_encoder === "libx264"
      ? workingEncoders.find((e) => e !== "libx264") || ""
      : "",
  );

  const elapsedLabel = $derived.by(() => {
    if (!startedAt || !isRunning) return "";
    const secs = Math.round((Date.now() - startedAt) / 1000);
    return `${Math.floor(secs / 60)}m ${String(secs % 60).padStart(2, "0")}s`;
  });

  // Everything except the outro is optional, and a missing outro is the one gap
  // worth naming out loud: the video simply stops when the narration does.
  const missingOutro = $derived(!s.outro.trim());

  function showError(err: unknown) {
    const e = err instanceof ApiError ? err : null;
    errorCode = e?.shortCode || "UI";
    errorMsg = e ? e.summary || e.message : (err as Error)?.message || t("error.generic");
  }
  const clearError = () => { errorMsg = ""; };

  function requestBody() {
    const [w, h] = String(s.outputSize || "").split("x");
    const settings: Record<string, any> = { ...s.settings };
    if (w && h) { settings.output_width = Number(w); settings.output_height = Number(h); }
    return {
      presenters: s.presentersDir.trim() || null,
      voices: s.voicesDir.trim() || null,
      broll: s.brollDir.trim() || null,
      backgrounds: s.backgroundDir.trim() || null,
      presenter_originals: s.originalsDir.trim() || null,
      store: s.store.trim() || null,
      outro: s.outro.trim() || null,
      bgm: s.bgm.trim() || null,
      out_dir: s.outDir.trim(),
      overwrite: s.overwrite,
      settings,
    };
  }

  async function pickFile(field: "store" | "outro" | "bgm", filters: string[]) {
    const r = await pickLocalFile({ filters });
    if (r?.ok && r.path) s[field] = String(r.path);
  }
  async function pickFolder(
    field: "presentersDir" | "voicesDir" | "brollDir" | "backgroundDir"
      | "originalsDir" | "outDir",
  ) {
    try {
      const d = await post<{ path?: string }>("/api/pick-folder", {});
      if (d?.path) s[field] = String(d.path);
    } catch (e) { showError(e); }
  }

  async function loadMachine() {
    try {
      const d = await post<any>("/api/composite/machine", { out_dir: s.outDir.trim() || null });
      machine = d.machine;
      encoders = d.encoders || {};
      if (!s.maxWorkers || s.maxWorkers < 1) s.maxWorkers = d.machine?.suggested_workers || 2;
    } catch (e) { showError(e); }
  }

  async function doPlan() {
    clearError();
    busy = "plan";
    try {
      const d = await post<any>("/api/reel/plan", requestBody());
      plan = d.outputs || [];
      planTotal = d.total || 0;
      skipped = d.skipped || [];
      previewIndex = 0;
      if (planTotal) await doPreview();
    } catch (e) { showError(e); plan = []; planTotal = 0; preview = null; }
    finally { busy = ""; }
  }

  async function doPreview(index = previewIndex) {
    clearError();
    busy = busy || "preview";
    try {
      const d = await post<any>("/api/reel/preview", { ...requestBody(), index });
      preview = d as Preview;
      previewIndex = d.index ?? index;
    } catch (e) { showError(e); preview = null; }
    finally { if (busy === "preview") busy = ""; }
  }

  async function doStart() {
    clearError();
    busy = "run";
    completed = 0; failed = []; warnings = []; running = [];
    startedAt = Date.now();
    try {
      const d = await post<any>("/api/reel/start", {
        ...requestBody(), max_workers: s.maxWorkers,
      });
      total = d.total || 0;
      if (!d.queued) { busy = ""; jobState = "idle"; return; }
      jobState = "running";
      poll();
    } catch (e) { showError(e); busy = ""; }
  }

  function poll() {
    if (pollTimer) clearTimeout(pollTimer);
    pollTimer = setTimeout(async () => {
      try {
        const d = await post<any>("/api/reel/progress", { out_dir: s.outDir.trim() });
        jobState = d.state || "";
        completed = d.completed || 0;
        total = d.total || total;
        running = d.running || [];
        failed = d.failed || [];
        if (d.result) warnings = d.result.warnings || [];
        if (["succeeded", "failed", "cancelled"].includes(jobState)) {
          busy = ""; running = []; return;
        }
      } catch (e) { showError(e); busy = ""; return; }
      poll();
    }, 1500);
  }

  async function doCancel() {
    try { await post("/api/reel/cancel", { out_dir: s.outDir.trim() }); }
    catch (e) { showError(e); }
  }

  $effect(() => {
    loadMachine();
    return () => { if (pollTimer) clearTimeout(pollTimer); };
  });

  const baseName = (p: string) => String(p || "").split(/[\\/]/).filter(Boolean).pop() || "";
  const ANCHORS = [
    ["top-left", "top-center", "top-right"],
    ["center-left", "center", "center-right"],
    ["bottom-left", "bottom-center", "bottom-right"],
  ];

  const roleLabel = (r: string) => t(`reel.role.${r}`);
  const fmt = (n: number) => `${n.toFixed(1)}s`;
</script>

<div class="rx">
  {#if errorMsg}
    <div class="rx-alert rx-alert--err">
      <span class="rx-alert__code">{errorCode}</span>{errorMsg}
    </div>
  {/if}

  <header class="rx-head">
    <div>
      <h1>{t("reel.title")}</h1>
      <p>{t("reel.subtitle")}</p>
    </div>
    <button class="rx-ghost" onclick={() => { showMachine = !showMachine; }}>
      {machine?.cpu?.logical_cores
        ? `${machine.cpu.logical_cores} ${t("reel.threads")}`
        : t("reel.machine")}
      · {s.maxWorkers} {t("reel.parallel")}
      {#if s.settings.video_encoder !== "libx264"}· {s.settings.video_encoder}{/if}
    </button>
  </header>

  {#if showMachine && machine}
    <section class="rx-card">
      <div class="rx-specs">
        <div><span>{t("reel.spec.cpu")}</span><b>{machine.cpu?.name || "—"}</b></div>
        <div><span>{t("reel.spec.cores")}</span><b>{machine.cpu?.physical_cores ?? "?"} / {machine.cpu?.logical_cores ?? "?"}</b></div>
        <div><span>{t("reel.spec.ram")}</span><b>{machine.memory?.total_gb?.toFixed(1)} GB</b></div>
      </div>
      <p class="rx-note">{t("reel.bench.hint")}</p>
    </section>
  {/if}

  <div class="rx-grid">
    <!-- ------------------------------------------------------- assets -->
    <section class="rx-card">
      <div class="rx-card__hd">
        <h2><span class="rx-step">1</span>{t("reel.assets.title")}</h2>
        <p>{t("reel.assets.sub")}</p>
      </div>

      <div class="rx-field">
        <label for="rx-pres">{t("reel.presenters")}</label>
        <div class="rx-input">
          <input id="rx-pres" type="text" bind:value={s.presentersDir} placeholder={t("reel.presenters.ph")} />
          <button onclick={() => pickFolder("presentersDir")}>{t("common.folder")}</button>
        </div>
        <small>{t("reel.presenters.hint")}</small>
      </div>

      <div class="rx-field">
        <label for="rx-bg">{t("reel.background")}</label>
        <div class="rx-input">
          <input id="rx-bg" type="text" bind:value={s.backgroundDir} placeholder={t("common.optional")} />
          <button onclick={() => pickFolder("backgroundDir")}>{t("common.folder")}</button>
        </div>
        <small>{t("reel.background.hint")}</small>
      </div>

      {#if s.backgroundDir.trim()}
        <div class="rx-field">
          <label for="rx-orig">{t("reel.originals")}</label>
          <div class="rx-input">
            <input id="rx-orig" type="text" bind:value={s.originalsDir} placeholder={t("common.optional")} />
            <button onclick={() => pickFolder("originalsDir")}>{t("common.folder")}</button>
          </div>
          <small>{t("reel.originals.hint")}</small>
        </div>
      {/if}

      <div class="rx-field">
        <label for="rx-voice">{t("reel.voices")}</label>
        <div class="rx-input">
          <input id="rx-voice" type="text" bind:value={s.voicesDir} placeholder={t("reel.voices.ph")} />
          <button onclick={() => pickFolder("voicesDir")}>{t("common.folder")}</button>
        </div>
        <small>{t("reel.voices.hint")}</small>
      </div>

      <div class="rx-field">
        <label for="rx-broll">{t("reel.broll")}</label>
        <div class="rx-input">
          <input id="rx-broll" type="text" bind:value={s.brollDir} placeholder={t("reel.broll.ph")} />
          <button onclick={() => pickFolder("brollDir")}>{t("common.folder")}</button>
        </div>
        <small>{t("reel.broll.hint")}</small>
      </div>

      <div class="rx-field">
        <label for="rx-store">{t("reel.store")}</label>
        <div class="rx-input">
          <input id="rx-store" type="text" bind:value={s.store} placeholder={t("common.optional")} />
          <button onclick={() => pickFile("store", ["mp4", "mov", "mkv", "webm", "m4v"])}>{t("common.file")}</button>
        </div>
        <small>{t("reel.store.hint")}</small>
      </div>

      <div class="rx-field">
        <label for="rx-outro">{t("reel.outro")}</label>
        <div class="rx-input">
          <input id="rx-outro" type="text" bind:value={s.outro} placeholder={t("common.optional")} />
          <button onclick={() => pickFile("outro", ["mp4", "mov", "mkv", "webm", "m4v"])}>{t("common.file")}</button>
        </div>
        <small class:rx-warn={missingOutro}>
          {missingOutro ? t("reel.outro.missing") : t("reel.outro.hint")}
        </small>
      </div>

      <div class="rx-field">
        <label for="rx-bgm">{t("reel.bgm")}</label>
        <div class="rx-input">
          <input id="rx-bgm" type="text" bind:value={s.bgm} placeholder={t("common.optional")} />
          <button onclick={() => pickFile("bgm", ["mp3", "wav", "m4a", "aac", "flac", "ogg"])}>{t("common.file")}</button>
        </div>
      </div>

      <div class="rx-field">
        <label for="rx-out">{t("reel.outDir")}</label>
        <div class="rx-input">
          <input id="rx-out" type="text" bind:value={s.outDir} />
          <button onclick={() => pickFolder("outDir")}>{t("common.folder")}</button>
        </div>
      </div>
    </section>

    <!-- ------------------------------------------------------- rhythm -->
    <section class="rx-card">
      <div class="rx-card__hd">
        <h2><span class="rx-step">2</span>{t("reel.rhythm.title")}</h2>
        <p>{t("reel.rhythm.sub")}</p>
      </div>

      <div class="rx-slider">
        <label for="rx-hook">{t("reel.hook")}<b>{fmt(s.settings.hook_sec)}</b></label>
        <input id="rx-hook" type="range" min="0" max="6" step="0.1" bind:value={s.settings.hook_sec} />
        <small>{t("reel.hook.hint")}</small>
      </div>

      <div class="rx-pair">
        <div class="rx-slider">
          <label for="rx-pmax">{t("reel.presenterLen")}<b>{fmt(s.settings.min_presenter_sec)}–{fmt(s.settings.max_presenter_sec)}</b></label>
          <input id="rx-pmax" type="range" min="1" max="8" step="0.2" bind:value={s.settings.max_presenter_sec} />
        </div>
        <div class="rx-slider">
          <label for="rx-bmax">{t("reel.brollLen")}<b>{fmt(s.settings.min_broll_sec)}–{fmt(s.settings.max_broll_sec)}</b></label>
          <input id="rx-bmax" type="range" min="1" max="8" step="0.2" bind:value={s.settings.max_broll_sec} />
        </div>
      </div>
      <p class="rx-note">{t("reel.lipsync.hint")}</p>

      <div class="rx-slider">
        <label for="rx-ramp">{t("reel.ramp")}<b>{s.settings.rhythm_ramp > 0 ? `+${(s.settings.rhythm_ramp * 100).toFixed(0)}%` : t("common.off")}</b></label>
        <input id="rx-ramp" type="range" min="0" max="1.2" step="0.05" bind:value={s.settings.rhythm_ramp} />
        <small>{t("reel.ramp.hint")}</small>
      </div>

      <div class="rx-slider">
        <label for="rx-snap">{t("reel.snap")}<b>{s.settings.snap_window_sec > 0 ? fmt(s.settings.snap_window_sec) : t("common.off")}</b></label>
        <input id="rx-snap" type="range" min="0" max="1.5" step="0.05" bind:value={s.settings.snap_window_sec} />
        <small>{t("reel.snap.hint")}</small>
      </div>

      <div class="rx-slider">
        <label for="rx-jit">{t("reel.jitter")}<b>{s.settings.cut_jitter_sec > 0 ? `±${fmt(s.settings.cut_jitter_sec)}` : t("common.off")}</b></label>
        <input id="rx-jit" type="range" min="0" max="2" step="0.1" bind:value={s.settings.cut_jitter_sec} />
        <small>{t("reel.jitter.hint")}</small>
      </div>

      <div class="rx-pair">
        <div class="rx-field">
          <label for="rx-trans">{t("reel.transition")}</label>
          <select id="rx-trans" bind:value={s.settings.transition}>
            <option value="auto">{t("reel.transition.auto")}</option>
            <option value="varied">{t("reel.transition.varied")}</option>
            <option value="cut">{t("reel.transition.cut")}</option>
            <option value="fade">fade</option>
            <option value="fadewhite">fadewhite</option>
            <option value="smoothleft">smoothleft</option>
            <option value="smoothright">smoothright</option>
            <option value="circleopen">circleopen</option>
            <option value="slideup">slideup</option>
            <option value="pixelize">pixelize</option>
          </select>
        </div>
        <div class="rx-slider">
          <label for="rx-tsec">{t("reel.transitionLen")}<b>{s.settings.transition_sec.toFixed(2)}s</b></label>
          <input id="rx-tsec" type="range" min="0" max="1" step="0.05"
                 bind:value={s.settings.transition_sec}
                 disabled={s.settings.transition === "cut"} />
        </div>
      </div>

      {#if s.backgroundDir.trim()}
        <div class="rx-field">
          <label for="rx-scope">{t("reel.scope")}</label>
          <select id="rx-scope" bind:value={s.settings.background_scope}>
            <option value="hook">{t("reel.scope.hook")}</option>
            <option value="all">{t("reel.scope.all")}</option>
          </select>
          <small>{t("reel.scope.hint")}</small>
        </div>

        <div class="rx-field">
          <span class="rx-sublabel">{t("reel.overlay.anchor")}</span>
          <div class="rx-anchors">
            {#each ANCHORS as row}
              {#each row as a}
                <button type="button" class="rx-anchor" class:on={s.settings.presenter_anchor === a}
                        aria-label={a} onclick={() => { s.settings.presenter_anchor = a; }}></button>
              {/each}
            {/each}
          </div>
        </div>

        <div class="rx-slider">
          <label for="rx-ovscale">{t("reel.overlay.scale")}<b>{(s.settings.presenter_scale * 100).toFixed(0)}%</b></label>
          <input id="rx-ovscale" type="range" min="0.15" max="1" step="0.01" bind:value={s.settings.presenter_scale} />
        </div>

        <div class="rx-pair">
          <div class="rx-field">
            <label for="rx-key">{t("reel.overlay.key")}</label>
            <select id="rx-key" bind:value={s.settings.presenter_key}>
              <option value="auto">{t("reel.key.auto")}</option>
              <option value="black">{t("reel.key.black")}</option>
              <option value="green">{t("reel.key.green")}</option>
              <option value="none">{t("reel.key.none")}</option>
            </select>
          </div>
          <div class="rx-slider">
            <label for="rx-choke">{t("reel.key.edge")}<b>{s.settings.presenter_key_choke}</b></label>
            <input id="rx-choke" type="range" min="0" max="4" step="1" bind:value={s.settings.presenter_key_choke} />
          </div>
        </div>
        <p class="rx-note">{t("reel.overlay.hint")}</p>
      {/if}

      <div class="rx-slider">
        <label for="rx-brollScale">{t("reel.brollScale")}<b>{(s.settings.broll_scale * 100).toFixed(0)}%</b></label>
        <input id="rx-brollScale" type="range" min="0.6" max="1" step="0.01" bind:value={s.settings.broll_scale} />
        <small>{s.settings.broll_scale >= 0.999 ? t("reel.brollScale.full") : t("reel.brollScale.hint")}</small>
      </div>

      <div class="rx-slider">
        <label for="rx-zoom">{t("reel.zoom")}<b>{s.settings.broll_zoom > 1 ? `${((s.settings.broll_zoom - 1) * 100).toFixed(0)}%` : t("common.off")}</b></label>
        <input id="rx-zoom" type="range" min="1" max="1.25" step="0.01" bind:value={s.settings.broll_zoom} />
        <small>{t("reel.zoom.hint")}</small>
      </div>
    </section>

    <!-- ------------------------------------------------------- output -->
    <section class="rx-card">
      <div class="rx-card__hd">
        <h2><span class="rx-step">3</span>{t("reel.run.title")}</h2>
        <p>{t("reel.run.sub")}</p>
      </div>

      <div class="rx-pair">
        <div class="rx-field">
          <label for="rx-size">{t("reel.size")}</label>
          <select id="rx-size" bind:value={s.outputSize}>
            <option value="1080x1920">1080 × 1920</option>
            <option value="720x1280">720 × 1280</option>
            <option value="1080x1350">1080 × 1350</option>
            <option value="1080x1080">1080 × 1080</option>
          </select>
        </div>
        <div class="rx-field">
          <label for="rx-group">{t("reel.groupBy")}</label>
          <select id="rx-group" bind:value={s.settings.group_by}>
            <option value="voice">{t("reel.groupBy.voice")}</option>
            <option value="presenter">{t("reel.groupBy.presenter")}</option>
            <option value="none">{t("reel.groupBy.none")}</option>
          </select>
        </div>
      </div>

      <div class="rx-pair">
        <div class="rx-field">
          <label for="rx-enc">{t("reel.encoder")}</label>
          <select id="rx-enc" bind:value={s.settings.video_encoder}>
            <option value="libx264">libx264</option>
            {#each workingEncoders.filter((e) => e !== "libx264") as e}
              <option value={e}>{e}</option>
            {/each}
          </select>
          {#if fasterEncoder}
            <small class="rx-tip">
              {t("reel.encoder.faster", { enc: fasterEncoder })}
              <button class="rx-link" onclick={() => { s.settings.video_encoder = fasterEncoder; }}>
                {t("common.use")}
              </button>
            </small>
          {/if}
        </div>
        <div class="rx-field">
          <label for="rx-work">{t("reel.parallelLabel")}</label>
          <input id="rx-work" type="number" min="1" max="8" bind:value={s.maxWorkers} />
        </div>
      </div>

      <label class="rx-check">
        <input type="checkbox" bind:checked={s.overwrite} />
        <span>{t("reel.overwrite")}</span>
      </label>

      <div class="rx-actions">
        <button class="rx-btn" onclick={doPlan} disabled={!canPlan}>
          {busy === "plan" ? t("common.working") : t("reel.plan")}
        </button>
        <button class="rx-btn rx-btn--primary" onclick={doStart}
                disabled={!canPlan || !planTotal || isRunning}>
          {t("reel.start", { n: planTotal })}
        </button>
        {#if isRunning}
          <button class="rx-btn rx-btn--danger" onclick={doCancel}>{t("common.cancel")}</button>
        {/if}
      </div>

      {#if planTotal > 0 && !isRunning}
        <p class="rx-note">
          {t("reel.planned", { n: planTotal })}
          {#if skipped.length}· {t("reel.skipped", { n: skipped.length })}{/if}
        </p>
      {/if}

      {#if total > 0}
        <div class="rx-progress">
          <div class="rx-bar"><span style={`width:${percent}%`}></span></div>
          <div class="rx-progress__meta">
            <b>{completed} / {total}</b>
            <span>{percent}%</span>
            {#if elapsedLabel}<span>{elapsedLabel}</span>{/if}
          </div>
          {#each running as label}
            <div class="rx-running">{label}</div>
          {/each}
        </div>
      {/if}

      {#each failed as f}
        <div class="rx-alert rx-alert--err rx-alert--sm">{f.label}: {f.error}</div>
      {/each}
      {#each warnings as w}
        <div class="rx-alert rx-alert--warn rx-alert--sm">{w}</div>
      {/each}
    </section>
  </div>

  <!-- ---------------------------------------------------------- timeline -->
  {#if preview}
    <section class="rx-card rx-timeline">
      <div class="rx-card__hd">
        <h2>{t("reel.timeline.title")}</h2>
        <p>
          {preview.output} · {fmt(preview.total_sec)}
          · {t("reel.timeline.onPause", { n: preview.cuts_on_pause })}
        </p>
      </div>

      <div class="rx-track">
        {#each preview.segments as seg}
          <div class={`rx-seg rx-seg--${seg.role}`}
               style={`flex:${seg.visible}`}
               title={`${roleLabel(seg.role)} · ${fmt(seg.visible)} · ${seg.source} @${seg.source_start.toFixed(2)}s`}>
            <span class="rx-seg__name">{roleLabel(seg.role)}</span>
            <span class="rx-seg__len">{fmt(seg.visible)}</span>
            {#if seg.snapped}<span class="rx-seg__pause" title={t("reel.timeline.snapped")}>♪</span>{/if}
          </div>
        {/each}
      </div>

      <div class="rx-legend">
        <span><i class="rx-sw rx-sw--presenter"></i>{t("reel.role.presenter")}</span>
        <span><i class="rx-sw rx-sw--broll"></i>{t("reel.role.broll")}</span>
        <span><i class="rx-sw rx-sw--store"></i>{t("reel.role.store")}</span>
        <span><i class="rx-sw rx-sw--outro"></i>{t("reel.role.outro")}</span>
        <span class="rx-legend__note">♪ {t("reel.timeline.snapped")}</span>
      </div>

      {#each [...preview.notes, ...preview.warnings] as n}
        <div class="rx-alert rx-alert--warn rx-alert--sm">{n}</div>
      {/each}

      {#if planTotal > 1}
        <div class="rx-row">
          <button class="rx-btn rx-btn--sm" disabled={previewIndex <= 0}
                  onclick={() => doPreview(previewIndex - 1)}>←</button>
          <span class="rx-note">{t("reel.timeline.nth", { i: previewIndex + 1, n: planTotal })}</span>
          <button class="rx-btn rx-btn--sm" disabled={previewIndex >= planTotal - 1}
                  onclick={() => doPreview(previewIndex + 1)}>→</button>
        </div>
      {/if}
    </section>
  {/if}

  {#if plan.length && !preview}
    <section class="rx-card">
      <div class="rx-card__hd"><h2>{t("reel.plan.title")}</h2></div>
      <ul class="rx-plan">
        {#each plan.slice(0, 24) as o}
          <li><code>{o.folder ? `${o.folder}/` : ""}{o.name}</code></li>
        {/each}
      </ul>
      {#if plan.length > 24}
        <p class="rx-note">{t("reel.plan.more", { n: plan.length - 24 })}</p>
      {/if}
    </section>
  {/if}
</div>

<style>
  .rx { display: flex; flex-direction: column; gap: 16px; padding: 4px 2px 32px; }

  .rx-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; }
  .rx-head h1 { margin: 0; font-size: 22px; letter-spacing: -0.01em; }
  .rx-head p { margin: 4px 0 0; color: var(--muted, #8b93a7); font-size: 13px; }

  .rx-ghost {
    border: 1px solid var(--line, #2a3044); background: transparent;
    color: var(--muted, #8b93a7); border-radius: 999px;
    padding: 6px 14px; font-size: 12px; cursor: pointer; white-space: nowrap;
  }
  .rx-ghost:hover { color: var(--fg, #e8ecf5); border-color: var(--accent, #5b8cff); }

  .rx-grid {
    display: grid; gap: 16px;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    align-items: start;
  }

  .rx-card {
    background: var(--panel, #151a26); border: 1px solid var(--line, #2a3044);
    border-radius: 14px; padding: 18px; display: flex; flex-direction: column; gap: 14px;
  }
  .rx-card__hd h2 {
    margin: 0; font-size: 15px; display: flex; align-items: center; gap: 9px;
  }
  .rx-card__hd p { margin: 5px 0 0; font-size: 12px; color: var(--muted, #8b93a7); }
  .rx-step {
    width: 21px; height: 21px; border-radius: 7px; display: grid; place-items: center;
    background: var(--accent, #5b8cff); color: #fff; font-size: 11px; font-weight: 700;
  }

  .rx-field { display: flex; flex-direction: column; gap: 6px; }
  .rx-field > label { font-size: 12px; font-weight: 600; color: var(--fg, #e8ecf5); }
  .rx-field small { font-size: 11px; color: var(--muted, #8b93a7); line-height: 1.45; }
  .rx-warn { color: var(--warn, #e0a44a) !important; }

  .rx-input { display: flex; gap: 6px; }
  .rx-input input { flex: 1; min-width: 0; }
  input[type="text"], input[type="number"], select {
    background: var(--bg, #0d111a); border: 1px solid var(--line, #2a3044);
    color: var(--fg, #e8ecf5); border-radius: 9px; padding: 8px 10px; font-size: 13px;
    width: 100%;
  }
  .rx-input button, .rx-btn {
    background: var(--bg, #0d111a); border: 1px solid var(--line, #2a3044);
    color: var(--fg, #e8ecf5); border-radius: 9px; padding: 8px 13px;
    font-size: 12px; cursor: pointer; white-space: nowrap;
  }
  .rx-input button:hover, .rx-btn:hover:not(:disabled) { border-color: var(--accent, #5b8cff); }
  .rx-btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .rx-btn--primary { background: var(--accent, #5b8cff); border-color: var(--accent, #5b8cff); color: #fff; }
  .rx-btn--danger { border-color: var(--err, #e05b5b); color: var(--err, #e05b5b); }
  .rx-btn--sm { padding: 4px 10px; }

  .rx-pair { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }

  .rx-slider { display: flex; flex-direction: column; gap: 5px; }
  .rx-slider label {
    font-size: 12px; font-weight: 600; display: flex; justify-content: space-between;
    gap: 8px; align-items: baseline;
  }
  .rx-slider label b { font-weight: 600; color: var(--accent, #5b8cff); font-variant-numeric: tabular-nums; }
  .rx-slider small { font-size: 11px; color: var(--muted, #8b93a7); line-height: 1.45; }
  input[type="range"] { width: 100%; accent-color: var(--accent, #5b8cff); }
  input[type="range"]:disabled { opacity: 0.4; }

  .rx-sublabel { font-size: 12px; font-weight: 600; }
  .rx-anchors {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px;
    width: 96px; aspect-ratio: 9/16; padding: 4px;
    background: var(--bg, #0d111a); border: 1px solid var(--line, #2a3044);
    border-radius: 8px;
  }
  .rx-anchor {
    border: 1px solid var(--line, #2a3044); background: transparent;
    border-radius: 4px; cursor: pointer; padding: 0;
  }
  .rx-anchor:hover { border-color: var(--accent, #5b8cff); }
  .rx-anchor.on { background: var(--accent, #5b8cff); border-color: var(--accent, #5b8cff); }

  .rx-check { display: flex; align-items: center; gap: 8px; font-size: 12px; cursor: pointer; }
  .rx-check input { accent-color: var(--accent, #5b8cff); }

  .rx-actions { display: flex; gap: 8px; flex-wrap: wrap; }
  .rx-row { display: flex; align-items: center; gap: 10px; }
  .rx-note { margin: 0; font-size: 12px; color: var(--muted, #8b93a7); line-height: 1.5; }
  .rx-tip { display: flex; align-items: center; gap: 6px; }
  .rx-link {
    background: none; border: none; color: var(--accent, #5b8cff);
    cursor: pointer; font-size: 11px; text-decoration: underline; padding: 0;
  }

  .rx-specs { display: grid; gap: 6px; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }
  .rx-specs div { display: flex; flex-direction: column; gap: 2px; font-size: 12px; }
  .rx-specs span { color: var(--muted, #8b93a7); font-size: 11px; }

  .rx-progress { display: flex; flex-direction: column; gap: 7px; }
  .rx-bar { height: 7px; border-radius: 999px; background: var(--bg, #0d111a); overflow: hidden; }
  .rx-bar span { display: block; height: 100%; background: var(--accent, #5b8cff); transition: width 0.3s; }
  .rx-progress__meta { display: flex; gap: 12px; font-size: 12px; color: var(--muted, #8b93a7); }
  .rx-running {
    font-size: 11px; color: var(--muted, #8b93a7);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }

  .rx-alert {
    border-radius: 10px; padding: 10px 13px; font-size: 12px; line-height: 1.5;
    border: 1px solid transparent;
  }
  .rx-alert--sm { padding: 7px 11px; font-size: 11px; }
  .rx-alert--err { background: rgba(224, 91, 91, 0.12); border-color: rgba(224, 91, 91, 0.4); color: #ffb4b4; }
  .rx-alert--warn { background: rgba(224, 164, 74, 0.12); border-color: rgba(224, 164, 74, 0.35); color: #f0cd94; }
  .rx-alert__code {
    font-family: ui-monospace, monospace; font-size: 10px; opacity: 0.75;
    margin-right: 8px; padding: 1px 5px; border-radius: 4px; background: rgba(0, 0, 0, 0.25);
  }

  /* The timeline is the point of this screen, so it gets the full width. */
  .rx-track {
    display: flex; gap: 2px; height: 62px; border-radius: 10px; overflow: hidden;
    background: var(--bg, #0d111a);
  }
  .rx-seg {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 2px; min-width: 0; padding: 4px 2px; overflow: hidden; position: relative;
    font-size: 10px; color: #fff; text-align: center;
  }
  .rx-seg__name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; }
  .rx-seg__len { opacity: 0.75; font-variant-numeric: tabular-nums; }
  .rx-seg__pause { position: absolute; top: 2px; left: 4px; opacity: 0.85; font-size: 11px; }
  .rx-seg--presenter { background: #3d6bd6; }
  .rx-seg--broll { background: #2f8f74; }
  .rx-seg--store { background: #b5762c; }
  .rx-seg--outro { background: #6b4bb0; }

  .rx-legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 11px; color: var(--muted, #8b93a7); }
  .rx-legend span { display: flex; align-items: center; gap: 6px; }
  .rx-sw { width: 11px; height: 11px; border-radius: 3px; display: inline-block; }
  .rx-sw--presenter { background: #3d6bd6; }
  .rx-sw--broll { background: #2f8f74; }
  .rx-sw--store { background: #b5762c; }
  .rx-sw--outro { background: #6b4bb0; }
  .rx-legend__note { margin-left: auto; }

  .rx-plan { margin: 0; padding-left: 18px; font-size: 11px; color: var(--muted, #8b93a7); }
  .rx-plan code { font-size: 11px; }
</style>
