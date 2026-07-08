import { a2 as M, a3 as G, g as O, a4 as q, $ as J, a5 as R, a6 as K, a7 as P, a8 as V, a9 as Q, aa as W, ab as L, ac as Z, ad as j, ae as y, af as ee, ag as H, ah as w, ai as ne, aj as U, ak as X, al as N, am as re, an as fe, ao as ae, ap as ie, aq as le, ar as ue, as as oe, D as se, E as ve } from "./Button-b7UlGxK-.js";
function ge(e, r) {
  return r;
}
function ce(e, r, i) {
  for (var o = [], d = r.length, l, u = r.length, t = 0; t < d; t++) {
    let _ = r[t];
    X(
      _,
      () => {
        if (l) {
          if (l.pending.delete(_), l.done.add(_), l.pending.size === 0) {
            var v = (
              /** @type {Set<EachOutroGroup>} */
              e.outrogroups
            );
            z(e, H(l.done)), v.delete(l), v.size === 0 && (e.outrogroups = null);
          }
        } else
          u -= 1;
      },
      !1
    );
  }
  if (u === 0) {
    var a = o.length === 0 && i !== null;
    if (a) {
      var p = (
        /** @type {Element} */
        i
      ), f = (
        /** @type {Element} */
        p.parentNode
      );
      ie(f), f.append(p), e.items.clear();
    }
    z(e, r, !a);
  } else
    l = {
      pending: new Set(r),
      done: /* @__PURE__ */ new Set()
    }, (e.outrogroups ?? (e.outrogroups = /* @__PURE__ */ new Set())).add(l);
}
function z(e, r, i = !0) {
  var o;
  if (e.pending.size > 0) {
    o = /* @__PURE__ */ new Set();
    for (const u of e.pending.values())
      for (const t of u)
        o.add(
          /** @type {EachItem} */
          e.items.get(t).e
        );
  }
  for (var d = 0; d < r.length; d++) {
    var l = r[d];
    if (o?.has(l)) {
      l.f |= w;
      const u = document.createDocumentFragment();
      le(l, u);
    } else
      ue(r[d], i);
  }
}
var B;
function he(e, r, i, o, d, l = null) {
  var u = e, t = /* @__PURE__ */ new Map(), a = (r & V) !== 0;
  if (a) {
    var p = (
      /** @type {Element} */
      e
    );
    u = p.appendChild(M());
  }
  var f = null, _ = Q(() => {
    var c = i();
    return (
      /** @type {V[]} */
      ee(c) ? c : c == null ? [] : H(c)
    );
  }), v, E = /* @__PURE__ */ new Map(), C = !0;
  function I(c) {
    (A.effect.f & ne) === 0 && (A.pending.delete(c), A.fallback = f, de(A, v, u, r, o), f !== null && (v.length === 0 ? (f.f & w) === 0 ? U(f) : (f.f ^= w, D(f, null, u)) : X(f, () => {
      f = null;
    })));
  }
  function n(c) {
    A.pending.delete(c);
  }
  var s = G(() => {
    v = /** @type {V[]} */
    O(_);
    for (var c = v.length, h = /* @__PURE__ */ new Set(), S = (
      /** @type {Batch} */
      J
    ), x = P(), m = 0; m < c; m += 1) {
      var k = v[m], b = o(k, m), g = C ? null : t.get(b);
      g ? (g.v && q(g.v, k), g.i && q(g.i, m), x && S.unskip_effect(g.e)) : (g = te(
        t,
        C ? u : B ?? (B = M()),
        k,
        b,
        m,
        d,
        r,
        i
      ), C || (g.e.f |= w), t.set(b, g)), h.add(b);
    }
    if (c === 0 && l && !f && (C ? f = R(() => l(u)) : (f = R(() => l(B ?? (B = M()))), f.f |= w)), c > h.size && K(), !C)
      if (E.set(S, h), x) {
        for (const [Y, $] of t)
          h.has(Y) || S.skip_effect($.e);
        S.oncommit(I), S.ondiscard(n);
      } else
        I(S);
    O(_);
  }), A = { effect: s, items: t, pending: E, outrogroups: null, fallback: f };
  C = !1;
}
function F(e) {
  for (; e !== null && (e.f & fe) === 0; )
    e = e.next;
  return e;
}
function de(e, r, i, o, d) {
  var l = (o & ae) !== 0, u = r.length, t = e.items, a = F(e.effect.first), p, f = null, _, v = [], E = [], C, I, n, s;
  if (l)
    for (s = 0; s < u; s += 1)
      C = r[s], I = d(C, s), n = /** @type {EachItem} */
      t.get(I).e, (n.f & w) === 0 && (n.nodes?.a?.measure(), (_ ?? (_ = /* @__PURE__ */ new Set())).add(n));
  for (s = 0; s < u; s += 1) {
    if (C = r[s], I = d(C, s), n = /** @type {EachItem} */
    t.get(I).e, e.outrogroups !== null)
      for (const g of e.outrogroups)
        g.pending.delete(n), g.done.delete(n);
    if ((n.f & N) !== 0 && (U(n), l && (n.nodes?.a?.unfix(), (_ ?? (_ = /* @__PURE__ */ new Set())).delete(n))), (n.f & w) !== 0)
      if (n.f ^= w, n === a)
        D(n, null, i);
      else {
        var A = f ? f.next : a;
        n === e.effect.last && (e.effect.last = n.prev), n.prev && (n.prev.next = n.next), n.next && (n.next.prev = n.prev), T(e, f, n), T(e, n, A), D(n, A, i), f = n, v = [], E = [], a = F(f.next);
        continue;
      }
    if (n !== a) {
      if (p !== void 0 && p.has(n)) {
        if (v.length < E.length) {
          var c = E[0], h;
          f = c.prev;
          var S = v[0], x = v[v.length - 1];
          for (h = 0; h < v.length; h += 1)
            D(v[h], c, i);
          for (h = 0; h < E.length; h += 1)
            p.delete(E[h]);
          T(e, S.prev, x.next), T(e, f, S), T(e, x, c), a = c, f = x, s -= 1, v = [], E = [];
        } else
          p.delete(n), D(n, a, i), T(e, n.prev, n.next), T(e, n, f === null ? e.effect.first : f.next), T(e, f, n), f = n;
        continue;
      }
      for (v = [], E = []; a !== null && a !== n; )
        (p ?? (p = /* @__PURE__ */ new Set())).add(a), E.push(a), a = F(a.next);
      if (a === null)
        continue;
    }
    (n.f & w) === 0 && v.push(n), f = n, a = F(n.next);
  }
  if (e.outrogroups !== null) {
    for (const g of e.outrogroups)
      g.pending.size === 0 && (z(e, H(g.done)), e.outrogroups?.delete(g));
    e.outrogroups.size === 0 && (e.outrogroups = null);
  }
  if (a !== null || p !== void 0) {
    var m = [];
    if (p !== void 0)
      for (n of p)
        (n.f & N) === 0 && m.push(n);
    for (; a !== null; )
      (a.f & N) === 0 && a !== e.fallback && m.push(a), a = F(a.next);
    var k = m.length;
    if (k > 0) {
      var b = (o & V) !== 0 && u === 0 ? i : null;
      if (l) {
        for (s = 0; s < k; s += 1)
          m[s].nodes?.a?.measure();
        for (s = 0; s < k; s += 1)
          m[s].nodes?.a?.fix();
      }
      ce(e, m, b);
    }
  }
  l && re(() => {
    if (_ !== void 0)
      for (n of _)
        n.nodes?.a?.apply();
  });
}
function te(e, r, i, o, d, l, u, t) {
  var a = (u & Z) !== 0 ? (u & j) === 0 ? y(i, !1, !1) : L(i) : null, p = (u & W) !== 0 ? L(d) : null;
  return {
    v: a,
    i: p,
    e: R(() => (l(r, a ?? i, p ?? d, t), () => {
      e.delete(o);
    }))
  };
}
function D(e, r, i) {
  if (e.nodes)
    for (var o = e.nodes.start, d = e.nodes.end, l = r && (r.f & w) === 0 ? (
      /** @type {EffectNodes} */
      r.nodes.start
    ) : i; o !== null; ) {
      var u = (
        /** @type {TemplateNode} */
        oe(o)
      );
      if (l.before(o), o === d)
        return;
      o = u;
    }
}
function T(e, r, i) {
  r === null ? e.effect.first = i : r.next = i, i === null ? e.effect.last = r : i.prev = r;
}
function me(e) {
  let r = null;
  return {
    mount(i, o) {
      i.replaceChildren(), r = se(e, { target: i, props: { ctx: o } });
    },
    unmount() {
      r && (ve(r), r = null);
    }
  };
}
export {
  he as e,
  ge as i,
  me as s
};
//# sourceMappingURL=screen-DJvJ_Ac1.js.map
