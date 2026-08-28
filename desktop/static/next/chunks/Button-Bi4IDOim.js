import { a4 as i, a5 as u, a6 as p, p as v, U as b, a as d, b as f, n as h, g as m, S as _, u as g, h as B } from "./api-CTiLmKWV.js";
import { p as c, r as x } from "./props-BAK19GNl.js";
function E(s, a, ...e) {
  var n = new p(s);
  i(() => {
    const t = a() ?? null;
    n.ensure(t, t && ((r) => t(r, ...e)));
  }, u);
}
var S = /* @__PURE__ */ new Set([
  "$$slots",
  "$$events",
  "$$legacy",
  "variant",
  "class",
  "children"
]), T = h("<button><!></button>");
function A(s, a) {
  v(a, !0);
  let e = c(a, "variant", 3, ""), n = c(a, "class", 3, ""), t = x(a, S);
  const r = g(() => ["btn", e(), n()].filter(Boolean).join(" "));
  var o = T();
  b(o, () => ({ type: "button", class: m(r), ...t }));
  var l = B(o);
  E(l, () => a.children ?? _), d(s, o), f();
}
export {
  A as B,
  E as s
};
//# sourceMappingURL=Button-Bi4IDOim.js.map
