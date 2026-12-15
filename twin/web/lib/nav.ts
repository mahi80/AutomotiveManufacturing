// Moving between the home screen, a plant's twin and the architecture view, with the browser's
// Back button working too: each move adds a history entry (?plant=steel, ?view=architecture).
import { PLANTS } from "./plants";
import { loadPlant } from "./workspace";
import { useTwin } from "./store";

export function go(to: string) {
  const url = new URL(window.location.href);
  url.search = to === "home" ? "" : to === "arch" ? "?view=architecture" : `?plant=${to}`;
  window.history.pushState({ to }, "", url);
  show(to);
}

export function show(to: string) {
  const s = useTwin.getState();
  if (to === "home") s.setView("home");
  else if (to === "arch") s.setView("arch");
  else if (to in PLANTS) s.openPlant(to);
  else { loadPlant(to).then(() => s.openPlant(to)).catch(() => s.setView("home")); return; }
  window.scrollTo(0, 0);
}

/** Where the current address points: used on load and when the browser's Back or Forward is pressed. */
export function fromUrl(): string {
  const q = new URLSearchParams(window.location.search);
  const plant = q.get("plant");
  if (plant && (plant in PLANTS || /^c[0-9a-f]{10}$/.test(plant))) return plant;
  if (q.get("view") === "architecture") return "arch";
  if (q.get("mode") === "feed") return "fasteners"; // old links to the live feed
  return "home";
}

export const onPop = () => show(fromUrl());
