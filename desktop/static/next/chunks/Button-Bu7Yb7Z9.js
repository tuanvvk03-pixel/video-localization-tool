import { a4 as i, a5 as u, a6 as p, p as v, T as b, a as d, b as f, n as h, g as m, S as _, u as g, h as B } from "./api-BMe1lvYX.js";
import { p as c, r as T } from "./props-3rbuPWib.js";
function x(s, a, ...e) {
  var n = new p(s);
  i(() => {
    const t = a() ?? null;
    n.ensure(t, t && ((r) => t(r, ...e)));
  }, u);
}
var E = /* @__PURE__ */ new Set([
  "$$slots",
  "$$events",
  "$$legacy",
  "variant",
  "class",
  "children"
]), S = h("<button><!></button>");
function A(s, a) {
  v(a, !0);
  let e = c(a, "variant", 3, ""), n = c(a, "class", 3, ""), t = T(a, E);
  const r = g(() => ["btn", e(), n()].filter(Boolean).join(" "));
  var o = S();
  b(o, () => ({ type: "button", class: m(r), ...t }));
  var l = B(o);
  x(l, () => a.children ?? _), d(s, o), f();
}
export {
  A as B,
  x as s
};
//# sourceMappingURL=Button-Bu7Yb7Z9.js.map
