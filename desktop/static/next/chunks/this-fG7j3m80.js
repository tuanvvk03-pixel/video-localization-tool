import { Y as u, T, Z as h, W as o, H as S, _ as Y, $ as b } from "./api-CTiLmKWV.js";
function n(r, s) {
  return r === s || r?.[b] === s;
}
function v(r = {}, s, i, e) {
  var c = (
    /** @type {ComponentContext} */
    u.r
  ), d = (
    /** @type {Effect} */
    S
  );
  return T(() => {
    var f, a;
    return h(() => {
      f = a, a = [], o(() => {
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
//# sourceMappingURL=this-fG7j3m80.js.map
