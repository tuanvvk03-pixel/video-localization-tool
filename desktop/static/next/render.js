import { c as S, w as Mt, N as we, i as L, l as o, O as Zt, M as Pe, t as l, q as Ae, P as Te, a as v, Q as Ee, h as e, n as p, j as n, k as Me, f as St, p as Re, x as Ce, y as Ne, g as i, b as De, s as te, e as Bt, u as f, B as yt, o as rt, r as Le, R as Be, C as Fe } from "./chunks/Button-b7UlGxK-.js";
import { o as Ie } from "./chunks/index-client-761Bd4BP.js";
import { e as ee, i as re, s as Je } from "./chunks/screen-DJvJ_Ac1.js";
import { S as Ft } from "./chunks/StatusBadge-CcV9SRjc.js";
import { P as Oe } from "./chunks/ProgressBar-C2a3pmWf.js";
function Ve(_t, y, g = {}) {
  let r = !1, d = null, j = null, U = !1;
  function B() {
    r = !0, d && (d.close(), d = null), j && (clearInterval(j), j = null);
  }
  function ut() {
    if (r || j) return;
    const F = g.pollIntervalMs ?? 2e3, s = () => {
      r || S("/api/job-progress", { job_workspace: _t }).then((T) => {
        if (r) return;
        y.onProgress?.(T);
        const at = String(T?.lifecycle || "");
        (at === "completed" || at === "failed") && (y.onDone?.(T), B());
      }).catch((T) => {
        r || y.onError?.(T);
      });
    };
    j = setInterval(s, F), s();
  }
  if (typeof EventSource > "u" || !_t)
    return ut(), B;
  try {
    const F = new URLSearchParams({ job_workspace: _t });
    d = new EventSource(`/api/job-events?${F.toString()}`), d.addEventListener("progress", (s) => {
      U = !0;
      try {
        y.onProgress?.(JSON.parse(s.data));
      } catch {
      }
    }), d.addEventListener("done", (s) => {
      U = !0;
      try {
        y.onDone?.(JSON.parse(s.data));
      } catch {
      }
      B();
    }), d.onerror = () => {
      r || U || (d?.close(), d = null, ut());
    };
  } catch (F) {
    y.onError?.(F), ut();
  }
  return B;
}
var ze = /* @__PURE__ */ new Set([
  "$$slots",
  "$$events",
  "$$legacy",
  "title",
  "sub",
  "bodyClass",
  "headerRight",
  "children"
]), Ue = p('<div class="card-title"> </div>'), We = p('<div class="card-sub"> </div>'), qe = p('<div class="card-header"><div><!> <!></div> <!></div>'), Ke = p("<div><!> <div><!></div></div>");
function Et(_t, y) {
  let g = Mt(y, "title", 3, ""), r = Mt(y, "sub", 3, ""), d = Mt(y, "bodyClass", 3, ""), j = Ee(y, ze);
  var U = Ke();
  we(U, () => ({ class: "card", ...j }));
  var B = e(U);
  {
    var ut = (T) => {
      var at = qe(), ft = e(at), ht = e(ft);
      {
        var jt = (E) => {
          var D = Ue(), W = e(D);
          l(() => n(W, g())), v(E, D);
        };
        L(ht, (E) => {
          g() && E(jt);
        });
      }
      var $t = o(ht, 2);
      {
        var Rt = (E) => {
          var D = We(), W = e(D);
          l(() => n(W, r())), v(E, D);
        };
        L($t, (E) => {
          r() && E(Rt);
        });
      }
      var wt = o(ft, 2);
      {
        var kt = (E) => {
          var D = Me(), W = St(D);
          Zt(W, () => y.headerRight), v(E, D);
        };
        L(wt, (E) => {
          y.headerRight && E(kt);
        });
      }
      v(T, at);
    };
    L(B, (T) => {
      (g() || r() || y.headerRight) && T(ut);
    });
  }
  var F = o(B, 2), s = e(F);
  Zt(s, () => y.children ?? Pe), l(() => Ae(F, 1, Te(d() ? `card-body ${d()}` : "card-body"))), v(_t, U);
}
var Ge = p('<div class="error-banner" data-testid="render-error"><div class="error-code"> </div> <div class="error-message"> </div></div>'), He = p('<div class="card" data-testid="render-empty"><div class="empty-card"><div class="empty-icon">▶</div> <h3> </h3> <p> </p></div></div>'), Qe = p('<div class="card" data-testid="render-loading"><div class="empty-card"><div class="empty-icon">…</div> <h3> </h3> <p> </p></div></div>'), Ye = p('<div class="kv"><div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div></div>'), Xe = p('<div class="info-banner"> </div>'), Ze = p('<div class="meta-empty"> </div>'), tr = p('<div class="artifact"><div><div class="artifact-name"> </div> <small> </small></div> <!> <div class="toolbar"><!> <!></div></div>'), er = p('<div class="artifact"><div><div class="artifact-name"> </div> <small> </small></div> <!> <div class="toolbar"><!></div></div>'), ae = p("<!> <!>", 1), rr = p('<div class="small-muted"> </div>'), ar = p('<div class="artifact-list"><!></div> <div class="toolbar"><!> <!></div> <!>', 1), sr = p('<video class="render-preview-video" controls="" preload="metadata"></video>', 2), ir = p('<div class="thumb render-thumb"></div>'), nr = p('<!> <div class="kv"><div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div> <div class="item"><div class="k"> </div><div class="v"> </div></div></div> <div class="toolbar" style="margin-top:16px"><!></div>', 1), or = p('<div class="section-block"><div style="font-weight:800"> </div> <div class="small-muted" style="margin-top:6px"> </div> <!> <div class="small-muted" style="margin-top:8px"> </div></div>'), dr = p('<div class="screen stack" data-testid="render-screen"><!> <!> <div class="grid-2"><div class="stack"><!></div> <div class="stack"><!> <!></div></div></div>');
function cr(_t, y) {
  Re(y, !0);
  let g = Mt(y, "ctx", 7);
  const r = (t, a) => (g()?.t ?? ((c) => c))(t, a), d = () => String(g()?.jobWorkspace || ""), j = () => String(g()?.parentProjectRoot || ""), U = [
    "artifacts/translate/final_subtitle.srt",
    "artifacts/translate/final_subtitle_manifest.json",
    "artifacts/tts/tts_manifest.json",
    "artifacts/aligned/alignment_manifest.json",
    "artifacts/mixed/mix_manifest.json",
    "artifacts/render/final.mp4",
    "artifacts/render/render_manifest.json"
  ], B = {
    "artifacts/translate/final_subtitle.srt": "voice_edited",
    "artifacts/translate/final_subtitle_manifest.json": "voice_edited",
    "artifacts/tts/tts_manifest.json": "tts_generated",
    "artifacts/aligned/alignment_manifest.json": "aligned",
    "artifacts/mixed/mix_manifest.json": "mixed",
    "artifacts/render/final.mp4": "rendered",
    "artifacts/render/render_manifest.json": "rendered"
  }, ut = {
    "artifacts/download/download_manifest.json": "artifact.download_manifest",
    "artifacts/transcribe/source.srt": "artifact.source_srt",
    "artifacts/transcribe/source_cleaned_zh.srt": "artifact.source_cleaned_zh_srt",
    "artifacts/translate/translated_auto.srt": "artifact.translated_auto_srt",
    "artifacts/translate/translated_voice.srt": "artifact.translated_voice_srt",
    "artifacts/translate/translated_manual.srt": "artifact.translated_manual_srt",
    "artifacts/translate/final_subtitle.srt": "artifact.final_subtitle_srt",
    "artifacts/translate/final_subtitle_manifest.json": "artifact.final_subtitle_manifest",
    "artifacts/edit/edited_voice.srt": "artifact.edited_voice_srt",
    "artifacts/edit/edit_manifest.json": "artifact.edit_manifest",
    "artifacts/tts/tts_manifest.json": "artifact.tts_manifest",
    "artifacts/aligned/alignment_manifest.json": "artifact.alignment_manifest",
    "artifacts/mixed/mix_manifest.json": "artifact.mix_manifest",
    "artifacts/render/final.mp4": "artifact.final_mp4",
    "artifacts/render/render_manifest.json": "artifact.render_manifest",
    "job_state.json": "artifact.job_state",
    "video_state.json": "artifact.video_state",
    "style_override.json": "artifact.style_override",
    "tts_override.json": "artifact.tts_override"
  };
  function F() {
    return {
      loadedJobWorkspace: "",
      loading: !1,
      busyAction: "",
      notice: "",
      status: null,
      progress: null,
      artifacts: [],
      extras: [],
      effectiveTts: {
        tts_provider: "edge_tts",
        tts_voice: "vi-VN-HoaiMyNeural",
        tts_rate: 0,
        tts_pitch: 0,
        mix_mode: "replace_original_speech"
      },
      effectiveStyle: {},
      renderSubtitleMode: "burn",
      importSummary: null
    };
  }
  let s = Ce(g()?.renderState || F());
  g() && (g().renderState = s);
  let T = te(""), at = te("UI"), ft = null, ht = "";
  Ie(() => It());
  function jt() {
    const t = g()?.settingsState;
    return t && t.loadedJobWorkspace === d() ? t : null;
  }
  function $t(t, a, c) {
    return {
      ...t?.settings || {},
      ...a?.settings || {},
      ...c ? {
        tts_provider: c.tts_provider,
        tts_voice: c.tts_voice,
        speed_multiplier: c.speed_multiplier,
        tts_rate: c.tts_rate,
        tts_pitch: c.tts_pitch,
        mix_mode: c.mix_mode,
        mix_duck_gain_db: c.mix_duck_gain_db
      } : {}
    };
  }
  async function Rt(t = !1) {
    if (d()) {
      if (!t && s.loadedJobWorkspace === d() && s.progress) {
        wt().catch(() => {
        }), Ct();
        return;
      }
      Ot(), s.loading = !0, s.notice = "", s.loadedJobWorkspace = d();
      try {
        const [
          a,
          c,
          _,
          m,
          q,
          mt,
          st,
          K
        ] = await Promise.all([
          S("/api/status", { job_workspace: d() }),
          S("/api/job-progress", { job_workspace: d() }),
          S("/api/list-artifacts", { job_workspace: d() }),
          S("/api/get-video-tts", { job_workspace: d() }),
          S("/api/get-video-style", { job_workspace: d() }),
          j() ? S("/api/get-project-tts", { project_root: j() }) : Promise.resolve({ settings: {} }),
          j() ? S("/api/get-project-style", { project_root: j() }) : Promise.resolve({ style: {} }),
          S("/api/get-import-config", { job_workspace: d() }).catch(() => ({ config: {} }))
        ]), At = jt(), Tt = $t(mt, m, At), Nt = { ...st.style || {}, ...q.style || {} }, $ = K && typeof K.config == "object" ? K.config : {};
        Object.assign(s, {
          loadedJobWorkspace: d(),
          loading: !1,
          status: a,
          progress: c,
          artifacts: zt(_.canonical || []),
          extras: Array.isArray(_.extras) ? _.extras : [],
          effectiveTts: Tt,
          effectiveStyle: Nt,
          renderSubtitleMode: String(At?.renderSubtitleMode || "burn"),
          importSummary: {
            use_auto_translate: $.use_auto_translate !== !1,
            source_language: String($.source_language || "auto"),
            translate_backend: String($.translate_backend || "block_v2")
          },
          notice: ""
        }), Ct(), g()?.pendingVoiceEditContinue && (g().pendingVoiceEditContinue = !1, E());
      } catch (a) {
        g() && (g().pendingVoiceEditContinue = !1), s.loading = !1, Vt(a);
      }
    }
  }
  async function wt() {
    if (!d()) return;
    const [t, a, c, _] = await Promise.all([
      S("/api/get-video-tts", { job_workspace: d() }).catch(() => ({ settings: {} })),
      j() ? S("/api/get-project-tts", { project_root: j() }).catch(() => ({ settings: {} })) : Promise.resolve({ settings: {} }),
      S("/api/get-video-style", { job_workspace: d() }).catch(() => ({ style: {} })),
      j() ? S("/api/get-project-style", { project_root: j() }).catch(() => ({ style: {} })) : Promise.resolve({ style: {} })
    ]), m = jt();
    s.effectiveTts = $t(a, t, m), s.effectiveStyle = { ..._.style || {}, ...c.style || {} }, m && typeof m.renderSubtitleMode == "string" && (s.renderSubtitleMode = m.renderSubtitleMode);
  }
  async function kt(t = !1) {
    if (!d()) return;
    const a = [
      S("/api/status", { job_workspace: d() }),
      S("/api/job-progress", { job_workspace: d() })
    ];
    t && a.push(S("/api/list-artifacts", { job_workspace: d() }));
    const [c, _, m] = await Promise.all(a);
    s.status = c, s.progress = _, m && (s.artifacts = zt(m.canonical || []), s.extras = Array.isArray(m.extras) ? m.extras : []);
  }
  async function E() {
    Ct(), await Jt("run_after_approval", async () => {
      await wt();
      const t = s.effectiveTts || {}, a = await S("/api/run-after-edit", {
        job_workspace: d(),
        project_name: ne(),
        project_root: j(),
        to_stage: "rendered",
        subtitle_mode: s.renderSubtitleMode,
        tts_provider: t.tts_provider || "edge_tts",
        tts_voice: t.tts_voice || "",
        tts_rate: Number(t.tts_rate) || 0,
        mix_mode: t.mix_mode || "replace_original_speech",
        mix_duck_gain_db: Number.isFinite(Number(t.mix_duck_gain_db)) ? Number(t.mix_duck_gain_db) : -15,
        async: !0
      }), c = await Be(d(), a);
      s.notice = c?.render_dir ? r("render.notice_run_finished", { path: c.render_dir }) : r("render.notice_run_started"), await kt(!0);
    });
  }
  async function D() {
    await W(`${d()}\\artifacts\\render`);
  }
  async function W(t) {
    await Jt("reveal", async () => {
      const a = await S("/api/reveal", { path: t });
      s.notice = r("render.notice_revealed", { path: a.path });
    });
  }
  function ie(t) {
    !t?.exists || !t.rel_path || window.open(Ut(t.rel_path, Number(t.modified_unix) || 0), "_blank", "noopener");
  }
  function Ct() {
    It(), d() && (ht = String(s.progress?.current_stage || ""), ft = Ve(d(), {
      onProgress: (t) => {
        s.progress = t;
        const a = String(t?.current_stage || "");
        a !== ht && (ht = a, kt(!0).catch(() => {
        }));
      },
      onDone: (t) => {
        s.progress = t, kt(!0).catch(() => {
        });
      }
    }));
  }
  function It() {
    ft && (ft(), ft = null);
  }
  async function Jt(t, a) {
    Ot(), s.busyAction = t;
    try {
      await a();
    } catch (c) {
      Vt(c);
    } finally {
      s.busyAction = "";
    }
  }
  function Ot() {
    Bt(T, "");
  }
  function Vt(t) {
    const a = t instanceof Fe ? t : null;
    Bt(at, a?.shortCode || "UI", !0), Bt(
      T,
      a ? a.summary || a.message : t?.message || r("error.generic"),
      !0
    );
  }
  function zt(t) {
    return Array.isArray(t) ? t.map((a) => ({ ...a })) : [];
  }
  function ne() {
    if (g()?.parentProject) return String(g().parentProject);
    const a = d().replace(/[\\/]+$/, "").split(/[\\/]/);
    return a[a.length - 1] || "job";
  }
  function Ut(t, a = 0) {
    if (!d()) return "";
    const c = new URLSearchParams({ workspace: d(), rel: t });
    return a && c.set("v", String(a)), `/media?${c.toString()}`;
  }
  function oe(t) {
    const a = t.rel_path ? ut[t.rel_path] : void 0;
    return a ? r(a) : t.label || t.rel_path || "";
  }
  function de(t) {
    return t.exists ? r("render.artifact_ready_meta", {
      size: _e(t.size_bytes || 0),
      updated: ue(t.modified_unix || 0)
    }) : r("render.artifact_pending_meta", {
      stage: r(`stage.${t.rel_path && B[t.rel_path] || "rendered"}`)
    });
  }
  function ce(t) {
    return r(t === "duck_original_speech" ? "settings.tts.mix_duck" : "settings.tts.mix_replace");
  }
  function Wt(t) {
    return r(t === "burn" || t === "hard" ? "render.subtitle_mode_hard" : "render.subtitle_mode_soft");
  }
  function ve(t) {
    const a = String(t || "auto"), c = `settings.translation.source_language_${a}`, _ = r(c);
    return _ === c ? a : _;
  }
  function le() {
    const t = s.effectiveTts || {};
    return r("render.current_voice_summary", {
      voice: t.tts_voice || "—",
      rate: qt(t.tts_rate),
      pitch: qt(t.tts_pitch),
      status: s.progress?.status_label || r("status.waiting")
    });
  }
  function qt(t) {
    const a = Number(t) || 0;
    return `${a > 0 ? "+" : ""}${a}%`;
  }
  function _e(t) {
    const a = Number(t) || 0;
    return a >= 1024 * 1024 ? `${(a / (1024 * 1024)).toFixed(1)} MB` : a >= 1024 ? `${(a / 1024).toFixed(1)} KB` : `${a} B`;
  }
  function ue(t) {
    const a = Number(t) || 0;
    return a ? new Date(a * 1e3).toLocaleString() : "—";
  }
  function fe(t) {
    const a = s.progress?.current_stage || "", c = s.progress?.lifecycle || "", _ = t.rel_path && B[t.rel_path] || "rendered";
    return t.exists ? { kind: "completed", text: r("status.completed") } : a === _ && c === "running" ? { kind: "running", text: r("status.running") } : s.status?.voice_edited ? { kind: "queued", text: r("status.waiting") } : { kind: "blocked", text: r("status.needs_review") };
  }
  function me() {
    const t = s.status?.voice_edited ? s.progress?.lifecycle || "queued" : "blocked", a = t === "blocked" ? r("status.needs_review") : r(`status.${t}`) || t;
    return { kind: t === "idle" ? "queued" : t, text: a };
  }
  const Kt = f(() => !!s.status?.voice_edited), Gt = f(() => s.artifacts.filter((t) => t.rel_path && U.includes(t.rel_path))), Pt = f(() => s.artifacts.find((t) => t.rel_path === "artifacts/render/final.mp4" && t.exists) || null), pe = f(() => i(Pt) ? Ut(i(Pt).rel_path, Number(i(Pt).modified_unix) || 0) : ""), Ht = f(() => Math.max(0, Math.min(100, Number(s.progress?.overall_percent) || 0))), Qt = f(me);
  Ne(() => {
    d(), Rt();
  });
  var Yt = ae(), Xt = St(Yt);
  {
    var ge = (t) => {
      var a = Ge(), c = e(a), _ = e(c), m = o(c, 2), q = e(m);
      l(() => {
        n(_, i(at)), n(q, i(T));
      }), v(t, a);
    };
    L(Xt, (t) => {
      i(T) && t(ge);
    });
  }
  var be = o(Xt, 2);
  {
    var xe = (t) => {
      var a = He(), c = e(a), _ = o(e(c), 2), m = e(_), q = o(_, 2), mt = e(q);
      l(
        (st, K) => {
          n(m, st), n(mt, K);
        },
        [() => r("render.empty_title"), () => r("render.empty_body")]
      ), v(t, a);
    }, he = f(() => !d()), ye = (t) => {
      var a = Qe(), c = e(a), _ = o(e(c), 2), m = e(_), q = o(_, 2), mt = e(q);
      l(
        (st, K) => {
          n(m, st), n(mt, K);
        },
        [() => r("render.loading_title"), () => r("common.loading")]
      ), v(t, a);
    }, ke = (t) => {
      var a = dr(), c = e(a);
      {
        var _ = ($) => {
          const M = f(() => s.importSummary);
          {
            let G = f(() => r("render.config_summary_title")), pt = f(() => r("render.config_summary_sub"));
            Et($, {
              get title() {
                return i(G);
              },
              get sub() {
                return i(pt);
              },
              bodyClass: "stack",
              children: (I, J) => {
                var R = Ye(), H = e(R), Q = e(H), Y = e(Q), X = o(Q), it = e(X), nt = o(H, 2), ot = e(nt), dt = e(ot), b = o(ot), w = e(b), P = o(nt, 2), A = e(P), O = e(A), x = o(A), Z = e(x), V = o(P, 2), z = e(V), ct = e(z), vt = o(z), gt = e(vt), lt = o(V, 2), tt = e(lt), bt = e(tt), C = o(tt), h = e(C);
                l(
                  (u, k, N, et, xt, Dt, Lt, Se, je, $e) => {
                    n(Y, u), n(it, k), n(dt, N), n(w, et), n(O, xt), n(Z, Dt), n(ct, Lt), n(gt, Se), n(bt, je), n(h, $e);
                  },
                  [
                    () => r("render.summary_source_language"),
                    () => ve(i(M).source_language),
                    () => r("render.summary_translate_mode"),
                    () => i(M).use_auto_translate ? r("render.summary_translate_on") : r("render.summary_translate_off"),
                    () => r("render.summary_translate_backend"),
                    () => String(i(M).translate_backend || "—"),
                    () => r("render.summary_tts_provider"),
                    () => String(s.effectiveTts?.tts_provider || "—"),
                    () => r("render.summary_subtitle_mode"),
                    () => Wt(s.renderSubtitleMode)
                  ]
                ), v(I, R);
              },
              $$slots: { default: !0 }
            });
          }
        };
        L(c, ($) => {
          s.importSummary && $(_);
        });
      }
      var m = o(c, 2);
      {
        var q = ($) => {
          var M = Xe(), G = e(M);
          l(() => n(G, s.notice)), v($, M);
        };
        L(m, ($) => {
          s.notice && $(q);
        });
      }
      var mt = o(m, 2), st = e(mt), K = e(st);
      {
        const $ = (pt) => {
          Ft(pt, {
            get kind() {
              return i(Qt).kind;
            },
            children: (I, J) => {
              var R = rt();
              l(() => n(R, i(Qt).text)), v(I, R);
            },
            $$slots: { default: !0 }
          });
        };
        let M = f(() => r("render.execution_title")), G = f(() => r("render.execution_sub"));
        Et(K, {
          get title() {
            return i(M);
          },
          get sub() {
            return i(G);
          },
          bodyClass: "stack",
          headerRight: $,
          children: (pt, I) => {
            var J = ar(), R = St(J), H = e(R);
            {
              var Q = (b) => {
                var w = Ze(), P = e(w);
                l((A) => n(P, A), [() => r("render.artifacts_empty")]), v(b, w);
              }, Y = (b) => {
                var w = ae(), P = St(w);
                ee(P, 17, () => i(Gt), re, (O, x) => {
                  const Z = f(() => fe(i(x)));
                  var V = tr(), z = e(V), ct = e(z), vt = e(ct), gt = o(ct, 2), lt = e(gt), tt = o(z, 2);
                  Ft(tt, {
                    get kind() {
                      return i(Z).kind;
                    },
                    children: (u, k) => {
                      var N = rt();
                      l(() => n(N, i(Z).text)), v(u, N);
                    },
                    $$slots: { default: !0 }
                  });
                  var bt = o(tt, 2), C = e(bt);
                  {
                    let u = f(() => !i(x).exists || !i(x).rel_path);
                    yt(C, {
                      get disabled() {
                        return i(u);
                      },
                      onclick: () => ie(i(x)),
                      children: (k, N) => {
                        var et = rt();
                        l((xt) => n(et, xt), [() => r("common.open")]), v(k, et);
                      },
                      $$slots: { default: !0 }
                    });
                  }
                  var h = o(C, 2);
                  {
                    let u = f(() => !i(x).exists || !i(x).path);
                    yt(h, {
                      get disabled() {
                        return i(u);
                      },
                      onclick: () => W(i(x).path),
                      children: (k, N) => {
                        var et = rt();
                        l((xt) => n(et, xt), [() => r("common.reveal")]), v(k, et);
                      },
                      $$slots: { default: !0 }
                    });
                  }
                  l(
                    (u, k) => {
                      n(vt, u), n(lt, k);
                    },
                    [
                      () => oe(i(x)),
                      () => de(i(x))
                    ]
                  ), v(O, V);
                });
                var A = o(P, 2);
                ee(A, 17, () => s.extras, re, (O, x) => {
                  var Z = er(), V = e(Z), z = e(V), ct = e(z), vt = o(z, 2), gt = e(vt), lt = o(V, 2);
                  Ft(lt, {
                    kind: "completed",
                    children: (C, h) => {
                      var u = rt();
                      l((k) => n(u, k), [() => r("render.extra_ready")]), v(C, u);
                    },
                    $$slots: { default: !0 }
                  });
                  var tt = o(lt, 2), bt = e(tt);
                  {
                    let C = f(() => !i(x).path);
                    yt(bt, {
                      get disabled() {
                        return i(C);
                      },
                      onclick: () => W(i(x).path),
                      children: (h, u) => {
                        var k = rt();
                        l((N) => n(k, N), [() => r("common.reveal")]), v(h, k);
                      },
                      $$slots: { default: !0 }
                    });
                  }
                  l(
                    (C, h) => {
                      n(ct, C), n(gt, h);
                    },
                    [
                      () => String(i(x).label || r("render.extra_artifacts")),
                      () => r("render.extra_count", { count: String(i(x).count || 0) })
                    ]
                  ), v(O, Z);
                }), v(b, w);
              };
              L(H, (b) => {
                !i(Gt).length && !s.extras.length ? b(Q) : b(Y, -1);
              });
            }
            var X = o(R, 2), it = e(X);
            {
              let b = f(() => !!s.busyAction || !i(Kt));
              yt(it, {
                variant: "strong",
                get disabled() {
                  return i(b);
                },
                onclick: E,
                children: (w, P) => {
                  var A = rt();
                  l((O) => n(A, O), [() => r("render.export_video")]), v(w, A);
                },
                $$slots: { default: !0 }
              });
            }
            var nt = o(it, 2);
            yt(nt, {
              onclick: D,
              children: (b, w) => {
                var P = rt();
                l((A) => n(P, A), [() => r("render.reveal_output")]), v(b, P);
              },
              $$slots: { default: !0 }
            });
            var ot = o(X, 2);
            {
              var dt = (b) => {
                var w = rr(), P = e(w);
                l((A) => n(P, A), [() => r("render.locked_hint_export")]), v(b, w);
              };
              L(ot, (b) => {
                i(Kt) || b(dt);
              });
            }
            v(pt, J);
          },
          $$slots: { headerRight: !0, default: !0 }
        });
      }
      var At = o(st, 2), Tt = e(At);
      {
        let $ = f(() => r("render.preview_title")), M = f(() => r("render.preview_sub"));
        Et(Tt, {
          get title() {
            return i($);
          },
          get sub() {
            return i(M);
          },
          children: (G, pt) => {
            var I = nr(), J = St(I);
            {
              var R = (h) => {
                var u = sr();
                l(() => Le(u, "src", i(pe))), v(h, u);
              }, H = (h) => {
                var u = ir();
                v(h, u);
              };
              L(J, (h) => {
                i(Pt) ? h(R) : h(H, -1);
              });
            }
            var Q = o(J, 2), Y = e(Q), X = e(Y), it = e(X), nt = o(X), ot = e(nt), dt = o(Y, 2), b = e(dt), w = e(b), P = o(b), A = e(P), O = o(dt, 2), x = e(O), Z = e(x), V = o(x), z = e(V), ct = o(O, 2), vt = e(ct), gt = e(vt), lt = o(vt), tt = e(lt), bt = o(Q, 2), C = e(bt);
            yt(C, {
              variant: "primary",
              onclick: D,
              children: (h, u) => {
                var k = rt();
                l((N) => n(k, N), [() => r("render.reveal")]), v(h, k);
              },
              $$slots: { default: !0 }
            }), l(
              (h, u, k, N, et, xt, Dt, Lt) => {
                n(it, h), n(ot, u), n(w, k), n(A, N), n(Z, et), n(z, xt), n(gt, Dt), n(tt, `${Lt ?? ""}\\artifacts\\render`);
              },
              [
                () => r("render.summary_preset"),
                () => r("render.summary_preset_value"),
                () => r("render.summary_audio_mix"),
                () => ce(s.effectiveTts.mix_mode),
                () => r("render.summary_subtitle_mode"),
                () => Wt(s.renderSubtitleMode),
                () => r("render.summary_output_folder"),
                () => d()
              ]
            ), v(G, I);
          },
          $$slots: { default: !0 }
        });
      }
      var Nt = o(Tt, 2);
      {
        let $ = f(() => r("render.current_title")), M = f(() => r("render.current_sub"));
        Et(Nt, {
          get title() {
            return i($);
          },
          get sub() {
            return i(M);
          },
          children: (G, pt) => {
            var I = or(), J = e(I), R = e(J), H = o(J, 2), Q = e(H), Y = o(H, 2);
            Oe(Y, {
              get percent() {
                return i(Ht);
              },
              style: "margin-top:14px"
            });
            var X = o(Y, 2), it = e(X);
            l(
              (nt, ot, dt) => {
                n(R, nt), n(Q, ot), n(it, dt);
              },
              [
                () => s.progress?.current_stage_label || r("render.current_idle"),
                () => le(),
                () => r("render.progress_value", { percent: String(i(Ht)) })
              ]
            ), v(G, I);
          },
          $$slots: { default: !0 }
        });
      }
      v(t, a);
    };
    L(be, (t) => {
      i(he) ? t(xe) : s.loading ? t(ye, 1) : t(ke, -1);
    });
  }
  v(_t, Yt), De();
}
const se = Je(cr), mr = se.mount, pr = se.unmount;
export {
  mr as mount,
  pr as unmount
};
//# sourceMappingURL=render.js.map
