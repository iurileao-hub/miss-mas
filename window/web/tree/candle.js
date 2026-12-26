// A lit candle, for a story that touches something painful. No glass, no scene, no joke.
import { CylinderGeometry, Group, LatheGeometry, Mesh, MeshBasicMaterial, MeshStandardMaterial, TorusGeometry, Vector2 } from "../vendor/three-0.188.0.js";
import { vec } from "./shape.js";
import { makeGlow } from "./trimmings.js";

const brass = new MeshStandardMaterial({ color: 0xc9923a, metalness: 1, roughness: 0.35 });
const wax = new MeshStandardMaterial({ color: 0xf7ecd4, roughness: 0.6, emissive: 0x6b4a1c, emissiveIntensity: 0.6 });

export function makeCandle() {
  const candle = new Group();
  const add = (geometry, material, y) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.y = y;
    candle.add(mesh);
    return mesh;
  };
  add(new CylinderGeometry(0.62, 0.46, 0.1, 32), brass, -0.86);
  add(new TorusGeometry(0.62, 0.035, 8, 32), brass, -0.81).rotation.x = Math.PI / 2;
  add(new CylinderGeometry(0.2, 0.22, 1.2, 24), wax, -0.22);
  add(new CylinderGeometry(0.014, 0.014, 0.12, 6), new MeshBasicMaterial({ color: 0x2a1a10 }), 0.43);
  const drop = [[0, 0], [0.075, 0.07], [0.09, 0.14], [0.06, 0.27], [0.02, 0.39], [0, 0.44]].map(([x, y]) => new Vector2(x, y));
  add(new LatheGeometry(drop, 16), new MeshBasicMaterial({ color: 0xffe9b0, toneMapped: false }), 0.43);
  const glow = makeGlow([vec(0, 0.63, 0)], [0.9], 0xffa63a, 0.75);
  glow.renderOrder = 6;
  candle.add(glow);
  return { candle, glow };
}
