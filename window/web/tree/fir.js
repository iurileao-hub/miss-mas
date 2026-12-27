// The green part: one sprig, drawn thousands of times, each lit once by the small lights around it.
import {
  BufferAttribute,
  DoubleSide,
  Float32BufferAttribute,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Matrix4,
  Mesh,
  Quaternion,
  ShaderMaterial,
} from "../vendor/three-0.188.0.js";
import { around, dice, FOOT, mix, reach, TIP, vec } from "./shape.js";

const GOLDEN = 2.399963;

/** Where the small lights are. They come first, because the needles need to know. */
export const LIGHTS = (() => {
  const { between } = dice(11);
  return Array.from({ length: 180 }, (_, i) => {
    const y = FOOT + 0.02 + 3.72 * (1 - (1 - (i + 0.5) / 180) ** 0.6);
    return around(i * GOLDEN + between(-0.25, 0.25), reach(y) * between(0.8, 0.99), y + between(-0.06, 0.04));
  });
})();

/** How much of these lights reaches a point. */
export const warmthOf = (lights) => (point) => {
  let sum = 0;
  for (const light of lights) {
    const far = point.distanceToSquared(light);
    if (far < 0.4) sum += (1 - far / 0.4) ** 2 / (1 + far * 38);
  }
  return sum;
};

/** Needles along a stem of length one: a triangle each. */
function sprig() {
  const position = [];
  const tip = [];
  const across = [];
  const { between } = dice(5);
  const needle = (root, direction, length, width) => {
    const side = vec().crossVectors(direction, vec(0, 0, 1)).normalize().multiplyScalar(width);
    const end = root.clone().addScaledVector(direction, length);
    position.push(...root.clone().add(side), ...root.clone().sub(side), ...end);
    tip.push(0, 0, 1);
    const out = vec(direction.x, direction.y, 0.15).normalize();
    for (let i = 0; i < 3; i += 1) across.push(...out);
  };
  for (let i = 0; i < 21; i += 1) {
    const along = 0.03 + (0.94 * i) / 21;
    const angle = i * GOLDEN;
    const lean = mix(0.82, 0.42, along);
    // Flatter than round, as on a real fir.
    const direction = vec(Math.cos(angle) * Math.sin(lean), Math.sin(angle) * Math.sin(lean) * 0.62 + 0.08, Math.cos(lean));
    needle(vec(0, 0, along), direction.normalize(), mix(0.36, 0.17, along) * between(0.85, 1.15), 0.0195);
  }
  needle(vec(0, 0, 0), vec(0.02, 0, 1).normalize(), 1.06, 0.017);
  needle(vec(0, 0, 0), vec(0, 0.02, 1).normalize(), 1.04, 0.017);
  return { position, tip, across };
}

/** Collects sprigs: where each one is, how it is turned, and how it is lit. */
export function planter(warmth) {
  const [place, turn, look] = [[], [], []];
  const { roll } = dice(24);
  const matrix = new Matrix4();
  const rotation = new Quaternion();
  const [x, y, z] = [vec(), vec(), vec()];

  const grow = (from, direction, up, size, outer) => {
    z.copy(direction).normalize();
    x.crossVectors(up, z).normalize();
    y.crossVectors(z, x);
    rotation.setFromRotationMatrix(matrix.makeBasis(x, y, z));
    place.push(from.x, from.y, from.z, size);
    turn.push(rotation.x, rotation.y, rotation.z, rotation.w);
    look.push(outer, roll(), warmth(from), warmth(from.clone().addScaledVector(z, size)));
  };
  return { grow, planted: { place, turn, look } };
}

function sprigs() {
  const { roll, between } = dice(23);
  const { grow, planted } = planter(warmthOf(LIGHTS));

  const levels = 23;
  for (let level = 0; level < levels; level += 1) {
    const high = level / (levels - 1);
    const base = FOOT + (TIP - FOOT - 0.28) * high ** 0.95;
    const radius = reach(base);
    const branches = Math.round(6 + radius * 6.8);
    for (let b = 0; b < branches; b += 1) {
      const angle = (b / branches) * Math.PI * 2 + level * 2.4 + between(-0.14, 0.14);
      const length = radius * between(0.88, 1.09) + 0.05;
      const rise = mix(0.2, 0.95, high * high) + between(-0.06, 0.06);
      const droop = mix(0.33, 0.12, high) * between(0.8, 1.2);
      // Out and up from the trunk, then down with its own weight, with the end lifting again.
      const at = (u) => around(angle, length * u, base + length * (rise * u - droop * u * u + 0.12 * u ** 4));
      const sideways = around(angle + Math.PI / 2, 1, 0);
      const steps = Math.max(3, Math.round(length * 7.6));
      for (let step = 0; step < steps; step += 1) {
        const u = 0.18 + (0.82 * (step + 0.6)) / steps;
        const from = at(u);
        const along = at(Math.min(1, u + 0.04)).sub(at(u - 0.04)).normalize();
        const up = vec().crossVectors(along, sideways).normalize();
        if (up.y < 0) up.negate();
        const size = (0.17 + 0.13 * length * (1 - u * 0.68)) * between(0.86, 1.18);
        for (const side of [-1, 1]) {
          const open = mix(1.05, 0.58, u) + between(-0.08, 0.08);
          const direction = along.clone().multiplyScalar(Math.cos(open)).addScaledVector(sideways, side * Math.sin(open));
          direction.y += between(-0.16, 0.04);
          grow(from, direction, up, size, u);
        }
        if (step % 2 === 0) grow(from, along, up, size * 0.95, u);
      }
      grow(at(0.97), at(1).sub(at(0.95)), vec(0, 1, 0), 0.2 + 0.05 * length, 1);
    }
  }
  // A dark middle, so that nobody sees through the tree.
  for (let i = 0; i < 640; i += 1) {
    const height = FOOT + 0.05 + 3.5 * (1 - Math.sqrt(1 - roll() * 0.97));
    const angle = between(0, Math.PI * 2);
    grow(around(angle, reach(height) * between(0.4, 0.58), height), around(angle, 1, between(-0.5, 0.25)), vec(0, 1, 0), between(0.26, 0.4) * (0.5 + 0.35 * reach(height)), 0.1);
  }
  for (let i = 0; i < 10; i += 1) grow(vec(0, TIP - 0.36 + 0.03 * i, 0), around(i * 0.7, 0.42, 1), around(i * 0.7, 1, 0), 0.19, 1);
  return planted;
}

