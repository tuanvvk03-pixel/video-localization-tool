<script lang="ts">
  // Composite screen (Phase H) — batch-produce ad creatives by crossing a pool
  // of presenter clips and voice-overs against shared background/logo/music.
  //
  // The layout column carries a live 9:16 preview rather than a wall of number
  // inputs: presenter placement is a visual decision, and dragging an anchor is
  // the only honest way to make it. Everything the preview shows is derived from
  // the same settings object the server receives, so what you see is what renders.
  import { post, ApiError, pickLocalFile } from "../../lib/api";
  import type { ScreenCtx } from "../../lib/screen";

  let { ctx }: { ctx: ScreenCtx } = $props();
  const t = (k: string, v?: Record<string, unknown>) => (ctx?.t ?? ((x: string) => x))(k, v);

  interface PlannedOutput {
    name: string; presenter: string | null; voice: string; folder?: string;
  }
  interface Trial {
    encoder: string; workers: number; sec_per_video: number | null;
    realtime_factor: number; ok: number; error: string;
  }
  interface CompositeState {
    background: string; overlaysDir: string; voicesDir: string;
    logo: string; bgm: string; outDir: string;
    outputSize: string; overwrite: boolean; maxWorkers: number;
    settings: Record<string, any>;
  }

  const ANCHORS = [
    ["top-left", "top-center", "top-right"],
    ["center-left", "center", "center-right"],
    ["bottom-left", "bottom-center", "bottom-right"],
  ];

  function defaultState(): CompositeState {
    return {
      background: "", overlaysDir: "", voicesDir: "", logo: "", bgm: "",
      outDir: "", outputSize: "1080x1920", overwrite: false, maxWorkers: 2,
      settings: {
        aspect_ratio: "9:16",
        overlay_anchor: "bottom-left", overlay_scale: 0.45,
        overlay_margin_x: 0.0, overlay_margin_y: 0.0, overlay_key: "auto",
        overlay_key_similarity: 0.02, overlay_key_blend: 0.01,
        logo_anchor: "top-right", logo_scale: 0.12,
        logo_margin_x: 0.03, logo_margin_y: 0.03,
        voice_gain_db: 0, bgm_gain_db: -14, background_gain_db: -60,
        overlay_key_choke: 1, overlay_key_feather: 1.2, tail_padding_sec: 0,
        video_encoder: "libx264", group_by: "voice",
      },
    };
  }

  let s = $state<CompositeState>((ctx?.compositeState as CompositeState) || defaultState());
  if (ctx) ctx.compositeState = s;

  // plan / run
  let plan = $state<PlannedOutput[]>([]);
  let planTotal = $state(0);
  let skipped = $state<Array<{ output: string; reason: string }>>([]);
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

  // machine / benchmark
  let machine = $state<any>(null);
  let encoders = $state<Record<string, string>>({});
  let trials = $state<Trial[]>([]);
  let bestTrial = $state<Trial | null>(null);
  let benchState = $state("");
  let benchPlanned = $state(0);
  let benchTimer: ReturnType<typeof setTimeout> | null = null;
  let eta = $state<any>(null);
  let showMachine = $state(false);

  const percent = $derived(total > 0 ? Math.round((completed / total) * 100) : 0);
  const canPlan = $derived(
    Boolean(s.background.trim() && s.outDir.trim()) && !busy,
  );
  const isRunning = $derived(jobState === "running");
  const workingEncoders = $derived(
    Object.entries(encoders).filter(([, v]) => v === "ok").map(([k]) => k),
  );
  // A hardware encoder that works here but is not selected is free speed being
  // left on the table — measured 3.6x on the development laptop. The default has
  // to stay libx264 (it works everywhere), so surface the upgrade instead.
  const fasterEncoder = $derived(
    s.settings.video_encoder === "libx264"
      ? workingEncoders.find((e) => e !== "libx264") || ""
      : "",
  );
  // dB is the unit ffmpeg wants, but "how much quieter than the voice" is what
  // anyone setting this is actually thinking. Show both.
  const bgmRatio = $derived(Math.pow(10, -Number(s.settings.bgm_gain_db) / 20));

  const elapsedLabel = $derived.by(() => {
    if (!startedAt || !isRunning) return "";
    const secs = Math.round((Date.now() - startedAt) / 1000);
    return `${Math.floor(secs / 60)}m ${String(secs % 60).padStart(2, "0")}s`;
  });

  function showError(err: unknown) {
    const e = err instanceof ApiError ? err : null;
    errorCode = e?.shortCode || "UI";
    errorMsg = e ? e.summary || e.message : (err as Error)?.message || t("error.generic");
  }
  const clearError = () => { errorMsg = ""; };

  function requestBody() {
    // An explicit frame size matters once backgrounds are mixed: without it the
    // size follows each background, so a low-res one yields a low-res output.
    const [w, h] = String(s.outputSize || "").split("x");
    const settings: Record<string, any> = { ...s.settings };
    if (w && h) { settings.output_width = Number(w); settings.output_height = Number(h); }
    else { delete settings.output_width; delete settings.output_height; }
    return {
      background: s.background.trim(),
      overlays: s.overlaysDir.trim() || null,
      voices: s.voicesDir.trim(),
      logo: s.logo.trim() || null,
      bgm: s.bgm.trim() || null,
      out_dir: s.outDir.trim(),
      overwrite: s.overwrite,
      settings,
    };
  }

  async function pickFile(field: "background" | "logo" | "bgm", filters: string[]) {
    const r = await pickLocalFile({ filters });
    if (r?.ok && r.path) s[field] = String(r.path);
  }
  // No folder helper in lib/api yet — /api/pick-folder is a plain POST.
  async function pickFolder(field: "background" | "overlaysDir" | "voicesDir" | "outDir") {
    try {
      const d = await post<{ path?: string }>("/api/pick-folder", {});
      if (d?.path) s[field] = String(d.path);
    } catch (e) { showError(e); }
  }

  const baseName = (p: string) => String(p || "").split(/[\\/]/).filter(Boolean).pop() || "";

  // ---- machine ------------------------------------------------------------
  async function loadMachine() {
    try {
      const d = await post<any>("/api/composite/machine", { out_dir: s.outDir.trim() || null });
      machine = d.machine;
      encoders = d.encoders || {};
      if (!s.maxWorkers || s.maxWorkers < 1) s.maxWorkers = d.machine?.suggested_workers || 2;
    } catch (e) { showError(e); }
  }

  async function runBenchmark() {
    clearError();
    trials = []; bestTrial = null; eta = null;
    try {
      const d = await post<any>("/api/composite/benchmark/start", {
        assets_dir: s.overlaysDir.trim() ? parentOf(s.overlaysDir) : "",
        all_encoders: true,
      });
      benchPlanned = d.planned || 0;
      benchState = "running";
      pollBenchmark();
    } catch (e) { showError(e); benchState = ""; }
  }

  /** engine expects a folder holding Background/ and AI/, not AI/ itself. */
  function parentOf(p: string): string {
    const parts = String(p).split(/[\\/]/).filter(Boolean);
    parts.pop();
    const joined = parts.join(String(p).includes("\\") ? "\\" : "/");
    return String(p).startsWith("/") ? "/" + joined : joined;
  }

  function pollBenchmark() {
    if (benchTimer) clearTimeout(benchTimer);
    benchTimer = setTimeout(async () => {
      try {
        const d = await post<any>("/api/composite/benchmark/progress", {
          video_count: planTotal || 0,
          seconds_each: 24,
        });
        trials = d.trials || [];
        benchPlanned = d.planned || benchPlanned;
        benchState = d.state || "";
        machine = d.machine || machine;
        encoders = d.encoders || encoders;
        if (d.best) {
          bestTrial = d.best;
          eta = d.eta || null;
        }
        if (["succeeded", "failed", "cancelled"].includes(benchState)) return;
      } catch (e) { showError(e); benchState = ""; return; }
      pollBenchmark();
    }, 1500);
  }

  function applyRecommendation() {
    if (!bestTrial) return;
    s.maxWorkers = bestTrial.workers;
    s.settings.video_encoder = bestTrial.encoder;
  }

  // ---- plan / run ---------------------------------------------------------
  async function doPlan() {
    clearError();
    busy = "plan";
    try {
      const d = await post<any>("/api/composite/plan", requestBody());
      plan = d.outputs || [];
      planTotal = d.total || 0;
      skipped = d.skipped || [];
    } catch (e) { showError(e); plan = []; planTotal = 0; }
    finally { busy = ""; }
  }

  async function doStart() {
    clearError();
    busy = "run";
    completed = 0; failed = []; warnings = []; running = [];
    startedAt = Date.now();
    try {
      const d = await post<any>("/api/composite/start", {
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
        const d = await post<any>("/api/composite/progress", { out_dir: s.outDir.trim() });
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
    try { await post("/api/composite/cancel", { out_dir: s.outDir.trim() }); }
    catch (e) { showError(e); }
  }
  async function revealOut() {
    try { await post("/api/reveal", { path: s.outDir.trim() }); } catch { /* best effort */ }
  }

  $effect(() => {
    void loadMachine();
    return () => {
      if (pollTimer) clearTimeout(pollTimer);
      if (benchTimer) clearTimeout(benchTimer);
    };
  });

  // Preview geometry: percentages of the frame, mirroring the ffmpeg anchor maths.
  function boxStyle(anchor: string, scale: number, mx: number, my: number, ratio: number) {
    const w = scale * 100;
    const h = w * ratio;                    // ratio = frame_w/frame_h * clip_h/clip_w
    const [v, hz] = anchor === "center" ? ["center", "center"] : anchor.split("-");
    const x = hz === "left" ? `left:${mx * 100}%`
      : hz === "right" ? `right:${mx * 100}%`
      : `left:50%;transform:translateX(-50%)`;
    const y = v === "top" ? `top:${my * 100}%`
      : v === "bottom" ? `bottom:${my * 100}%`
      : `top:50%`;
    const centreBoth = anchor === "center" ? "transform:translate(-50%,-50%);" : "";
    return `width:${w}%;height:${h}%;${x};${y};${centreBoth}`;
  }
</script>

<div class="cx">
  {#if errorMsg}
    <div class="cx-alert cx-alert--err">
      <span class="cx-alert__code">{errorCode}</span>{errorMsg}
    </div>
  {/if}

  <header class="cx-head">
    <div>
      <h1>{t("composite.title")}</h1>
      <p>{t("composite.subtitle")}</p>
    </div>
    <button class="cx-ghost" onclick={() => { showMachine = !showMachine; }}>
      {machine?.cpu?.logical_cores ? `${machine.cpu.logical_cores} ${t("composite.threads")}` : t("composite.machine")}
      · {s.maxWorkers} {t("composite.parallel")}
      {#if s.settings.video_encoder !== "libx264"}· {s.settings.video_encoder}{/if}
    </button>
  </header>

  {#if showMachine}
    <section class="cx-card cx-machine">
      <div class="cx-card__hd">
        <h2>{t("composite.machine.title")}</h2>
        <p>{t("composite.machine.sub")}</p>
      </div>

      {#if machine}
        <div class="cx-specs">
          <div><span>{t("composite.spec.cpu")}</span><b>{machine.cpu?.name || "—"}</b></div>
          <div><span>{t("composite.spec.cores")}</span><b>{machine.cpu?.physical_cores ?? "?"} / {machine.cpu?.logical_cores ?? "?"}</b></div>
          <div><span>{t("composite.spec.ram")}</span><b>{machine.memory?.total_gb?.toFixed(1)} GB ({machine.memory?.free_gb?.toFixed(1)} {t("composite.free")})</b></div>
          {#if machine.disk_free_gb}
            <div><span>{t("composite.spec.disk")}</span><b>{machine.disk_free_gb.toFixed(0)} GB {t("composite.free")}</b></div>
          {/if}
          {#each machine.gpus || [] as g}
            <div><span>GPU</span><b>{g}</b></div>
          {/each}
        </div>

        <div class="cx-enc">
          {#each Object.entries(encoders) as [name, status]}
            <div class="cx-enc__row" class:ok={status === "ok"}>
              <span class="cx-dot"></span>
              <code>{name}</code>
              <small>{status === "ok" ? t("composite.enc.ok") : status}</small>
            </div>
          {/each}
        </div>
      {/if}

      <div class="cx-row">
        <button class="cx-btn" onclick={runBenchmark} disabled={benchState === "running"}>
          {benchState === "running"
            ? t("composite.bench.running", { n: trials.length, total: benchPlanned })
            : t("composite.bench.run")}
        </button>
        {#if bestTrial}
          <button class="cx-btn cx-btn--primary" onclick={applyRecommendation}>
            {t("composite.bench.apply")}
          </button>
        {/if}
      </div>

      {#if trials.length}
        <table class="cx-table">
          <thead>
            <tr><th>{t("composite.bench.encoder")}</th><th>{t("composite.parallel")}</th>
                <th>{t("composite.bench.perVideo")}</th><th>{t("composite.bench.speed")}</th></tr>
          </thead>
          <tbody>
            {#each trials as tr}
              <tr class:best={bestTrial && tr.encoder === bestTrial.encoder && tr.workers === bestTrial.workers}>
                <td><code>{tr.encoder}</code></td>
                <td>{tr.workers}</td>
                <td>{tr.sec_per_video ? `${tr.sec_per_video.toFixed(1)}s` : "—"}</td>
                <td>{tr.realtime_factor ? `${tr.realtime_factor.toFixed(1)}x` : "—"}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}

      {#if bestTrial}
        <div class="cx-reco">
          <strong>{t("composite.bench.best", { enc: bestTrial.encoder, n: bestTrial.workers })}</strong>
          {#if eta && planTotal}
            <span>{t("composite.bench.eta", { n: planTotal, mins: Math.round(eta.total_minutes) })}</span>
          {/if}
        </div>
      {/if}
    </section>
  {/if}

  <div class="cx-grid">
    <!-- ------------------------------------------------ assets -->
    <section class="cx-card">
      <div class="cx-card__hd">
        <h2><span class="cx-step">1</span>{t("composite.assets.title")}</h2>
        <p>{t("composite.assets.sub")}</p>
      </div>

      <div class="cx-field">
        <label for="cx-bg">{t("composite.background")}</label>
        <div class="cx-input">
          <input id="cx-bg" type="text" bind:value={s.background} placeholder="nen.mp4 / thư mục" />
          <button onclick={() => pickFile("background", ["mp4", "mov", "mkv", "webm", "m4v"])}>{t("common.file")}</button>
          <button onclick={() => pickFolder("background")}>{t("common.folder")}</button>
        </div>
        <small>{t("composite.background.hint")}</small>
      </div>

      <div class="cx-field">
        <label for="cx-ai">{t("composite.overlays")}</label>
        <div class="cx-input">
          <input id="cx-ai" type="text" bind:value={s.overlaysDir} placeholder="./AI" />
          <button onclick={() => pickFolder("overlaysDir")}>{t("common.folder")}</button>
        </div>
        <small>{t("composite.overlays.hint")}</small>
      </div>

      <div class="cx-field">
        <label for="cx-vo">{t("composite.voices")}</label>
        <div class="cx-input">
          <input id="cx-vo" type="text" bind:value={s.voicesDir} placeholder="./Sound" />
          <button onclick={() => pickFolder("voicesDir")}>{t("common.folder")}</button>
        </div>
        <small class={s.voicesDir.trim() ? "cx-accent" : ""}>
          {s.voicesDir.trim() ? t("composite.voices.hint") : t("composite.voices.empty")}
        </small>
      </div>

      <div class="cx-two">
        <div class="cx-field">
          <label for="cx-logo">{t("composite.logo")}</label>
          <div class="cx-input">
            <input id="cx-logo" type="text" bind:value={s.logo} placeholder="logo.png" />
            <button onclick={() => pickFile("logo", ["png", "webp", "jpg", "jpeg"])}>…</button>
          </div>
        </div>
        <div class="cx-field">
          <label for="cx-bgm">{t("composite.bgm")}</label>
          <div class="cx-input">
            <input id="cx-bgm" type="text" bind:value={s.bgm} placeholder="nhac.mp3" />
            <button onclick={() => pickFile("bgm", ["mp3", "wav", "m4a", "aac"])}>…</button>
          </div>
        </div>
      </div>

      <div class="cx-field">
        <label for="cx-out">{t("composite.outDir")}</label>
        <div class="cx-input">
          <input id="cx-out" type="text" bind:value={s.outDir} placeholder="./output" />
          <button onclick={() => pickFolder("outDir")}>{t("common.folder")}</button>
        </div>
      </div>

      <div class="cx-field">
        <label class="cx-lbl" for="cx-group">{t("composite.groupBy")}</label>
        <select id="cx-group" bind:value={s.settings.group_by}>
          <option value="voice">{t("composite.groupBy.voice")}</option>
          <option value="background">{t("composite.groupBy.background")}</option>
          <option value="none">{t("composite.groupBy.none")}</option>
        </select>
        <small>{t("composite.groupBy.hint")}</small>
      </div>
    </section>

    <!-- ------------------------------------------------ layout + preview -->
    <section class="cx-card">
      <div class="cx-card__hd">
        <h2><span class="cx-step">2</span>{t("composite.layout.title")}</h2>
        <p>{t("composite.layout.sub")}</p>
      </div>

      <div class="cx-stage">
        <div class="cx-frame">
          <div class="cx-frame__bg">{baseName(s.background) || t("composite.preview.bg")}</div>
          <div class="cx-frame__ov"
               style={boxStyle(s.settings.overlay_anchor, s.settings.overlay_scale,
                               s.settings.overlay_margin_x, s.settings.overlay_margin_y, 1.0)}>
            <span>AI</span>
          </div>
          <div class="cx-frame__logo"
               style={boxStyle(s.settings.logo_anchor, s.settings.logo_scale,
                               s.settings.logo_margin_x, s.settings.logo_margin_y, 0.5625)}>
            <span>◆</span>
          </div>
          <div class="cx-frame__size">{s.outputSize || "auto"}</div>
        </div>

        <div class="cx-controls">
          <div class="cx-field">
            <span class="cx-lbl">{t("composite.overlay.anchor")}</span>
            <div class="cx-anchors">
              {#each ANCHORS as row}
                {#each row as a}
                  <button type="button" class="cx-anchor"
                          class:on={s.settings.overlay_anchor === a}
                          aria-label={a}
                          onclick={() => { s.settings.overlay_anchor = a; }}></button>
                {/each}
              {/each}
            </div>
          </div>

          <div class="cx-field">
            <span class="cx-lbl">{t("composite.overlay.scale")}
              <b>{Math.round(s.settings.overlay_scale * 100)}%</b></span>
            <input type="range" min="0.05" max="1" step="0.01" bind:value={s.settings.overlay_scale} />
          </div>

          <div class="cx-field">
            <span class="cx-lbl">{t("composite.overlay.margin")}
              <b>{Math.round(s.settings.overlay_margin_x * 100)}%</b></span>
            <input type="range" min="0" max="0.2" step="0.005"
                   value={s.settings.overlay_margin_x}
                   oninput={(e) => {
                     const v = Number((e.target as HTMLInputElement).value);
                     s.settings.overlay_margin_x = v; s.settings.overlay_margin_y = v;
                   }} />
          </div>

          <div class="cx-field">
            <label class="cx-lbl" for="cx-key">{t("composite.overlay.key")}</label>
            <select id="cx-key" bind:value={s.settings.overlay_key}>
              <option value="auto">{t("composite.key.auto")}</option>
              <option value="none">{t("composite.key.none")}</option>
              <option value="black">{t("composite.key.black")}</option>
              <option value="green">{t("composite.key.green")}</option>
            </select>
            <small>{t("composite.overlay.key.hint")}</small>
          </div>

          {#if s.settings.overlay_key !== "none"}
            <div class="cx-field">
              <span class="cx-lbl">{t("composite.key.strength")}
                <b>{s.settings.overlay_key_similarity.toFixed(3)}</b></span>
              <input type="range" min="0.005" max="0.08" step="0.005"
                     bind:value={s.settings.overlay_key_similarity} />
              <small class={s.settings.overlay_key_similarity > 0.05 ? "cx-warn" : ""}>
                {s.settings.overlay_key_similarity > 0.05
                  ? t("composite.key.strength.risk")
                  : t("composite.key.strength.hint")}
              </small>
            </div>
          {/if}
        </div>
      </div>

      <details class="cx-more">
        <summary>{t("composite.more")}</summary>
        <div class="cx-two">
          <div class="cx-field">
            <label class="cx-lbl" for="cx-size">{t("composite.outputSize")}</label>
            <select id="cx-size" bind:value={s.outputSize}>
              <option value="1080x1920">1080 × 1920 (9:16)</option>
              <option value="720x1280">720 × 1280 (9:16)</option>
              <option value="1080x1080">1080 × 1080 (1:1)</option>
              <option value="">{t("composite.outputSize.auto")}</option>
            </select>
            <small>{t("composite.outputSize.hint")}</small>
          </div>
          <div class="cx-field">
            <label class="cx-lbl" for="cx-la">{t("composite.logo.anchor")}</label>
            <select id="cx-la" bind:value={s.settings.logo_anchor}>
              {#each ANCHORS.flat() as a}<option value={a}>{a}</option>{/each}
            </select>
          </div>
          <div class="cx-field">
            <span class="cx-lbl">{t("composite.logo.scale")} <b>{Math.round(s.settings.logo_scale * 100)}%</b></span>
            <input type="range" min="0.02" max="0.5" step="0.01" bind:value={s.settings.logo_scale} />
          </div>
          <div class="cx-field">
            <span class="cx-lbl">{t("composite.bgGain")}
              <b>{s.settings.background_gain_db <= -60
                    ? t("composite.bgGain.off")
                    : s.settings.background_gain_db + " dB"}</b></span>
            <input type="range" min="-60" max="0" step="1"
                   bind:value={s.settings.background_gain_db} />
            <small>{s.settings.background_gain_db <= -60
                      ? t("composite.bgGain.hint.off")
                      : t("composite.bgGain.hint.on")}</small>
          </div>
          <div class="cx-field">
            <span class="cx-lbl">{t("composite.edgeClean")}
              <b>{s.settings.overlay_key_choke === 0 && s.settings.overlay_key_feather === 0
                    ? t("composite.edgeClean.off") : t("composite.edgeClean.on")}</b></span>
            <input type="range" min="0" max="3" step="1"
                   value={s.settings.overlay_key_choke}
                   oninput={(e) => {
                     const v = Number((e.target as HTMLInputElement).value);
                     s.settings.overlay_key_choke = v;
                     s.settings.overlay_key_feather = v === 0 ? 0 : 1.2;
                   }} />
            <small>{t("composite.edgeClean.hint")}</small>
          </div>
          <div class="cx-field">
            <span class="cx-lbl">{t("composite.bgmGain")}
              <b>{s.settings.bgm_gain_db} dB</b></span>
            <input type="range" min="-40" max="0" step="1" bind:value={s.settings.bgm_gain_db} />
            <small>{bgmRatio >= 1
              ? t("composite.bgmGain.ratio", { n: bgmRatio.toFixed(1) })
              : t("composite.bgmGain.louder")}</small>
          </div>
          <div class="cx-field">
            <label class="cx-lbl" for="cx-enc">{t("composite.encoder")}</label>
            <select id="cx-enc" bind:value={s.settings.video_encoder}>
              {#each (workingEncoders.length ? workingEncoders : ["libx264"]) as e}
                <option value={e}>{e}</option>
              {/each}
            </select>
            <small>{t("composite.encoder.hint")}</small>
          </div>
          <div class="cx-field">
            <span class="cx-lbl">{t("composite.workers")} <b>{s.maxWorkers}</b></span>
            <input type="range" min="1" max="8" step="1" bind:value={s.maxWorkers} />
          </div>
        </div>
      </details>
    </section>
  </div>

  <!-- ------------------------------------------------ run -->
  <section class="cx-card">
    <div class="cx-card__hd">
      <h2><span class="cx-step">3</span>{t("composite.run.title")}</h2>
    </div>

    {#if fasterEncoder}
      <button class="cx-tip" onclick={() => { s.settings.video_encoder = fasterEncoder; }}>
        {t("composite.encoder.faster", { enc: fasterEncoder })}
      </button>
    {/if}

    <div class="cx-row cx-row--run">
      <label class="cx-check">
        <input type="checkbox" bind:checked={s.overwrite} />
        {t("composite.overwrite")}
      </label>
      <div class="cx-spacer"></div>
      <button class="cx-btn" onclick={doPlan} disabled={!canPlan}>{t("composite.plan")}</button>
      <button class="cx-btn cx-btn--primary" onclick={doStart}
              disabled={!canPlan || planTotal === 0 || isRunning}>
        {t("composite.start", { n: planTotal })}
      </button>
      {#if isRunning}
        <button class="cx-btn cx-btn--danger" onclick={doCancel}>{t("common.cancel")}</button>
      {/if}
      {#if s.outDir.trim()}
        <button class="cx-ghost" onclick={revealOut}>{t("composite.reveal")}</button>
      {/if}
    </div>

    {#if planTotal > 0 && !isRunning && completed === 0}
      <div class="cx-plan">
        <p class="cx-plan__count">{t("composite.planned", { n: planTotal })}</p>
        <ul>
          {#each plan.slice(0, 8) as o}
            <li>
              <code>{o.folder ? `${o.folder}/${o.name}` : o.name}</code>
              <span>{o.presenter ?? "—"} × {o.voice}</span>
            </li>
          {/each}
          {#if plan.length > 8}<li class="muted">… +{plan.length - 8}</li>{/if}
        </ul>
      </div>
    {/if}

    {#if skipped.length}
      <p class="cx-note">{t("composite.skipped", { n: skipped.length })}</p>
    {/if}

    {#if total > 0 && (isRunning || completed > 0)}
      <div class="cx-progress">
        <div class="cx-progress__bar"><div style="width:{percent}%"></div></div>
        <div class="cx-progress__meta">
          <b>{completed} / {total}</b>
          <span>{percent}%</span>
          {#if elapsedLabel}<span>{elapsedLabel}</span>{/if}
          <span class="cx-state cx-state--{jobState}">{jobState}</span>
        </div>
        {#each running as r}<div class="cx-running">{r}</div>{/each}
      </div>
    {/if}

    {#each warnings as w}<div class="cx-alert cx-alert--warn">{w}</div>{/each}
    {#each failed as f}
      <div class="cx-alert cx-alert--err"><b>{f.label}</b>{f.error}</div>
    {/each}
  </section>
</div>

<style>
  .cx { display: flex; flex-direction: column; gap: 1rem; padding-bottom: 2rem; }

  .cx-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; }
  .cx-head h1 { margin: 0; font-size: 1.35rem; color: var(--text-1); }
  .cx-head p { margin: .25rem 0 0; color: var(--text-3); font-size: .9rem; }

  .cx-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(23rem, 1fr)); gap: 1rem; }

  .cx-card {
    background: var(--bg-1); border: 1px solid var(--line-soft);
    border-radius: var(--radius-lg); padding: 1.1rem; display: flex;
    flex-direction: column; gap: .9rem; box-shadow: var(--shadow-md);
  }
  .cx-card__hd h2 { margin: 0; font-size: 1rem; color: var(--text-1); display: flex; align-items: center; gap: .55rem; }
  .cx-card__hd p { margin: .3rem 0 0; color: var(--text-3); font-size: .85rem; }
  .cx-step {
    width: 1.5rem; height: 1.5rem; border-radius: 50%; display: grid; place-items: center;
    background: linear-gradient(135deg, var(--brand-4), var(--brand-5));
    color: #1a1206; font-size: .8rem; font-weight: 700;
  }

  .cx-field { display: flex; flex-direction: column; gap: .35rem; }
  .cx-field label, .cx-lbl { font-size: .82rem; color: var(--text-2); display: flex; justify-content: space-between; }
  .cx-lbl b { color: var(--brand-5); font-variant-numeric: tabular-nums; }
  .cx-field small { color: var(--text-3); font-size: .76rem; line-height: 1.35; }
  .cx-accent { color: var(--brand-5) !important; }
  .cx-warn { color: var(--warning) !important; }
  .cx-tip {
    text-align: left; width: 100%; cursor: pointer;
    background: rgba(254,168,55,.10); border: 1px solid rgba(254,168,55,.35);
    border-radius: var(--radius-sm); padding: .6rem .8rem;
    color: var(--text-1); font-size: .84rem;
  }
  .cx-tip:hover { background: rgba(254,168,55,.18); }

  .cx-input { display: flex; gap: .4rem; }
  .cx-input input { flex: 1; min-width: 0; }
  .cx-input input, select {
    background: var(--bg-0); border: 1px solid var(--line); color: var(--text-1);
    border-radius: var(--radius-sm); padding: .5rem .65rem; font-size: .85rem;
  }
  .cx-input button {
    background: var(--bg-3); border: 1px solid var(--line); color: var(--text-2);
    border-radius: var(--radius-sm); padding: .5rem .7rem; font-size: .8rem; cursor: pointer;
    white-space: nowrap;
  }
  .cx-input button:hover { background: var(--bg-2); color: var(--text-1); }
  .cx-two { display: grid; grid-template-columns: 1fr 1fr; gap: .75rem; }

  /* ---- preview stage ---- */
  .cx-stage { display: grid; grid-template-columns: minmax(8rem, 10rem) 1fr; gap: 1rem; align-items: start; }
  .cx-frame {
    position: relative; aspect-ratio: 9 / 16; border-radius: var(--radius-md);
    border: 1px solid var(--line); overflow: hidden;
    background: repeating-linear-gradient(45deg, var(--bg-2) 0 8px, var(--bg-3) 8px 16px);
  }
  .cx-frame__bg {
    position: absolute; inset: 0; display: grid; place-items: center; padding: .5rem;
    text-align: center; font-size: .62rem; color: var(--text-3); word-break: break-all;
  }
  .cx-frame__ov {
    position: absolute; border-radius: 6px; display: grid; place-items: center;
    background: linear-gradient(160deg, rgba(222,116,28,.85), rgba(89,62,103,.85));
    border: 1px solid var(--brand-5); color: #fff; font-size: .7rem; font-weight: 700;
    transition: all .12s ease-out;
  }
  .cx-frame__logo {
    position: absolute; border-radius: 4px; display: grid; place-items: center;
    background: rgba(254,168,55,.9); color: #1a1206; font-size: .6rem;
    transition: all .12s ease-out;
  }
  .cx-frame__size {
    position: absolute; left: 50%; bottom: .3rem; transform: translateX(-50%);
    font-size: .58rem; color: var(--text-3); background: rgba(0,0,0,.5);
    padding: .1rem .35rem; border-radius: 4px;
  }
  .cx-controls { display: flex; flex-direction: column; gap: .75rem; }

  .cx-anchors { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3px; width: 5.2rem; }
  .cx-anchor {
    aspect-ratio: 1; border-radius: 4px; border: 1px solid var(--line);
    background: var(--bg-0); cursor: pointer; padding: 0;
  }
  .cx-anchor:hover { border-color: var(--brand-4); }
  .cx-anchor.on { background: linear-gradient(135deg, var(--brand-4), var(--brand-5)); border-color: var(--brand-5); }

  .cx-more { border-top: 1px solid var(--line-soft); padding-top: .6rem; }
  .cx-more summary { cursor: pointer; font-size: .82rem; color: var(--text-2); }
  .cx-more .cx-two { margin-top: .8rem; }

  /* ---- machine ---- */
  .cx-specs { display: grid; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr)); gap: .5rem; }
  .cx-specs div { display: flex; flex-direction: column; background: var(--bg-0); border-radius: var(--radius-sm); padding: .45rem .6rem; }
  .cx-specs span { font-size: .7rem; color: var(--text-3); text-transform: uppercase; letter-spacing: .04em; }
  .cx-specs b { font-size: .82rem; color: var(--text-1); font-weight: 600; }

  .cx-enc { display: flex; flex-direction: column; gap: .3rem; }
  .cx-enc__row { display: flex; align-items: center; gap: .5rem; font-size: .78rem; color: var(--text-3); }
  .cx-enc__row code { color: var(--text-2); min-width: 6.5rem; }
  .cx-enc__row small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cx-dot { width: .5rem; height: .5rem; border-radius: 50%; background: var(--danger); flex: none; }
  .cx-enc__row.ok .cx-dot { background: var(--brand-5); }
  .cx-enc__row.ok small { color: var(--brand-5); }

  .cx-table { width: 100%; border-collapse: collapse; font-size: .8rem; }
  .cx-table th { text-align: left; color: var(--text-3); font-weight: 500; font-size: .72rem;
    text-transform: uppercase; letter-spacing: .04em; padding: .3rem .5rem; }
  .cx-table td { padding: .35rem .5rem; border-top: 1px solid var(--line-soft); color: var(--text-2); }
  .cx-table tr.best td { background: rgba(254,168,55,.10); color: var(--text-1); font-weight: 600; }

  .cx-reco {
    display: flex; flex-wrap: wrap; gap: .5rem 1rem; align-items: baseline;
    background: rgba(254,168,55,.10); border: 1px solid rgba(254,168,55,.3);
    border-radius: var(--radius-sm); padding: .6rem .8rem; font-size: .84rem; color: var(--text-1);
  }
  .cx-reco span { color: var(--text-2); }

  /* ---- run ---- */
  .cx-row { display: flex; gap: .5rem; align-items: center; flex-wrap: wrap; }
  .cx-row--run { border-top: 1px solid var(--line-soft); padding-top: .8rem; }
  .cx-spacer { flex: 1; }
  .cx-check { display: inline-flex; align-items: center; gap: .4rem; font-size: .82rem; color: var(--text-2); }

  .cx-btn {
    background: var(--bg-3); border: 1px solid var(--line); color: var(--text-1);
    border-radius: var(--radius-sm); padding: .55rem 1rem; font-size: .85rem;
    cursor: pointer; font-weight: 500;
  }
  .cx-btn:hover:not(:disabled) { background: var(--bg-2); }
  .cx-btn:disabled { opacity: .45; cursor: not-allowed; }
  .cx-btn--primary {
    background: linear-gradient(135deg, var(--brand-4), var(--brand-5));
    border-color: transparent; color: #1a1206; font-weight: 700;
  }
  .cx-btn--danger { border-color: var(--danger); color: var(--danger); background: transparent; }
  .cx-ghost {
    background: transparent; border: 1px solid var(--line); color: var(--text-3);
    border-radius: var(--radius-sm); padding: .45rem .8rem; font-size: .78rem; cursor: pointer;
  }
  .cx-ghost:hover { color: var(--text-1); border-color: var(--brand-4); }

  .cx-plan__count { margin: 0 0 .4rem; font-size: .85rem; color: var(--text-2); }
  .cx-plan ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: .2rem; }
  .cx-plan li { display: flex; justify-content: space-between; gap: 1rem; font-size: .76rem;
    background: var(--bg-0); border-radius: 6px; padding: .3rem .55rem; }
  .cx-plan li code { color: var(--text-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cx-plan li span { color: var(--text-3); white-space: nowrap; }
  .muted { color: var(--text-3); }
  .cx-note { margin: 0; font-size: .8rem; color: var(--text-3); }

  .cx-progress { display: flex; flex-direction: column; gap: .4rem; }
  .cx-progress__bar { height: .5rem; background: var(--bg-0); border-radius: 99px; overflow: hidden; }
  .cx-progress__bar div {
    height: 100%; background: linear-gradient(90deg, var(--brand-4), var(--brand-5));
    transition: width .3s ease-out;
  }
  .cx-progress__meta { display: flex; gap: .9rem; font-size: .8rem; color: var(--text-3); align-items: baseline; }
  .cx-progress__meta b { color: var(--text-1); font-variant-numeric: tabular-nums; }
  .cx-state { margin-left: auto; text-transform: uppercase; font-size: .68rem; letter-spacing: .05em; }
  .cx-state--running { color: var(--running); }
  .cx-state--succeeded { color: var(--brand-5); }
  .cx-state--failed { color: var(--danger); }
  .cx-running { font-size: .74rem; color: var(--text-3); padding-left: .2rem; }

  .cx-alert {
    border-radius: var(--radius-sm); padding: .6rem .8rem; font-size: .82rem;
    display: flex; gap: .5rem; align-items: baseline; flex-wrap: wrap;
  }
  .cx-alert--err { background: rgba(184,91,86,.14); border: 1px solid rgba(184,91,86,.45); color: var(--text-1); }
  .cx-alert--warn { background: rgba(254,168,55,.10); border: 1px solid rgba(254,168,55,.35); color: var(--text-2); }
  .cx-alert__code { font-size: .7rem; color: var(--danger); font-weight: 700; }

  @media (max-width: 720px) {
    .cx-stage { grid-template-columns: 1fr; }
    .cx-two { grid-template-columns: 1fr; }
  }
</style>
