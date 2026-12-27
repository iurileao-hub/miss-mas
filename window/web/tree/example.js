// The ornament on the invitation, made by hand: an umbrella that lived in the fridge, a guess about the beach, and the cat.
import {
  BoxGeometry,
  Color,
  ConeGeometry,
  CylinderGeometry,
  DoubleSide,
  Group,
  Mesh,
  MeshStandardMaterial,
  SphereGeometry,
  TorusGeometry,
} from "../vendor/three-0.188.0.js";

const paint = (color, more) => new MeshStandardMaterial({ color: new Color(color), roughness: 0.75, ...more });
const [WHITE, RED, SAND, STEEL, FUR, CREAM, DARK, SEA] = [
  paint(0xd8d5cc, { side: DoubleSide }), paint(0xc4283f, { side: DoubleSide }), paint(0xd9b06c), paint(0xaab4c4, { metalness: 0.6, roughness: 0.35 }),
  paint(0xe08a3c), paint(0xfbead0), paint(0x1c1a24), paint(0x2f7fa8, { roughness: 0.25 }),
];
const MINT = paint(0x6fb8a4, { roughness: 0.4 });

export function makeExample() {
  const all = new Group();
  const add = (parent, geometry, material, x = 0, y = 0, z = 0, size = [1, 1, 1]) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.scale.set(...size);
    parent.add(mesh);
    return mesh;
  };
  const ball = (r) => new SphereGeometry(r, 20, 14);

  // Each of these grows from the ground when its turn comes.
  const ground = () => {
    const [foot, group] = [new Group(), new Group()];
    foot.position.y = -0.45;
    group.position.y = 0.45;
    all.add(foot.add(group));
    return [foot, group];
  };
  const [snow, snowy] = ground();
  add(snowy, new CylinderGeometry(0.66, 0.6, 0.08, 40), WHITE, 0, -0.45);
  const [shore, beach] = ground();
  add(beach, new CylinderGeometry(0.66, 0.6, 0.08, 40), SAND, 0, -0.45);
  add(beach, new CylinderGeometry(0.665, 0.64, 0.05, 40, 1, false, -0.75, 1.5), SEA, 0, -0.432, 0.005);
  for (const [x, z, r] of [[-0.34, 0.1, 0.13], [0.42, -0.12, 0.16], [0.02, -0.3, 0.2]]) add(beach, ball(r), SAND, x, -0.43, z, [1, 0.32, 1]);

  // The fridge, with the door open and the light on.
  const fridge = new Group();
  add(fridge, new BoxGeometry(0.42, 0.7, 0.05), MINT, 0, 0, -0.16);
  for (const x of [-0.19, 0.19]) add(fridge, new BoxGeometry(0.04, 0.7, 0.34), MINT, x, 0, 0);
  for (const y of [-0.33, 0.33]) add(fridge, new BoxGeometry(0.42, 0.04, 0.34), MINT, 0, y, 0);
  add(fridge, new BoxGeometry(0.34, 0.62, 0.01), paint(0xb9d3e6, { emissive: 0xbfe2ff, emissiveIntensity: 0.22 }), 0, 0, -0.13);
  for (const y of [-0.13, 0.08]) add(fridge, new BoxGeometry(0.34, 0.012, 0.28), STEEL, 0, y, 0);
  for (const [x, y, color] of [[-0.09, -0.07, 0x3f8f5a], [0.0, -0.07, 0xe2b23c], [0.09, -0.07, 0x3f8f5a]]) {
    add(fridge, new CylinderGeometry(0.03, 0.034, 0.1, 12), paint(color, { roughness: 0.3 }), x, y, 0.05);
  }
  add(fridge, ball(0.055), RED, -0.06, -0.26, 0.05);
  add(fridge, ball(0.055), paint(0x7fae4e), 0.07, -0.26, 0.03);
  const door = new Group();
  door.position.set(-0.21, 0, 0.17);
  door.rotation.y = -2.35;
  add(door, new BoxGeometry(0.42, 0.7, 0.05), MINT, 0.21, 0, 0.02);
  add(door, new BoxGeometry(0.34, 0.6, 0.02), WHITE, 0.21, 0, -0.012);
  add(door, new BoxGeometry(0.02, 0.2, 0.03), STEEL, 0.37, 0.08, 0.06);
  fridge.add(door);
  fridge.position.set(0.1, -0.06, -0.1);
  fridge.rotation.y = -0.18;
  all.add(fridge);

  // The umbrella, at last where the guess wanted it.
  const umbrella = new Group();
  for (let i = 0; i < 8; i += 1) {
    add(umbrella, new SphereGeometry(0.46, 6, 8, (i * Math.PI) / 4, Math.PI / 4, 0, 1.08), i % 2 ? WHITE : RED, 0, -0.2, 0, [1, 0.82, 1]);
  }
  add(umbrella, new CylinderGeometry(0.013, 0.013, 0.62, 8), STEEL, 0, -0.12, 0);
  add(umbrella, ball(0.024), STEEL, 0, 0.19, 0);
  umbrella.position.set(0.05, 0.48, -0.06);
  umbrella.rotation.set(0.12, 0.2, 0.2);
  all.add(umbrella);

  // The cat, as far from it as the beach allows.
  const cat = new Group();
  add(cat, ball(0.13), FUR, 0, 0, 0, [0.85, 1.12, 0.8]);
  add(cat, ball(0.075), CREAM, 0, -0.03, 0.055, [0.85, 1.15, 0.8]);
  add(cat, ball(0.108), FUR, 0, 0.19, 0.03, [1.08, 0.94, 0.95]);
  add(cat, ball(0.045), CREAM, 0, 0.158, 0.105, [1.15, 0.8, 0.8]);
  add(cat, ball(0.012), RED, 0, 0.175, 0.142);
  for (const side of [-1, 1]) {
    const ear = add(cat, new ConeGeometry(0.04, 0.085, 4), FUR, side * 0.072, 0.29, 0.02);
    ear.rotation.z = -side * 0.55; // Flat, because of the umbrella.
    add(cat, ball(0.031), WHITE, side * 0.042, 0.212, 0.11);
    add(cat, ball(0.017), DARK, side * 0.036, 0.222, 0.134);
    add(cat, ball(0.034), CREAM, side * 0.055, -0.125, 0.09, [1, 0.6, 1.3]);
  }
  const tail = add(cat, new TorusGeometry(0.085, 0.024, 8, 18, 3.6), FUR, 0.13, -0.05, -0.06);
  tail.rotation.set(0, 0.5, -1.2);
  cat.position.set(-0.39, -0.28, 0.24);
  cat.rotation.y = 0.35;
  all.add(cat);

  const star = add(beach, new ConeGeometry(0.055, 0.03, 5), paint(0xe2694f), 0.36, -0.4, 0.3);
  star.rotation.y = 0.4;
  const toy = add(beach, ball(0.07), WHITE, 0.2, -0.35, 0.42);
  add(toy, new SphereGeometry(0.0705, 8, 12, 0, 1.05), RED);
  add(toy, new SphereGeometry(0.0705, 8, 12, 2.1, 1.05), SEA);

  // What is there at each step of the invitation: all of it, the clue, then the guess, and then the truth.
  all.userData.steps = [[shore, fridge, umbrella, cat], [snow, fridge, umbrella], [shore, fridge, umbrella], [shore, fridge, umbrella, cat]];
  return all;
}
