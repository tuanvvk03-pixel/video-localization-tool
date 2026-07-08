import { d as fr, p as hr, w as gr, x as br, f as Yt, i as N, g as v, l as c, B as st, o as lt, t as y, j as h, a as x, q as gt, G as Z, m as R, z as xr, b as kr, s as ct, H as wr, I as yr, c as P, u as E, h as n, r as et, n as F, e as D, C as bt, J as jr, K as xt, L as kt, F as Zt, M as Sr, v as Qt } from "./chunks/Button-b7UlGxK-.js";
import { e as dt, i as vt, s as $r } from "./chunks/screen-DJvJ_Ac1.js";
import { b as zr } from "./chunks/input-B_7e7YCk.js";
import { b as Fr } from "./chunks/this-DyyQ88Od.js";
const Ir = /[^A-Za-z0-9._-]+/g, Pr = [
  "tts_provider",
  "tts_voice",
  "translate_backend",
  "subtitle_extractor",
  "external_srt_path"
];
function Nr() {
  return {
    selectedFiles: [],
    activeIndex: 0,
    projectName: "",
    preview: null,
    importProjectBusy: !1,
    useAutoTranslate: !0,
    translateBackend: "block_v2",
    ttsProvider: "edge_tts",
    subtitleExtractor: "audio_only",
    externalSrtPath: ""
  };
}
function M(u) {
  const l = String(u || "").split(/[\\/]/).filter(Boolean);
  return l[l.length - 1] || "";
}
function wt(u) {
  return String(u || "").replace(/\.(mp4|mov|mkv|webm|avi)$/i, "");
}
function Er(u) {
  let l = 5381;
  const s = String(u || "");
  for (let i = 0; i < s.length; i += 1)
    l = (l << 5) + l ^ s.charCodeAt(i);
  return l >>> 0;
}
function te(u) {
  let l = 0;
  const s = String(u || "");
  for (let i = 0; i < s.length; i += 1) l = l * 31 + s.charCodeAt(i) >>> 0;
  return l.toString(36).slice(0, 5) || "0";
}
function tt(u) {
  const l = String(u || ""), s = l.replace(Ir, "-").replace(/^-+|-+$/g, "").replace(/^[._-]+|[._-]+$/g, ""), i = /[^\x00-\x7F]/.test(l);
  return s ? i ? `${s}-${te(l)}` : s : `video-${te(l)}`;
}
function ee(u, l) {
  const s = String(u.path || "").trim(), i = wt(u.name || M(s) || "video");
  if (!s)
    return tt(`${i}-n${l}`);
  const a = s.replace(/\\/g, "/"), z = Er(a).toString(36), U = `i${l}`;
  let B = tt(`${i}-${z}-${U}`);
  return B.length > 96 && (B = tt(`${i.slice(0, 32)}-${z}-${U}`)), B || tt(`v-${z}-${U}`);
}
function re(u) {
  const l = String(u || "").trim();
  return !l || /[\\/]\s*$/.test(l) ? !1 : /\.(mp4|mov|mkv|webm|avi)$/i.test(l);
}
function Tr(u) {
  const l = String(u || "").trim();
  return l ? /[\\/]\s*$/.test(l) ? !0 : !(/\.(mp4|mov|mkv|webm|avi)$/i.test(l) || /\.[a-z0-9]{1,6}$/i.test(l)) : !1;
}
function Q(u) {
  return String(u).padStart(2, "0");
}
function ie(u) {
  const l = Math.max(0, Math.round(Number(u) || 0)), s = Math.floor(l / 3600), i = Math.floor(l % 3600 / 60), a = l % 60;
  return s > 0 ? `${Q(s)}:${Q(i)}:${Q(a)}` : `${Q(i)}:${Q(a)}`;
}
function ae(u) {
  const l = Number(u) || 0;
  if (l <= 0) return "0 B";
  const s = ["B", "KB", "MB", "GB"];
  let i = l, a = 0;
  for (; i >= 1024 && a < s.length - 1; )
    i /= 1024, a += 1;
  const z = i >= 100 || a === 0 ? 0 : 1;
  return `${i.toFixed(z)} ${s[a]}`;
}
function Rr(u) {
  const l = {};
  if (!u) return l;
  for (const s of Pr) {
    const i = u[s];
    i != null && String(i).trim() !== "" && (l[s] = i);
  }
  return l;
}
function oe(u) {
  const l = u.subtitleExtractor || "audio_only";
  return {
    translate_backend: u.translateBackend,
    tts_provider: u.ttsProvider,
    use_auto_translate: !!u.useAutoTranslate,
    subtitle_extractor: l,
    external_srt_path: l === "external_srt" ? String(u.externalSrtPath || "").trim() : ""
  };
}
function Br(u, l) {
  const s = l?.override || {};
  let i = s.subtitle_extractor;
  (i == null || i === "" || i === "__inherit__") && (i = u.subtitle_extractor);
  let a = String(i || "audio_only").toLowerCase();
  (a === "ocr_only" || a === "hybrid") && (a = "audio_only"), a !== "external_srt" && a !== "audio_only" && (a = "audio_only");
  let z = "";
  return s.external_srt_path != null && String(s.external_srt_path).trim() ? z = String(s.external_srt_path).trim() : a === "external_srt" && (z = String(u.external_srt_path || "").trim()), {
    ...u,
    subtitle_extractor: a,
    external_srt_path: a === "external_srt" ? z : ""
  };
}
const ne = (u, l = Sr) => {
  var s = Lr();
  y(() => {
    et(s, "aria-label", l()), et(s, "data-tooltip", l());
  }), x(u, s);
};
var Lr = F('<span class="info-dot has-tooltip" role="img" tabindex="0">i</span>'), Ar = F('<div class="error-banner" data-testid="import-error"><div class="error-code"> </div> <div class="error-message"> </div></div>'), se = F('<span class="small-muted"> </span>'), Cr = F('<span class="small-muted" style="color:var(--accent, #5b8def)" title="Video này có cấu hình riêng">● riêng</span>'), Or = F('<div role="button" tabindex="0"><strong> </strong> <!> <!> <span style="flex:1"></span> <!> <!></div>'), Dr = F('<div class="stack"><div class="card-sub"> </div> <div class="stack"></div></div>'), Mr = F('<div class="field stack"><label for="import-project-name">Tên dự án (project)</label> <input id="import-project-name" type="text" class="input"/> <div class="small-muted">Nhiều video sẽ được gộp thành một project có thư mục riêng.</div></div>'), Ur = F('<div class="item"><div class="k import-info-label"><span> </span> <!></div> <div class="v"> </div></div>'), Vr = F('<div class="meta-preview"><div class="thumb"></div> <div><div style="font-size:18px;font-weight:800"> </div> <div class="small-muted" style="margin-top:6px"> </div> <div class="kv"></div></div></div>'), Wr = F("<option> </option>"), qr = F('<div><span class="import-option-name"> </span> <!></div>'), Hr = F('<div class="field"><label for="ov-tts-provider">TTS provider (riêng)</label> <select id="ov-tts-provider" class="input"><option> </option><option>edge_tts</option><option>azure_tts</option></select></div> <div class="field"><label for="ov-tts-voice">TTS voice (riêng)</label> <input id="ov-tts-voice" type="text" class="input" placeholder="Để trống để dùng chung"/></div> <div class="field"><label for="ov-backend">Translate backend (riêng)</label> <select id="ov-backend" class="input"><option> </option><option>block_v2</option><option>legacy</option></select></div> <div class="field"><label for="ov-extractor"> </label> <select id="ov-extractor" class="input"><option> </option><option> </option><option> </option></select></div> <div class="field"><label for="ov-srt"> </label> <input id="ov-srt" type="text" class="input"/></div>', 1), Jr = F('<div class="section-block stack"><div class="card-sub">Cấu hình riêng cho video đang chọn</div> <div class="small-muted"> </div> <!></div>'), Gr = F('<!> <div class="screen video-step" data-testid="import-screen"><div class="card"><h2 class="scr-title"> </h2> <p class="scr-sub"> </p> <div class="stack"><div role="button" tabindex="-1"><input type="file" accept="video/*,.mp4,.mov,.mkv" multiple="" hidden=""/> <div class="dropzone-icon">🎬</div> <div class="big"> </div> <div class="small"> </div> <!></div> <!> <!></div> <div class="video-hint"><span> </span> <button type="button" class="linklike"> </button></div></div> <details class="advanced-block"><summary> </summary> <div class="advanced-body stack"><!> <div class="section-block stack"><div class="stack"><div class="card-sub"> </div> <div class="small-muted"> </div></div> <div class="field"><div class="field-label-row"><label for="import-tts-provider"> </label></div> <select id="import-tts-provider" class="input"></select> <div class="import-option-list"></div></div></div> <!></div></details> <div class="toolbar" style="margin-top:8px"><!> <!></div></div>', 1);
function Kr(u, l) {
  hr(l, !0);
  let s = gr(l, "ctx", 7);
  const i = (t, e) => (s()?.t ?? ((r) => r))(t, e);
  let a = br(s()?.importState || Nr());
  s() && (s().importState = a);
  let z = ct(""), U = ct("UI"), B = 0, J = ct(void 0), rt = ct(!1);
  function G() {
    if (!a.selectedFiles.length) return null;
    const t = Math.min(Math.max(a.activeIndex | 0, 0), a.selectedFiles.length - 1);
    return a.selectedFiles[t];
  }
  const ce = () => a.selectedFiles.length > 0, K = () => a.selectedFiles.length >= 2;
  function yt() {
    const t = a.selectedFiles[0];
    return t ? wt(t.name || "project") : "";
  }
  function X() {
    D(z, "");
  }
  function j(t) {
    const e = de(t);
    D(U, e.shortCode || "UI", !0), D(z, e.summary || e.message, !0);
  }
  function de(t) {
    return t instanceof bt ? t : new bt({
      code: "ui_error",
      short_code: "UI",
      message: t && t.message ? t.message : String(t || i("error.generic"))
    });
  }
  function ve(t) {
    const e = String(t || "").trim();
    s().workspaceRoot = e;
    try {
      localStorage.setItem("workspace_root", e);
    } catch {
    }
    const r = document.getElementById("workspaceRootInput");
    r && (r.value = e);
  }
  async function _e(t) {
    const e = [
      "Video files (*.mp4;*.mov;*.mkv;*.webm;*.avi)",
      "All files (*.*)"
    ], r = await wr({ filters: e, fallbackInput: t ?? null });
    if (r && r.ok && Array.isArray(r.paths) && r.paths.length) {
      for (const o of r.paths)
        await _t({ name: M(o), path: o, size: 0 });
      return;
    }
    if (!(r && r.ok && (r.cancelled || r.browser_fallback))) {
      if (r && r.unavailable) {
        const o = await yr({ filters: e, fallbackInput: t ?? null });
        if (o && o.ok && o.path) {
          await _t({
            name: M(o.path),
            path: o.path,
            size: 0
          });
          return;
        }
        if (o && o.ok && (o.cancelled || o.browser_fallback)) return;
        o && o.error && j(new Error(o.error));
        return;
      }
      r && r.error && j(new Error(r.error));
    }
  }
  async function pe() {
    const t = v(J)?.files ? Array.from(v(J).files) : [];
    t.length && await jt(t);
  }
  async function jt(t) {
    for (const e of t)
      await _t(e);
  }
  function ue(t) {
    for (const e of a.selectedFiles)
      if (t.path && e.path === t.path || !t.path && e.name === t.name && e.size === t.size) return e;
    return null;
  }
  async function _t(t) {
    const e = ++B, r = String(t?.path || "").trim(), o = String(t?.name || M(r) || "").trim(), m = Number(t?.size) || 0;
    X();
    const f = {
      name: o,
      path: r,
      size: m,
      duration: null,
      override: {},
      _file: t instanceof File ? t : null
    }, p = a.selectedFiles.findIndex((d) => f.path && d.path ? d.path === f.path : d.name === f.name && d.size === f.size);
    if (p >= 0) {
      a.activeIndex = p;
      return;
    }
    a.selectedFiles.push(f), a.activeIndex = a.selectedFiles.length - 1, a.preview = pt({ name: o, path: r, size: m, duration: null });
    try {
      const d = await fe(t);
      if (e !== B) return;
      const _ = ue(f);
      if (!_) return;
      const g = String(d?.name || _.name || M(_.path) || "").trim(), k = String(d?.path || _.path).trim(), w = Number(d?.size);
      _.name = g, _.path = k, Number.isFinite(w) && w > 0 && (_.size = w), d?.duration != null && (_.duration = d.duration), G() === _ && (a.preview = pt({
        name: _.name,
        path: _.path,
        size: _.size,
        duration: _.duration
      }));
    } catch (d) {
      if (e !== B) return;
      j(d);
    }
  }
  function me(t) {
    if (t < 0 || t >= a.selectedFiles.length) return;
    a.selectedFiles.splice(t, 1), a.activeIndex >= a.selectedFiles.length && (a.activeIndex = Math.max(0, a.selectedFiles.length - 1));
    const e = G();
    a.preview = e ? pt({
      name: e.name,
      path: e.path,
      size: e.size,
      duration: e.duration
    }) : null;
  }
  async function fe(t) {
    const e = String(t?.path || "").trim();
    if (e) {
      const o = await P("/api/inspect-local-video", { path: e });
      return {
        name: o.name || M(e),
        path: o.path || e,
        size: Number(o.size) || 0,
        duration: Number.isFinite(Number(o.duration_s)) ? Number(o.duration_s) : null
      };
    }
    const r = await he(t);
    return {
      name: String(t?.name || "").trim(),
      path: "",
      size: Number(t?.size) || 0,
      duration: r
    };
  }
  function he(t) {
    return new Promise((e) => {
      if (!t || typeof URL > "u" || typeof document > "u") {
        e(null);
        return;
      }
      const r = URL.createObjectURL(t), o = document.createElement("video");
      o.preload = "metadata";
      const m = (f) => {
        o.removeAttribute("src"), o.load(), URL.revokeObjectURL(r);
        const p = Number(f);
        e(Number.isFinite(p) && p > 0 ? p : null);
      };
      o.onloadedmetadata = () => m(Number(o.duration)), o.onerror = () => m(null), o.src = r;
    });
  }
  function pt(t) {
    return {
      kind: "local_selection",
      sourceType: i("import.source_local"),
      title: t.name || i("import.preview_untitled"),
      sourceName: t.name || "",
      fileSize: t.size || 0,
      duration: t.duration != null ? Number(t.duration) : null,
      workspace: "",
      workspaceRoot: "",
      inputPath: t.path || "",
      jobId: ""
    };
  }
  function ge(t, e) {
    return {
      kind: "local_ready",
      sourceType: i("import.source_local"),
      title: t.source_name || t.job_id || i("import.preview_untitled"),
      sourceName: t.source_name || "",
      fileSize: 0,
      duration: t.source_duration_s,
      workspace: t.job_workspace,
      workspaceRoot: t.workspace_root || "",
      inputPath: t.input_video_path,
      jobId: t.job_id,
      voiceStatus: e && e.voice_edit_status ? e.voice_edit_status : ""
    };
  }
  function be(t) {
    const e = [];
    return t.duration != null && e.push({
      label: i("import.field_duration"),
      value: ie(t.duration),
      hint: i("import.hint_duration")
    }), t.fileSize && e.push({
      label: i("import.field_file_size"),
      value: ae(t.fileSize),
      hint: i("import.hint_file_size")
    }), t.jobId && e.push({
      label: i("import.field_job_id"),
      value: t.jobId,
      hint: i("import.hint_job_id")
    }), t.workspace && e.push({
      label: i("import.field_workspace"),
      value: t.workspace,
      hint: i("import.hint_workspace")
    }), t.inputPath && e.push({
      label: i("import.field_input_path"),
      value: t.inputPath,
      hint: i("import.hint_input_path")
    }), t.voiceStatus && e.push({
      label: i("import.field_status"),
      value: i(`stage.${t.voiceStatus}`),
      hint: i("import.hint_status")
    }), e.length === 0 && e.push({
      label: i("import.field_status"),
      value: i("import.status_waiting"),
      hint: i("import.hint_status")
    }), e;
  }
  function L(t) {
    const e = G();
    if (!e) return;
    const r = { ...e.override || {} };
    for (const [o, m] of Object.entries(t || {}))
      m == null || String(m).trim() === "" || m === "__inherit__" ? delete r[o] : r[o] = m;
    e.override = r;
  }
  async function St(t, e) {
    if ((e.subtitle_extractor || "") !== "external_srt") return;
    const r = String(e.external_srt_path || "").trim();
    if (!r)
      throw j(new Error(i("import.external_srt_required"))), new Error("missing_external_srt");
    await P("/api/import-external-srt", { job_workspace: t, srt_path: r });
  }
  async function xe({ navigateOnSuccess: t }) {
    const e = G(), r = String(s().workspaceRoot || "").trim();
    if (r && !Tr(r))
      return j(new Error(i("error.workspace_root_invalid"))), null;
    if (!e || !String(e.path || "").trim())
      return j(new Error(i("import.path_required"))), null;
    const o = String(e.path).trim();
    if (!re(o))
      return j(new Error(i("import.path_invalid_file"))), null;
    X();
    try {
      const m = M(o), f = tt(wt(m || "video")), p = { video: o, job_id: f, force: !1 };
      r && (p.workspace_root = r);
      let d;
      try {
        d = await P("/api/init-job", p);
      } catch (g) {
        if (g instanceof bt && g.code === "workspace_exists")
          d = await P("/api/init-job", { ...p, force: !0 });
        else
          throw g;
      }
      ve(d.workspace_root || r);
      let _ = null;
      try {
        _ = await P("/api/status", { job_workspace: d.job_workspace });
      } catch {
        _ = null;
      }
      return a.preview = ge(d, _), s().jobWorkspace = d.job_workspace, s().parentProject = void 0, s().parentProjectRoot = void 0, d;
    } catch (m) {
      return j(m), null;
    }
  }
  async function ke() {
    const t = a.selectedFiles;
    if (t.length < 2) return null;
    for (const r of t) {
      if (!String(r.path || "").trim())
        return j(new Error(i("import.multi_path_required"))), null;
      if (!re(r.path))
        return j(new Error(i("import.multi_invalid_path", { path: r.path }))), null;
    }
    X();
    const e = (a.projectName || yt() || "project").trim();
    try {
      const r = await P("/api/init-project", {
        project_name: e,
        config_overrides: {
          translate_backend: a.translateBackend,
          tts_provider: a.ttsProvider
        }
      }), o = r.project_root, m = [];
      for (let p = 0; p < t.length; p += 1) {
        const d = t[p], _ = Rr(d.override), g = {
          project_root: o,
          video: d.path,
          video_id: ee(d, p),
          force: !1
        };
        Object.keys(_).length && (g.override = _);
        const k = await P("/api/add-video-to-project", g);
        m.push(k);
      }
      const f = oe(a);
      for (let p = 0; p < m.length; p += 1) {
        const d = m[p], _ = String(d.workspace || "").trim();
        if (!_) continue;
        const g = String(d.video_id || "");
        let k = t[p];
        for (let S = 0; S < t.length; S += 1)
          if (ee(t[S], S) === g) {
            k = t[S];
            break;
          }
        const w = Br(f, k);
        await P("/api/save-import-config", { job_workspace: _, config: w });
        try {
          await St(_, w);
        } catch (S) {
          return j(S instanceof Error ? S : new Error(String(S))), null;
        }
      }
      return s().projectRoot = o, s().projectId = r.project_id, s().projectName = r.project_name, s().projectVideos = m, s().jobWorkspace = "", s().parentProject = r.project_id, s().parentProjectRoot = o, r;
    } catch (r) {
      return j(r), null;
    }
  }
  async function we() {
    if (a.importProjectBusy) return;
    const t = oe(a);
    X(), a.importProjectBusy = !0;
    try {
      if (K()) {
        const r = await ke();
        if (!r) return;
        s().importConfig = { project_root: r.project_root, ...t }, s().settingsState = null, s().navigate("settings");
        return;
      }
      let e = String(s().jobWorkspace || "").trim();
      if (a.preview && a.preview.kind === "local_ready" && a.preview.workspace)
        e = String(a.preview.workspace).trim();
      else {
        const r = await xe({ navigateOnSuccess: !1 });
        if (!r || !r.job_workspace) return;
        e = String(r.job_workspace).trim();
      }
      if (!e) return;
      try {
        await P("/api/save-video-tts", {
          job_workspace: e,
          settings: { tts_provider: t.tts_provider }
        });
        const r = await P("/api/save-import-config", { job_workspace: e, config: t });
        try {
          await St(e, r.config || t);
        } catch (o) {
          j(o);
          return;
        }
        s().importConfig = { job_workspace: e, ...r.config || t }, s().settingsState = null, s().navigate("settings");
      } catch (r) {
        j(r);
      }
    } finally {
      a.importProjectBusy = !1;
    }
  }
  async function ye() {
    if (!s().workspaceRoot) {
      j(new Error(i("error.workspace_missing")));
      return;
    }
    X();
    try {
      await P("/api/reveal", { path: s().workspaceRoot });
    } catch (t) {
      j(t);
    }
  }
  function je(t) {
    t.preventDefault(), D(rt, !1);
    const e = t.dataTransfer && t.dataTransfer.files ? Array.from(t.dataTransfer.files) : [];
    e.length && jt(e);
  }
  const $t = E(() => [
    ["edge_tts", "edge_tts", i("import.tts_provider_edge_hint")],
    [
      "azure_tts",
      "azure_tts",
      i("import.tts_provider_azure_hint")
    ]
  ]), Se = (t) => !!(t.override?.tts_voice || t.override?.tts_provider || t.override?.translate_backend);
  var zt = Gr(), Ft = Yt(zt);
  {
    var $e = (t) => {
      var e = Ar(), r = n(e), o = n(r), m = c(r, 2), f = n(m);
      y(() => {
        h(o, v(U)), h(f, v(z));
      }), x(t, e);
    };
    N(Ft, (t) => {
      v(z) && t($e);
    });
  }
  var ze = c(Ft, 2), It = n(ze), Pt = n(It), Fe = n(Pt), Nt = c(Pt, 2), Ie = n(Nt), Et = c(Nt, 2), V = n(Et), ut = n(V);
  Fr(ut, (t) => D(J, t), () => v(J));
  var Tt = c(ut, 4), Pe = n(Tt), Rt = c(Tt, 2), Ne = n(Rt), Ee = c(Rt, 2);
  st(Ee, {
    variant: "primary",
    onclick: () => _e(v(J)),
    children: (t, e) => {
      var r = lt();
      y((o) => h(r, o), [() => i("import.choose_file")]), x(t, r);
    },
    $$slots: { default: !0 }
  });
  var Bt = c(V, 2);
  {
    var Te = (t) => {
      var e = Dr(), r = n(e), o = n(r), m = c(r, 2);
      dt(m, 21, () => a.selectedFiles, vt, (f, p, d) => {
        var _ = Or(), g = n(_), k = n(g), w = c(g, 2);
        {
          var S = (b) => {
            var I = se(), C = n(I);
            y((O) => h(C, `(${O ?? ""})`), [() => ae(v(p).size)]), x(b, I);
          };
          N(w, (b) => {
            v(p).size > 0 && b(S);
          });
        }
        var T = c(w, 2);
        {
          var W = (b) => {
            var I = se(), C = n(I);
            y((O) => h(C, O), [() => ie(v(p).duration)]), x(b, I);
          };
          N(T, (b) => {
            v(p).duration != null && b(W);
          });
        }
        var A = c(T, 4);
        {
          var q = (b) => {
            var I = Cr();
            x(b, I);
          }, Y = E(() => Se(v(p)));
          N(A, (b) => {
            v(Y) && b(q);
          });
        }
        var it = c(A, 2);
        st(it, {
          variant: "secondary",
          onclick: (b) => {
            b.stopPropagation(), me(d);
          },
          children: (b, I) => {
            var C = lt("Xoá");
            x(b, C);
          },
          $$slots: { default: !0 }
        }), y(() => {
          gt(_, 1, `import-file-info ${a.activeIndex === d ? "active" : ""}`), jr(_, `cursor:pointer;padding:8px 10px;border:${a.activeIndex === d ? "2px solid var(--accent, #5b8def)" : "1px solid var(--border, #2b2f3a)"};border-radius:6px;display:flex;align-items:center;gap:10px;`), h(k, v(p).name || `video ${d + 1}`);
        }), R("click", _, (b) => {
          b.target?.tagName !== "BUTTON" && (a.activeIndex = d);
        }), x(f, _);
      }), y((f) => h(o, f), [
        () => K() ? `${a.selectedFiles.length} video (chế độ multi)` : "1 video (chế độ single)"
      ]), x(t, e);
    };
    N(Bt, (t) => {
      a.selectedFiles.length > 0 && t(Te);
    });
  }
  var Re = c(Bt, 2);
  {
    var Be = (t) => {
      var e = Mr(), r = c(n(e), 2);
      y((o) => et(r, "placeholder", o), [() => yt() || "project"]), zr(r, () => a.projectName, (o) => a.projectName = o), x(t, e);
    }, Le = E(() => K());
    N(Re, (t) => {
      v(Le) && t(Be);
    });
  }
  var Ae = c(Et, 2), Lt = n(Ae), Ce = n(Lt), At = c(Lt, 2), Oe = n(At), mt = c(It, 2), Ct = n(mt), De = n(Ct), Me = c(Ct, 2), Ot = n(Me);
  {
    var Ue = (t) => {
      var e = Vr(), r = c(n(e), 2), o = n(r), m = n(o), f = c(o, 2), p = n(f), d = c(f, 2);
      dt(d, 21, () => be(a.preview), vt, (_, g) => {
        var k = Ur(), w = n(k), S = n(w), T = n(S), W = c(S, 2);
        ne(W, () => v(g).hint || v(g).label);
        var A = c(w, 2), q = n(A);
        y(() => {
          h(T, v(g).label), h(q, v(g).value);
        }), x(_, k);
      }), y(
        (_, g) => {
          h(m, _), h(p, `${g ?? ""} - ${a.preview?.sourceType ?? ""}`);
        },
        [
          () => a.preview?.title || a.preview?.sourceName || i("import.preview_untitled"),
          () => i("import.source_type")
        ]
      ), x(t, e);
    };
    N(Ot, (t) => {
      a.preview && t(Ue);
    });
  }
  var Dt = c(Ot, 2), Mt = n(Dt), Ut = n(Mt), Ve = n(Ut), We = c(Ut, 2), qe = n(We), He = c(Mt, 2), Vt = n(He), Je = n(Vt), Ge = n(Je), ft = c(Vt, 2);
  dt(ft, 21, () => v($t), vt, (t, e) => {
    var r = E(() => Qt(v(e), 2));
    let o = () => v(r)[0], m = () => v(r)[1];
    var f = Wr(), p = n(f), d = {};
    y(() => {
      h(p, m()), d !== (d = o()) && (f.value = (f.__value = o()) ?? "");
    }), x(t, f);
  });
  var Ke = c(ft, 2);
  dt(Ke, 21, () => v($t), vt, (t, e) => {
    var r = E(() => Qt(v(e), 3));
    let o = () => v(r)[0], m = () => v(r)[1], f = () => v(r)[2];
    var p = qr(), d = n(p), _ = n(d), g = c(d, 2);
    ne(g, f), y(() => {
      gt(p, 1, `import-option-item ${a.ttsProvider === o() ? "active" : ""}`), et(p, "data-value", o()), h(_, m());
    }), x(t, p);
  });
  var Xe = c(Dt, 2);
  {
    var Ye = (t) => {
      const e = E(G);
      var r = Jr(), o = c(n(r), 2), m = n(o), f = c(o, 2);
      {
        var p = (d) => {
          var _ = Hr(), g = Yt(_), k = c(n(g), 2), w = n(k), S = n(w);
          w.value = w.__value = "__inherit__";
          var T = c(w);
          T.value = T.__value = "edge_tts";
          var W = c(T);
          W.value = W.__value = "azure_tts";
          var A;
          xt(k);
          var q = c(g, 2), Y = c(n(q), 2), it = c(q, 2), b = c(n(it), 2), I = n(b), C = n(I);
          I.value = I.__value = "__inherit__";
          var O = c(I);
          O.value = O.__value = "block_v2";
          var qt = c(O);
          qt.value = qt.__value = "legacy";
          var Ht;
          xt(b);
          var Jt = c(it, 2), Gt = n(Jt), ir = n(Gt), H = c(Gt, 2), at = n(H), ar = n(at);
          at.value = at.__value = "__inherit__";
          var ot = c(at), or = n(ot);
          ot.value = ot.__value = "audio_only";
          var ht = c(ot), nr = n(ht);
          ht.value = ht.__value = "external_srt";
          var Kt;
          xt(H);
          var sr = c(Jt, 2), Xt = n(sr), lr = n(Xt), nt = c(Xt, 2);
          y(
            ($, cr, dr, vr, _r, pr, ur, mr) => {
              h(S, $), A !== (A = v(e).override.tts_provider || "__inherit__") && (k.value = (k.__value = v(e).override.tts_provider || "__inherit__") ?? "", kt(k, v(e).override.tts_provider || "__inherit__")), Zt(Y, v(e).override.tts_voice || ""), h(C, cr), Ht !== (Ht = v(e).override.translate_backend || "__inherit__") && (b.value = (b.__value = v(e).override.translate_backend || "__inherit__") ?? "", kt(b, v(e).override.translate_backend || "__inherit__")), h(ir, dr), h(ar, vr), h(or, _r), h(nr, pr), Kt !== (Kt = v(e).override.subtitle_extractor || "__inherit__") && (H.value = (H.__value = v(e).override.subtitle_extractor || "__inherit__") ?? "", kt(H, v(e).override.subtitle_extractor || "__inherit__")), h(lr, ur), et(nt, "placeholder", mr), Zt(nt, v(e).override.external_srt_path || "");
            },
            [
              () => i("import.per_video_inherit"),
              () => i("import.per_video_inherit"),
              () => i("import.per_video_subtitle_mode"),
              () => i("import.per_video_inherit"),
              () => i("settings.extractor.mode.audio_only"),
              () => i("settings.extractor.mode.external_srt"),
              () => i("import.per_video_external_srt"),
              () => i("import.per_video_external_srt_placeholder")
            ]
          ), R("change", k, ($) => L({ tts_provider: $.currentTarget.value })), R("change", Y, ($) => L({ tts_voice: $.currentTarget.value })), Z("blur", Y, ($) => L({ tts_voice: $.currentTarget.value })), R("change", b, ($) => L({ translate_backend: $.currentTarget.value })), R("change", H, ($) => L({ subtitle_extractor: $.currentTarget.value })), R("change", nt, ($) => L({ external_srt_path: $.currentTarget.value })), Z("blur", nt, ($) => L({ external_srt_path: $.currentTarget.value })), x(d, _);
        };
        N(f, (d) => {
          v(e) && d(p);
        });
      }
      y(() => h(m, v(e) ? `Đang chỉnh: ${v(e).name || `video ${a.activeIndex + 1}`}. Để trống nếu muốn dùng chung cấu hình project.` : "Chọn một video ở danh sách trên để gán cấu hình riêng.")), x(t, r);
    }, Ze = E(() => K());
    N(Xe, (t) => {
      v(Ze) && t(Ye);
    });
  }
  var Qe = c(mt, 2), Wt = n(Qe);
  {
    let t = E(() => !s().workspaceRoot);
    st(Wt, {
      get disabled() {
        return v(t);
      },
      onclick: ye,
      children: (e, r) => {
        var o = lt();
        y((m) => h(o, m), [() => i("import.open_jobs_folder")]), x(e, o);
      },
      $$slots: { default: !0 }
    });
  }
  var tr = c(Wt, 2);
  {
    var er = (t) => {
      {
        let e = E(() => !!a.importProjectBusy);
        st(t, {
          variant: "primary",
          get disabled() {
            return v(e);
          },
          onclick: we,
          children: (r, o) => {
            var m = lt();
            y((f) => h(m, f), [
              () => a.importProjectBusy ? i("import.project_creating") : K() ? i("import.multi_save_continue") : i("import.save_config")
            ]), x(r, m);
          },
          $$slots: { default: !0 }
        });
      }
    }, rr = E(() => ce() || a.preview && a.preview.kind === "local_ready");
    N(tr, (t) => {
      v(rr) && t(er);
    });
  }
  y(
    (t, e, r, o, m, f, p, d, _, g) => {
      h(Fe, t), h(Ie, e), gt(V, 1, `dropzone ${v(rt) ? "active" : ""}`), h(Pe, r), h(Ne, o), h(Ce, m), h(Oe, `${f ?? ""} →`), mt.open = !!a.preview, h(De, p), h(Ve, d), h(qe, _), h(Ge, g);
    },
    [
      () => i("import.input_title"),
      () => i("import.input_sub"),
      () => i("import.drop_big"),
      () => i("import.drop_small"),
      () => i("import.download_redirect"),
      () => i("rail.download"),
      () => i("import.advanced_summary"),
      () => i("import.config_title"),
      () => i("import.config_sub"),
      () => i("import.tts_provider_label")
    ]
  ), Z("dragover", V, (t) => {
    t.preventDefault(), D(rt, !0);
  }), Z("dragleave", V, () => D(rt, !1)), Z("drop", V, je), R("change", ut, pe), R("click", At, () => s().navigate("download")), xr(ft, () => a.ttsProvider, (t) => a.ttsProvider = t), x(u, zt), kr();
}
fr(["change", "click"]);
const le = $r(Kr), ti = le.mount, ei = le.unmount;
export {
  ti as mount,
  ei as unmount
};
//# sourceMappingURL=import.js.map
