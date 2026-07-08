import { V as u, S, W as T, T as h, X as o, Y, Z as b } from "./Button-b7UlGxK-.js";
function n(r, s) {
  return r === s || r?.[b] === s;
}
function v(r = {}, s, i, e) {
  var c = (
    /** @type {ComponentContext} */
    u.r
  ), d = (
    /** @type {Effect} */
    o
  );
  return S(() => {
    var f, a;
    return T(() => {
      f = a, a = [], h(() => {
        n(i(...a), r) || (s(r, ...a), f && n(i(...f), r) && s(null, ...f));
      });
    }), () => {
      let t = d;
      for (; t !== c && t.parent !== null && t.parent.f & Y; )
        t = t.parent;
      const p = () => {
        a && n(i(...a), r) && s(null, ...a);
      }, w = t.teardown;
      t.teardown = () => {
        p(), w?.();
      };
    };
  }), r;
}
export {
  v as b
};
//# sourceMappingURL=this-DyyQ88Od.js.map
