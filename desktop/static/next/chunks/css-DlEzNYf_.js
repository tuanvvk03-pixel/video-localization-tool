import { G as n, H as d } from "./api-BMe1lvYX.js";
function s(r, t) {
  n(() => {
    var e = r.getRootNode(), a = (
      /** @type {ShadowRoot} */
      e.host ? (
        /** @type {ShadowRoot} */
        e
      ) : (
        /** @type {Document} */
        e.head ?? /** @type {Document} */
        e.ownerDocument.head
      )
    );
    if (!a.querySelector("#" + t.hash)) {
      const o = d("style");
      o.id = t.hash, o.textContent = t.code, a.appendChild(o);
    }
  });
}
export {
  s as a
};
//# sourceMappingURL=css-DlEzNYf_.js.map
