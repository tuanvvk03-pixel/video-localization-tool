import { ax as D, ay as R, az as m, g as v, w, e as L, aA as T, I as B, am as y, aB as Y, W as M, aC as $, aD as h, ad as z, aE as C, $ as K, aF as N } from "./api-BMe1lvYX.js";
let o = !1;
function U(e) {
  var r = o;
  try {
    return o = !1, [e(), o];
  } finally {
    o = r;
  }
}
const q = {
  get(e, r) {
    if (!e.exclude.has(r))
      return e.props[r];
  },
  set(e, r) {
    return !1;
  },
  getOwnPropertyDescriptor(e, r) {
    if (!e.exclude.has(r) && r in e.props)
      return {
        enumerable: !0,
        configurable: !0,
        value: e.props[r]
      };
  },
  has(e, r) {
    return e.exclude.has(r) ? !1 : r in e.props;
  },
  ownKeys(e) {
    return Reflect.ownKeys(e.props).filter((r) => !e.exclude.has(r));
  }
};
// @__NO_SIDE_EFFECTS__
function G(e, r, a) {
  return new Proxy(
    { props: e, exclude: r },
    q
  );
}
function W(e, r, a, t) {
  var x = !0, _ = (a & Y) !== 0, p = (a & C) !== 0, d = (
    /** @type {V} */
    t
  ), c = !0, S = (
    /** @type {Derived<V> | undefined} */
    void 0
  ), g = () => p && x ? (S ?? (S = h(
    /** @type {() => V} */
    t
  )), v(S)) : (c && (c = !1, d = p ? M(
    /** @type {() => V} */
    t
  ) : (
    /** @type {V} */
    t
  )), d);
  let i;
  if (_) {
    var A = K in e || N in e;
    i = D(e, r)?.set ?? (A && r in e ? (n) => e[r] = n : void 0);
  }
  var s, I = !1;
  _ ? [s, I] = U(() => (
    /** @type {V} */
    e[r]
  )) : s = /** @type {V} */
  e[r], s === void 0 && t !== void 0 && (s = g(), i && (R(), i(s)));
  var u;
  if (u = () => {
    var n = (
      /** @type {V} */
      e[r]
    );
    return n === void 0 ? g() : (c = !0, n);
  }, (a & m) === 0)
    return u;
  if (i) {
    var E = e.$$legacy;
    return (
      /** @type {() => V} */
      (function(n, l) {
        return arguments.length > 0 ? ((!l || E || I) && i(l ? u() : n), n) : u();
      })
    );
  }
  var P = !1, f = ((a & $) !== 0 ? h : z)(() => (P = !1, u()));
  _ && v(f);
  var O = (
    /** @type {Effect} */
    B
  );
  return (
    /** @type {() => V} */
    (function(n, l) {
      if (arguments.length > 0) {
        const b = l ? v(f) : _ ? w(n) : n;
        return L(f, b), P = !0, d !== void 0 && (d = b), n;
      }
      return T && P || (O.f & y) !== 0 ? f.v : v(f);
    })
  );
}
export {
  W as p,
  G as r
};
//# sourceMappingURL=props-3rbuPWib.js.map
