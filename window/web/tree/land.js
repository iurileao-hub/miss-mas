// The night around the tree: the sky, the hills, a small wood, and two houses with a trail from each one to the tree.
// Every light has a source. The snow is blue from the sky, and warm only near the tree and near a lit window.
import {
  BoxGeometry,
  BufferGeometry,
  ConeGeometry,
  CylinderGeometry,
  Float32BufferAttribute,
  Group,
  InstancedMesh,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  Quaternion,
  ShaderMaterial,
  TorusGeometry,
  Vector3,
} from "../vendor/three-0.188.0.js";
import { clamp, dice, mix, vec } from "./shape.js";
import { makeGlow } from "./trimmings.js";

const HOME = -8.2; // How far behind the tree the houses are.
const smooth = (from, to, value) => {
  const t = clamp((value - from) / (to - from));
  return t * t * (3 - 2 * t);
};

/** The height of the snow. The tree stands on a small mound, and the hills begin behind it. */
export function ground(x, z) {
  const near = Math.hypot(x, z);
  const hills = smooth(-3, -21, z) * (2.5 + 0.8 * Math.sin(x * 0.3 + 1.4) + 0.35 * Math.sin(x * 0.85 + z * 0.3));
  const drifts = 0.1 * Math.sin(x * 0.75 + z * 0.5) + 0.06 * Math.sin(x * 1.7 - z * 0.9 + 2);
  return 0.2 * Math.exp((-near * near) / 1.5) + drifts * smooth(0.6, 3, near) + hills;
}

const NOISE = `
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
// What is far away takes the color of the air.
vec3 air(vec3 color, float z) { return mix(color, vec3(0.043, 0.090, 0.250), 1.0 - exp(-pow(max(-z - 5.0, 0.0) * 0.062, 1.5))); }`;

const SKY = `
varying vec2 at; uniform float horizon, aspect, time;
${NOISE}
void main() {
  float up = clamp((at.y - horizon) / (1.0 - horizon), 0.0, 1.0);
  vec3 color = mix(vec3(0.043, 0.090, 0.250), vec3(0.015, 0.036, 0.130), smoothstep(0.0, 0.42, up));
  color = mix(color, vec3(0.0040, 0.0085, 0.036), smoothstep(0.3, 1.0, up));
  // The last of the day, low and behind the hills.
  color += vec3(0.230, 0.095, 0.085) * exp(-up * 8.0) * (0.55 + 0.45 * noise(vec2(at.x * aspect * 1.6, 3.0)));
  color *= 0.94 + 0.12 * noise(vec2(at.x * aspect * 2.0, at.y * 7.0));
  vec2 p = vec2(at.x * aspect, at.y) * 26.0, cell = floor(p);
  float luck = hash(cell);
  if (luck > 0.74) {
    vec2 middle = 0.2 + 0.6 * vec2(hash(cell + 7.0), hash(cell + 13.0));
    float bright = pow(hash(cell + 3.0), 3.0);
    float far = length(fract(p) - middle);
    color += vec3(0.72, 0.82, 1.0) * smoothstep(0.035 + 0.05 * bright, 0.0, far) * (0.25 + bright) * smoothstep(0.08, 0.45, up) * (0.8 + 0.2 * sin(time * (0.5 + luck) + luck * 90.0));
  }
  float x = at.x * aspect;
  for (int i = 0; i < 2; i += 1) {
    float n = float(i);
    float ridge = horizon + 0.052 - 0.022 * n + 0.032 * noise(vec2(x * (3.2 + n) + n * 9.0, 1.0)) + 0.010 * noise(vec2(x * 13.0 + n * 4.0, 2.0));
    vec3 hill = mix(vec3(0.050, 0.086, 0.225), vec3(0.030, 0.064, 0.185), n);
    color = mix(color, hill, smoothstep(0.003, -0.003, at.y - ridge));
  }
  gl_FragColor = vec4(color, 1.0);
  #include <colorspace_fragment>
}`;

