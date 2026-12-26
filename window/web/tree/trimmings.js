// What the tree wears before anyone tells a story: lights, popcorn and cranberries, plain balls, the star.
// Plain balls are red, silver or blue. A golden ball always means a right guess, so none is golden here.
import {
  AdditiveBlending,
  BufferGeometry,
  Color,
  ConeGeometry,
  CylinderGeometry,
  Float32BufferAttribute,
  Group,
  IcosahedronGeometry,
  InstancedMesh,
  LatheGeometry,
  Matrix4,
  Mesh,
  MeshStandardMaterial,
  Points,
  ShaderMaterial,
  SphereGeometry,
  Vector2,
} from "../vendor/three-0.188.0.js";
import { LIGHTS } from "./fir.js";
import { around, dice, FOOT, PLACES, reach, TIP, vec } from "./shape.js";

const GLOW = `
attribute float size, luck; varying float shine; uniform float time, scale;
void main() {
  vec4 at = modelViewMatrix * vec4(position, 1.0);
  shine = 0.78 + 0.22 * sin(time * (0.7 + luck) + luck * 40.0);
  gl_Position = projectionMatrix * at;
  gl_PointSize = size * scale / -at.z;
}`;
const GLOW_COLOR = `
varying float shine; uniform vec3 color; uniform float halo;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  float a = pow(max(1.0 - d, 0.0), 2.4) * halo + smoothstep(0.13, 0.05, d);
  gl_FragColor = vec4(mix(color, vec3(1.0, 0.96, 0.84), smoothstep(0.3, 0.0, d)) * shine, a * shine);
  #include <colorspace_fragment>
}`;

export function makeGlow(points, sizes, color, halo = 0.5) {
  const { roll } = dice(8);
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(points.flatMap((p) => [p.x, p.y, p.z]), 3));
  geometry.setAttribute("size", new Float32BufferAttribute(sizes, 1));
  geometry.setAttribute("luck", new Float32BufferAttribute(points.map(() => roll()), 1));
  const uniforms = { time: { value: 0 }, scale: { value: 1 }, color: { value: new Color(color) }, halo: { value: halo } };
  const material = new ShaderMaterial({ vertexShader: GLOW, fragmentShader: GLOW_COLOR, uniforms, transparent: true, depthWrite: false, blending: AdditiveBlending });
  const glow = new Points(geometry, material);
  glow.frustumCulled = false;
  return glow;
}

function beads() {
  const popcorn = [];
  const cranberries = [];
  const { between } = dice(31);
  // One long string that goes around and up, hanging a little between the branches that hold it.
  const turns = 5.4;
  let angle = 0;
  let count = 0;
  while (angle < turns * Math.PI * 2) {
    const part = angle / (turns * Math.PI * 2);
    const y = 0.98 + 3.05 * part ** 0.9;
    const radius = reach(y) + 0.035;
    const sag = 0.11 * Math.abs(Math.sin(angle * 2.5)) ** 0.8 * Math.min(1, radius);
    const at = around(angle, radius, y - sag + 0.05);
    (count % 3 === 2 ? cranberries : popcorn).push({ at, size: count % 3 === 2 ? between(0.029, 0.034) : between(0.029, 0.039) });
    angle += 0.069 / Math.max(radius, 0.12);
    count += 1;
  }
  return { popcorn, cranberries };
}

function scatter(geometry, material, items) {
  const mesh = new InstancedMesh(geometry, material, items.length);
  const matrix = new Matrix4();
  items.forEach(({ at, size, color }, i) => {
    mesh.setMatrixAt(i, matrix.makeScale(size, size, size).setPosition(at));
    if (color) mesh.setColorAt(i, color);
  });
  return mesh;
}

function plainBalls() {
  const { between, roll } = dice(47);
  const colors = [0xa3142c, 0xa3142c, 0xb9c3d2, 0x234f86].map((c) => new Color(c));
  const found = [];
  for (let i = 0; i < 900 && found.length < 58; i += 1) {
    const y = FOOT + 0.12 + 3.3 * (1 - Math.sqrt(1 - roll() * 0.96));
    const at = around(between(-Math.PI, Math.PI), reach(y) * between(0.93, 1.02), y - 0.06);
    const free = PLACES.slice(0, 14).every((place) => place.at.distanceTo(at) > 0.47) && found.every((ball) => ball.at.distanceTo(at) > 0.36);
    if (free) found.push({ at, size: between(0.082, 0.112), color: colors[found.length % colors.length] });
  }
  return found;
}

