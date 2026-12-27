// The tree on the page: it turns with a finger, and everything that hangs on it is also a real button.
import {
  ACESFilmicToneMapping,
  BoxGeometry,
  DirectionalLight,
  Group,
  HemisphereLight,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  Sprite,
  SpriteMaterial,
  SRGBColorSpace,
  TextureLoader,
  TorusGeometry,
  WebGLRenderer,
} from "../vendor/three-0.188.0.js";
import { makeCandle } from "./candle.js";
import { makeFir } from "./fir.js";
import { makeBall, makeRoom } from "./glass.js";
import { ground, Land } from "./land.js";
import { clamp, dice, mix, PLACES, reach, TIP, vec } from "./shape.js";
import { makeGlow, makeTrimmings } from "./trimmings.js";

const SIZE = 0.37;
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const textures = new TextureLoader();
const ribbon = new MeshStandardMaterial({ color: 0xf4ead6, roughness: 0.7 });

function present(color) {
  const box = new Group();
  const paper = new MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.05 });
  const add = (geometry, material, x = 0, y = 0, z = 0) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.set(x, y, z);
    box.add(mesh);
    return mesh;
  };
  add(new BoxGeometry(1.36, 1.24, 1.36), paper);
  add(new BoxGeometry(1.46, 0.26, 1.46), paper, 0, 0.56);
  add(new BoxGeometry(0.26, 1.46, 1.49), ribbon, 0, 0.0);
  add(new BoxGeometry(1.49, 1.46, 0.26), ribbon, 0, 0.0);
  for (const side of [-1, 1]) {
    const loop = add(new TorusGeometry(0.21, 0.075, 8, 18), ribbon, side * 0.22, 0.92, 0);
    loop.rotation.set(0, 0.35 * side, side * 0.5);
    loop.scale.set(1.15, 0.85, 1);
  }
  box.scale.setScalar(0.82);
  return box;
}

function ornament(thing, ready) {
  if (thing.kind === "present") return present(thing.waits ? 0xb3263e : 0x2c5f9e);
  if (thing.kind === "candle") {
    const { candle, glow } = makeCandle();
    candle.userData.glow = glow;
    return candle;
  }
  const ball = makeBall({ hit: "gold", making: "frosted" }[thing.kind] ?? "clear");
  if (thing.cover) {
    const map = textures.load(thing.cover, ready);
    map.colorSpace = SRGBColorSpace;
    const picture = new Sprite(new SpriteMaterial({ map, transparent: true, depthWrite: false, toneMapped: false }));
    picture.scale.setScalar(1.78);
    picture.renderOrder = 3;
    ball.add(picture);
  }
  return ball;
}

