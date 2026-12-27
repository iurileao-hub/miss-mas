// Glass, clear or golden, and the metal cap. The same for an ornament on the tree and for one up close.
import {
  BackSide,
  BoxGeometry,
  Color,
  CylinderGeometry,
  DirectionalLight,
  FrontSide,
  Group,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PMREMGenerator,
  Scene,
  ShaderMaterial,
  SphereGeometry,
  TorusGeometry,
} from "../vendor/three-0.188.0.js";

const VERTEX = `
varying vec3 n, v;
void main() {
  vec4 at = modelViewMatrix * vec4(position, 1.0);
  n = normalize(normalMatrix * normal); v = normalize(-at.xyz);
  gl_Position = projectionMatrix * at;
}`;
const FRAGMENT = `
varying vec3 n, v; uniform vec3 middle, rim, alpha; uniform float shine;
float spot(vec3 m, vec3 from, float tight) { return pow(max(dot(m, normalize(normalize(from) + v)), 0.0), tight); }
void main() {
  vec3 m = normalize(n) * (gl_FrontFacing ? 1.0 : -1.0);
  float edge = pow(1.0 - abs(dot(m, v)), alpha.z);
  // A window reflected as a long curve near the edge, where it never covers what is inside, and a fainter one across.
  float out_ = length(m.xy), turn = atan(m.y, m.x);
  float light = smoothstep(0.075, 0.02, abs(out_ - 0.80)) * smoothstep(0.62, 0.30, abs(turn - 2.25)) * 0.85;
  light += smoothstep(0.05, 0.0, abs(out_ - 0.86)) * smoothstep(0.55, 0.1, abs(turn + 0.75)) * 0.30;
  light += spot(m, vec3(-0.5, 1.2, 0.3), 14.0) * 0.06;
  // The small lights of the tree, on the glass.
  float lamps = spot(m, vec3(1.0, 0.42, -0.55), 900.0) + spot(m, vec3(0.9, -0.25, -0.65), 1400.0) + spot(m, vec3(-1.0, -0.5, -0.45), 1100.0) + spot(m, vec3(0.35, -1.0, -0.5), 1600.0) + spot(m, vec3(-0.95, 0.12, -0.6), 1700.0);
  light *= shine; lamps = min(lamps, 1.0) * shine;
  gl_FragColor = vec4(mix(middle, rim, edge) + light + vec3(1.0, 0.66, 0.32) * lamps, clamp(mix(alpha.x, alpha.y, edge) + light + lamps, 0.0, 1.0));
  #include <colorspace_fragment>
}`;

const KINDS = {
  clear: { back: [0x0d1a38, 0x24406f, [0.8, 0.92, 1.4]], front: [0xbfd4f2, 0xdce9fb, [0.0, 0.6, 3.0]] },
  // About 10% opaque in the middle, where the object is, and 80% at the rim: that is what reads as gold.
  gold: { back: [0x6b4309, 0xc98a1c, [0.7, 0.95, 1.2]], front: [0xf0ae2e, 0xf7c052, [0.1, 0.8, 1.7]] },
  frosted: { back: [0x2c456f, 0x5f7fae, [0.6, 0.9, 1.4]], front: [0xdfe9f8, 0xf4f8ff, [0.34, 0.85, 1.6]] },
};
const materials = new Map();

function glass(kind, side) {
  const key = kind + side;
  if (!materials.has(key)) {
    const [middle, rim, alpha] = KINDS[kind][side];
    materials.set(key, new ShaderMaterial({
      vertexShader: VERTEX, fragmentShader: FRAGMENT, transparent: true, depthWrite: false,
      side: side === "back" ? BackSide : FrontSide,
      uniforms: { middle: { value: new Color(middle) }, rim: { value: new Color(rim) }, alpha: { value: alpha }, shine: { value: side === "back" ? 0 : 1 } },
    }));
  }
  return materials.get(key);
}

const sphere = new SphereGeometry(1, 40, 28);
const brass = new MeshStandardMaterial({ color: 0xe0a63c, metalness: 1, roughness: 0.28, emissive: 0x3a2404 });
const lid = new CylinderGeometry(0.17, 0.19, 0.15, 18);
const loop = new TorusGeometry(0.075, 0.02, 8, 20);
const edge = new TorusGeometry(0.19, 0.022, 8, 28);

/** A glass ball of radius one with its cap. What goes inside is drawn between the two halves. */
export function makeBall(kind) {
  const ball = new Group();
  const back = new Mesh(sphere, glass(kind, "back"));
  const front = new Mesh(sphere, glass(kind, "front"));
  back.renderOrder = 1;
  front.renderOrder = 5;
  const cap = new Mesh(lid, brass);
  cap.position.y = 1.04;
  const ring = new Mesh(loop, brass);
  ring.position.y = 1.18;
  const collar = new Mesh(edge, brass);
  collar.position.y = 0.975;
  collar.rotation.x = Math.PI / 2;
  ball.add(back, front, cap, ring, collar);
  return ball;
}

/** A dim room with a few lamps, for metal to have something to reflect. */
export function makeRoom(renderer) {
  const room = new Scene();
  room.background = new Color(0x18243f);
  const lamp = new BoxGeometry(1, 1, 1);
  for (const [x, y, z, size, color, power] of [[-4, 4, 4, 2.2, 0xfff1d8, 9], [4, 2, 3, 1.4, 0xffb765, 6], [0, -4, 1, 5, 0x5f7fb2, 0.8], [3, 1, -4, 2, 0xcfe0ff, 5]]) {
    const mesh = new Mesh(lamp, new MeshBasicMaterial({ color: new Color(color).multiplyScalar(power) }));
    mesh.position.set(x, y, z);
    mesh.scale.setScalar(size);
    room.add(mesh);
  }
  const generator = new PMREMGenerator(renderer);
  const { texture } = generator.fromScene(room, 0.03);
  generator.dispose();
  return texture;
}

/** The light an ornament is seen in up close. The workshop takes its pictures in the same light. */
export function lightUp(scene, renderer) {
  scene.environment = makeRoom(renderer);
  scene.environmentIntensity = 1.0;
  scene.add(new HemisphereLight(0xfff6e8, 0x8c9cc0, 2.2));
  const key = new DirectionalLight(0xfff0d8, 3.0);
  key.position.set(-1.6, 2.4, 3);
  scene.add(key);
}
