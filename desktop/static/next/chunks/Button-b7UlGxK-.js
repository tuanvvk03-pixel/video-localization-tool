var Zn = Object.defineProperty;
var Mr = (e) => {
  throw TypeError(e);
};
var Jn = (e, t, r) => t in e ? Zn(e, t, { enumerable: !0, configurable: !0, writable: !0, value: r }) : e[t] = r;
var U = (e, t, r) => Jn(e, typeof t != "symbol" ? t + "" : t, r), nr = (e, t, r) => t.has(e) || Mr("Cannot " + r);
var a = (e, t, r) => (nr(e, t, "read from private field"), r ? r.call(e) : t.get(e)), g = (e, t, r) => t.has(e) ? Mr("Cannot add the same private member more than once") : t instanceof WeakSet ? t.add(e) : t.set(e, r), w = (e, t, r, n) => (nr(e, t, "write to private field"), n ? n.call(e, r) : t.set(e, r), r), k = (e, t, r) => (nr(e, t, "access private method"), r);
var Wr;
typeof window < "u" && ((Wr = window.__svelte ?? (window.__svelte = {})).v ?? (Wr.v = /* @__PURE__ */ new Set())).add("5");
const sa = 1, aa = 2, fa = 4, la = 8, ua = 16, Xn = 1, Qn = 4, ei = 8, ti = 16, ri = 1, ni = 2, C = Symbol("uninitialized"), ii = "http://www.w3.org/1999/xhtml", si = "@attach", Zr = !1;
var Jr = Array.isArray, ai = Array.prototype.indexOf, xt = Array.prototype.includes, fi = Array.from, li = Object.defineProperty, Ke = Object.getOwnPropertyDescriptor, ui = Object.getOwnPropertyDescriptors, oi = Object.prototype, ci = Array.prototype, Xr = Object.getPrototypeOf, Lr = Object.isExtensible;
const Qr = () => {
};
function hi(e) {
  for (var t = 0; t < e.length; t++)
    e[t]();
}
function en() {
  var e, t, r = new Promise((n, i) => {
    e = n, t = i;
  });
  return { promise: r, resolve: e, reject: t };
}
function oa(e, t) {
  if (Array.isArray(e))
    return e;
  if (t === void 0 || !(Symbol.iterator in e))
    return Array.from(e);
  const r = [];
  for (const n of e)
    if (r.push(n), r.length === t) break;
  return r;
}
const L = 2, st = 4, Zt = 8, kr = 1 << 24, ie = 16, ce = 32, Re = 64, ur = 128, X = 512, I = 1024, M = 2048, he = 4096, Q = 8192, fe = 16384, ut = 32768, Fr = 1 << 25, qe = 65536, Bt = 1 << 17, di = 1 << 18, ot = 1 << 19, vi = 1 << 20, ca = 1 << 25, He = 65536, qt = 1 << 21, We = 1 << 22, Oe = 1 << 23, Ze = Symbol("$state"), _i = Symbol("legacy props"), pi = Symbol(""), It = Symbol("attributes"), or = Symbol("class"), cr = Symbol("style"), dt = Symbol("text"), Mt = Symbol("form reset"), Jt = new class extends Error {
  constructor() {
    super(...arguments);
    U(this, "name", "StaleReactionError");
    U(this, "message", "The reaction that called `getAbortSignal()` was re-run or destroyed");
  }
}(), Xt = (
  // We gotta write it like this because after downleveling the pure comment may end up in the wrong location
  !!globalThis.document?.contentType && /* @__PURE__ */ globalThis.document.contentType.includes("xml")
);
function wi() {
  throw new Error("https://svelte.dev/e/async_derived_orphan");
}
function da(e, t, r) {
  throw new Error("https://svelte.dev/e/each_key_duplicate");
}
function gi(e) {
  throw new Error("https://svelte.dev/e/effect_in_teardown");
}
function yi() {
  throw new Error("https://svelte.dev/e/effect_in_unowned_derived");
}
function bi(e) {
  throw new Error("https://svelte.dev/e/effect_orphan");
}
function mi() {
  throw new Error("https://svelte.dev/e/effect_update_depth_exceeded");
}
function Ei(e) {
  throw new Error("https://svelte.dev/e/props_invalid_value");
}
function ki() {
  throw new Error("https://svelte.dev/e/state_descriptors_fixed");
}
function Si() {
  throw new Error("https://svelte.dev/e/state_prototype_fixed");
}
function Ai() {
  throw new Error("https://svelte.dev/e/state_unsafe_mutation");
}
function Ti() {
  throw new Error("https://svelte.dev/e/svelte_boundary_reset_onerror");
}
function Oi() {
  console.warn("https://svelte.dev/e/derived_inert");
}
function Pi() {
  console.warn("https://svelte.dev/e/select_multiple_invalid_value");
}
function Ri() {
  console.warn("https://svelte.dev/e/svelte_boundary_reset_noop");
}
function tn(e) {
  return e === this.v;
}
function Ni(e, t) {
  return e != e ? t == t : e !== t || e !== null && typeof e == "object" || typeof e == "function";
}
function rn(e) {
  return !Ni(e, this.v);
}
let Ci = !1, V = null;
function at(e) {
  V = e;
}
function nn(e, t = !1, r) {
  V = {
    p: V,
    i: !1,
    c: null,
    e: null,
    s: e,
    x: null,
    r: (
      /** @type {Effect} */
      E
    ),
    l: null
  };
}
function sn(e) {
  var t = (
    /** @type {ComponentContext} */
    V
  ), r = t.e;
  if (r !== null) {
    t.e = null;
    for (var n of r)
      An(n);
  }
  return t.i = !0, V = t.p, /** @type {T} */
  {};
}
function an() {
  return !0;
}
let Ne = [];
function fn() {
  var e = Ne;
  Ne = [], hi(e);
}
function Pe(e) {
  if (Ne.length === 0 && !wt) {
    var t = Ne;
    queueMicrotask(() => {
      t === Ne && fn();
    });
  }
  Ne.push(e);
}
function Ii() {
  for (; Ne.length > 0; )
    fn();
}
function ln(e) {
  var t = E;
  if (t === null)
    return y.f |= Oe, e;
  if ((t.f & ut) === 0 && (t.f & st) === 0)
    throw e;
  Te(e, t);
}
function Te(e, t) {
  for (; t !== null; ) {
    if ((t.f & ur) !== 0) {
      if ((t.f & ut) === 0)
        throw e;
      try {
        t.b.error(e);
        return;
      } catch (r) {
        e = r;
      }
    }
    t = t.parent;
  }
  throw e;
}
const Mi = -7169;
function N(e, t) {
  e.f = e.f & Mi | t;
}
function Sr(e) {
  (e.f & X) !== 0 || e.deps === null ? N(e, I) : N(e, he);
}
function un(e) {
  if (e !== null)
    for (const t of e)
      (t.f & L) === 0 || (t.f & He) === 0 || (t.f ^= He, un(
        /** @type {Derived} */
        t.deps
      ));
}
function on(e, t, r) {
  (e.f & M) !== 0 ? t.add(e) : (e.f & he) !== 0 && r.add(e), un(e.deps), N(e, I);
}
let Nt = !1;
function Li(e) {
  var t = Nt;
  try {
    return Nt = !1, [e(), Nt];
  } finally {
    Nt = t;
  }
}
function Fi(e) {
  let t = 0, r = Pt(0), n;
  return () => {
    Pr() && (z(r), cs(() => (t === 0 && (n = Bn(() => e(() => gt(r)))), t += 1, () => {
      Pe(() => {
        t -= 1, t === 0 && (n?.(), n = void 0, gt(r));
      });
    })));
  };
}
var ji = qe | ot;
function Di(e, t, r, n) {
  new xi(e, t, r, n);
}
var W, Er, Z, Me, B, J, D, Y, pe, Le, Se, Xe, kt, St, we, zt, R, Bi, qi, Hi, hr, Lt, Ft, dr, vr;
class xi {
  /**
   * @param {TemplateNode} node
   * @param {BoundaryProps} props
   * @param {((anchor: Node) => void)} children
   * @param {((error: unknown) => unknown) | undefined} [transform_error]
   */
  constructor(t, r, n, i) {
    g(this, R);
    /** @type {Boundary | null} */
    U(this, "parent");
    U(this, "is_pending", !1);
    /**
     * API-level transformError transform function. Transforms errors before they reach the `failed` snippet.
     * Inherited from parent boundary, or defaults to identity.
     * @type {(error: unknown) => unknown}
     */
    U(this, "transform_error");
    /** @type {TemplateNode} */
    g(this, W);
    /** @type {TemplateNode | null} */
    g(this, Er, null);
    /** @type {BoundaryProps} */
    g(this, Z);
    /** @type {((anchor: Node) => void)} */
    g(this, Me);
    /** @type {Effect} */
    g(this, B);
    /** @type {Effect | null} */
    g(this, J, null);
    /** @type {Effect | null} */
    g(this, D, null);
    /** @type {Effect | null} */
    g(this, Y, null);
    /** @type {DocumentFragment | null} */
    g(this, pe, null);
    g(this, Le, 0);
    g(this, Se, 0);
    g(this, Xe, !1);
    /** @type {Set<Effect>} */
    g(this, kt, /* @__PURE__ */ new Set());
    /** @type {Set<Effect>} */
    g(this, St, /* @__PURE__ */ new Set());
    /**
     * A source containing the number of pending async deriveds/expressions.
     * Only created if `$effect.pending()` is used inside the boundary,
     * otherwise updating the source results in needless `Batch.ensure()`
     * calls followed by no-op flushes
     * @type {Source<number> | null}
     */
    g(this, we, null);
    g(this, zt, Fi(() => (w(this, we, Pt(a(this, Le))), () => {
      w(this, we, null);
    })));
    w(this, W, t), w(this, Z, r), w(this, Me, (s) => {
      var f = (
        /** @type {Effect} */
        E
      );
      f.b = this, f.f |= ur, n(s);
    }), this.parent = /** @type {Effect} */
    E.b, this.transform_error = i ?? this.parent?.transform_error ?? ((s) => s), w(this, B, Cr(() => {
      k(this, R, hr).call(this);
    }, ji));
  }
  /**
   * Defer an effect inside a pending boundary until the boundary resolves
   * @param {Effect} effect
   */
  defer_effect(t) {
    on(t, a(this, kt), a(this, St));
  }
  /**
   * Returns `false` if the effect exists inside a boundary whose pending snippet is shown
   * @returns {boolean}
   */
  is_rendered() {
    return !this.is_pending && (!this.parent || this.parent.is_rendered());
  }
  has_pending_snippet() {
    return !!a(this, Z).pending;
  }
  /**
   * Update the source that powers `$effect.pending()` inside this boundary,
   * and controls when the current `pending` snippet (if any) is removed.
   * Do not call from inside the class
   * @param {1 | -1} d
   * @param {Batch} batch
   */
  update_pending_count(t, r) {
    k(this, R, dr).call(this, t, r), w(this, Le, a(this, Le) + t), !(!a(this, we) || a(this, Xe)) && (w(this, Xe, !0), Pe(() => {
      w(this, Xe, !1), a(this, we) && Ut(a(this, we), a(this, Le));
    }));
  }
  get_effect_pending() {
    return a(this, zt).call(this), z(
      /** @type {Source<number>} */
      a(this, we)
    );
  }
  /** @param {unknown} error */
  error(t) {
    if (!a(this, Z).onerror && !a(this, Z).failed)
      throw t;
    m?.is_fork ? (a(this, J) && m.skip_effect(a(this, J)), a(this, D) && m.skip_effect(a(this, D)), a(this, Y) && m.skip_effect(a(this, Y)), m.oncommit(() => {
      k(this, R, vr).call(this, t);
    })) : k(this, R, vr).call(this, t);
  }
}
W = new WeakMap(), Er = new WeakMap(), Z = new WeakMap(), Me = new WeakMap(), B = new WeakMap(), J = new WeakMap(), D = new WeakMap(), Y = new WeakMap(), pe = new WeakMap(), Le = new WeakMap(), Se = new WeakMap(), Xe = new WeakMap(), kt = new WeakMap(), St = new WeakMap(), we = new WeakMap(), zt = new WeakMap(), R = new WeakSet(), Bi = function() {
  try {
    w(this, J, ne(() => a(this, Me).call(this, a(this, W))));
  } catch (t) {
    this.error(t);
  }
}, /**
 * @param {unknown} error The deserialized error from the server's hydration comment
 */
