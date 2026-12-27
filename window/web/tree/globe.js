// One ornament up close. It loads the 3D file only when someone opens it.
import {
  ACESFilmicToneMapping,
  Color,
  GLTFLoader,
  Group,
  PerspectiveCamera,
  Scene,
  WebGLRenderer,
} from "../vendor/three-0.188.0.js";
import { Backdrop } from "./backdrop.js";
import { makeCandle } from "./candle.js";
import { lightUp, makeBall } from "./glass.js";
import { clamp, dice, vec } from "./shape.js";
import { makeGlow } from "./trimmings.js";

const GLASS = 0.9;
const LAMP = new Color(0xffb84d);
const SHINE = 1600; // Milliseconds that a thing stays lit after it is said.
const ARRIVE = 520; // How long a thing takes to grow into its place.
const HOP = 350; // And how long each of its two little hops takes.
const calm = matchMedia("(prefers-reduced-motion: reduce)");

export class Globe {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new WebGLRenderer({ canvas, antialias: true });
    this.renderer.toneMapping = ACESFilmicToneMapping;
    this.camera = new PerspectiveCamera(28, 1, 0.1, 20);
    this.scene = new Scene();
    lightUp(this.scene, this.renderer);
    this.lamps = this.scene.children.filter((child) => child.isLight).map((lamp) => ({ lamp, full: lamp.intensity }));
    this.lit = new Map();
    this.coming = new Map();
    this.step = 0;
    this.turning = new Group();
    this.backdrop = new Backdrop();
    this.scene.add(this.turning, this.backdrop.group);
    const { between } = dice(9);
    this.flakes = Array.from({ length: 110 }, () => vec().set(between(-1, 1), between(-1, 1), between(-1, 1)).clampLength(0, 1).multiplyScalar(0.8));
    this.snow = makeGlow(this.flakes, this.flakes.map(() => between(0.022, 0.05)), 0xffffff);
    this.snow.renderOrder = 4;
    this.stir = 0;
    const sizes = new ResizeObserver(() => this.fit());
    for (const place of document.querySelectorAll(".globe")) sizes.observe(place);

