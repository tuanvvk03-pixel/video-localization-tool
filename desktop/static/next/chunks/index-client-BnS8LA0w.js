import { Y as e, x as f, W as t } from "./api-BMe1lvYX.js";
function c(n) {
  throw new Error("https://svelte.dev/e/lifecycle_outside_component");
}
function u(n) {
  e === null && c(), f(() => {
    const o = t(n);
    if (typeof o == "function") return (
      /** @type {() => void} */
      o
    );
  });
}
function r(n) {
  e === null && c(), u(() => () => t(n));
}
export {
  r as o
};
//# sourceMappingURL=index-client-BnS8LA0w.js.map