export class Stage {
  /** `onlost` is called if the phone takes 3D away from the page. */
  constructor(box, canvas, doors, onlost) {
    // The tree fits the box, and the snow goes on below it, behind the buttons.
    this.box = box;
    this.canvas = canvas;
    this.doors = doors;
    this.renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: "low-power" });
    this.renderer.toneMapping = ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.2;
    this.camera = new PerspectiveCamera(30, 1, 0.1, 60);
    this.scene = new Scene();
    this.scene.environment = makeRoom(this.renderer);
    this.scene.environmentIntensity = 0.75;
    this.scene.add(new HemisphereLight(0xbcd0f5, 0x1b2740, 1.1));
    const key = new DirectionalLight(0xffe6c4, 2.1);
    key.position.set(-2.4, 3.2, 4);
    this.scene.add(key);

    this.lamps = { value: 1 };
    this.fir = makeFir(this.lamps);
    const trimmings = makeTrimmings(this.lamps);
    this.land = new Land(this.lamps);
    this.turning = new Group();
    this.turning.add(this.fir, trimmings.group);
    const { between } = dice(77);
    const flakes = Array.from({ length: 170 }, () => vec(between(-3.2, 3.2), between(0, 6), between(-2.6, 3.2)));
    this.snow = makeGlow(flakes, flakes.map(() => between(0.05, 0.13)), 0xdfe9ff);
    this.scene.add(this.turning, this.land.group, this.snow);
    this.glows = [...trimmings.glows, ...this.land.glows, this.snow];

    this.things = new Map();
    this.angle = 0;
    this.goal = 0;
    this.speed = 0;
    this.level = 0;
    this.paused = false;
    this.listen();
    const sizes = new ResizeObserver(() => this.fit());
    const names = doors.map((door) => door.querySelector(".name"));
    for (const seen of [box, canvas.parentElement, ...names]) sizes.observe(seen);
    canvas.addEventListener("webglcontextlost", () => {
      sizes.disconnect();
      this.renderer.setAnimationLoop(null);
      onlost();
    });
    this.fit();
    this.last = performance.now();
    this.slow = [];
    this.renderer.setAnimationLoop((time) => this.frame(time));
  }

  fit() {
    const { clientWidth: width, clientHeight: height } = this.box;
    const all = this.canvas.parentElement.clientHeight;
    if (!width || !height) return;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, [2, 1.5, 1.25][this.level]));
    this.renderer.setSize(width, all, false);
    this.camera.aspect = width / height;
    // Room for the whole tree, star and lowest branches included, whichever side is short.
    const [tall, wide] = [TIP + 0.78, 4.2];
    const half = Math.tan((this.camera.fov * Math.PI) / 360);
    const far = Math.max(tall / 2 / half, wide / 2 / (half * this.camera.aspect)) + 0.9;
    const middle = tall / 2 - 0.12;
    this.camera.position.set(0, middle + 0.35, far);
    this.camera.lookAt(0, middle, 0);
    this.camera.setViewOffset(width, height, 0, 0, width, all);
    this.camera.updateMatrixWorld();
    this.half = half;
    this.all = all;
    const horizon = vec(0, this.camera.position.y, -400).project(this.camera).y;
    this.land.arrange((z) => (far - z) * half * this.camera.aspect, width / all, (horizon + 1) / 2);
    // Each house on the page covers the one in the picture, with the name of whoever lives there above the roof.
    this.land.houses.forEach(({ position: { x, z } }, i) => {
      const [roof, step] = [1.52, 0].map((up) => vec(x, ground(x, z) + up, z).project(this.camera));
      const { style, firstElementChild: { nextElementSibling: name } } = this.doors[i];
      style.width = "max-content"; // Or a longer name would be measured inside the room of the old one.
      const wide = Math.max(name.offsetWidth, ((roof.y - step.y) / 2) * all * 0.95);
      const top = ((1 - roof.y) / 2) * all - name.offsetHeight;
      style.width = `${wide}px`;
      style.height = `${((1 - step.y) / 2) * all - top}px`;
      style.transform = `translate(${clamp(((roof.x + 1) / 2) * width - wide / 2, 4, width - wide - 4)}px, ${top}px)`;
    });
    const scale = (this.renderer.getPixelRatio() * height) / (2 * half);
    for (const glow of this.glows) glow.material.uniforms.scale.value = scale;
    this.dirty = true;
  }

  listen() {
    let from = null;
    this.moved = false;
    this.box.addEventListener("pointerdown", (event) => {
      from = { x: event.clientX, angle: this.angle, at: event.timeStamp };
      this.moved = false;
      this.speed = 0;
    });
    addEventListener("pointermove", (event) => {
      if (!from) return;
      const distance = event.clientX - from.x;
      if (Math.abs(distance) > 7) this.moved = true;
      if (!this.moved) return;
      const next = from.angle + distance * 0.009;
      this.speed = (next - this.angle) / Math.max(8, event.timeStamp - from.at);
      from.at = event.timeStamp;
      this.angle = this.goal = next;
      this.held = true;
    });
    for (const name of ["pointerup", "pointercancel"]) {
      addEventListener(name, (event) => {
        // A finger that stopped before leaving wants the tree to stay where it is.
        if (from && (calm.matches || event.timeStamp - from.at > 60)) this.speed = 0;
        from = null;
        this.held = false;
      });
    }
    // Turning the tree over an ornament is not a tap on it.
    this.box.addEventListener("click", (event) => {
      if (this.moved && event.detail) event.stopPropagation(); // The keyboard also clicks, with no detail.
    }, true);
  }

  homes(...lit) {
    this.land.light(...lit);
    this.dirty = true;
  }

  /** Before the invitation is accepted, the lights on the tree are out. */
  sleep() {
    this.lamps.value = 0.04;
    this.dirty = true;
  }

  /** And then they come on, once. */
  wake() {
    this.waking = true;
    this.dirty = true;
  }

  /** Brings a place to the front by the shortest way around. */
  face(place, now = false) {
    const away = -PLACES[place % PLACES.length].angle * 0.8 - this.angle;
    this.goal = this.angle + Math.atan2(Math.sin(away), Math.cos(away));
    this.speed = 0;
    if (now) this.angle = this.goal;
  }

  /** `things` is what hangs now: id, kind, place, cover, waits, and the button that stands for it. */
  show(things) {
    const next = new Map();
    for (const thing of things) {
      const key = `${thing.id} ${thing.kind} ${thing.waits}`;
      const known = this.things.get(key);
      const body = known?.body ?? new Group().add(ornament(thing, () => (this.dirty = true)));
      if (!known) {
        const place = PLACES[thing.place % PLACES.length];
        body.position.copy(place.at);
        body.userData.turn = place.angle;
        body.scale.setScalar(SIZE);
        this.turning.add(body);
        const { glow } = body.children[0].userData;
        if (glow) {
          this.glows.push(glow);
          this.fit();
        }
      }
      next.set(key, { ...thing, body });
      thing.button.addEventListener("focus", () => thing.button.matches(":focus-visible") && this.face(thing.place));
    }
    for (const [key, { body }] of this.things) if (!next.has(key)) this.turning.remove(body);
    this.things = next;
    if (!this.shown) {
      const first = things.find((thing) => thing.waits) ?? things.findLast((thing) => thing.fresh) ?? things.at(-1);
      if (first) this.face(first.place, true);
      this.shown = true;
    }
    this.dirty = true;
  }

  frame(time) {
    if (document.hidden || (this.paused && !this.dirty)) {
      this.last = time;
      return;
    }
    // Nobody notices more than 30 pictures a second in falling snow, and the battery does.
    const busy = this.held || this.waking || Math.abs(this.speed) > 1e-5 || Math.abs(this.goal - this.angle) > 0.002;
    if (!busy && !this.dirty && (calm.matches || time - this.last < 32)) return;
    const step = Math.min(100, time - this.last);
    this.last = time;
    this.dirty = false;
    if (this.waking) {
      this.lamps.value = calm.matches ? 1 : Math.min(1, this.lamps.value + step / 2200);
      this.waking = this.lamps.value < 1;
    }
    if (!this.held) {
      if (Math.abs(this.speed) > 1e-5) {
        this.goal = this.angle += clamp(this.speed, -0.004, 0.004) * step;
        this.speed *= 0.94 ** (step / 16);
      } else {
        this.angle = calm.matches ? this.goal : mix(this.angle, this.goal, 1 - 0.9 ** (step / 16));
      }
    }
    const seconds = time / 1000;
    const sway = calm.matches ? 0 : Math.sin(seconds * 0.35) * 0.05;
    this.turning.rotation.y = this.angle + sway;
    if (!calm.matches) {
      this.move(seconds, step);
      this.watch(step); // Before drawing, because it may clear the canvas.
    }
    this.renderer.render(this.scene, this.camera);
    this.place(this.turning.rotation.y);
  }

  move(seconds, step) {
    for (const glow of this.glows) glow.material.uniforms.time.value = seconds;
    this.land.breathe(seconds);
    const flakes = this.snow.geometry.getAttribute("position");
    for (let i = 0; i < flakes.count; i += 1) {
      const y = flakes.getY(i) - step * 0.00028 * (1 + (i % 5) * 0.2);
      flakes.setY(i, y < 0 ? 6 : y);
      flakes.setX(i, flakes.getX(i) + Math.sin(seconds * 0.6 + i) * 0.0009);
    }
    flakes.needsUpdate = true;
    for (const { body, waits } of this.things.values()) {
      // A present that waits for this person shakes now and then, as if something were inside.
      const beat = waits ? Math.max(0, Math.sin(seconds * 1.25)) ** 14 : 0;
      body.rotation.z = Math.sin(seconds * 24) * 0.13 * beat;
    }
  }

  /** Puts every button on top of what it stands for. */
  place(turned) {
    const { clientWidth: width, clientHeight: height } = this.box;
    const at = vec();
    for (const { body, button } of this.things.values()) {
      body.rotation.y = -turned;
      body.getWorldPosition(at);
      // Behind the tree, but sticking out at the side, it can still be seen, and so it can still be tapped.
      const { y } = body.position;
      const front = Math.cos(body.userData.turn + turned) > -0.05 || Math.abs(at.x) > reach(y) * 0.8;
      const size = Math.max(48, ((SIZE * 2) / (this.camera.position.z - at.z) / (2 * this.half)) * height);
      at.project(this.camera);
      const style = button.parentElement.style;
      style.transform = `translate(${((at.x + 1) / 2) * width - size / 2}px, ${((1 - at.y) / 2) * this.all - size / 2}px)`;
      style.width = style.height = `${size}px`;
      style.pointerEvents = front ? "" : "none";
      style.opacity = front ? "" : 0;
      style.zIndex = front ? Math.round(at.z * -1000) + 2000 : 0;
    }
  }

  /** Draws less when the phone cannot keep up. */
  watch(step) {
    this.slow.push(step);
    if (this.slow.length < 45) return;
    const usual = this.slow.toSorted((a, b) => a - b)[22];
    this.slow = [];
    if (usual > 48 && this.level < 2) {
      this.level += 1;
      this.fir.userData.thin([1, 0.72, 0.5][this.level]);
      this.fit();
    }
  }

  pause(paused) {
    this.paused = paused;
    this.dirty = true;
  }
}
