import { d as Xt, p as Yt, w as Zt, x as ta, y as aa, f as C, i as y, g as s, l as i, B as x, o as k, t as p, j as c, a as _, r as D, F as ea, m as oa, b as ra, s as pt, c as T, C as F, h as l, u as $, n as g, e as A, q as sa } from "./chunks/Button-b7UlGxK-.js";
import { e as da, i as na, s as la } from "./chunks/screen-DJvJ_Ac1.js";
import { b as ia, a as ua } from "./chunks/input-B_7e7YCk.js";
var ca = g('<div class="error-banner" data-testid="download-error"><div class="error-code"> </div> <div class="error-message"> </div></div>'), va = g('<img class="download-queue-thumb" alt="" loading="lazy"/>'), pa = g('<div class="download-queue-meta small-muted"> </div> <!>', 1), _a = g('<div class="small-muted"> </div>'), fa = g('<div class="info-banner"> </div> <!>', 1), ba = g('<div class="download-queue-row stack"><div class="download-queue-head"><div class="download-queue-url"> </div> <div> </div></div> <!> <!> <!> <!></div>'), ma = g('<div class="card"><div class="card-body stack"><div class="card-title"> </div> <label class="checkbox-row"><input type="checkbox"/> <span> </span></label> <div class="download-queue-list"></div></div></div>'), ha = g('<!> <div class="screen download-screen" data-testid="download-screen"><div class="dlhero"><h2> </h2> <p> </p></div> <div class="card dlbox"><div class="card-body stack"><div class="field"><label for="dl-urls"> </label> <textarea id="dl-urls" class="input download-url-textarea" rows="8"></textarea></div> <div class="toolbar download-toolbar"><!> <!> <!></div> <div class="warning-banner"> </div> <div class="field"><label for="dl-output"> </label> <input id="dl-output" class="input" type="text"/></div> <div class="toolbar download-footer-actions"><!> <!></div></div></div> <!></div>', 1);
function ga(ft, O) {
  Yt(O, !0);
  let f = Zt(O, "ctx", 7);
  const d = (t, e) => (f()?.t ?? ((o) => o))(t, e);
  function bt() {
    return {
      urlsText: "",
      outputRoot: "",
      outputTouched: !1,
      forceReuse: !1,
      lines: [],
      busy: "",
      lastJobWorkspace: ""
    };
  }
  let a = ta(f()?.downloadState || bt());
  f() && (f().downloadState = a);
  let E = pt(""), U = pt("UI");
  const M = () => String(f()?.workspaceRoot || "").trim();
  function I() {
    A(E, "");
  }
  function R(t) {
    const e = t instanceof F ? t : null;
    A(U, e?.shortCode || "UI", !0), A(
      E,
      e ? e.summary || e.message : t?.message || d("error.generic"),
      !0
    );
  }
  function mt(t) {
    return String(t || "").split(/\r?\n/).map((e) => e.trim()).filter(Boolean);
  }
  async function ht() {
    if (a.outputTouched && a.outputRoot.trim()) return;
    const t = M();
    if (t) {
      a.outputRoot = t, a.outputTouched = !1;
      return;
    }
    try {
      const e = await T("/api/default-download-root", {}), o = String(e.workspace_root || "").trim();
      o && (a.outputRoot = o, a.outputTouched = !1);
    } catch {
    }
  }
  async function gt() {
    I();
    try {
      const t = await T("/api/default-download-root", {}), e = String(t.workspace_root || "").trim();
      if (!e) throw new Error(d("download.default_folder_failed"));
      a.outputRoot = e, a.outputTouched = !0;
    } catch (t) {
      R(t);
    }
  }
  async function wt() {
    if (I(), !a.outputRoot.trim()) {
      R(new Error(d("download.output_required")));
      return;
    }
    const e = mt(a.urlsText);
    if (!e.length) {
      R(new Error(d("download.urls_required")));
      return;
    }
    a.busy = "analyze", a.lines = e.map((o) => ({
      url: o,
      phase: "pending",
      message: d("download.phase_pending"),
      probe: null,
      jobWorkspace: ""
    }));
    for (let o = 0; o < e.length; o += 1) {
      const r = e[o];
      a.lines[o] = {
        ...a.lines[o],
        phase: "probing",
        message: d("download.phase_probing")
      };
      try {
        const n = await T("/api/probe-video-url", { url: r });
        a.lines[o] = {
          url: r,
          phase: "ready",
          message: d("download.phase_ready"),
          probe: n,
          jobWorkspace: ""
        };
      } catch (n) {
        const h = n instanceof F ? n.message : String(n || "");
        a.lines[o] = {
          url: r,
          phase: "error",
          message: h,
          probe: null,
          jobWorkspace: ""
        };
      }
    }
    a.busy = "";
  }
  async function yt(t) {
    I();
    const e = a.outputRoot.trim();
    if (!e) {
      R(new Error(d("download.output_required")));
      return;
    }
    const o = a.lines[t];
    if (!(!o || o.phase !== "ready")) {
      a.busy = `download:${t}`, a.lines[t] = {
        ...o,
        phase: "downloading",
        message: d("download.phase_downloading")
      };
      try {
        const r = await T("/api/init-job-from-url", { url: o.url, workspace_root: e, force: !!a.forceReuse }), n = String(r.job_workspace || "").trim();
        a.lines[t] = {
          ...o,
          phase: "done",
          message: d("download.phase_done"),
          jobWorkspace: n
        }, a.lastJobWorkspace = n, a.busy = "";
      } catch (r) {
        const n = r instanceof F ? r.message : String(r || "");
        a.lines[t] = {
          ...o,
          phase: "error",
          message: n,
          jobWorkspace: o.jobWorkspace
        }, a.busy = "";
      }
    }
  }
  function xt() {
    const t = a.lastJobWorkspace.trim();
    t && L(t);
  }
  function L(t) {
    const e = String(t || "").trim();
    if (!e || !f()?.navigate) return;
    f().jobWorkspace = e;
    const o = a.outputRoot.trim();
    if (o) {
      f().workspaceRoot = o;
      try {
        localStorage.setItem("workspace_root", o);
      } catch {
      }
      const r = document.getElementById("workspaceRootInput");
      r && (r.value = o);
    }
    f().preflightAfterOpenJob = !0, f().navigate("edit", { stepIndex: 0 });
  }
  async function kt() {
    I();
    const t = M() || a.outputRoot.trim();
    if (!t) {
      R(new Error(d("download.workspace_missing")));
      return;
    }
    try {
      await T("/api/reveal", { path: t });
    } catch (e) {
      R(e);
    }
  }
  function $t(t) {
    const e = Math.max(0, Math.round(Number(t) || 0));
    if (!e) return "—";
    const o = Math.floor(e / 3600), r = Math.floor(e % 3600 / 60), n = e % 60;
    return o > 0 ? `${o}:${String(r).padStart(2, "0")}:${String(n).padStart(2, "0")}` : `${r}:${String(n).padStart(2, "0")}`;
  }
  const Rt = $(() => !!(M() || a.outputRoot.trim()));
  aa(() => {
    ht();
  });
  var N = ha(), G = C(N);
  {
    var St = (t) => {
      var e = ca(), o = l(e), r = l(o), n = i(o, 2), h = l(n);
      p(() => {
        c(r, s(U)), c(h, s(E));
      }), _(t, e);
    };
    y(G, (t) => {
      s(E) && t(St);
    });
  }
  var jt = i(G, 2), H = l(jt), K = l(H), Wt = l(K), qt = i(K, 2), Tt = l(qt), Q = i(H, 2), Et = l(Q), V = l(Et), X = l(V), It = l(X), Y = i(X, 2), Z = i(V, 2), tt = l(Z);
  {
    let t = $(() => !!a.busy);
    x(tt, {
      variant: "strong",
      get disabled() {
        return s(t);
      },
      onclick: wt,
      children: (e, o) => {
        var r = k();
        p((n) => c(r, n), [() => d("download.analyze")]), _(e, r);
      },
      $$slots: { default: !0 }
    });
  }
  var at = i(tt, 2);
  {
    let t = $(() => !!a.busy);
    x(at, {
      variant: "secondary",
      get disabled() {
        return s(t);
      },
      onclick: () => {
        a.lines = [], a.busy = "";
      },
      children: (e, o) => {
        var r = k();
        p((n) => c(r, n), [() => d("download.clear_queue")]), _(e, r);
      },
      $$slots: { default: !0 }
    });
  }
  var Pt = i(at, 2);
  {
    let t = $(() => !!a.busy);
    x(Pt, {
      get disabled() {
        return s(t);
      },
      onclick: gt,
      children: (e, o) => {
        var r = k();
        p((n) => c(r, n), [() => d("download.use_default_folder")]), _(e, r);
      },
      $$slots: { default: !0 }
    });
  }
  var et = i(Z, 2), Jt = l(et), ot = i(et, 2), rt = l(ot), Mt = l(rt), z = i(rt, 2), zt = i(ot, 2), st = l(zt);
  {
    let t = $(() => !a.lastJobWorkspace || !!a.busy);
    x(st, {
      variant: "primary",
      get disabled() {
        return s(t);
      },
      onclick: xt,
      children: (e, o) => {
        var r = k();
        p((n) => c(r, n), [() => d("download.open_edit")]), _(e, r);
      },
      $$slots: { default: !0 }
    });
  }
  var Bt = i(st, 2);
  {
    let t = $(() => !s(Rt));
    x(Bt, {
      variant: "secondary",
      get disabled() {
        return s(t);
      },
      onclick: kt,
      children: (e, o) => {
        var r = k();
        p((n) => c(r, n), [() => d("download.open_workspace")]), _(e, r);
      },
      $$slots: { default: !0 }
    });
  }
  var Ct = i(Q, 2);
  {
    var Dt = (t) => {
      var e = ma(), o = l(e), r = l(o), n = l(r), h = i(r, 2), P = l(h), Ft = i(P, 2), At = l(Ft), Ot = i(h, 2);
      da(Ot, 21, () => a.lines, na, (W, u, Ut) => {
        var dt = ba(), nt = l(dt), lt = l(nt), Lt = l(lt), it = i(lt, 2), Nt = l(it), ut = i(nt, 2);
        {
          var Gt = (v) => {
            var b = pa(), m = C(b), J = l(m), S = i(m, 2);
            {
              var w = (j) => {
                var q = va();
                p((B) => D(q, "src", B), [() => String(s(u).probe.thumbnail)]), _(j, q);
              };
              y(S, (j) => {
                s(u).probe.thumbnail && j(w);
              });
            }
            p((j) => c(J, j), [
              () => d("download.probe_summary", {
                title: s(u).probe.title || s(u).probe.video_id || "—",
                duration: $t(s(u).probe.duration),
                extractor: s(u).probe.extractor || "—"
              })
            ]), _(v, b);
          };
          y(ut, (v) => {
            s(u).probe && s(u).phase === "ready" && v(Gt);
          });
        }
        var ct = i(ut, 2);
        {
          var Ht = (v) => {
            var b = _a(), m = l(b);
            p(() => c(m, s(u).message)), _(v, b);
          };
          y(ct, (v) => {
            s(u).phase === "error" && s(u).message && v(Ht);
          });
        }
        var vt = i(ct, 2);
        {
          var Kt = (v) => {
            {
              let b = $(() => !!a.busy);
              x(v, {
                variant: "primary",
                get disabled() {
                  return s(b);
                },
                onclick: () => yt(Ut),
                children: (m, J) => {
                  var S = k();
                  p((w) => c(S, w), [() => d("download.confirm_download")]), _(m, S);
                },
                $$slots: { default: !0 }
              });
            }
          };
          y(vt, (v) => {
            s(u).phase === "ready" && v(Kt);
          });
        }
        var Qt = i(vt, 2);
        {
          var Vt = (v) => {
            var b = fa(), m = C(b), J = l(m), S = i(m, 2);
            x(S, {
              variant: "secondary",
              onclick: () => L(s(u).jobWorkspace),
              children: (w, j) => {
                var q = k();
                p((B) => c(q, B), [() => d("download.open_this_edit")]), _(w, q);
              },
              $$slots: { default: !0 }
            }), p((w) => c(J, w), [
              () => d("download.done_notice", { path: s(u).jobWorkspace })
            ]), _(v, b);
          };
          y(Qt, (v) => {
            s(u).phase === "done" && s(u).jobWorkspace && v(Vt);
          });
        }
        p(
          (v) => {
            c(Lt, s(u).url), sa(it, 1, `download-queue-status download-queue-status--${s(u).phase ?? ""}`), c(Nt, v);
          },
          [
            () => s(u).phase === "error" ? d("download.status_error") : s(u).message || s(u).phase
          ]
        ), _(W, dt);
      }), p(
        (W, u) => {
          c(n, W), c(At, u);
        },
        [
          () => d("download.queue_title"),
          () => d("download.force_reuse")
        ]
      ), ua(P, () => a.forceReuse, (W) => a.forceReuse = W), _(t, e);
    };
    y(Ct, (t) => {
      a.lines.length && t(Dt);
    });
  }
  p(
    (t, e, o, r, n, h, P) => {
      c(Wt, t), c(Tt, e), c(It, o), D(Y, "placeholder", r), c(Jt, n), c(Mt, h), D(z, "placeholder", P), ea(z, a.outputRoot);
    },
    [
      () => d("rail.download"),
      () => d("download.sub"),
      () => d("download.urls_label"),
      () => d("download.urls_placeholder"),
      () => d("download.ytdlp_warning"),
      () => d("download.output_root_label"),
      () => d("download.output_root_placeholder")
    ]
  ), ia(Y, () => a.urlsText, (t) => a.urlsText = t), oa("input", z, (t) => {
    a.outputRoot = t.currentTarget.value, a.outputTouched = !0;
  }), _(ft, N), ra();
}
Xt(["input"]);
const _t = la(ga), ka = _t.mount, $a = _t.unmount;
export {
  ka as mount,
  $a as unmount
};
//# sourceMappingURL=download.js.map
