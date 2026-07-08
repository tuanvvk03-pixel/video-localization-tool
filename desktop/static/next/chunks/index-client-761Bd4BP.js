import { V as e, y as f, T as t } from "./Button-b7UlGxK-.js";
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
//# sourceMappingURL=index-client-761Bd4BP.js.map