qi = function(t) {
  const r = a(this, Z).failed;
  r && w(this, Y, ne(() => {
    r(
      a(this, W),
      () => t,
      () => () => {
      }
    );
  }));
}, Hi = function() {
  const t = a(this, Z).pending;
  t && (this.is_pending = !0, w(this, D, ne(() => t(a(this, W)))), Pe(() => {
    var r = w(this, pe, document.createDocumentFragment()), n = ft();
    r.append(n), w(this, J, k(this, R, Ft).call(this, () => ne(() => a(this, Me).call(this, n)))), a(this, Se) === 0 && (a(this, W).before(r), w(this, pe, null), yt(
      /** @type {Effect} */
      a(this, D),
      () => {
        w(this, D, null);
      }
    ), k(this, R, Lt).call(
      this,
      /** @type {Batch} */
      m
    ));
  }));
}, hr = function() {
  try {
    if (this.is_pending = this.has_pending_snippet(), w(this, Se, 0), w(this, Le, 0), w(this, J, ne(() => {
      a(this, Me).call(this, a(this, W));
    })), a(this, Se) > 0) {
      var t = w(this, pe, document.createDocumentFragment());
      Cn(a(this, J), t);
      const r = (
        /** @type {(anchor: Node) => void} */
        a(this, Z).pending
      );
      w(this, D, ne(() => r(a(this, W))));
    } else
      k(this, R, Lt).call(
        this,
        /** @type {Batch} */
        m
      );
  } catch (r) {
    this.error(r);
  }
}, /**
 * @param {Batch} batch
 */
Lt = function(t) {
  this.is_pending = !1, t.transfer_effects(a(this, kt), a(this, St));
}, /**
 * @template T
 * @param {() => T} fn
 */
Ft = function(t) {
  var r = E, n = y, i = V;
  de(a(this, B)), ee(a(this, B)), at(a(this, B).ctx);
  try {
    return Ve.ensure(), t();
  } catch (s) {
    return ln(s), null;
  } finally {
    de(r), ee(n), at(i);
  }
}, /**
 * Updates the pending count associated with the currently visible pending snippet,
 * if any, such that we can replace the snippet with content once work is done
 * @param {1 | -1} d
 * @param {Batch} batch
 */
dr = function(t, r) {
  var n;
  if (!this.has_pending_snippet()) {
    this.parent && k(n = this.parent, R, dr).call(n, t, r);
    return;
  }
  w(this, Se, a(this, Se) + t), a(this, Se) === 0 && (k(this, R, Lt).call(this, r), a(this, D) && yt(a(this, D), () => {
    w(this, D, null);
  }), a(this, pe) && (a(this, W).before(a(this, pe)), w(this, pe, null)));
}, /**
 * @param {unknown} error
 */
vr = function(t) {
  a(this, J) && (j(a(this, J)), w(this, J, null)), a(this, D) && (j(a(this, D)), w(this, D, null)), a(this, Y) && (j(a(this, Y)), w(this, Y, null));
  var r = a(this, Z).onerror;
  let n = a(this, Z).failed;
  var i = !1, s = !1;
  const f = () => {
    if (i) {
      Ri();
      return;
    }
    i = !0, s && Ti(), a(this, Y) !== null && yt(a(this, Y), () => {
      w(this, Y, null);
    }), k(this, R, Ft).call(this, () => {
      k(this, R, hr).call(this);
    });
  }, l = (u) => {
    try {
      s = !0, r?.(u, f), s = !1;
    } catch (o) {
      Te(o, a(this, B) && a(this, B).parent);
    }
    n && w(this, Y, k(this, R, Ft).call(this, () => {
      try {
        return ne(() => {
          var o = (
            /** @type {Effect} */
            E
          );
          o.b = this, o.f |= ur, n(
            a(this, W),
            () => u,
            () => f
          );
        });
      } catch (o) {
        return Te(
          o,
          /** @type {Effect} */
          a(this, B).parent
        ), null;
      }
    }));
  };
  Pe(() => {
    var u;
    try {
      u = this.transform_error(t);
    } catch (o) {
      Te(o, a(this, B) && a(this, B).parent);
      return;
    }
    u !== null && typeof u == "object" && typeof /** @type {any} */
    u.then == "function" ? u.then(
      l,
      /** @param {unknown} e */
      (o) => Te(o, a(this, B) && a(this, B).parent)
    ) : l(u);
  });
};
function cn(e, t, r, n) {
  const i = mt;
  var s = e.filter((h) => !h.settled), f = t.map(i);
  if (r.length === 0 && s.length === 0) {
    n(f);
    return;
  }
  var l = (
    /** @type {Effect} */
    E
  ), u = Vi(), o = s.length === 1 ? s[0].promise : s.length > 1 ? Promise.all(s.map((h) => h.promise)) : null;
  function v(h) {
    if ((l.f & fe) === 0) {
      u();
      try {
        n([...f, ...h]);
      } catch (_) {
        Te(_, l);
      }
      Ht();
    }
  }
  var d = hn();
  if (r.length === 0) {
    o.then(() => v([])).finally(d);
    return;
  }
  function c() {
    Promise.all(r.map((h) => /* @__PURE__ */ Ui(h))).then(v).catch((h) => Te(h, l)).finally(d);
  }
  o ? o.then(() => {
    u(), c(), Ht();
  }) : c();
}
function Vi() {
  var e = (
    /** @type {Effect} */
    E
  ), t = y, r = V, n = (
    /** @type {Batch} */
    m
  );
  return function(s = !0) {
    de(e), ee(t), at(r), s && (e.f & fe) === 0 && (n?.activate(), n?.apply());
  };
}
function Ht(e = !0) {
  de(null), ee(null), at(null), e && m?.deactivate();
}
function hn() {
  var e = (
    /** @type {Effect} */
    E
  ), t = e.b, r = (
    /** @type {Batch} */
    m
  ), n = !!t?.is_rendered();
  return t?.update_pending_count(1, r), r.increment(n, e), () => {
    t?.update_pending_count(-1, r), r.decrement(n, e);
  };
}
// @__NO_SIDE_EFFECTS__
function mt(e) {
  var t = L | M;
  return E !== null && (E.f |= ot), {
    ctx: V,
    deps: null,
    effects: null,
    equals: tn,
    f: t,
    fn: e,
    reactions: null,
    rv: 0,
    v: (
      /** @type {V} */
      C
    ),
    wv: 0,
    parent: E,
    ac: null
  };
}
const vt = Symbol("obsolete");
// @__NO_SIDE_EFFECTS__
function Ui(e, t, r) {
  let n = (
    /** @type {Effect | null} */
    E
  );
  n === null && wi();
  var i = (
    /** @type {Promise<V>} */
    /** @type {unknown} */
    void 0
  ), s = Pt(
    /** @type {V} */
    C
  ), f = !y, l = /* @__PURE__ */ new Set();
  return os(() => {
    var u = (
      /** @type {Effect} */
      E
    ), o = en();
    i = o.promise;
    try {
      Promise.resolve(e()).then(o.resolve, (h) => {
        h !== Jt && o.reject(h);
      }).finally(Ht);
    } catch (h) {
      o.reject(h), Ht();
    }
    var v = (
      /** @type {Batch} */
      m
    );
    if (f) {
      if ((u.f & ut) !== 0)
        var d = hn();
      if (
        // boundary can be null if the async derived is inside an $effect.root not connected to the component render tree
        n.b?.is_rendered()
      )
        v.async_deriveds.get(u)?.reject(vt);
      else
        for (const h of l.values())
          h.reject(vt);
      l.add(o), v.async_deriveds.set(u, o);
    }
    const c = (h, _ = void 0) => {
      d?.(), l.delete(o), _ !== vt && (v.activate(), _ ? (s.f |= Oe, Ut(s, _)) : ((s.f & Oe) !== 0 && (s.f ^= Oe), Ut(s, h)), v.deactivate());
    };
    o.promise.then(c, (h) => c(null, h || "unknown"));
  }), Rr(() => {
    for (const u of l)
      u.reject(vt);
  }), new Promise((u) => {
    function o(v) {
      function d() {
        v === i ? u(s) : o(i);
      }
      v.then(d, d);
    }
    o(i);
  });
}
// @__NO_SIDE_EFFECTS__
function Gi(e) {
  const t = /* @__PURE__ */ mt(e);
  return In(t), t;
}
// @__NO_SIDE_EFFECTS__
function Yi(e) {
  const t = /* @__PURE__ */ mt(e);
  return t.equals = rn, t;
}
function $i(e) {
  var t = e.effects;
  if (t !== null) {
    e.effects = null;
    for (var r = 0; r < t.length; r += 1)
      j(
        /** @type {Effect} */
        t[r]
      );
  }
}
function Ar(e) {
  var t, r = E, n = e.parent;
  if (!be && n !== null && e.v !== C && // if it was never evaluated before, it's guaranteed to fail downstream, so we try to execute instead
  (n.f & (fe | Q)) !== 0)
    return Oi(), e.v;
  de(n);
  try {
    e.f &= ~He, $i(e), t = jn(e);
  } finally {
    de(r);
  }
  return t;
}
function dn(e) {
  var t = Ar(e);
  if (!e.equals(t) && (e.wv = Ln(), (!m?.is_fork || e.deps === null) && (m !== null ? (m.capture(e, t, !0), _r?.capture(e, t, !0)) : e.v = t, e.deps === null))) {
    N(e, I);
    return;
  }
  be || (se !== null ? (Pr() || m?.is_fork) && se.set(e, t) : Sr(e));
}
function zi(e) {
  if (e.effects !== null)
    for (const t of e.effects)
      (t.teardown || t.ac) && (t.teardown?.(), t.ac?.abort(Jt), t.fn !== null && (t.teardown = Qr), t.ac = null, Et(t, 0), Ir(t));
}
function vn(e) {
  if (e.effects !== null)
    for (const t of e.effects)
      t.teardown && t.fn !== null && lt(t);
}
let ir = null, Ge = null, m = null, _r = null, se = null, pr = null, wt = !1, sr = !1, $e = null, jt = null;
var jr = 0;
let Ki = 1;
var Qe, Ae, Fe, et, tt, rt, ge, nt, q, At, ye, te, le, it, je, S, wr, _t, gr, _n, pn, Ye, Wi, pt;
const Kt = class Kt {
  constructor() {
    g(this, S);
    U(this, "id", Ki++);
    /** True as soon as `#process` was called */
    g(this, Qe, !1);
    U(this, "linked", !0);
    /** @type {Batch | null} */
    g(this, Ae, null);
    /** @type {Batch | null} */
    g(this, Fe, null);
    /** @type {Map<Effect, ReturnType<typeof deferred<any>>>} */
    U(this, "async_deriveds", /* @__PURE__ */ new Map());
    /**
     * The current values of any signals that are updated in this batch.
     * Tuple format: [value, is_derived] (note: is_derived is false for deriveds, too, if they were overridden via assignment)
     * They keys of this map are identical to `this.#previous`
     * @type {Map<Value, [any, boolean]>}
     */
    U(this, "current", /* @__PURE__ */ new Map());
    /**
     * The values of any signals (sources and deriveds) that are updated in this batch _before_ those updates took place.
     * They keys of this map are identical to `this.#current`
     * @type {Map<Value, any>}
     */
    U(this, "previous", /* @__PURE__ */ new Map());
    /**
     * When the batch is committed (and the DOM is updated), we need to remove old branches
     * and append new ones by calling the functions added inside (if/each/key/etc) blocks
     * @type {Set<(batch: Batch) => void>}
     */
    g(this, et, /* @__PURE__ */ new Set());
    /**
     * If a fork is discarded, we need to destroy any effects that are no longer needed
     * @type {Set<(batch: Batch) => void>}
     */
    g(this, tt, /* @__PURE__ */ new Set());
    /**
     * The number of async effects that are currently in flight
     */
    g(this, rt, 0);
    /**
     * Async effects that are currently in flight, _not_ inside a pending boundary
     * @type {Map<Effect, number>}
     */
    g(this, ge, /* @__PURE__ */ new Map());
    /**
     * A deferred that resolves when the batch is committed, used with `settled()`
     * TODO replace with Promise.withResolvers once supported widely enough
     * @type {{ promise: Promise<void>, resolve: (value?: any) => void, reject: (reason: unknown) => void } | null}
     */
    g(this, nt, null);
    /**
     * The root effects that need to be flushed
     * @type {Effect[]}
     */
    g(this, q, []);
    /**
     * Effects created while this batch was active.
     * @type {Effect[]}
     */
    g(this, At, []);
    /**
     * Deferred effects (which run after async work has completed) that are DIRTY
     * @type {Set<Effect>}
     */
    g(this, ye, /* @__PURE__ */ new Set());
    /**
     * Deferred effects that are MAYBE_DIRTY
     * @type {Set<Effect>}
     */
    g(this, te, /* @__PURE__ */ new Set());
    /**
     * A map of branches that still exist, but will be destroyed when this batch
     * is committed — we skip over these during `process`.
     * The value contains child effects that were dirty/maybe_dirty before being reset,
     * so they can be rescheduled if the branch survives.
     * @type {Map<Effect, { d: Effect[], m: Effect[] }>}
     */
    g(this, le, /* @__PURE__ */ new Map());
    /**
     * Inverse of #skipped_branches which we need to tell prior batches to unskip them when committing
     * @type {Set<Effect>}
     */
    g(this, it, /* @__PURE__ */ new Set());
    U(this, "is_fork", !1);
    g(this, je, !1);
    Ge === null ? ir = Ge = this : (w(Ge, Fe, this), w(this, Ae, Ge)), Ge = this;
  }
  /**
   * Add an effect to the #skipped_branches map and reset its children
   * @param {Effect} effect
   */
  skip_effect(t) {
    a(this, le).has(t) || a(this, le).set(t, { d: [], m: [] }), a(this, it).delete(t);
  }
  /**
   * Remove an effect from the #skipped_branches map and reschedule
   * any tracked dirty/maybe_dirty child effects
   * @param {Effect} effect
   * @param {(e: Effect) => void} callback
   */
  unskip_effect(t, r = (n) => this.schedule(n)) {
    var n = a(this, le).get(t);
    if (n) {
      a(this, le).delete(t);
      for (var i of n.d)
        N(i, M), r(i);
      for (i of n.m)
        N(i, he), r(i);
    }
    a(this, it).add(t);
  }
  /**
   * Associate a change to a given source with the current
   * batch, noting its previous and current values
   * @param {Value} source
   * @param {any} value
   * @param {boolean} [is_derived]
   */
  capture(t, r, n = !1) {
    t.v !== C && !this.previous.has(t) && this.previous.set(t, t.v), (t.f & Oe) === 0 && (this.current.set(t, [r, n]), se?.set(t, r)), this.is_fork || (t.v = r);
  }
  activate() {
    m = this;
  }
  deactivate() {
    m = null, se = null;
  }
  flush() {
    try {
      sr = !0, m = this, k(this, S, _t).call(this);
    } finally {
      jr = 0, pr = null, $e = null, jt = null, sr = !1, m = null, se = null, xe.clear();
    }
  }
  discard() {
    for (const t of a(this, tt)) t(this);
    a(this, tt).clear();
    for (const t of this.async_deriveds.values())
      t.reject(vt);
    k(this, S, pt).call(this), a(this, nt)?.resolve();
  }
  /**
   * @param {Effect} effect
   */
  register_created_effect(t) {
    a(this, At).push(t);
  }
  /**
   * @param {boolean} blocking
   * @param {Effect} effect
   */
  increment(t, r) {
    if (w(this, rt, a(this, rt) + 1), t) {
      let n = a(this, ge).get(r) ?? 0;
      a(this, ge).set(r, n + 1);
    }
  }
  /**
   * @param {boolean} blocking
   * @param {Effect} effect
   */
  decrement(t, r) {
    if (w(this, rt, a(this, rt) - 1), t) {
      let n = a(this, ge).get(r) ?? 0;
      n === 1 ? a(this, ge).delete(r) : a(this, ge).set(r, n - 1);
    }
    a(this, je) || (w(this, je, !0), Pe(() => {
      w(this, je, !1), this.linked && this.flush();
    }));
  }
  /**
   * @param {Set<Effect>} dirty_effects
   * @param {Set<Effect>} maybe_dirty_effects
   */
  transfer_effects(t, r) {
    for (const n of t)
      a(this, ye).add(n);
    for (const n of r)
      a(this, te).add(n);
    t.clear(), r.clear();
  }
  /** @param {(batch: Batch) => void} fn */
  oncommit(t) {
    a(this, et).add(t);
  }
  /** @param {(batch: Batch) => void} fn */
  ondiscard(t) {
    a(this, tt).add(t);
  }
  settled() {
    return (a(this, nt) ?? w(this, nt, en())).promise;
  }
  static ensure() {
    if (m === null) {
      const t = m = new Kt();
      !sr && !wt && Pe(() => {
        a(t, Qe) || t.flush();
      });
    }
    return m;
  }
  apply() {
    {
      se = null;
      return;
    }
  }
  /**
   *
   * @param {Effect} effect
   */
  schedule(t) {
    if (pr = t, t.b?.is_pending && (t.f & (st | Zt | kr)) !== 0 && (t.f & ut) === 0) {
      t.b.defer_effect(t);
      return;
    }
    for (var r = t; r.parent !== null; ) {
      r = r.parent;
      var n = r.f;
      if ($e !== null && r === E && (y === null || (y.f & L) === 0))
        return;
      if ((n & (Re | ce)) !== 0) {
        if ((n & I) === 0)
          return;
        r.f ^= I;
      }
    }
    a(this, q).push(r);
  }
};
Qe = new WeakMap(), Ae = new WeakMap(), Fe = new WeakMap(), et = new WeakMap(), tt = new WeakMap(), rt = new WeakMap(), ge = new WeakMap(), nt = new WeakMap(), q = new WeakMap(), At = new WeakMap(), ye = new WeakMap(), te = new WeakMap(), le = new WeakMap(), it = new WeakMap(), je = new WeakMap(), S = new WeakSet(), wr = function() {
  if (this.is_fork) return !0;
  for (const n of a(this, ge).keys()) {
    for (var t = n, r = !1; t.parent !== null; ) {
      if (a(this, le).has(t)) {
        r = !0;
        break;
      }
      t = t.parent;
    }
    if (!r)
      return !0;
  }
  return !1;
}, _t = function() {
  var u, o, v;
  w(this, Qe, !0), jr++ > 1e3 && (k(this, S, pt).call(this), Ji());
  for (const d of a(this, ye))
    a(this, te).delete(d), N(d, M), this.schedule(d);
  for (const d of a(this, te))
    N(d, he), this.schedule(d);
  const t = a(this, q);
  w(this, q, []), this.apply();
  var r = $e = [], n = [], i = jt = [];
  for (const d of t)
    try {
      k(this, S, gr).call(this, d, r, n);
    } catch (c) {
      throw yn(d), k(this, S, wr).call(this) || this.discard(), c;
    }
  if (m = null, i.length > 0) {
    var s = Kt.ensure();
    for (const d of i)
      s.schedule(d);
  }
  if ($e = null, jt = null, k(this, S, wr).call(this)) {
    k(this, S, Ye).call(this, n), k(this, S, Ye).call(this, r);
    for (const [d, c] of a(this, le))
      gn(d, c);
    i.length > 0 && /** @type {unknown} */
    k(u = m, S, _t).call(u);
    return;
  }
  const f = k(this, S, _n).call(this);
  if (f) {
    k(this, S, Ye).call(this, n), k(this, S, Ye).call(this, r), k(o = f, S, pn).call(o, this);
    return;
  }
  a(this, ye).clear(), a(this, te).clear();
  for (const d of a(this, et)) d(this);
  a(this, et).clear(), _r = this, Dr(n), Dr(r), _r = null, a(this, nt)?.resolve();
  var l = (
    /** @type {Batch | null} */
    /** @type {unknown} */
    m
  );
  if (a(this, rt) === 0 && (a(this, q).length === 0 || l !== null) && k(this, S, pt).call(this), a(this, q).length > 0)
    if (l !== null) {
      const d = l;
      a(d, q).push(...a(this, q).filter((c) => !a(d, q).includes(c)));
    } else
      l = this;
  l !== null && k(v = l, S, _t).call(v);
}, /**
 * Traverse the effect tree, executing effects or stashing
 * them for later execution as appropriate
 * @param {Effect} root
 * @param {Effect[]} effects
 * @param {Effect[]} render_effects
 */
