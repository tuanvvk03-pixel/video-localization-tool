import { H as n, I as d } from "./api-BzdV0qxR.js";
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
//# sourceMappingURL=css-C5vgOrA3.js.map
