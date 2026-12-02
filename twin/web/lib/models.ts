// Real machine models.
// Put a .glb file in public/models and add an entry here, keyed "plant/station".
// The station then renders the model instead of the built-in placeholder machine.
//
//   "fasteners/oven": { url: "/models/baking-oven.glb", scale: 1, rotationY: Math.PI / 2, y: 0 },
//   "moulding/press": { url: "/models/moulding-press.glb" },
//
// Keep each model's origin at floor level, with the product flowing along x.
// Compress before adding:
//   npx @gltf-transform/cli optimize in.glb out.glb --compress draco --texture-compress webp
export interface ModelSlot {
  url: string;
  scale?: number;
  rotationY?: number;
  y?: number;
}

export const MODELS: Record<string, ModelSlot> = {};