const VERTEX = `
attribute float tip; attribute vec4 place, turn, look; varying vec3 color;
uniform float frost, lamps;
vec3 rotate(vec3 v) { return v + 2.0 * cross(turn.xyz, cross(turn.xyz, v) + turn.w * v); }
void main() {
  vec3 at = place.xyz + rotate(position * place.w);
  vec3 out_ = normalize(mat3(modelMatrix) * rotate(normal));
  vec3 bulk = mat3(modelMatrix) * normalize(vec3(at.x, 0.42, at.z));
  float edge = smoothstep(0.12, 1.0, look.x * 0.78 + tip * 0.22);
  float open = mix(0.05, 1.0, edge * edge) * (0.5 + 0.5 * tip);
  vec3 needle = mix(vec3(0.006, 0.040, 0.030), vec3(0.020, 0.100, 0.076), 0.6 * tip + 0.4 * look.y);
  float snow = frost * smoothstep(0.55, 1.0, edge) * tip * smoothstep(-0.1, 0.75, out_.y) * (0.25 + 0.75 * look.y);
  needle = mix(needle, vec3(0.46, 0.60, 0.76), snow);
  float key = max(dot(bulk, normalize(vec3(-0.45, 0.55, 0.75))), 0.0) * (0.55 + 0.45 * max(dot(out_, normalize(vec3(-0.45, 0.55, 0.75))), 0.0));
  vec3 night = vec3(0.20, 0.32, 0.56) * (0.55 + 0.45 * out_.y);
  float lamp = mix(look.z, look.w, tip);
  color = needle * open * (night * 1.5 + vec3(1.0, 0.90, 0.76) * key * 1.7);
  color += (needle * 1.5 + vec3(0.030, 0.024, 0.008)) * vec3(1.0, 0.62, 0.26) * pow(lamp, 1.6) * mix(0.7, 1.0, edge) * 4.2 * lamps;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(at, 1.0);
}`;
const FRAGMENT = `
varying vec3 color;
void main() {
  gl_FragColor = vec4(color, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export const makeFir = (lamps) => needles(sprigs(), lamps);

/** Draws every sprig at once. `lamps` says how strong the small lights are now. */
export function needles({ place, turn, look }, lamps) {
  const shape = sprig();
  const count = place.length / 4;
  // Shuffled, so that drawing fewer of them thins the tree evenly instead of cutting a piece off.
  const { roll } = dice(3);
  const order = Array.from({ length: count }, (_, i) => i);
  for (let i = count - 1; i > 0; i -= 1) {
    const j = Math.floor(roll() * (i + 1));
    [order[i], order[j]] = [order[j], order[i]];
  }
  const shuffled = (values) => new InstancedBufferAttribute(Float32Array.from(order.flatMap((i) => values.slice(i * 4, i * 4 + 4))), 4);

  const geometry = new InstancedBufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(shape.position, 3));
  geometry.setAttribute("normal", new Float32BufferAttribute(shape.across, 3));
  geometry.setAttribute("tip", new BufferAttribute(new Float32Array(shape.tip), 1));
  geometry.setAttribute("place", shuffled(place));
  geometry.setAttribute("turn", shuffled(turn));
  geometry.setAttribute("look", shuffled(look));
  geometry.instanceCount = count;
  const material = new ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT, side: DoubleSide, uniforms: { frost: { value: 0.85 }, lamps } });
  const fir = new Mesh(geometry, material);
  fir.frustumCulled = false;
  fir.userData.thin = (part) => {
    geometry.instanceCount = Math.round(count * part);
  };
  fir.userData.count = count;
  return fir;
}
