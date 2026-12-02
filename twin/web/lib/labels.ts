// Labels are plain DOM elements laid over the canvas. The scene projects each
// anchor point every frame and moves its element (see LabelProjector in Scene.tsx).
export type Anchor = [number, number, number];

export const labels = new Map<string, { el: HTMLElement; pos: Anchor }>();

export function bindLabel(key: string, pos: Anchor) {
  return (el: HTMLElement | null) => {
    if (el) labels.set(key, { el, pos });
    else labels.delete(key);
  };
}