gr = function(t, r, n) {
  t.f ^= I;
  for (var i = t.first; i !== null; ) {
    var s = i.f, f = (s & (ce | Re)) !== 0, l = f && (s & I) !== 0, u = l || (s & Q) !== 0 || a(this, le).has(i);
    if (!u && i.fn !== null) {
      f ? i.f ^= I : (s & st) !== 0 ? r.push(i) : Rt(i) && ((s & ie) !== 0 && a(this, te).add(i), lt(i));
      var o = i.first;
      if (o !== null) {
        i = o;
        continue;
      }
    }
    for (; i !== null; ) {
      var v = i.next;
      if (v !== null) {
        i = v;
        break;
      }
      i = i.parent;
    }
  }
}, _n = function() {
  for (var t = a(this, Ae); t !== null; ) {
    if (!t.is_fork) {
      for (const [r, [, n]] of this.current)
        if (t.current.has(r) && !n)
          return t;
    }
    t = a(t, Ae);
  }
  return null;
}, /**
 * @param {Batch} batch
 */
pn = function(t) {
  var n;
  for (const [i, s] of t.current)
    !this.previous.has(i) && t.previous.has(i) && this.previous.set(i, t.previous.get(i)), this.current.set(i, s);
  for (const [i, s] of t.async_deriveds) {
    const f = this.async_deriveds.get(i);
    f && s.promise.then(f.resolve).catch(f.reject);
  }
  t.async_deriveds.clear(), this.transfer_effects(a(t, ye), a(t, te));
  const r = (i) => {
    var s = i.reactions;
    if (s !== null)
      for (const u of s) {
        var f = u.f;
        if ((f & L) !== 0)
          r(
            /** @type {Derived} */
            u
          );
        else {
          var l = (
            /** @type {Effect} */
            u
          );
          f & (We | ie) && !this.async_deriveds.has(l) && (a(this, te).delete(l), N(l, M), this.schedule(l));
        }
      }
  };
  for (const i of this.current.keys())
    r(i);
  this.oncommit(() => t.discard()), k(n = t, S, pt).call(n), m = this, k(this, S, _t).call(this);
}, /**
 * @param {Effect[]} effects
 */
