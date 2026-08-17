import { d as P, p as W, x as q, l as i, h as n, i as z, t as f, g as a, j as c, r as C, m as F, a as h, b as S, s as b, e as s, c as T, n as x } from "./chunks/api-BzdV0qxR.js";
import { a as $ } from "./chunks/css-C5vgOrA3.js";
import { s as A } from "./chunks/screen-BAcI_OdJ.js";
var B = x('<p class="muted svelte-1ha78o2"> </p>'), E = x('<section class="next-demo svelte-1ha78o2"><h2>Svelte foundation — live</h2> <p class="muted svelte-1ha78o2">This screen is compiled from <code>frontend/src/screens/Demo.svelte</code> and mounted by the legacy router via the <code>mount/unmount</code> bridge.</p> <div class="row svelte-1ha78o2"><button> </button> <span class="badge svelte-1ha78o2"> </span></div> <!></section>');
const G = {
  hash: "svelte-1ha78o2",
  code: '.next-demo.svelte-1ha78o2 {padding:16px;font-family:system-ui, sans-serif;}.muted.svelte-1ha78o2 {color:#888;font-size:0.9em;}.row.svelte-1ha78o2 {display:flex;gap:12px;align-items:center;margin:12px 0;}.badge.svelte-1ha78o2 {padding:2px 8px;border-radius:6px;background:#eee;}.badge[data-state="ok"].svelte-1ha78o2 {background:#d6f5d6;}.badge[data-state="error"].svelte-1ha78o2 {background:#f5d6d6;}.badge[data-state="loading"].svelte-1ha78o2 {background:#f5efd6;}'
};
function H(l, r) {
  W(r, !0), $(l, G);
  let t = b("idle"), o = b("");
  async function p() {
    s(t, "loading"), s(o, "");
    try {
      const e = await T("/api/ping", {});
      s(t, "ok"), s(o, e?.status ? `server: ${e.status}` : "pong", !0);
    } catch (e) {
      s(t, "error"), s(o, e?.message || "request failed", !0);
    }
  }
  q(() => {
    p();
  });
  var u = E(), m = i(n(u), 4), d = n(m), _ = n(d), v = i(d, 2), y = n(v), w = i(m, 2);
  {
    var j = (e) => {
      var g = B(), D = n(g);
      f(() => c(D, `workspace: ${r.ctx.jobWorkspace ?? ""}`)), h(e, g);
    };
    z(w, (e) => {
      r.ctx?.jobWorkspace && e(j);
    });
  }
  f(() => {
    d.disabled = a(t) === "loading", c(_, a(t) === "loading" ? "Pinging…" : "Ping backend"), C(v, "data-state", a(t)), c(y, `${a(t) ?? ""}${a(o) ? ` · ${a(o)}` : ""}`);
  }), F("click", d, p), h(l, u), S();
}
P(["click"]);
const k = A(H), L = k.mount, M = k.unmount;
export {
  L as mount,
  M as unmount
};
//# sourceMappingURL=demo.js.map
