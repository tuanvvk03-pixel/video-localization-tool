// Build entry → ../desktop/static/next/reel.js (router mount/unmount).
import Reel from "../screens/reel/Reel.svelte";
import { screenFromComponent } from "../lib/screen";

const screen = screenFromComponent(Reel);

export const mount = screen.mount;
export const unmount = screen.unmount;