const SNOW = `
varying vec3 at, up; uniform float time, lamps; uniform vec4 homes;
${NOISE}
void main() {
  vec3 n = normalize(up + 0.10 * vec3(noise(at.xz * 2.3) - 0.5, 0.0, noise(at.xz * 2.3 + 9.0) - 0.5));
  float moon = smoothstep(-0.1, 0.95, dot(n, normalize(vec3(-0.62, 0.62, 0.32))));
  vec3 color = mix(vec3(0.010, 0.026, 0.100), vec3(0.074, 0.138, 0.345), moon);
  float r = length(at.xz * vec2(1.0, 0.9));
  // The small lights on the tree, seen on the snow, with the shade of the lowest branches in the middle.
  float warm = lamps * (0.80 * exp(-r * r / 2.6) + 0.20 * exp(-r * r / 13.0));
  vec2 left = (at.xz - vec2(-homes.x, homes.y + 1.15)) * vec2(1.0, 0.72), right = (at.xz - vec2(homes.x, homes.y + 1.15)) * vec2(1.0, 0.72);
  warm += 0.85 * (homes.z * exp(-dot(left, left) / 0.6) + homes.w * exp(-dot(right, right) / 0.6));
  warm = min(warm, 1.0) * (0.3 + 0.7 * n.y);
  color = color * mix(vec3(1.0), vec3(0.9, 0.75, 0.28), warm) + vec3(0.78, 0.385, 0.115) * warm;
  color *= mix(1.0, 0.35, exp(-r * r / 0.45));
  // A few crystals catch the light.
  vec2 cell = floor(at.xz * 22.0);
  float luck = hash(cell);
  color += mix(vec3(0.30, 0.42, 0.75), vec3(1.0, 0.70, 0.35), warm) * step(0.985, luck) * smoothstep(0.32, 0.0, length(fract(at.xz * 22.0) - 0.5)) * (0.5 + 0.5 * sin(time * 1.3 + luck * 700.0)) * smoothstep(-7.0, 1.0, at.z);
  color = air(color, at.z);
  // Towards the visitor the snow falls into the night, where the words are.
  color = mix(color, vec3(0.0075, 0.0165, 0.062), smoothstep(1.6, 6.2, at.z));
  gl_FragColor = vec4(color, 1.0);
  #include <colorspace_fragment>
}`;

const PINE = `
attribute float edge; varying vec3 color;
${NOISE}
void main() {
  vec4 world = modelMatrix * instanceMatrix * vec4(position, 1.0);
  vec3 n = normalize(mat3(instanceMatrix) * normal);
  float light = 0.35 + 0.65 * max(dot(n, normalize(vec3(-0.62, 0.62, 0.32))), 0.0);
  // Dark near the trunk, with the snow resting on the ends.
  color = mix(vec3(0.004, 0.018, 0.034), vec3(0.082, 0.142, 0.320), pow(edge, 1.7) * (0.55 + 0.45 * hash(world.xz * 3.0 + position.y))) * light;
  color = air(color, world.z);
  gl_Position = projectionMatrix * viewMatrix * world;
}`;
const PLAIN = `
varying vec3 color;
void main() {
  gl_FragColor = vec4(color, 1.0);
  #include <colorspace_fragment>
}`;

/** A flat list of triangles, each with its own normal. */
function solid(points) {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(points.flat(), 3));
  geometry.computeVertexNormals();
  return geometry;
}

function snowfield() {
  const [wide, deep, columns, rows] = [60, 42, 110, 64];
  const position = [];
  const index = [];
  for (let row = 0; row <= rows; row += 1) {
    for (let column = 0; column <= columns; column += 1) {
      // More detail where the visitor looks.
      const side = (column / columns) * 2 - 1;
      const x = (wide / 2) * Math.sign(side) * Math.abs(side) ** 1.6;
      const z = 12 - deep * (row / rows);
      position.push(x, ground(x, z), z);
      const a = row * (columns + 1) + column;
      if (row < rows && column < columns) index.push(a, a + 1, a + columns + 1, a + 1, a + columns + 2, a + columns + 1);
    }
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(position, 3));
  geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}

function pine() {
  const [position, normal, edge] = [[], [], []];
  for (const [y, radius, height] of [[0.34, 0.46, 0.56], [0.56, 0.39, 0.54], [0.78, 0.31, 0.5], [0.99, 0.23, 0.46], [1.2, 0.14, 0.42]]) {
    const cone = new ConeGeometry(radius, height, 11, 3, true).toNonIndexed();
    cone.translate(0, y, 0);
    const at = cone.getAttribute("position");
    position.push(...at.array);
    normal.push(...cone.getAttribute("normal").array);
    for (let i = 0; i < at.count; i += 1) edge.push(1 - (at.getY(i) - y + height / 2) / height);
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(position, 3));
  geometry.setAttribute("normal", new Float32BufferAttribute(normal, 3));
  geometry.setAttribute("edge", new Float32BufferAttribute(edge, 1));
  return geometry;
}

