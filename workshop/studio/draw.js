// Opens the finished object the way a phone does, measures it, and takes its pictures.
import { Color, GLTFLoader, Group, MeshBasicMaterial, PerspectiveCamera, Scene, Vector3, WebGLRenderer, ACESFilmicToneMapping, DoubleSide } from "/window/vendor/three-0.188.0.js";
import { lightUp, makeBall } from "/window/tree/glass.js";

const GLASS = 0.9;
const INSIDE = 0.8;
const EYE = new Vector3(0, 0.32, 4.5);
const NIGHT = new Color(0x14234a);
const FIR = new Color(0x1c4a38);

const renderer = new WebGLRenderer({ alpha: true, antialias: true });
renderer.toneMapping = ACESFilmicToneMapping;

function picture(size) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  return canvas;
}

/** One view of the scene, as a canvas. `reach` is how far from the center the picture goes. */
function shot(scene, size, { reach, background = null, eye = EYE, straight = false }) {
  const from = straight ? new Vector3(0, 0, 60) : eye;
  const camera = new PerspectiveCamera((2 * Math.atan(reach / from.length()) * 180) / Math.PI, 1, 0.1, 100);
  camera.position.copy(from);
  camera.lookAt(0, 0, 0);
  scene.background = background;
  renderer.setPixelRatio(1);
  renderer.setSize(size, size, false);
  renderer.render(scene, camera);
  const copy = picture(size);
  copy.getContext("2d").drawImage(renderer.domElement, 0, 0);
  return copy;
}

function measure(inside) {
  const point = new Vector3();
  let radius = 0;
  let lowest = 0;
  inside.updateWorldMatrix(true, true);
  inside.traverse((node) => {
    const at = node.geometry?.getAttribute("position");
    for (let i = 0; i < (at?.count ?? 0); i += 1) {
      point.fromBufferAttribute(at, i).applyMatrix4(node.matrixWorld);
      radius = Math.max(radius, point.length());
      lowest = Math.min(lowest, point.y);
    }
  });
  return { radius: Number(radius.toFixed(3)), lowest: Number(lowest.toFixed(3)) };
}

/** How tall the bulk of the scene is from the front, leaving out thin tips, and how much of the view it covers. */
function bulk(inside) {
  const size = 256;
  const white = new Scene();
  white.overrideMaterial = new MeshBasicMaterial({ color: 0xffffff, side: DoubleSide, toneMapped: false });
  const home = inside.parent;
  white.add(inside);
  const view = shot(white, size, { reach: 1, background: new Color(0), straight: true });
  home.add(inside);
  const pixels = view.getContext("2d").getImageData(0, 0, size, size).data;
  const rows = Array.from({ length: size }, (_, y) => {
    let filled = 0;
    for (let x = 0; x < size; x += 1) if (pixels[(y * size + x) * 4] > 127) filled += 1;
    return filled;
  });
  const total = rows.reduce((sum, filled) => sum + filled, 0);
  const row = (part) => {
    let seen = 0;
    return rows.findIndex((filled) => (seen += filled) >= total * part);
  };
  return { tall: total ? Number(((2 * (row(0.97) - row(0.02) + 1)) / size).toFixed(2)) : 0, covered: Number((total / size ** 2).toFixed(3)) };
}

const packed = (canvas, type, quality) => canvas.toDataURL(type, quality).split(",")[1];

async function draw(gold) {
  const file = await (await fetch("/scene.glb")).arrayBuffer();
  const { scene: inside } = await new GLTFLoader().parseAsync(file, "");
  const scene = new Scene();
  lightUp(scene, renderer);
  const turning = new Group();
  turning.add(inside);
  scene.add(turning);
  const report = { ...measure(inside), ...bulk(inside) };

  const cover = shot(scene, 480, { reach: INSIDE });

  const ball = makeBall(gold ? "gold" : "clear");
  ball.scale.setScalar(GLASS);
  scene.add(ball);
  const sheet = document.createElement("canvas");
  [sheet.width, sheet.height] = [1200, 900];
  const paper = sheet.getContext("2d");
  paper.drawImage(shot(scene, 900, { reach: 1.12, background: NIGHT }), 0, 0);
  paper.drawImage(shot(scene, 120, { reach: 1.12, background: FIR }), 0, 780);
  ball.visible = false;
  [Math.PI, -Math.PI / 2, Math.PI / 2].forEach((angle, i) => {
    turning.rotation.y = angle;
    paper.drawImage(shot(scene, 300, { reach: 0.86, background: NIGHT }), 900, i * 300);
  });
  return { ...report, cover: packed(cover, "image/webp", 0.9), sheet: packed(sheet, "image/png") };
}

draw(new URLSearchParams(location.search).has("gold")).then(
  (drawn) => (globalThis.done = drawn),
  (error) => (globalThis.done = { error: String(error?.message ?? error) }),
);