function star() {
  const points = [];
  const corner = (i, r) => vec(Math.sin((i * Math.PI) / 5) * r, Math.cos((i * Math.PI) / 5) * r, 0);
  for (let i = 0; i < 10; i += 1) {
    const [a, b] = [corner(i, i % 2 ? 0.12 : 0.29), corner(i + 1, i % 2 ? 0.29 : 0.12)];
    points.push(...vec(0, 0, 0.085), ...b, ...a, ...vec(0, 0, -0.085), ...a, ...b);
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(points, 3));
  geometry.computeVertexNormals();
  const material = new MeshStandardMaterial({ color: 0xf2b84b, metalness: 0.55, roughness: 0.32, emissive: 0x8a5208, emissiveIntensity: 0.75 });
  const mesh = new Mesh(geometry, material);
  mesh.position.y = TIP + 0.16;
  return mesh;
}

export function makeTrimmings() {
  const group = new Group();
  const { popcorn, cranberries } = beads();
  const kernel = new IcosahedronGeometry(1, 0);
  const { roll } = dice(2);
  const bumps = kernel.getAttribute("position");
  for (let i = 0; i < bumps.count; i += 1) {
    const grow = 0.8 + 0.4 * Math.abs(Math.sin(bumps.getX(i) * 5 + bumps.getY(i) * 7 + bumps.getZ(i) * 3));
    bumps.setXYZ(i, bumps.getX(i) * grow, bumps.getY(i) * grow, bumps.getZ(i) * grow);
  }
  kernel.computeVertexNormals();
  group.add(scatter(kernel, new MeshStandardMaterial({ color: 0xf6ecd6, roughness: 0.95, emissive: 0x3a2a14 }), popcorn));
  group.add(scatter(new SphereGeometry(1, 7, 5), new MeshStandardMaterial({ color: 0xc0142c, roughness: 0.28, emissive: 0x2c0206 }), cranberries));

  const balls = plainBalls();
  group.add(scatter(new SphereGeometry(1, 18, 12), new MeshStandardMaterial({ metalness: 0.82, roughness: 0.24 }), balls));
  const caps = balls.map(({ at, size }) => ({ at: at.clone().add(vec(0, size * 1.06, 0)), size: size * 0.26 }));
  group.add(scatter(new CylinderGeometry(1, 1.1, 1.2, 8), new MeshStandardMaterial({ color: 0xc9ced6, metalness: 1, roughness: 0.35 }), caps));

  const trunk = new Mesh(new CylinderGeometry(0.07, 0.19, 3.2, 12), new MeshStandardMaterial({ color: 0x4a2d1c, roughness: 1 }));
  trunk.position.y = 1.5;
  group.add(trunk);
  const inner = new Mesh(new ConeGeometry(0.62, 3.5, 14), new MeshStandardMaterial({ color: 0x06140e, roughness: 1 }));
  inner.position.y = 2.42;
  group.add(inner);
  group.add(star());

  const small = makeGlow(LIGHTS, LIGHTS.map(() => 0.46 + 0.3 * roll()), 0xffa63a, 0.62);
  const halo = makeGlow([vec(0, TIP + 0.16, 0)], [2.6], 0xffa63a, 0.42);
  group.add(small, halo);
  return { group, glows: [small, halo] };
}

/** The mound of snow the tree stands on. It does not turn with the tree. */
export function makeMound() {
  const profile = Array.from({ length: 13 }, (_, i) => new Vector2((0.98 * i) / 12, 0.17 * Math.cos(((i / 12) * Math.PI) / 2) ** 1.3 - 0.02));
  return new Mesh(new LatheGeometry(profile.reverse(), 48), new MeshStandardMaterial({ color: 0x7f93b8, roughness: 1, envMapIntensity: 0.4 }));
}