const paint = (color, more) => new MeshStandardMaterial({ color, roughness: 0.92, envMapIntensity: 0.35, ...more });
const SNOWY = paint(0xb9cdf2);
const WOOD = paint(0x3b2620);
const GREEN = paint(0x1d4a36);
const RED = paint(0xa3142c);

/** One house, 1.3 wide, looking at the visitor. */
function house(color) {
  const home = new Group();
  const wall = paint(color);
  const pane = new MeshStandardMaterial({ color: 0x5b4630, roughness: 0.4, emissive: 0xffb03a, emissiveIntensity: 0.12 });
  const add = (geometry, material, x = 0, y = 0, z = 0, turn = 0) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.rotation.z = turn;
    home.add(mesh);
    return mesh;
  };
  const [w, h, top, d] = [0.56, 0.62, 1.12, 0.46];
  const front = [[-w, -0.3], [w, -0.3], [w, h], [0, top], [-w, h]];
  const triangles = [];
  for (let i = 1; i < 4; i += 1) triangles.push([...front[0], d], [...front[i], d], [...front[i + 1], d]);
  for (const [a, b] of [[1, 2], [4, 0]]) {
    const [p, q] = [front[a], front[b]];
    triangles.push([...p, d], [...p, -d], [...q, d], [...p, -d], [...q, -d], [...q, d]);
  }
  add(solid(triangles), wall);
  const slope = Math.atan2(top - h, w);
  const long = Math.hypot(top - h, w) + 0.2;
  for (const side of [-1, 1]) {
    const [x, y] = [side * (w / 2 + 0.06), (top + h) / 2 - 0.02];
    add(new BoxGeometry(long, 0.07, 1.14), WOOD, x, y, 0, -side * slope);
    add(new BoxGeometry(long - 0.02, 0.1, 1.17), SNOWY, x + side * 0.03, y + 0.075, 0, -side * slope);
  }
  add(new BoxGeometry(0.2, 0.52, 0.2), WOOD, 0.3, 1.14, -0.12);
  add(new BoxGeometry(0.25, 0.08, 0.25), SNOWY, 0.3, 1.43, -0.12);
  add(new BoxGeometry(0.25, 0.48, 0.05), WOOD, 0, 0.18, d);
  add(new TorusGeometry(0.07, 0.024, 6, 14), GREEN, 0, 0.27, d + 0.04);
  add(new BoxGeometry(0.05, 0.035, 0.03), RED, 0, 0.2, d + 0.06);
  add(new BoxGeometry(0.4, 0.09, 0.22), SNOWY, 0, -0.03, d + 0.1);
  for (const x of [-0.33, 0.33]) {
    add(new BoxGeometry(0.27, 0.28, 0.04), SNOWY, x, 0.29, d);
    add(new BoxGeometry(0.22, 0.23, 0.05), pane, x, 0.29, d + 0.005);
    add(new BoxGeometry(0.018, 0.23, 0.06), WOOD, x, 0.29, d + 0.005);
    add(new BoxGeometry(0.22, 0.018, 0.06), WOOD, x, 0.29, d + 0.005);
    add(new BoxGeometry(0.31, 0.05, 0.09), SNOWY, x, 0.15, d + 0.02);
  }
  add(new CylinderGeometry(0.085, 0.085, 0.05, 16), pane, 0, 0.78, d).rotation.x = Math.PI / 2;
  const light = makeGlow([vec(-0.33, 0.29, d + 0.12), vec(0.33, 0.29, d + 0.12), vec(0, 0.78, d + 0.1)], [1.5, 1.5, 0.8], 0xffa63a, 0.34);
  const smoke = makeGlow(Array.from({ length: 7 }, () => vec()), Array(7).fill(0.4), 0x93a8d8, 0.16, 0);
  home.add(light, smoke);
  home.userData = { pane, light, smoke };
  return home;
}

