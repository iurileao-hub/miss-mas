// What is behind an ornament up close: the same tree, too near to be sharp, and the branch the ornament hangs from.
import {
  AdditiveBlending,
  BufferGeometry,
  Color,
  CylinderGeometry,
  Float32BufferAttribute,
  Group,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  MeshStandardMaterial,
  ShaderMaterial,
  TorusGeometry,
} from "../vendor/three-0.188.0.js";
import { needles, planter, warmthOf } from "./fir.js";
import { dice, mix, vec } from "./shape.js";
import { makeGlow } from "./trimmings.js";

const DARK = `
varying vec2 at; uniform float aspect, foot, shift;
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
void main() {
  vec2 p = vec2(at.x * aspect + shift * 0.6, at.y);
  // Branches out of focus: broad strokes that hang down to both sides.
  float strokes = noise(vec2(p.x * 2.1 + abs(p.y - 1.2) * 0.8, p.y * 3.4 - abs(p.x) * 1.4)) * 0.65 + noise(p * 5.5 + 4.0) * 0.35;
  vec3 color = mix(vec3(0.0030, 0.0085, 0.0230), vec3(0.0085, 0.0520, 0.0400), smoothstep(0.25, 0.85, strokes));
  color += vec3(0.045, 0.027, 0.007) * exp(-dot(p - vec2(0.55, 0.45), p - vec2(0.55, 0.45)) * 3.0);
  color += vec3(0.020, 0.014, 0.005) * exp(-dot(p - vec2(-0.7, -0.1), p - vec2(-0.7, -0.1)) * 2.4);
  color = mix(color, vec3(0.0036, 0.0075, 0.0290), smoothstep(foot + 0.25, foot - 0.35, at.y) * 0.86);
  color *= 1.0 - 0.35 * smoothstep(0.6, 1.5, length(at));
  gl_FragColor = vec4(color + (hash(gl_FragCoord.xy) - 0.5) * 0.0016, 1.0);
  #include <colorspace_fragment>
}`;
const LAMP = `
attribute vec4 lamp; attribute vec4 tint; varying vec2 at; varying vec3 color; uniform float aspect, foot, shift, time;
void main() {
  vec2 middle = lamp.xy * vec2(min(aspect, 1.9), 1.0) + vec2(shift * (0.5 + lamp.z * 6.0), 0.0);
  float calm = mix(0.05, 1.0, smoothstep(foot - 0.05, foot + 0.4, middle.y));
  color = tint.rgb * calm * (0.82 + 0.18 * sin(time * (0.4 + tint.w) + tint.w * 50.0));
  at = position.xy;
  gl_Position = vec4((middle + position.xy * lamp.z) * vec2(1.0 / aspect, 1.0), 0.9999, 1.0);
}`;
// A lens draws a light out of focus as a disc, a little brighter at its edge.
const DISC = `
varying vec2 at; varying vec3 color;
void main() {
  float d = length(at);
  gl_FragColor = vec4(color * smoothstep(1.0, 0.94, d) * (0.62 + 0.38 * smoothstep(0.45, 0.97, d)), 1.0);
  #include <colorspace_fragment>
}`;

function lamps() {
  const { roll, between } = dice(61);
  const [lamp, tint] = [[], []];
  const colors = [0xffa94a, 0xffb95e, 0xff9a3c, 0xffc777, 0xe0526a, 0x7fa4ff].map((color) => new Color(color));
  for (let i = 0; i < 66; i += 1) {
    // Loose strings of lights that cross the picture, as they do on the tree.
    const string = i % 5;
    const x = between(-1.08, 1.08);
    const y = 1.0 - string * 0.42 - 0.28 * Math.cos(x * 2.4 + string) + between(-0.13, 0.13);
    const size = mix(0.020, 0.084, roll() ** 1.4);
    const color = colors[roll() < 0.88 ? Math.floor(roll() * 4) : 4 + Math.floor(roll() * 2)];
    const bright = mix(0.42, 0.12, ((size - 0.02) / 0.064) ** 0.6) * between(0.55, 1.15);
    lamp.push(x, y, size, 0);
    tint.push(color.r * bright, color.g * bright, color.b * bright, roll());
  }
  const geometry = new InstancedBufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
  geometry.setAttribute("lamp", new InstancedBufferAttribute(new Float32Array(lamp), 4));
  geometry.setAttribute("tint", new InstancedBufferAttribute(new Float32Array(tint), 4));
  geometry.instanceCount = lamp.length / 4;
  return geometry;
}

