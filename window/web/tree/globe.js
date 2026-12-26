// One ornament up close. It loads the 3D file only when someone opens it.
import {
  ACESFilmicToneMapping,
  DirectionalLight,
  GLTFLoader,
  Group,
  HemisphereLight,
  PerspectiveCamera,
  Scene,
  WebGLRenderer,
} from "../vendor/three-0.188.0.js";
import { makeCandle } from "./candle.js";
import { makeBall, makeRoom } from "./glass.js";
import { clamp, dice, vec } from "./shape.js";
import { makeGlow } from "./trimmings.js";

const GLASS = 0.9;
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
    this.scene.environment = makeRoom(this.renderer);
    this.scene.environmentIntensity = 1.0;
    this.scene.add(new HemisphereLight(0xfff6e8, 0x8c9cc0, 2.2));
    const key = new DirectionalLight(0xfff0d8, 3.0);
    key.position.set(-1.6, 2.4, 3);
    this.scene.add(key);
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
