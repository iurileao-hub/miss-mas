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
import { makeCandle } from "./candle.js";
import { lightUp, makeBall } from "./glass.js";
import { clamp, dice, vec } from "./shape.js";
import { makeGlow } from "./trimmings.js";

const GLASS = 0.9;
const LAMP = new Color(0xffb84d);
const SHINE = 1600; // Milliseconds that a thing stays lit after it is said.
const calm = matchMedia("(prefers-reduced-motion: reduce)");

export class Globe {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true });
    this.renderer.toneMapping = ACESFilmicToneMapping;
    this.camera = new PerspectiveCamera(28, 1, 0.1, 20);
    this.camera.position.set(0, 0.32, 4.5);
    this.camera.lookAt(0, 0.07, 0);
    this.scene = new Scene();
    lightUp(this.scene, this.renderer);
    this.lamps = this.scene.children.filter((child) => child.isLight).map((lamp) => ({ lamp, full: lamp.intensity }));
    this.lit = new Map();
    this.turning = new Group();
    this.scene.add(this.turning);
    const { between } = dice(9);
    this.flakes = Array.from({ length: 110 }, () => vec().set(between(-1, 1), between(-1, 1), between(-1, 1)).clampLength(0, 1).multiplyScalar(0.8));
    this.snow = makeGlow(this.flakes, this.flakes.map(() => between(0.022, 0.05)), 0xffffff);
    this.snow.renderOrder = 4;
    this.stir = 0;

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
    });
    for (const name of ["pointerup", "pointercancel"]) canvas.addEventListener(name, () => (from = null));
  }

  async open(ornament) {
    this.close();
    const ticket = {};
    this.ticket = ticket;
    this.angle = 0;
    this.tilt = 0;
    if (ornament.kind === "candle") {
      const { candle, glow } = makeCandle();
      this.inside = candle;
      this.glows = [glow];
    } else {
      const { scene } = await new GLTFLoader().loadAsync(ornament.scene);
      if (this.ticket !== ticket) return;
      this.inside = scene;
      this.glows = [this.snow];
      this.ball = makeBall(ornament.kind === "hit" ? "gold" : "clear");
      this.ball.scale.setScalar(GLASS);
      this.scene.add(this.ball);
      if (ornament.kind !== "hit") this.scene.add(this.snow);
    }
    this.turning.add(this.inside);
    this.wide = 0;
    this.canvas.dataset.ready = ornament.id;
    this.last = performance.now();
    this.renderer.setAnimationLoop((time) => this.frame(time));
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
      this.lit.set(part, { skins, left: 0 });
    }
    this.lit.get(part).left = SHINE;
  }

  /** What was just said shines, and the rest of the room goes a little dark around it. */
  shine(step) {
    if (!this.lit.size) return;
    let most = 0;
    for (const thing of this.lit.values()) {
      thing.left = Math.max(0, thing.left - step);
      const now = Math.min(1, (SHINE - thing.left) / 160, thing.left / 700);
      most = Math.max(most, now);
      for (const { skin, color, strength } of thing.skins) {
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
    const { clientWidth: width, clientHeight: height } = this.canvas;
    if (!width) return;
    const ratio = Math.min(devicePixelRatio, 2);
    if (this.wide !== width) {
      this.wide = width;
      this.renderer.setPixelRatio(ratio);
      this.renderer.setSize(width, height, false);
      this.camera.aspect = width / height;
      this.camera.updateProjectionMatrix();
      for (const glow of this.glows) glow.material.uniforms.scale.value = (ratio * height) / (2 * Math.tan((this.camera.fov * Math.PI) / 360));
    }
    const step = Math.min(100, time - this.last);
    this.last = time;
    const seconds = time / 1000;
    this.shine(step);
    this.turning.rotation.set(this.tilt, this.angle + (calm.matches ? 0 : Math.sin(seconds * 0.5) * 0.22), 0);
    for (const glow of this.glows) glow.material.uniforms.time.value = calm.matches ? 0 : seconds;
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
  }

  close() {
    this.ticket = null;
    this.renderer.setAnimationLoop(null);
    delete this.canvas.dataset.ready;
    this.lit.clear();
    this.dim(1);
    if (!this.inside) return;
    this.inside.traverse((node) => {
      node.geometry?.dispose();
      node.material?.map?.dispose();
      node.material?.dispose();
    });
    this.turning.remove(this.inside);
    this.scene.remove(this.snow);
    if (this.ball) this.scene.remove(this.ball);
    this.inside = this.ball = null;
  }
}
