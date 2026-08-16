// Build entry → ../desktop/static/next/composite.js (router mount/unmount).
import Composite from "../screens/composite/Composite.svelte";
import { screenFromComponent } from "../lib/screen";

const screen = screenFromComponent(Composite);

export const mount = screen.mount;
export const unmount = screen.unmount;