export class Land {
  constructor(lamps) {
    this.group = new Group();
    this.homes = { value: new Float32Array(4) };
    this.time = { value: 0 };
    const shader = (vertexShader, fragmentShader, uniforms, more) => new ShaderMaterial({ vertexShader, fragmentShader, uniforms, ...more });

    const sky = new BufferGeometry();
    sky.setAttribute("position", new Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.sky = { horizon: { value: 0.5 }, aspect: { value: 1 }, time: this.time };
    const above = new Mesh(sky, shader("varying vec2 at; void main() { at = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 1.0, 1.0); }", SKY, this.sky, { depthWrite: false }));
    const snow = new Mesh(snowfield(), shader("varying vec3 at, up; void main() { at = position; up = normal; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }", SNOW, { time: this.time, lamps, homes: this.homes }));
    // Drawn after the tree, so that no phone paints what the tree covers.
    [snow, above].forEach((mesh, i) => {
      mesh.frustumCulled = false;
      mesh.renderOrder = 10 + i;
    });
    this.group.add(above, snow);

    this.houses = [house(0x9c2f2b), house(0x2f6a57)];
    this.group.add(...this.houses);
    this.wood = new InstancedMesh(pine(), shader(PINE, PLAIN, {}), 130);
    this.steps = new InstancedMesh(new CylinderGeometry(1, 1, 0.02, 8), new MeshBasicMaterial({ color: 0x0d1c4a, transparent: true, opacity: 0.4 }), 64);
    this.wood.frustumCulled = this.steps.frustumCulled = false;
    this.group.add(this.wood, this.steps);
    this.glows = this.houses.flatMap((home) => [home.userData.light, home.userData.smoke]);
    this.light(false, false);
    this.breathe(0);
  }

  /** Puts the houses as far apart as the screen allows. `reach` says how much of a depth is on the screen, to each side. */
  arrange(reach, aspect, horizon) {
    this.sky.aspect.value = aspect;
    this.sky.horizon.value = horizon;
    const away = clamp(reach(HOME) - 0.92, 1.9, 5);
    if (away === this.away) return;
    this.away = away;
    this.homes.value.set([away, HOME]);
    this.houses.forEach((home, i) => {
      const side = i ? 1 : -1;
      home.position.set(side * away, ground(side * away, HOME) + 0.02, HOME);
      home.rotation.y = -side * 0.42;
    });
    this.plant();
    this.walk();
  }

  plant() {
    const { between, roll } = dice(19);
    const matrix = new Matrix4();
    const upright = new Quaternion();
    let planted = 0;
    for (let i = 0; i < 2000 && planted < this.wood.count; i += 1) {
      const z = -9.4 - 14 * roll() ** 1.2;
      const x = between(-1, 1) * (8 - z * 0.75);
      // They grow together, and leave room for the houses.
      if (Math.sin(x * 0.9 + z * 0.4) + Math.sin(x * 0.37 - z * 0.7) < between(-0.6, 0.9)) continue;
      if (Math.abs(Math.abs(x) - this.away) < 1.15 && z > HOME - 2.2) continue;
      const size = between(0.75, 1.5);
      this.wood.setMatrixAt(planted, matrix.compose(vec(x, ground(x, z) - 0.1, z), upright, new Vector3(size * between(0.85, 1.1), size, size)));
      planted += 1;
    }
    this.wood.instanceMatrix.needsUpdate = true;
  }

  /** Somebody already walked from each house to the tree. */
  walk() {
    const matrix = new Matrix4();
    const turn = new Quaternion();
    const { between } = dice(4);
    const each = this.steps.count / 2;
    for (let i = 0; i < this.steps.count; i += 1) {
      const side = i < each ? -1 : 1;
      const part = (i % each) / (each - 1);
      const x = side * (mix(this.away - 0.2, 0.75, part ** 0.8) + 0.45 * Math.sin(part * Math.PI)) + (i % 2 ? 0.07 : -0.07) + between(-0.02, 0.02);
      const z = mix(HOME + 0.95, 0.35, part);
      this.steps.setMatrixAt(i, matrix.compose(vec(x, ground(x, z) + 0.012, z), turn, vec(0.042, 0.4, 0.075)));
    }
    this.steps.instanceMatrix.needsUpdate = true;
  }

  /** A lit window means that somebody in that house is expected. */
  light(...lit) {
    lit.forEach((on, i) => {
      this.homes.value[2 + i] = on ? 1 : 0.06;
      const { pane, light, smoke } = this.houses[i].userData;
      pane.emissiveIntensity = on ? 2.4 : 0.12;
      light.visible = smoke.visible = on;
    });
  }

  breathe(seconds) {
    this.time.value = seconds;
    for (const { userData } of this.houses) {
      const at = userData.smoke.geometry.getAttribute("position");
      const size = userData.smoke.geometry.getAttribute("size");
      for (let i = 0; i < at.count; i += 1) {
        const age = (seconds * 0.11 + i / at.count) % 1;
        at.setXYZ(i, 0.3 + 0.16 * Math.sin(age * 5 + i) * age + age * 0.25, 1.5 + age * 1.15, -0.12);
        size.setX(i, (0.22 + 0.75 * age) * Math.min(1, (1 - age) * 3));
      }
      at.needsUpdate = size.needsUpdate = true;
    }
  }
}