Ye = function(t) {
  for (var r = 0; r < t.length; r += 1)
    on(t[r], a(this, ye), a(this, te));
}, Wi = function() {
  var d;
  for (let c = ir; c !== null; c = a(c, Fe)) {
    var t = c.id < this.id, r = [];
    for (const [h, [_, p]] of this.current) {
      if (c.current.has(h)) {
        var n = (
          /** @type {[any, boolean]} */
          c.current.get(h)[0]
        );
        if (t && _ !== n)
          c.current.set(h, [_, p]);
        else
          continue;
      }
      r.push(h);
    }
    if (t)
      for (const [h, _] of this.async_deriveds) {
        const p = c.async_deriveds.get(h);
        p && _.promise.then(p.resolve).catch(p.reject);
      }
    var i = [...c.current.keys()].filter(
      (h) => !/** @type {[any, boolean]} */
      c.current.get(h)[1]
    );
    if (!(!a(c, Qe) || i.length === 0)) {
      var s = i.filter((h) => !this.current.has(h));
      if (s.length === 0)
        t && c.discard();
      else if (r.length > 0) {
        if (t)
          for (const h of a(this, it))
            c.unskip_effect(h, (_) => {
              var p;
              (_.f & (ie | We)) !== 0 ? c.schedule(_) : k(p = c, S, Ye).call(p, [_]);
            });
        c.activate();
        var f = /* @__PURE__ */ new Set(), l = /* @__PURE__ */ new Map();
        for (var u of r)
          wn(u, s, f, l);
        l = /* @__PURE__ */ new Map();
        var o = [...c.current].filter(([h, _]) => {
          const p = this.current.get(h);
          return p ? p[0] !== _[0] || p[1] !== _[1] : !0;
        }).map(([h]) => h);
        if (o.length > 0)
          for (const h of a(this, At))
            (h.f & (fe | Q | Bt)) === 0 && Tr(h, o, l) && ((h.f & (We | ie)) !== 0 ? (N(h, M), c.schedule(h)) : a(c, ye).add(h));
        if (a(c, q).length > 0 && !a(c, je)) {
          c.apply();
          for (var v of a(c, q))
            k(d = c, S, gr).call(d, v, [], []);
          w(c, q, []);
        }
        c.deactivate();
      }
    }
  }
}, pt = function() {
  if (this.linked) {
    var t = a(this, Ae), r = a(this, Fe);
    t === null ? ir = r : w(t, Fe, r), r === null ? Ge = t : w(r, Ae, t), this.linked = !1;
  }
};
let Ve = Kt;
function Zi(e) {
  var t = wt;
  wt = !0;
  try {
    for (var r; ; ) {
      if (Ii(), m === null)
        return (
          /** @type {T} */
          r
        );
      m.flush();
    }
  } finally {
    wt = t;
  }
}
function Ji() {
  try {
    mi();
  } catch (e) {
    Te(e, pr);
  }
}
let _e = null;
function Dr(e) {
  var t = e.length;
  if (t !== 0) {
    for (var r = 0; r < t; ) {
      var n = e[r++];
      if ((n.f & (fe | Q)) === 0 && Rt(n) && (_e = /* @__PURE__ */ new Set(), lt(n), n.deps === null && n.first === null && n.nodes === null && n.teardown === null && n.ac === null && Pn(n), _e?.size > 0)) {
        xe.clear();
        for (const i of _e) {
          if ((i.f & (fe | Q)) !== 0) continue;
          const s = [i];
          let f = i.parent;
          for (; f !== null; )
            _e.has(f) && (_e.delete(f), s.push(f)), f = f.parent;
          for (let l = s.length - 1; l >= 0; l--) {
            const u = s[l];
            (u.f & (fe | Q)) === 0 && lt(u);
          }
        }
        _e.clear();
      }
    }
    _e = null;
  }
}
function wn(e, t, r, n) {
  if (!r.has(e) && (r.add(e), e.reactions !== null))
    for (const i of e.reactions) {
      const s = i.f;
      (s & L) !== 0 ? wn(
        /** @type {Derived} */
        i,
        t,
        r,
        n
      ) : (s & (We | ie)) !== 0 && (s & M) === 0 && Tr(i, t, n) && (N(i, M), Or(
        /** @type {Effect} */
        i
      ));
    }
}
function Tr(e, t, r) {
  const n = r.get(e);
  if (n !== void 0) return n;
  if (e.deps !== null)
    for (const i of e.deps) {
      if (xt.call(t, i))
        return !0;
      if ((i.f & L) !== 0 && Tr(
        /** @type {Derived} */
        i,
        t,
        r
      ))
        return r.set(
          /** @type {Derived} */
          i,
          !0
        ), !0;
    }
  return r.set(e, !1), !1;
}
function Or(e) {
  m.schedule(e);
}
function gn(e, t) {
  if (!((e.f & ce) !== 0 && (e.f & I) !== 0)) {
    (e.f & M) !== 0 ? t.d.push(e) : (e.f & he) !== 0 && t.m.push(e), N(e, I);
    for (var r = e.first; r !== null; )
      gn(r, t), r = r.next;
  }
}
function yn(e) {
  N(e, I);
  for (var t = e.first; t !== null; )
    yn(t), t = t.next;
}
let Vt = /* @__PURE__ */ new Set();
const xe = /* @__PURE__ */ new Map();
let bn = !1;
function Pt(e, t) {
  var r = {
    f: 0,
    // TODO ideally we could skip this altogether, but it causes type errors
    v: e,
    reactions: null,
    equals: tn,
    rv: 0,
    wv: 0
  };
  return r;
}
// @__NO_SIDE_EFFECTS__
function Ee(e, t) {
  const r = Pt(e);
  return In(r), r;
}
// @__NO_SIDE_EFFECTS__
function va(e, t = !1, r = !0) {
  const n = Pt(e);
  return t || (n.equals = rn), n;
}
function ke(e, t, r = !1) {
  y !== null && // since we are untracking the function inside `$inspect.with` we need to add this check
  // to ensure we error if state is set inside an inspect effect
  (!ae || (y.f & Bt) !== 0) && an() && (y.f & (L | ie | We | Bt)) !== 0 && (oe === null || !oe.has(e)) && Ai();
  let n = r ? ze(t) : t;
  return Ut(e, n, jt);
}
function Ut(e, t, r = null) {
  if (!e.equals(t)) {
    xe.set(e, be ? t : e.v);
    var n = Ve.ensure();
    if (n.capture(e, t), (e.f & L) !== 0) {
      const i = (
        /** @type {Derived} */
        e
      );
      (e.f & M) !== 0 && Ar(i), se === null && Sr(i);
    }
    e.wv = Ln(), mn(e, M, r), E !== null && (E.f & I) !== 0 && (E.f & (ce | Re)) === 0 && (K === null ? vs([e]) : K.push(e)), !n.is_fork && Vt.size > 0 && !bn && Xi();
  }
  return t;
}
function Xi() {
  bn = !1;
  for (const e of Vt) {
    (e.f & I) !== 0 && N(e, he);
    let t;
    try {
      t = Rt(e);
    } catch {
      t = !0;
    }
    t && lt(e);
  }
  Vt.clear();
}
function gt(e) {
  ke(e, e.v + 1);
}
function mn(e, t, r) {
  var n = e.reactions;
  if (n !== null)
    for (var i = n.length, s = 0; s < i; s++) {
      var f = n[s], l = f.f, u = (l & M) === 0;
      if (u && N(f, t), (l & Bt) !== 0)
        Vt.add(
          /** @type {Effect} */
          f
        );
      else if ((l & L) !== 0) {
        var o = (
          /** @type {Derived} */
          f
        );
        se?.delete(o), (l & He) === 0 && (l & X && (E === null || (E.f & qt) === 0) && (f.f |= He), mn(o, he, r));
      } else if (u) {
        var v = (
          /** @type {Effect} */
          f
        );
        (l & ie) !== 0 && _e !== null && _e.add(v), r !== null ? r.push(v) : Or(v);
      }
    }
}
function ze(e) {
  if (typeof e != "object" || e === null || Ze in e)
    return e;
  const t = Xr(e);
  if (t !== oi && t !== ci)
    return e;
  var r = /* @__PURE__ */ new Map(), n = Jr(e), i = /* @__PURE__ */ Ee(0), s = Be, f = (l) => {
    if (Be === s)
      return l();
    var u = y, o = Be;
    ee(null), Ur(s);
    var v = l();
    return ee(u), Ur(o), v;
  };
  return n && r.set("length", /* @__PURE__ */ Ee(
    /** @type {any[]} */
    e.length
  )), new Proxy(
    /** @type {any} */
    e,
    {
      defineProperty(l, u, o) {
        (!("value" in o) || o.configurable === !1 || o.enumerable === !1 || o.writable === !1) && ki();
        var v = r.get(u);
        return v === void 0 ? f(() => {
          var d = /* @__PURE__ */ Ee(o.value);
          return r.set(u, d), d;
        }) : ke(v, o.value, !0), !0;
      },
      deleteProperty(l, u) {
        var o = r.get(u);
        if (o === void 0) {
          if (u in l) {
            const v = f(() => /* @__PURE__ */ Ee(C));
            r.set(u, v), gt(i);
          }
        } else
          ke(o, C), gt(i);
        return !0;
      },
      get(l, u, o) {
        if (u === Ze)
          return e;
        var v = r.get(u), d = u in l;
        if (v === void 0 && (!d || Ke(l, u)?.writable) && (v = f(() => {
          var h = ze(d ? l[u] : C), _ = /* @__PURE__ */ Ee(h);
          return _;
        }), r.set(u, v)), v !== void 0) {
          var c = z(v);
          return c === C ? void 0 : c;
        }
        return Reflect.get(l, u, o);
      },
      getOwnPropertyDescriptor(l, u) {
        var o = Reflect.getOwnPropertyDescriptor(l, u);
        if (o && "value" in o) {
          var v = r.get(u);
          v && (o.value = z(v));
        } else if (o === void 0) {
          var d = r.get(u), c = d?.v;
          if (d !== void 0 && c !== C)
            return {
              enumerable: !0,
              configurable: !0,
              value: c,
              writable: !0
            };
        }
        return o;
      },
      has(l, u) {
        if (u === Ze)
          return !0;
        var o = r.get(u), v = o !== void 0 && o.v !== C || Reflect.has(l, u);
        if (o !== void 0 || E !== null && (!v || Ke(l, u)?.writable)) {
          o === void 0 && (o = f(() => {
            var c = v ? ze(l[u]) : C, h = /* @__PURE__ */ Ee(c);
            return h;
          }), r.set(u, o));
          var d = z(o);
          if (d === C)
            return !1;
        }
        return v;
      },
      set(l, u, o, v) {
        var d = r.get(u), c = u in l;
        if (n && u === "length")
          for (var h = o; h < /** @type {Source<number>} */
          d.v; h += 1) {
            var _ = r.get(h + "");
            _ !== void 0 ? ke(_, C) : h in l && (_ = f(() => /* @__PURE__ */ Ee(C)), r.set(h + "", _));
          }
        if (d === void 0)
          (!c || Ke(l, u)?.writable) && (d = f(() => /* @__PURE__ */ Ee(void 0)), ke(d, ze(o)), r.set(u, d));
        else {
          c = d.v !== C;
          var p = f(() => ze(o));
          ke(d, p);
        }
        var P = Reflect.getOwnPropertyDescriptor(l, u);
        if (P?.set && P.set.call(v, o), !c) {
          if (n && typeof u == "string") {
            var A = (
              /** @type {Source<number>} */
              r.get("length")
            ), T = Number(u);
            Number.isInteger(T) && T >= A.v && ke(A, T + 1);
          }
          gt(i);
        }
        return !0;
      },
      ownKeys(l) {
        z(i);
        var u = Reflect.ownKeys(l).filter((d) => {
          var c = r.get(d);
          return c === void 0 || c.v !== C;
        });
        for (var [o, v] of r)
          v.v !== C && !(o in l) && u.push(o);
        return u;
      },
      setPrototypeOf() {
        Si();
      }
    }
  );
}
function xr(e) {
  try {
    if (e !== null && typeof e == "object" && Ze in e)
      return e[Ze];
  } catch {
  }
  return e;
}
function Qi(e, t) {
  return Object.is(xr(e), xr(t));
}
var Br, En, kn, Sn;
function es() {
  if (Br === void 0) {
    Br = window, En = /Firefox/.test(navigator.userAgent);
    var e = Element.prototype, t = Node.prototype, r = Text.prototype;
    kn = Ke(t, "firstChild").get, Sn = Ke(t, "nextSibling").get, Lr(e) && (e[or] = void 0, e[It] = null, e[cr] = void 0, e.__e = void 0), Lr(r) && (r[dt] = void 0);
  }
}
function ft(e = "") {
  return document.createTextNode(e);
}
// @__NO_SIDE_EFFECTS__
function Gt(e) {
  return (
    /** @type {TemplateNode | null} */
    kn.call(e)
  );
}
// @__NO_SIDE_EFFECTS__
function Qt(e) {
  return (
    /** @type {TemplateNode | null} */
    Sn.call(e)
  );
}
function ts(e, t) {
  return /* @__PURE__ */ Gt(e);
}
function _a(e, t = !1) {
  {
    var r = /* @__PURE__ */ Gt(e);
    return r instanceof Comment && r.data === "" ? /* @__PURE__ */ Qt(r) : r;
  }
}
function pa(e, t = 1, r = !1) {
  let n = e;
  for (; t--; )
    n = /** @type {TemplateNode} */
    /* @__PURE__ */ Qt(n);
  return n;
}
function wa(e) {
  e.textContent = "";
}
function rs() {
  return !1;
}
function ns(e, t, r) {
  return (
    /** @type {T extends keyof HTMLElementTagNameMap ? HTMLElementTagNameMap[T] : Element} */
    r ? document.createElement(e, { is: r }) : document.createElement(e)
  );
}
function is(e, t) {
  if (t) {
    const r = document.body;
    e.autofocus = !0, Pe(() => {
      document.activeElement === r && e.focus();
    });
  }
}
let qr = !1;
function ss() {
  qr || (qr = !0, document.addEventListener(
    "reset",
    (e) => {
      Promise.resolve().then(() => {
        if (!e.defaultPrevented)
          for (
            const t of
            /**@type {HTMLFormElement} */
            e.target.elements
          )
            t[Mt]?.();
      });
    },
    // In the capture phase to guarantee we get noticed of it (no possibility of stopPropagation)
    { capture: !0 }
  ));
}
function er(e) {
  var t = y, r = E;
  ee(null), de(null);
  try {
    return e();
  } finally {
    ee(t), de(r);
  }
}
function as(e, t, r, n = r) {
  e.addEventListener(t, () => er(r));
  const i = (
    /** @type {any} */
    e[Mt]
  );
  i ? e[Mt] = () => {
    i(), n(!0);
  } : e[Mt] = () => n(!0), ss();
}
function fs(e) {
  E === null && (y === null && bi(), yi()), be && gi();
}
function ls(e, t) {
  var r = t.last;
  r === null ? t.last = t.first = e : (r.next = e, e.prev = r, t.last = e);
}
function ve(e, t) {
  var r = E;
  r !== null && (r.f & Q) !== 0 && (e |= Q);
  var n = {
    ctx: V,
    deps: null,
    nodes: null,
    f: e | M | X,
    first: null,
    fn: t,
    last: null,
    next: null,
    parent: r,
    b: r && r.b,
    prev: null,
    teardown: null,
    wv: 0,
    ac: null
  };
  m?.register_created_effect(n);
  var i = n;
  if ((e & st) !== 0)
    $e !== null ? $e.push(n) : Ve.ensure().schedule(n);
  else if (t !== null) {
    try {
      lt(n);
    } catch (f) {
      throw j(n), f;
    }
    i.deps === null && i.teardown === null && i.nodes === null && i.first === i.last && // either `null`, or a singular child
    (i.f & ot) === 0 && (i = i.first, (e & ie) !== 0 && (e & qe) !== 0 && i !== null && (i.f |= qe));
  }
  if (i !== null && (i.parent = r, r !== null && ls(i, r), y !== null && (y.f & L) !== 0 && (e & Re) === 0)) {
    var s = (
      /** @type {Derived} */
      y
    );
    (s.effects ?? (s.effects = [])).push(i);
  }
  return n;
}
function Pr() {
  return y !== null && !ae;
}
function Rr(e) {
  const t = ve(Zt, null);
  return N(t, I), t.teardown = e, t;
}
function ga(e) {
  fs();
  var t = (
    /** @type {Effect} */
    E.f
  ), r = !y && (t & ce) !== 0 && V !== null && !V.i;
  if (r) {
    var n = (
      /** @type {ComponentContext} */
      V
    );
    (n.e ?? (n.e = [])).push(e);
  } else
    return An(e);
}
function An(e) {
  return ve(st | vi, e);
}
function us(e) {
  Ve.ensure();
  const t = ve(Re | ot, e);
  return (r = {}) => new Promise((n) => {
    r.outro ? yt(t, () => {
      j(t), n(void 0);
    }) : (j(t), n(void 0));
  });
}
function Nr(e) {
  return ve(st, e);
}
function os(e) {
  return ve(We | ot, e);
}
function cs(e, t = 0) {
  return ve(Zt | t, e);
}
function ya(e, t = [], r = [], n = []) {
  cn(n, t, r, (i) => {
    ve(Zt, () => {
      e(...i.map(z));
    });
  });
}
function Cr(e, t = 0) {
  var r = ve(ie | t, e);
  return r;
}
function Tn(e, t = 0) {
  var r = ve(kr | t, e);
  return r;
}
function ne(e) {
  return ve(ce | ot, e);
}
function On(e) {
  var t = e.teardown;
  if (t !== null) {
    const r = be, n = y;
    Vr(!0), ee(null);
    try {
      t.call(null);
    } finally {
      Vr(r), ee(n);
    }
  }
}
function Ir(e, t = !1) {
  var r = e.first;
  for (e.first = e.last = null; r !== null; ) {
    const i = r.ac;
    i !== null && er(() => {
      i.abort(Jt);
    });
    var n = r.next;
    (r.f & Re) !== 0 ? r.parent = null : j(r, t), r = n;
  }
}
function hs(e) {
  for (var t = e.first; t !== null; ) {
    var r = t.next;
    (t.f & ce) === 0 && j(t), t = r;
  }
}
function j(e, t = !0) {
  var r = !1;
  (t || (e.f & di) !== 0) && e.nodes !== null && e.nodes.end !== null && (ds(
    e.nodes.start,
    /** @type {TemplateNode} */
    e.nodes.end
  ), r = !0), e.f |= Fr, Ir(e, t && !r), Et(e, 0);
  var n = e.nodes && e.nodes.t;
  if (n !== null)
    for (const s of n)
      s.stop();
  On(e), e.f ^= Fr, e.f |= fe;
  var i = e.parent;
  i !== null && i.first !== null && Pn(e), e.next = e.prev = e.teardown = e.ctx = e.deps = e.fn = e.nodes = e.ac = e.b = null;
}
function ds(e, t) {
  for (; e !== null; ) {
    var r = e === t ? null : /* @__PURE__ */ Qt(e);
    e.remove(), e = r;
  }
}
function Pn(e) {
  var t = e.parent, r = e.prev, n = e.next;
  r !== null && (r.next = n), n !== null && (n.prev = r), t !== null && (t.first === e && (t.first = n), t.last === e && (t.last = r));
}
function yt(e, t, r = !0) {
  var n = [];
  Rn(e, n, !0);
  var i = () => {
    r && j(e), t && t();
  }, s = n.length;
  if (s > 0) {
    var f = () => --s || i();
    for (var l of n)
      l.out(f);
  } else
    i();
}
function Rn(e, t, r) {
  if ((e.f & Q) === 0) {
    e.f ^= Q;
    var n = e.nodes && e.nodes.t;
    if (n !== null)
      for (const l of n)
        (l.is_global || r) && t.push(l);
    for (var i = e.first; i !== null; ) {
      var s = i.next;
      if ((i.f & Re) === 0) {
        var f = (i.f & qe) !== 0 || // If this is a branch effect without a block effect parent,
        // it means the parent block effect was pruned. In that case,
        // transparency information was transferred to the branch effect.
        (i.f & ce) !== 0 && (e.f & ie) !== 0;
        Rn(i, t, f ? r : !1);
      }
      i = s;
    }
  }
}
function Hr(e) {
  Nn(e, !0);
}
function Nn(e, t) {
  if ((e.f & Q) !== 0) {
    e.f ^= Q, (e.f & I) === 0 && (N(e, M), Ve.ensure().schedule(e));
    for (var r = e.first; r !== null; ) {
      var n = r.next, i = (r.f & qe) !== 0 || (r.f & ce) !== 0;
      Nn(r, i ? t : !1), r = n;
    }
    var s = e.nodes && e.nodes.t;
    if (s !== null)
      for (const f of s)
        (f.is_global || t) && f.in();
  }
}
function Cn(e, t) {
  if (e.nodes)
    for (var r = e.nodes.start, n = e.nodes.end; r !== null; ) {
      var i = r === n ? null : /* @__PURE__ */ Qt(r);
      t.append(r), r = i;
    }
}
let Dt = !1, be = !1;
function Vr(e) {
  be = e;
}
let y = null, ae = !1;
function ee(e) {
  y = e;
}
let E = null;
function de(e) {
  E = e;
}
let oe = null;
function In(e) {
  y !== null && (oe ?? (oe = /* @__PURE__ */ new Set())).add(e);
}
let H = null, G = 0, K = null;
function vs(e) {
  K = e;
}
let Mn = 1, Ce = 0, Be = Ce;
function Ur(e) {
  Be = e;
}
function Ln() {
  return ++Mn;
}
function Rt(e) {
  var t = e.f;
  if ((t & M) !== 0)
    return !0;
  if (t & L && (e.f &= ~He), (t & he) !== 0) {
    for (var r = (
      /** @type {Value[]} */
      e.deps
    ), n = r.length, i = 0; i < n; i++) {
      var s = r[i];
      if (Rt(
        /** @type {Derived} */
        s
      ) && dn(
        /** @type {Derived} */
        s
      ), s.wv > e.wv)
        return !0;
    }
    (t & X) !== 0 && // During time traveling we don't want to reset the status so that
    // traversal of the graph in the other batches still happens
    se === null && N(e, I);
  }
  return !1;
}
function Fn(e, t, r = !0) {
  var n = e.reactions;
  if (n !== null && !(oe !== null && oe.has(e)))
    for (var i = 0; i < n.length; i++) {
      var s = n[i];
      (s.f & L) !== 0 ? Fn(
        /** @type {Derived} */
        s,
        t,
        !1
      ) : t === s && (r ? N(s, M) : (s.f & I) !== 0 && N(s, he), Or(
        /** @type {Effect} */
        s
      ));
    }
}
function jn(e) {
  var p;
  var t = H, r = G, n = K, i = y, s = oe, f = V, l = ae, u = Be, o = e.f;
  H = /** @type {null | Value[]} */
  null, G = 0, K = null, y = (o & (ce | Re)) === 0 ? e : null, oe = null, at(e.ctx), ae = !1, Be = ++Ce, e.ac !== null && (er(() => {
    e.ac.abort(Jt);
  }), e.ac = null);
  try {
    e.f |= qt;
    var v = (
      /** @type {Function} */
      e.fn
    ), d = v();
    e.f |= ut;
    var c = e.deps, h = m?.is_fork;
    if (H !== null) {
      var _;
      if (h || Et(e, G), c !== null && G > 0)
        for (c.length = G + H.length, _ = 0; _ < H.length; _++)
          c[G + _] = H[_];
      else
        e.deps = c = H;
      if (Pr() && (e.f & X) !== 0)
        for (_ = G; _ < c.length; _++)
          ((p = c[_]).reactions ?? (p.reactions = [])).push(e);
    } else !h && c !== null && G < c.length && (Et(e, G), c.length = G);
    if (an() && K !== null && !ae && c !== null && (e.f & (L | he | M)) === 0)
      for (_ = 0; _ < /** @type {Source[]} */
      K.length; _++)
        Fn(
          K[_],
          /** @type {Effect} */
          e
        );
    if (i !== null && i !== e) {
      if (Ce++, i.deps !== null)
        for (let P = 0; P < r; P += 1)
          i.deps[P].rv = Ce;
      if (t !== null)
        for (const P of t)
          P.rv = Ce;
      K !== null && (n === null ? n = K : n.push(.../** @type {Source[]} */
      K));
    }
    return (e.f & Oe) !== 0 && (e.f ^= Oe), d;
  } catch (P) {
    return ln(P);
  } finally {
    e.f ^= qt, H = t, G = r, K = n, y = i, oe = s, at(f), ae = l, Be = u;
  }
}
function _s(e, t) {
  let r = t.reactions;
  if (r !== null) {
    var n = ai.call(r, e);
    if (n !== -1) {
      var i = r.length - 1;
      i === 0 ? r = t.reactions = null : (r[n] = r[i], r.pop());
    }
  }
  if (r === null && (t.f & L) !== 0 && // Destroying a child effect while updating a parent effect can cause a dependency to appear
  // to be unused, when in fact it is used by the currently-updating parent. Checking `new_deps`
  // allows us to skip the expensive work of disconnecting and immediately reconnecting it
  (H === null || !xt.call(H, t))) {
    var s = (
      /** @type {Derived} */
      t
    );
    (s.f & X) !== 0 && (s.f ^= X, s.f &= ~He), s.v !== C && Sr(s), zi(s), Et(s, 0);
  }
}
function Et(e, t) {
  var r = e.deps;
  if (r !== null)
    for (var n = t; n < r.length; n++)
      _s(e, r[n]);
}
function lt(e) {
  var t = e.f;
  if ((t & fe) === 0) {
    N(e, I);
    var r = E, n = Dt;
    E = e, Dt = !0;
    try {
      (t & (ie | kr)) !== 0 ? hs(e) : Ir(e), On(e);
      var i = jn(e);
      e.teardown = typeof i == "function" ? i : null, e.wv = Mn;
      var s;
      Zr && Ci && (e.f & M) !== 0 && e.deps;
    } finally {
      Dt = n, E = r;
    }
  }
}
async function ba() {
  await Promise.resolve(), Zi();
}
function z(e) {
  var t = e.f, r = (t & L) !== 0;
  if (y !== null && !ae) {
    var n = E !== null && (E.f & fe) !== 0;
    if (!n && (oe === null || !oe.has(e))) {
      var i = y.deps;
      if ((y.f & qt) !== 0)
        e.rv < Ce && (e.rv = Ce, H === null && i !== null && i[G] === e ? G++ : H === null ? H = [e] : H.push(e));
      else {
        y.deps ?? (y.deps = []), xt.call(y.deps, e) || y.deps.push(e);
        var s = e.reactions;
        s === null ? e.reactions = [y] : xt.call(s, y) || s.push(y);
      }
    }
  }
  if (be && xe.has(e))
    return xe.get(e);
  if (r) {
    var f = (
      /** @type {Derived} */
      e
    );
    if (be) {
      var l = f.v;
      return ((f.f & I) === 0 && f.reactions !== null || xn(f)) && (l = Ar(f)), xe.set(f, l), l;
    }
    var u = (f.f & X) === 0 && !ae && y !== null && (Dt || (y.f & X) !== 0), o = (f.f & ut) === 0;
    Rt(f) && (u && (f.f |= X), dn(f)), u && !o && (vn(f), Dn(f));
  }
  if (se?.has(e))
    return se.get(e);
  if ((e.f & Oe) !== 0)
    throw e.v;
  return e.v;
}
function Dn(e) {
  if (e.f |= X, e.deps !== null)
    for (const t of e.deps)
      (t.reactions ?? (t.reactions = [])).push(e), (t.f & L) !== 0 && (t.f & X) === 0 && (vn(
        /** @type {Derived} */
        t
      ), Dn(
        /** @type {Derived} */
        t
      ));
}
function xn(e) {
  if (e.v === C) return !0;
  if (e.deps === null) return !1;
  for (const t of e.deps)
    if (xe.has(t) || (t.f & L) !== 0 && xn(
      /** @type {Derived} */
      t
    ))
      return !0;
  return !1;
}
function Bn(e) {
  var t = ae;
  try {
    return ae = !0, e();
  } finally {
    ae = t;
  }
}
const Ie = Symbol("events"), qn = /* @__PURE__ */ new Set(), yr = /* @__PURE__ */ new Set();
function Hn(e, t, r, n = {}) {
  function i(s) {
    if (n.capture || br.call(t, s), !s.cancelBubble)
      return er(() => r?.call(this, s));
  }
  return e.startsWith("pointer") || e.startsWith("touch") || e === "wheel" ? Pe(() => {
    t.addEventListener(e, i, n);
  }) : t.addEventListener(e, i, n), i;
}
function ma(e, t, r, n, i) {
  var s = { capture: n, passive: i }, f = Hn(e, t, r, s);
  (t === document.body || // @ts-ignore
  t === window || // @ts-ignore
  t === document || // Firefox has quirky behavior, it can happen that we still get "canplay" events when the element is already removed
  t instanceof HTMLMediaElement) && Rr(() => {
    t.removeEventListener(e, f, s);
  });
}
function ps(e, t, r) {
  (t[Ie] ?? (t[Ie] = {}))[e] = r;
}
function ws(e) {
  for (var t = 0; t < e.length; t++)
    qn.add(e[t]);
  for (var r of yr)
    r(e);
}
let Gr = null;
function br(e) {
  var t = this, r = (
    /** @type {Node} */
    t.ownerDocument
  ), n = e.type, i = e.composedPath?.() || [], s = (
    /** @type {null | Element} */
    i[0] || e.target
  );
  Gr = e;
  var f = 0, l = Gr === e && e[Ie];
  if (l) {
    var u = i.indexOf(l);
    if (u !== -1 && (t === document || t === /** @type {any} */
    window)) {
      e[Ie] = t;
      return;
    }
    var o = i.indexOf(t);
    if (o === -1)
      return;
    u <= o && (f = u);
  }
  if (s = /** @type {Element} */
  i[f] || e.target, s !== t) {
    li(e, "currentTarget", {
      configurable: !0,
      get() {
        return s || r;
      }
    });
    var v = y, d = E;
    ee(null), de(null);
    try {
      for (var c, h = []; s !== null && s !== t; ) {
        try {
          var _ = s[Ie]?.[n];
          _ != null && (!/** @type {any} */
          s.disabled || // DOM could've been updated already by the time this is reached, so we check this as well
          // -> the target could not have been disabled because it emits the event in the first place
          e.target === s) && _.call(s, e);
        } catch (p) {
          c ? h.push(p) : c = p;
        }
        if (e.cancelBubble) break;
        f++, s = f < i.length ? (
          /** @type {Element} */
          i[f]
        ) : null;
      }
      if (c) {
        for (let p of h)
          queueMicrotask(() => {
            throw p;
          });
        throw c;
      }
    } finally {
      e[Ie] = t, delete e.currentTarget, ee(v), de(d);
    }
  }
}
const gs = (
  // We gotta write it like this because after downleveling the pure comment may end up in the wrong location
  globalThis?.window?.trustedTypes && /* @__PURE__ */ globalThis.window.trustedTypes.createPolicy("svelte-trusted-html", {
    /** @param {string} html */
    createHTML: (e) => e
  })
);
function ys(e) {
  return (
    /** @type {string} */
    gs?.createHTML(e) ?? e
  );
}
function bs(e) {
  var t = ns("template");
  return t.innerHTML = ys(e.replaceAll("<!>", "<!---->")), t.content;
}
function Yt(e, t) {
  var r = (
    /** @type {Effect} */
    E
  );
  r.nodes === null && (r.nodes = { start: e, end: t, a: null, t: null });
}
// @__NO_SIDE_EFFECTS__
function ms(e, t) {
  var r = (t & ri) !== 0, n = (t & ni) !== 0, i, s = !e.startsWith("<!>");
  return () => {
    i === void 0 && (i = bs(s ? e : "<!>" + e), r || (i = /** @type {TemplateNode} */
    /* @__PURE__ */ Gt(i)));
    var f = (
      /** @type {TemplateNode} */
      n || En ? document.importNode(i, !0) : i.cloneNode(!0)
    );
    if (r) {
      var l = (
        /** @type {TemplateNode} */
        /* @__PURE__ */ Gt(f)
      ), u = (
        /** @type {TemplateNode} */
        f.lastChild
      );
      Yt(l, u);
    } else
      Yt(f, f);
    return f;
  };
}
function Ea(e = "") {
  {
    var t = ft(e + "");
    return Yt(t, t), t;
  }
}
function ka() {
  var e = document.createDocumentFragment(), t = document.createComment(""), r = ft();
  return e.append(t, r), Yt(t, r), e;
}
function Es(e, t) {
  e !== null && e.before(
    /** @type {Node} */
    t
  );
}
function ks(e) {
  return e.endsWith("capture") && e !== "gotpointercapture" && e !== "lostpointercapture";
}
const Ss = [
  "beforeinput",
  "click",
  "change",
  "dblclick",
  "contextmenu",
  "focusin",
  "focusout",
  "input",
  "keydown",
  "keyup",
  "mousedown",
  "mousemove",
  "mouseout",
  "mouseover",
  "mouseup",
  "pointerdown",
  "pointermove",
  "pointerout",
  "pointerover",
  "pointerup",
  "touchend",
  "touchmove",
  "touchstart"
];
function As(e) {
  return Ss.includes(e);
}
const Ts = {
  // no `class: 'className'` because we handle that separately
  formnovalidate: "formNoValidate",
  ismap: "isMap",
  nomodule: "noModule",
  playsinline: "playsInline",
  readonly: "readOnly",
  defaultvalue: "defaultValue",
  defaultchecked: "defaultChecked",
  srcobject: "srcObject",
  novalidate: "noValidate",
  allowfullscreen: "allowFullscreen",
  disablepictureinpicture: "disablePictureInPicture",
  disableremoteplayback: "disableRemotePlayback"
};
function Os(e) {
  return e = e.toLowerCase(), Ts[e] ?? e;
}
const Ps = ["touchstart", "touchmove"];
function Rs(e) {
  return Ps.includes(e);
}
function Sa(e, t) {
  var r = t == null ? "" : typeof t == "object" ? `${t}` : t;
  r !== /** @type {any} */
  (e[dt] ?? (e[dt] = e.nodeValue)) && (e[dt] = r, e.nodeValue = `${r}`);
}
function Aa(e, t) {
  return Ns(e, t);
}
const Ct = /* @__PURE__ */ new Map();
function Ns(e, { target: t, anchor: r, props: n = {}, events: i, context: s, intro: f = !0, transformError: l }) {
  es();
  var u = void 0, o = us(() => {
    var v = r ?? t.appendChild(ft());
    Di(
      /** @type {TemplateNode} */
      v,
      {
        pending: () => {
        }
      },
      (h) => {
        nn({});
        var _ = (
          /** @type {ComponentContext} */
          V
        );
        s && (_.c = s), i && (n.$$events = i), u = e(h, n) || {}, sn();
      },
      l
    );
    var d = /* @__PURE__ */ new Set(), c = (h) => {
      for (var _ = 0; _ < h.length; _++) {
        var p = h[_];
        if (!d.has(p)) {
          d.add(p);
          var P = Rs(p);
          for (const me of [t, document]) {
            var A = Ct.get(me);
            A === void 0 && (A = /* @__PURE__ */ new Map(), Ct.set(me, A));
            var T = A.get(p);
            T === void 0 ? (me.addEventListener(p, br, { passive: P }), A.set(p, 1)) : A.set(p, T + 1);
          }
        }
      }
    };
    return c(fi(qn)), yr.add(c), () => {
      for (var h of d)
        for (const P of [t, document]) {
          var _ = (
            /** @type {Map<string, number>} */
            Ct.get(P)
          ), p = (
            /** @type {number} */
            _.get(h)
          );
          --p == 0 ? (P.removeEventListener(h, br), _.delete(h), _.size === 0 && Ct.delete(P)) : _.set(h, p);
        }
      yr.delete(c), v !== r && v.parentNode?.removeChild(v);
    };
  });
  return mr.set(u, o), u;
}
let mr = /* @__PURE__ */ new WeakMap();
function Ta(e, t) {
  const r = mr.get(e);
  return r ? (mr.delete(e), r(t)) : Promise.resolve();
}
var re, ue, $, De, Tt, Ot, Wt;
class Vn {
  /**
   * @param {TemplateNode} anchor
   * @param {boolean} transition
   */
  constructor(t, r = !0) {
    /** @type {TemplateNode} */
    U(this, "anchor");
    /** @type {Map<Batch, Key>} */
    g(this, re, /* @__PURE__ */ new Map());
    /**
     * Map of keys to effects that are currently rendered in the DOM.
     * These effects are visible and actively part of the document tree.
     * Example:
     * ```
     * {#if condition}
     * 	foo
     * {:else}
     * 	bar
     * {/if}
     * ```
     * Can result in the entries `true->Effect` and `false->Effect`
     * @type {Map<Key, Effect>}
     */
    g(this, ue, /* @__PURE__ */ new Map());
    /**
     * Similar to #onscreen with respect to the keys, but contains branches that are not yet
     * in the DOM, because their insertion is deferred.
     * @type {Map<Key, Branch>}
     */
    g(this, $, /* @__PURE__ */ new Map());
    /**
     * Keys of effects that are currently outroing
     * @type {Set<Key>}
     */
    g(this, De, /* @__PURE__ */ new Set());
    /**
     * Whether to pause (i.e. outro) on change, or destroy immediately.
     * This is necessary for `<svelte:element>`
     */
    g(this, Tt, !0);
    /**
     * @param {Batch} batch
     */
    g(this, Ot, (t) => {
      if (a(this, re).has(t)) {
        var r = (
          /** @type {Key} */
          a(this, re).get(t)
        ), n = a(this, ue).get(r);
        if (n)
          Hr(n), a(this, De).delete(r);
        else {
          var i = a(this, $).get(r);
          i && (Hr(i.effect), a(this, ue).set(r, i.effect), a(this, $).delete(r), i.fragment.lastChild.remove(), this.anchor.before(i.fragment), n = i.effect);
        }
        for (const [s, f] of a(this, re)) {
          if (a(this, re).delete(s), s === t)
            break;
          const l = a(this, $).get(f);
          l && (j(l.effect), a(this, $).delete(f));
        }
        for (const [s, f] of a(this, ue)) {
          if (s === r || a(this, De).has(s)) continue;
          const l = () => {
            if (Array.from(a(this, re).values()).includes(s)) {
              var o = document.createDocumentFragment();
              Cn(f, o), o.append(ft()), a(this, $).set(s, { effect: f, fragment: o });
            } else
              j(f);
            a(this, De).delete(s), a(this, ue).delete(s);
          };
          a(this, Tt) || !n ? (a(this, De).add(s), yt(f, l, !1)) : l();
        }
      }
    });
    /**
     * @param {Batch} batch
     */
    g(this, Wt, (t) => {
      a(this, re).delete(t);
      const r = Array.from(a(this, re).values());
      for (const [n, i] of a(this, $))
        r.includes(n) || (j(i.effect), a(this, $).delete(n));
    });
    this.anchor = t, w(this, Tt, r);
  }
  /**
   *
   * @param {any} key
   * @param {null | ((target: TemplateNode) => void)} fn
   */
  ensure(t, r) {
    var n = (
      /** @type {Batch} */
      m
    ), i = rs();
    if (r && !a(this, ue).has(t) && !a(this, $).has(t))
      if (i) {
        var s = document.createDocumentFragment(), f = ft();
        s.append(f), a(this, $).set(t, {
          effect: ne(() => r(f)),
          fragment: s
        });
      } else
        a(this, ue).set(
          t,
          ne(() => r(this.anchor))
        );
    if (a(this, re).set(n, t), i) {
      for (const [l, u] of a(this, ue))
        l === t ? n.unskip_effect(u) : n.skip_effect(u);
      for (const [l, u] of a(this, $))
        l === t ? n.unskip_effect(u.effect) : n.skip_effect(u.effect);
      n.oncommit(a(this, Ot)), n.ondiscard(a(this, Wt));
    } else
      a(this, Ot).call(this, n);
  }
}
re = new WeakMap(), ue = new WeakMap(), $ = new WeakMap(), De = new WeakMap(), Tt = new WeakMap(), Ot = new WeakMap(), Wt = new WeakMap();
function Cs(e, t, ...r) {
  var n = new Vn(e);
  Cr(() => {
    const i = t() ?? null;
    n.ensure(i, i && ((s) => i(s, ...r)));
  }, qe);
}
function Oa(e, t, r = !1) {
  var n = new Vn(e), i = r ? qe : 0;
  function s(f, l) {
    n.ensure(f, l);
  }
  Cr(() => {
    var f = !1;
    t((l, u = 0) => {
      f = !0, s(u, l);
    }), f || s(-1, null);
  }, i);
}
function Is(e, t) {
  var r = void 0, n;
  Tn(() => {
    r !== (r = t()) && (n && (j(n), n = null), r && (n = ne(() => {
      Nr(() => (
        /** @type {(node: Element) => void} */
        r(e)
      ));
    })));
  });
}
function Un(e) {
  var t, r, n = "";
  if (typeof e == "string" || typeof e == "number") n += e;
  else if (typeof e == "object") if (Array.isArray(e)) {
    var i = e.length;
    for (t = 0; t < i; t++) e[t] && (r = Un(e[t])) && (n && (n += " "), n += r);
  } else for (r in e) e[r] && (n && (n += " "), n += r);
  return n;
}
function Ms() {
  for (var e, t, r = 0, n = "", i = arguments.length; r < i; r++) (e = arguments[r]) && (t = Un(e)) && (n && (n += " "), n += t);
  return n;
}
function Ls(e) {
  return typeof e == "object" ? Ms(e) : e ?? "";
}
const Yr = [...` 	
\r\f \v\uFEFF`];
function Fs(e, t, r) {
  var n = e == null ? "" : "" + e;
  if (r) {
    for (var i of Object.keys(r))
      if (r[i])
        n = n ? n + " " + i : i;
      else if (n.length)
        for (var s = i.length, f = 0; (f = n.indexOf(i, f)) >= 0; ) {
          var l = f + s;
          (f === 0 || Yr.includes(n[f - 1])) && (l === n.length || Yr.includes(n[l])) ? n = (f === 0 ? "" : n.substring(0, f)) + n.substring(l + 1) : f = l;
        }
  }
  return n === "" ? null : n;
}
function $r(e, t = !1) {
  var r = t ? " !important;" : ";", n = "";
  for (var i of Object.keys(e)) {
    var s = e[i];
    s != null && s !== "" && (n += " " + i + ": " + s + r);
  }
  return n;
}
function ar(e) {
  return e[0] !== "-" || e[1] !== "-" ? e.toLowerCase() : e;
}
function js(e, t) {
  if (t) {
    var r = "", n, i;
    if (Array.isArray(t) ? (n = t[0], i = t[1]) : n = t, e) {
      e = String(e).replaceAll(/\s*\/\*.*?\*\/\s*/g, "").trim();
      var s = !1, f = 0, l = !1, u = [];
      n && u.push(...Object.keys(n).map(ar)), i && u.push(...Object.keys(i).map(ar));
      var o = 0, v = -1;
      const p = e.length;
      for (var d = 0; d < p; d++) {
        var c = e[d];
        if (l ? c === "/" && e[d - 1] === "*" && (l = !1) : s ? s === c && (s = !1) : c === "/" && e[d + 1] === "*" ? l = !0 : c === '"' || c === "'" ? s = c : c === "(" ? f++ : c === ")" && f--, !l && s === !1 && f === 0) {
          if (c === ":" && v === -1)
            v = d;
          else if (c === ";" || d === p - 1) {
            if (v !== -1) {
              var h = ar(e.substring(o, v).trim());
              if (!u.includes(h)) {
                c !== ";" && d++;
                var _ = e.substring(o, d).trim();
                r += " " + _ + ";";
              }
            }
            o = d + 1, v = -1;
          }
        }
      }
    }
    return n && (r += $r(n)), i && (r += $r(i, !0)), r = r.trim(), r === "" ? null : r;
  }
  return e == null ? null : String(e);
}
function Ds(e, t, r, n, i, s) {
  var f = (
    /** @type {any} */
    e[or]
  );
  if (f !== r || f === void 0) {
    var l = Fs(r, n, s);
    l == null ? e.removeAttribute("class") : t ? e.className = l : e.setAttribute("class", l), e[or] = r;
  } else if (s && i !== s)
    for (var u in s) {
      var o = !!s[u];
      (i == null || o !== !!i[u]) && e.classList.toggle(u, o);
    }
  return s;
}
function fr(e, t = {}, r, n) {
  for (var i in r) {
    var s = r[i];
    t[i] !== s && (r[i] == null ? e.style.removeProperty(i) : e.style.setProperty(i, s, n));
  }
}
function xs(e, t, r, n) {
  var i = (
    /** @type {any} */
    e[cr]
  );
  if (i !== t) {
    var s = js(t, n);
    s == null ? e.removeAttribute("style") : e.style.cssText = s, e[cr] = t;
  } else n && (Array.isArray(n) ? (fr(e, r?.[0], n[0]), fr(e, r?.[1], n[1], "important")) : fr(e, r, n));
  return n;
}
function $t(e, t, r = !1) {
  if (e.multiple) {
    if (t == null)
      return;
    if (!Jr(t))
      return Pi();
    for (var n of e.options)
      n.selected = t.includes(bt(n));
    return;
  }
  for (n of e.options) {
    var i = bt(n);
    if (Qi(i, t)) {
      n.selected = !0;
      return;
    }
  }
  (!r || t !== void 0) && (e.selectedIndex = -1);
}
function Gn(e) {
  var t = new MutationObserver(() => {
    $t(e, e.__value);
  });
  t.observe(e, {
    // Listen to option element changes
    childList: !0,
    subtree: !0,
    // because of <optgroup>
    // Listen to option element value attribute changes
    // (doesn't get notified of select value changes,
    // because that property is not reflected as an attribute)
    attributes: !0,
    attributeFilter: ["value"]
  }), Rr(() => {
    t.disconnect();
  });
}
function Pa(e, t, r = t) {
  var n = /* @__PURE__ */ new WeakSet(), i = !0;
  as(e, "change", (s) => {
    var f = s ? "[selected]" : ":checked", l;
    if (e.multiple)
      l = [].map.call(e.querySelectorAll(f), bt);
    else {
      var u = e.querySelector(f) ?? // will fall back to first non-disabled option if no option is selected
      e.querySelector("option:not([disabled])");
      l = u && bt(u);
    }
    r(l), e.__value = l, m !== null && n.add(m);
  }), Nr(() => {
    var s = t();
    if (e === document.activeElement) {
      var f = (
        /** @type {Batch} */
        m
      );
      if (n.has(f))
        return;
    }
    if ($t(e, s, i), i && s === void 0) {
      var l = e.querySelector(":checked");
      l !== null && (s = bt(l), r(s));
    }
    e.__value = s, i = !1;
  }), Gn(e);
}
function bt(e) {
  return "__value" in e ? e.__value : e.value;
}
const ct = Symbol("class"), ht = Symbol("style"), Yn = Symbol("is custom element"), $n = Symbol("is html"), Bs = Xt ? "input" : "INPUT", qs = Xt ? "option" : "OPTION", Hs = Xt ? "select" : "SELECT", Vs = Xt ? "progress" : "PROGRESS";
function Ra(e, t) {
  var r = tr(e);
  r.value === (r.value = // treat null and undefined the same for the initial value
  t ?? void 0) || // @ts-expect-error
  // `progress` elements always need their value set when it's `0`
  e.value === t && (t !== 0 || e.nodeName !== Vs) || (e.value = t ?? "");
}
function Na(e, t) {
  var r = tr(e);
  r.checked !== (r.checked = // treat null and undefined the same for the initial value
  t ?? void 0) && (e.checked = t);
}
function Us(e, t) {
  t ? e.hasAttribute("selected") || e.setAttribute("selected", "") : e.removeAttribute("selected");
}
function lr(e, t, r, n) {
  var i = tr(e);
  i[t] !== (i[t] = r) && (t === "loading" && (e[pi] = r), r == null ? e.removeAttribute(t) : typeof r != "string" && zn(e).includes(t) ? e[t] = r : e.setAttribute(t, r));
}
function Gs(e, t, r, n, i = !1, s = !1) {
  var f = tr(e), l = f[Yn], u = !f[$n], o = t || {}, v = e.nodeName === qs;
  for (var d in t)
    d in r || (r[d] = null);
  r.class ? r.class = Ls(r.class) : r[ct] && (r.class = null), r[ht] && (r.style ?? (r.style = null));
  var c = zn(e);
  if (e.nodeName === Bs && "type" in r && ("value" in r || "__value" in r)) {
    var h = r.type;
    (h !== o.type || h === void 0 && e.hasAttribute("type")) && (o.type = h, lr(e, "type", h));
  }
  for (const b in r) {
    let O = r[b];
    if (v && b === "value" && O == null) {
      e.value = e.__value = "", o[b] = O;
      continue;
    }
    if (b === "class") {
      var _ = e.namespaceURI === "http://www.w3.org/1999/xhtml";
      Ds(e, _, O, n, t?.[ct], r[ct]), o[b] = O, o[ct] = r[ct];
      continue;
    }
    if (b === "style") {
      xs(e, O, t?.[ht], r[ht]), o[b] = O, o[ht] = r[ht];
      continue;
    }
    var p = o[b];
    if (!(O === p && !(O === void 0 && e.hasAttribute(b)))) {
      o[b] = O;
      var P = b[0] + b[1];
      if (P !== "$$")
        if (P === "on") {
          const F = {}, Ue = "$$" + b;
          let x = b.slice(2);
          var A = As(x);
          if (ks(x) && (x = x.slice(0, -7), F.capture = !0), !A && p) {
            if (O != null) continue;
            e.removeEventListener(x, o[Ue], F), o[Ue] = null;
          }
          if (A)
            ps(x, e, O), ws([x]);
          else if (O != null) {
            let Kn = function(Wn) {
              o[b].call(this, Wn);
            };
            o[Ue] = Hn(x, e, Kn, F);
          }
        } else if (b === "style")
          lr(e, b, O);
        else if (b === "autofocus")
          is(
            /** @type {HTMLElement} */
            e,
            !!O
          );
        else if (!l && (b === "__value" || b === "value" && O != null))
          e.value = e.__value = O;
        else if (b === "selected" && v)
          Us(
            /** @type {HTMLOptionElement} */
            e,
            O
          );
        else {
          var T = b;
          u || (T = Os(T));
          var me = T === "defaultValue" || T === "defaultChecked";
          if (O == null && !l && !me)
            if (f[b] = null, T === "value" || T === "checked") {
              let F = (
                /** @type {HTMLInputElement} */
                e
              );
              const Ue = t === void 0;
              if (T === "value") {
                let x = F.defaultValue;
                F.removeAttribute(T), F.defaultValue = x, F.value = F.__value = Ue ? x : null;
              } else {
                let x = F.defaultChecked;
                F.removeAttribute(T), F.defaultChecked = x, F.checked = Ue ? x : !1;
              }
            } else
              e.removeAttribute(b);
          else me || c.includes(T) && (l || typeof O != "string") ? (e[T] = O, T in f && (f[T] = C)) : typeof O != "function" && lr(e, T, O);
        }
    }
  }
  return o;
}
function Ys(e, t, r = [], n = [], i = [], s, f = !1, l = !1) {
  cn(i, r, n, (u) => {
    var o = void 0, v = {}, d = e.nodeName === Hs, c = !1;
    if (Tn(() => {
      var _ = t(...u.map(z)), p = Gs(
        e,
        o,
        _,
        s,
        f,
        l
      );
      c && d && "value" in _ && $t(
        /** @type {HTMLSelectElement} */
        e,
        _.value
      );
      for (let A of Object.getOwnPropertySymbols(v))
        _[A] || j(v[A]);
      for (let A of Object.getOwnPropertySymbols(_)) {
        var P = _[A];
        A.description === si && (!o || P !== o[A]) && (v[A] && j(v[A]), v[A] = ne(() => Is(e, () => P))), p[A] = P;
      }
      o = p;
    }), d) {
      var h = (
        /** @type {HTMLSelectElement} */
        e
      );
      Nr(() => {
        $t(
          h,
          /** @type {Record<string | symbol, any>} */
          o.value,
          !0
        ), Gn(h);
      });
    }
    c = !0;
  });
}
function tr(e) {
  return (
    /** @type {Record<string | symbol, unknown>} **/
    /** @type {any} */
    e[It] ?? (e[It] = {
      [Yn]: e.nodeName.includes("-"),
      [$n]: e.namespaceURI === ii
    })
  );
}
var zr = /* @__PURE__ */ new Map();
function zn(e) {
  var t = e.getAttribute("is") || e.nodeName, r = zr.get(t);
  if (r) return r;
  zr.set(t, r = []);
  for (var n, i = e, s = Element.prototype; s !== i; ) {
    n = ui(i);
    for (var f in n)
      n[f].set && // better safe than sorry, we don't want spread attributes to mess with HTML content
      f !== "innerHTML" && f !== "textContent" && f !== "innerText" && r.push(f);
    i = Xr(i);
  }
  return r;
}
const $s = {
  get(e, t) {
    if (!e.exclude.has(t))
      return e.props[t];
  },
  set(e, t) {
    return !1;
  },
  getOwnPropertyDescriptor(e, t) {
    if (!e.exclude.has(t) && t in e.props)
      return {
        enumerable: !0,
        configurable: !0,
        value: e.props[t]
      };
  },
  has(e, t) {
    return e.exclude.has(t) ? !1 : t in e.props;
  },
  ownKeys(e) {
    return Reflect.ownKeys(e.props).filter((t) => !e.exclude.has(t));
  }
};
// @__NO_SIDE_EFFECTS__
function zs(e, t, r) {
  return new Proxy(
    { props: e, exclude: t },
    $s
  );
}
function Kr(e, t, r, n) {
  var i = !0, s = (r & ei) !== 0, f = (r & ti) !== 0, l = (
    /** @type {V} */
    n
  ), u = !0, o = (
    /** @type {Derived<V> | undefined} */
    void 0
  ), v = () => f && i ? (o ?? (o = /* @__PURE__ */ mt(
    /** @type {() => V} */
    n
  )), z(o)) : (u && (u = !1, l = f ? Bn(
    /** @type {() => V} */
    n
  ) : (
    /** @type {V} */
    n
  )), l);
  let d;
  if (s) {
    var c = Ze in e || _i in e;
    d = Ke(e, t)?.set ?? (c && t in e ? (b) => e[t] = b : void 0);
  }
  var h, _ = !1;
  s ? [h, _] = Li(() => (
    /** @type {V} */
    e[t]
  )) : h = /** @type {V} */
  e[t], h === void 0 && n !== void 0 && (h = v(), d && (Ei(), d(h)));
  var p;
  if (p = () => {
    var b = (
      /** @type {V} */
      e[t]
    );
    return b === void 0 ? v() : (u = !0, b);
  }, (r & Qn) === 0)
    return p;
  if (d) {
    var P = e.$$legacy;
    return (
      /** @type {() => V} */
      (function(b, O) {
        return arguments.length > 0 ? ((!O || P || _) && d(O ? p() : b), b) : p();
      })
    );
  }
  var A = !1, T = ((r & Xn) !== 0 ? mt : Yi)(() => (A = !1, p()));
  s && z(T);
  var me = (
    /** @type {Effect} */
    E
  );
  return (
    /** @type {() => V} */
    (function(b, O) {
      if (arguments.length > 0) {
        const F = O ? z(T) : s ? ze(b) : b;
        return ke(T, F), A = !0, l !== void 0 && (l = F), b;
      }
      return be && A || (me.f & fe) !== 0 ? T.v : z(T);
    })
  );
}
class Je extends Error {
  constructor(t) {
    super(t.message || t.code || "ApiError"), this.code = t.code || "unknown", this.shortCode = t.short_code || t.code || "unknown", this.summary = t.summary || "", this.logTail = Array.isArray(t.log_tail) ? t.log_tail : [], this.status = t.status || 0;
  }
}
async function rr(e, t) {
  let r;
  try {
    r = await fetch(e, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(t ?? {})
    });
  } catch (i) {
    throw new Je({
      code: "network_error",
      short_code: "NET",
      message: i?.message || "Network error",
      status: 0
    });
  }
  let n;
  try {
    n = await r.json();
  } catch {
    throw new Je({
      code: "http_error",
      short_code: "HTTP",
      message: `HTTP ${r.status}`,
      status: r.status
    });
  }
  if (!n.ok) {
    const i = n.error || { code: "unknown", message: "Unknown error" };
    throw new Je({ ...i, status: r.status });
  }
  return n.data;
}
function Ks(e) {
  return !!e && typeof e == "object" && e.async === !0;
}
async function Ca(e, t, r = {}) {
  if (!Ks(t)) return t;
  const n = r.intervalMs ?? 800;
  for (; ; ) {
    await new Promise((f) => setTimeout(f, n));
    let i;
    try {
      i = await rr("/api/job-progress", { job_workspace: e });
    } catch {
      continue;
    }
    r.onProgress?.(i);
    const s = i.job;
    if (s) {
      if (s.state === "succeeded") {
        const f = s.result;
        if (f && f.ok === !1)
          throw new Je(f.error || { code: "run_failed", message: "Run failed" });
        return f?.data ?? {};
      }
      if (s.state === "failed")
        throw new Je({ code: "run_failed", message: s.error || "Run failed" });
      if (s.state === "cancelled")
        throw new Je({ code: "cancelled", message: "Run was cancelled." });
    }
  }
}
function Ws() {
  const e = window;
  return !!(e.pywebview && e.pywebview.api && e.pywebview.api.pick_file);
}
async function Ia(e) {
  if (Ws())
    try {
      const r = await window.pywebview.api.pick_file(e ?? null);
      if (r && (r.path || r.cancelled)) return r;
    } catch (t) {
      return { ok: !1, error: t?.message || String(t) };
    }
  try {
    const t = await rr("/api/pick-file", {
      filters: e ?? null
    });
    return t?.cancelled ? { ok: !0, cancelled: !0 } : { ok: !0, path: t?.path || "" };
  } catch (t) {
    return { ok: !1, error: t?.message || String(t) };
  }
}
async function Zs(e) {
  const t = window.pywebview?.api;
  if (!t?.pick_file) return { ok: !1, unavailable: !0 };
  try {
    return await t.pick_file(e || null) || { ok: !1, error: "empty_response" };
  } catch (r) {
    return { ok: !1, error: r?.message || String(r) };
  }
}
async function Js(e) {
  const t = window.pywebview?.api;
  if (typeof t?.pick_files != "function") return { ok: !1, unavailable: !0 };
  try {
    return await t.pick_files(e || null) || { ok: !1, error: "empty_response" };
  } catch (r) {
    return { ok: !1, error: r?.message || String(r) };
  }
}
async function Xs(e) {
  try {
    return { ok: !0, ...await rr("/api/pick-file", { filters: e }) };
  } catch (t) {
    return { ok: !1, error: t?.message || String(t) };
  }
}
async function Qs(e) {
  try {
    return { ok: !0, ...await rr("/api/pick-files", { filters: e }) };
  } catch (t) {
    return { ok: !1, error: t?.message || String(t) };
  }
}
function ea(e) {
  return !e || e.unavailable === !0 ? !1 : e.ok === !0 && (!!e.path || e.cancelled === !0);
}
function ta(e) {
  return !e || e.unavailable === !0 ? !1 : e.ok === !0 && Array.isArray(e.paths) && e.paths.length > 0 ? !0 : e.ok === !0 && e.cancelled === !0;
}
async function Ma(e = {}) {
  const { filters: t = null, fallbackInput: r = null } = e, n = await Zs(t);
  if (ea(n)) return n;
  const i = await Xs(t);
  return i.ok ? i : r ? (r.click(), { ok: !0, browser_fallback: !0 }) : i.ok === !1 ? i : n;
}
async function La(e = {}) {
  const { filters: t = null, fallbackInput: r = null } = e, n = await Js(t);
  if (ta(n)) return n;
  const i = await Qs(t);
  return i.ok ? i : r ? (r.click(), { ok: !0, browser_fallback: !0 }) : i.ok === !1 ? i : n;
}
var ra = /* @__PURE__ */ new Set([
  "$$slots",
  "$$events",
  "$$legacy",
  "variant",
  "class",
  "children"
]), na = /* @__PURE__ */ ms("<button><!></button>");
function Fa(e, t) {
  nn(t, !0);
  let r = Kr(t, "variant", 3, ""), n = Kr(t, "class", 3, ""), i = /* @__PURE__ */ zs(t, ra);
  const s = /* @__PURE__ */ Gi(() => ["btn", r(), n()].filter(Boolean).join(" "));
  var f = na();
  Ys(f, () => ({ type: "button", class: z(s), ...i }));
  var l = ts(f);
  Cs(l, () => t.children ?? Qr), Es(e, f), sn();
}
export {
  m as $,
  Na as A,
  Fa as B,
  Je as C,
  Aa as D,
  Ta as E,
  Ra as F,
  ma as G,
  La as H,
  Ma as I,
  xs as J,
  Gn as K,
  $t as L,
  Qr as M,
  Ys as N,
  Cs as O,
  Ls as P,
  zs as Q,
  Ca as R,
  Nr as S,
  Bn as T,
  Ia as U,
  V,
  cs as W,
  E as X,
  Fr as Y,
  Ze as Z,
  as as _,
  Es as a,
  ba as a0,
  Us as a1,
  ft as a2,
  Cr as a3,
  Ut as a4,
  ne as a5,
  da as a6,
  rs as a7,
  fa as a8,
  Yi as a9,
  aa,
  Pt as ab,
  sa as ac,
  ua as ad,
  va as ae,
  Jr as af,
  fi as ag,
  ca as ah,
  fe as ai,
  Hr as aj,
  yt as ak,
  Q as al,
  Pe as am,
  ce as an,
  la as ao,
  wa as ap,
  Cn as aq,
  j as ar,
  Qt as as,
  sn as b,
  rr as c,
  ws as d,
  ke as e,
  _a as f,
  z as g,
  ts as h,
  Oa as i,
  Sa as j,
  ka as k,
  pa as l,
  ps as m,
  ms as n,
  Ea as o,
  nn as p,
  Ds as q,
  lr as r,
  Ee as s,
  ya as t,
  Gi as u,
  oa as v,
  Kr as w,
  ze as x,
  ga as y,
  Pa as z
};
//# sourceMappingURL=Button-b7UlGxK-.js.map
