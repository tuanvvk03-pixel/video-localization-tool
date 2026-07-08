import { w as t, N as o, t as p, J as v, g as n, a as f, Q as m, u as _, h as g, n as w } from "./Button-b7UlGxK-.js";
var h = /* @__PURE__ */ new Set(["$$slots", "$$events", "$$legacy", "percent", "wide"]), u = w('<div><div class="fill"></div></div>');
function $(r, e) {
  let a = t(e, "percent", 3, 0), i = t(e, "wide", 3, !1), d = m(e, h);
  const c = _(() => Math.max(0, Math.min(100, Number(a()) || 0)));
  var s = u();
  o(s, () => ({
    class: i() ? "progress progress--wide" : "progress",
    ...d
  }));
  var l = g(s);
  p(() => v(l, `width:${n(c) ?? ""}%`)), f(r, s);
}
export {
  $ as P
};
//# sourceMappingURL=ProgressBar-C2a3pmWf.js.map