/** The branch in focus. It comes in from the left, above the ornament, and bends a little under it. */
function branch() {
  const group = new Group();
  const { between } = dice(83);
  const stem = (u) => vec(mix(-2.5, 1.75, u), 1.56 + 0.12 * Math.sin(u * 3.1) - 0.3 * u * u, mix(-0.75, 0.12, u));
  const lights = [0.13, 0.33, 0.47, 0.72, 0.9].map((u, i) => stem(u).add(vec(0, -0.1 - 0.05 * (i % 2), 0.16)));
  const { grow, planted } = planter(warmthOf(lights));
  const twig = (at, length, steps, size) => {
    for (let i = 0; i < steps; i += 1) {
      const u = (i + 0.4) / steps;
      const from = at(u);
      const along = at(Math.min(1, u + 0.03)).sub(at(Math.max(0, u - 0.03))).normalize();
      const up = vec(0, 1, 0.25).normalize();
      const sideways = vec().crossVectors(up, along).normalize();
      for (const side of [-1, 1]) {
        const open = mix(1.0, 0.6, u) + between(-0.1, 0.1);
        const direction = along.clone().multiplyScalar(Math.cos(open)).addScaledVector(sideways, side * Math.sin(open));
        direction.y += between(-0.3, -0.02);
        grow(from, direction, up, size * mix(1.15, 0.7, u) * between(0.85, 1.15), mix(0.45, 1, u));
      }
      grow(from, along, up, size, mix(0.5, 1, u));
    }
  };
  twig(stem, 4, 30, 0.4);
  for (const [u, x, y, z] of [[0.2, 0.5, -0.36, 0.65], [0.36, 0.42, -0.2, -0.8], [0.54, 0.62, -0.1, 0.7], [0.62, 0.75, 0.1, -0.7], [0.8, 0.45, -0.42, 0.45]]) {
    const root = stem(u);
    twig((v) => root.clone().add(vec(x * v, y * v * v, z * v)), 1, 9, 0.3);
  }
  group.add(needles(planted, { value: 2.4 }));
  const bark = new MeshStandardMaterial({ color: 0x4a2f20, roughness: 1 });
  for (let i = 0; i < 14; i += 1) {
    const [a, b] = [stem(i / 14), stem((i + 1.1) / 14)];
    const piece = new Mesh(new CylinderGeometry(mix(0.03, 0.012, (i + 1) / 14), mix(0.032, 0.014, i / 14), a.distanceTo(b), 7), bark);
    piece.position.copy(a).add(b).multiplyScalar(0.5);
    piece.quaternion.setFromUnitVectors(vec(0, 1, 0), b.sub(a).normalize());
    group.add(piece);
  }
  const small = makeGlow(lights, lights.map(() => 0.5), 0xffa63a, 0.55);
  group.add(small);
  // The hook goes from the ring of the ornament over the branch.
  const wire = new MeshStandardMaterial({ color: 0xd9b36a, metalness: 1, roughness: 0.3 });
  const hang = stem(0.59);
  const straight = new Mesh(new CylinderGeometry(0.008, 0.008, hang.y - 1.09, 6), wire);
  straight.position.set(0, (hang.y + 1.09) / 2, 0);
  const over = new Mesh(new TorusGeometry(0.045, 0.008, 6, 16, Math.PI), wire);
  over.position.set(-0.045, hang.y, 0);
  group.add(straight, over);
  return { group, small };
}

export class Backdrop {
  constructor() {
    const flat = new BufferGeometry();
    flat.setAttribute("position", new Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.uniforms = { aspect: { value: 1 }, foot: { value: -1 }, shift: { value: 0 }, time: { value: 0 } };
    const layer = (geometry, vertexShader, fragmentShader, order, more) => {
      const mesh = new Mesh(geometry, new ShaderMaterial({ vertexShader, fragmentShader, uniforms: this.uniforms, depthWrite: false, ...more }));
      mesh.frustumCulled = false;
      mesh.renderOrder = order;
      return mesh;
    };
    const { group, small } = branch();
    this.small = small;
    this.group = new Group();
    this.group.add(
      layer(flat, "varying vec2 at; void main() { at = position.xy; gl_Position = vec4(position.xy, 0.99999, 1.0); }", DARK, 10),
      layer(lamps(), LAMP, DISC, -9, { blending: AdditiveBlending, transparent: true }),
      group,
    );
  }
}
