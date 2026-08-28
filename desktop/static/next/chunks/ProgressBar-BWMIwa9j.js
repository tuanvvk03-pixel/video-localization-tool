import { U as c, t as l, E as v, g as n, a as f, u as m, h as _, n as g } from "./api-CTiLmKWV.js";
import { p as t, r as h } from "./props-BAK19GNl.js";
var u = /* @__PURE__ */ new Set(["$$slots", "$$events", "$$legacy", "percent", "wide"]), w = g('<div><div class="fill"></div></div>');
function b(r, e) {
  let a = t(e, "percent", 3, 0), i = t(e, "wide", 3, !1), d = h(e, u);
  const o = m(() => Math.max(0, Math.min(100, Number(a()) || 0)));
  var s = w();
  c(s, () => ({
    class: i() ? "progress progress--wide" : "progress",
    ...d
  }));
  var p = _(s);
  l(() => v(p, `width:${n(o) ?? ""}%`)), f(r, s);
}
export {
  b as P
};
//# sourceMappingURL=ProgressBar-BWMIwa9j.js.map