    let from = null;
    canvas.addEventListener("pointerdown", (event) => {
      from = event;
      canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener("pointermove", (event) => {
      if (!from) return;
      this.angle += (event.clientX - from.clientX) * 0.011;
      this.tilt = clamp(this.tilt + (event.clientY - from.clientY) * 0.005, -0.25, 0.7);
      this.stir = Math.min(1, this.stir + Math.abs(event.clientX - from.clientX) * 0.004);
      from = event;
      this.dirty = true;
    });
    for (const name of ["pointerup", "pointercancel"]) canvas.addEventListener(name, () => (from = null));
    canvas.addEventListener("webglcontextlost", () => {
      this.lost = true;
      this.close();
    });
  }

  /** `level` says how much the tree had to give up to keep up with this phone. */
  async open(ornament, level = 0) {
    this.close();
    if (this.lost) throw new Error("this page has no 3D any more");
    this.level = level;
    const ticket = {};
    this.ticket = ticket;
    this.angle = 0;
    this.tilt = 0;
    this.grown = calm.matches ? 1 : 0;
    this.glows = [];
    if (ornament.kind !== "candle") {
      // The empty glass is there at once.
      this.ball = makeBall(ornament.kind === "hit" ? "gold" : "clear");
      this.ball.scale.setScalar(GLASS);
      this.scene.add(this.ball);
    }
    this.fit();
    this.last = performance.now();
    this.renderer.setAnimationLoop((time) => this.frame(time));
    if (ornament.kind === "candle") {
      const { candle, glow } = makeCandle();
      this.inside = candle;
      this.glows = [glow];
    } else {
      const inside = ornament.kind === "example" ? (await import("./example.js")).makeExample() : (await new GLTFLoader().loadAsync(ornament.scene)).scene;
      if (this.ticket !== ticket) return;
      this.inside = inside;
      this.glows = [this.snow];
      if (ornament.kind !== "hit") this.scene.add(this.snow);
    }
    this.turning.add(this.inside);
    this.tell(this.step);
    this.fit();
    this.canvas.dataset.ready = ornament.id;
  }

  /** The ornament goes where the page left room for it, and its surroundings fill the whole screen. */
  fit() {
    const place = this.canvas.parentElement?.querySelector(".globe")?.getBoundingClientRect();
    const all = this.canvas.getBoundingClientRect();
    if (!place?.height || !all.height) return;
    const ratio = Math.min(devicePixelRatio, [2, 1.5, 1.25][this.level]);
    this.renderer.setPixelRatio(ratio);
    this.renderer.setSize(all.width, all.height, false);
    this.dirty = true;
    this.camera.aspect = place.width / place.height;
    const half = Math.tan((this.camera.fov * Math.PI) / 360);
    const far = Math.max(1.34 / half, 1.06 / (half * this.camera.aspect));
    this.camera.position.set(0, 0.3 + far * 0.055, far);
    this.camera.lookAt(0, 0.3, 0);
    this.camera.setViewOffset(place.width, place.height, all.left - place.left, all.top - place.top, all.width, all.height);
    const { aspect, foot } = this.backdrop.uniforms;
    aspect.value = all.width / all.height;
    foot.value = 1 - (2 * (place.bottom - all.top)) / all.height;
    for (const glow of [...this.glows, this.backdrop.small]) glow.material.uniforms.scale.value = (ratio * place.height) / (2 * half);
  }

  /** The example puts itself together while the game is explained. After its last step, it stays whole. */
  tell(step) {
    this.step = step;
    const { steps } = this.inside?.userData ?? {};
    if (!steps) return;
    const here = new Set(steps[step] ?? steps[0]);
    for (const thing of new Set(steps.flat())) {
      if (here.has(thing) && !thing.visible && !calm.matches) this.coming.set(thing, 0);
      thing.visible = here.has(thing);
    }
    this.dirty = true;
  }

  arrive(step) {
    for (const [thing, since] of this.coming) {
      const t = Math.min(1, (since + step) / ARRIVE) - 1;
      thing.scale.setScalar(Math.max(0.001, 1 + 2.7 * t ** 3 + 1.7 * t ** 2)); // A little too big, and back.
      if (t < 0) this.coming.set(thing, since + step);
      else this.coming.delete(thing);
    }
  }

  /** Lights up the thing with this name, as it is said. A name that is not in the scene lights nothing. */
  light(part) {
    const thing = this.inside?.getObjectByName(part);
    if (!thing) return;
    if (!this.lit.has(part)) {
      const skins = [];
      thing.traverse((node) => {
        if (!node.material?.emissive) return;
        // The file shares one material among many things, and only this one should light up.
        node.material = node.material.clone();
        skins.push({ skin: node.material, color: node.material.emissive.clone(), strength: node.material.emissiveIntensity });
      });
      this.lit.set(part, { thing, floor: thing.position.y, skins, left: 0 });
    }
    this.lit.get(part).left = SHINE;
  }

  /** What was just said hops and shines, and the rest of the room goes a little dark around it. */
  shine(step) {
    if (!this.lit.size) return;
    let most = 0;
    for (const one of this.lit.values()) {
      one.left = Math.max(0, one.left - step);
      const since = SHINE - one.left;
      const now = Math.min(1, since / 160, one.left / 700);
      most = Math.max(most, now);
      const high = calm.matches || since > 2 * HOP ? 0 : since > HOP ? 0.03 : 0.07;
      one.thing.position.y = one.floor + high * Math.abs(Math.sin((since / HOP) * Math.PI));
      for (const { skin, color, strength } of one.skins) {
        skin.emissive.lerpColors(color, LAMP, now);
        skin.emissiveIntensity = strength + (0.75 - strength) * now;
      }
    }
    this.dim(1 - 0.5 * most);
  }

  dim(level) {
    this.scene.environmentIntensity = level;
    for (const { lamp, full } of this.lamps) lamp.intensity = full * level;
  }

  frame(time) {
    // As on the tree: 30 pictures a second are enough for snow, and none at all when nothing moves.
    const busy = this.dirty || this.stir > 0.01 || this.coming.size || (this.inside && this.grown < 1) || [...this.lit.values()].some(({ left }) => left > 0);
    if (!busy && (calm.matches || time - this.last < 32)) return;
    this.dirty = false;
    const step = Math.min(100, time - this.last);
    this.last = time;
    const seconds = time / 1000;
    this.shine(step);
    this.arrive(step);
    this.turning.rotation.set(this.tilt, this.angle + (calm.matches ? 0 : Math.sin(seconds * 0.5) * 0.22), 0);
    if (this.inside && this.grown < 1) this.grown = Math.min(1, this.grown + step / 420);
    this.turning.scale.setScalar(1 - 0.16 * (1 - this.grown) ** 3);
    const { shift, time: now } = this.backdrop.uniforms;
    shift.value = Math.sin(this.turning.rotation.y) * 0.05;
    now.value = calm.matches ? 0 : seconds;
    for (const glow of [...this.glows, this.backdrop.small]) glow.material.uniforms.time.value = now.value;
    if (!calm.matches || this.stir > 0.01) {
      // Turning the globe stirs the snow, which then settles.
      this.stir *= 0.985 ** (step / 16);
      const at = this.snow.geometry.getAttribute("position");
      this.flakes.forEach((flake, i) => {
        flake.y += step * (-0.00009 * (1 + (i % 4) * 0.3) + this.stir * 0.0011 * Math.sin(i * 2.1 + seconds * 3));
        flake.x += step * (0.00003 * Math.sin(seconds + i) + this.stir * 0.0009 * Math.cos(i + seconds * 4));
        if (flake.y < -0.42) flake.y = 0.78;
        flake.clampLength(0, 0.82);
        at.setXYZ(i, flake.x, flake.y, flake.z);
      });
      at.needsUpdate = true;
    }
    this.renderer.render(this.scene, this.camera);
    this.canvas.dataset.drawn = "";
  }

  close() {
    this.ticket = null;
    this.renderer.setAnimationLoop(null);
    delete this.canvas.dataset.ready;
    delete this.canvas.dataset.drawn;
    this.renderer.setSize(1, 1, false); // A full screen of pixels is a lot to keep for later.
    this.lit.clear();
    this.coming.clear();
    this.dim(1);
    if (this.ball) this.scene.remove(this.ball);
    this.ball = null;
    if (!this.inside) return;
    this.inside.traverse((node) => {
      node.geometry?.dispose();
      node.material?.map?.dispose();
      node.material?.dispose();
    });
    this.turning.remove(this.inside);
    this.scene.remove(this.snow);
    this.inside = null;
  }
}
