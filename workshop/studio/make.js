// The only page that runs what the elf wrote. All that leaves it is a file.
import { GLTFExporter, THREE } from "/all.js";

async function make() {
  const { buildScene } = await import("/scene.js");
  if (typeof buildScene !== "function") throw new Error("scene.js does not export buildScene");
  const group = await buildScene(THREE);
  if (!group?.isObject3D) throw new Error("buildScene did not return a THREE.Group");
  const bytes = new Uint8Array(await new GLTFExporter().parseAsync(group, { binary: true, maxTextureSize: 512 }));
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

make().then(
  (glb) => (globalThis.done = { glb }),
  (error) => (globalThis.done = { error: String(error?.message ?? error) }),
);
