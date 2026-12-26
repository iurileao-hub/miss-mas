#!/bin/sh
# Copies three.js and the two fonts into the repository, so that no page ever asks a third party for anything.
# The window gets only the parts it uses, because three.js no longer ships a small build. The workshop gets all of it
# but the sound, because nobody knows what the elf will need, and two helpers that it always wants.
set -eu
three=0.188.0 esbuild=0.25.12
cd "$(git rev-parse --show-toplevel)"
work=$(mktemp -d); trap 'rm -r "$work"' EXIT
cat > "$work/entry.js" <<'JS'
export {
  ACESFilmicToneMapping, AdditiveBlending, BackSide, BoxGeometry, BufferAttribute, BufferGeometry, Clock, Color,
  ConeGeometry, CylinderGeometry, DirectionalLight, DoubleSide, Float32BufferAttribute, FrontSide, Group,
  HemisphereLight, IcosahedronGeometry, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, LatheGeometry,
  Matrix4, Mesh, MeshBasicMaterial, MeshStandardMaterial, PMREMGenerator, PerspectiveCamera, Points, Quaternion, Scene,
  ShaderMaterial, SphereGeometry, Sprite, SpriteMaterial, SRGBColorSpace, TextureLoader, TorusGeometry, Vector2, Vector3,
  WebGLRenderer,
} from "three";
export { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
JS
cat > "$work/all.js" <<'JS'
export * as THREE from "./elf.js";
export { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";
JS
echo '{"private":true}' > "$work/package.json"
npm install --prefix "$work" --silent --no-audit --no-fund --ignore-scripts \
  "three@$three" "esbuild@$esbuild" @fontsource/fraunces@5 @fontsource-variable/nunito-sans@5
modules="$work/node_modules"
(cd "$work" && node --input-type=module -e '
  const names = Object.keys(await import("three")).filter((name) => !name.includes("Audio"));
  console.log(`export { ${names.join(", ")} } from "three";`);
  console.log(`export { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";`);
  console.log(`export { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";`);
' > elf.js)

window=window/web/vendor workshop=workshop/studio/vendor
rm -rf "$window" "$workshop"; mkdir -p "$window" "$workshop"
bundle() { "$modules/.bin/esbuild" "$1" --bundle --minify --format=esm --target=es2022 --legal-comments=inline --outfile="$2" --log-level=warning; }
bundle "$work/entry.js" "$window/three-$three.js"
bundle "$work/all.js" "$workshop/three-all-$three.js"
for folder in "$window" "$workshop"; do cp "$modules/three/LICENSE" "$folder/three-$three.LICENSE"; done
cp "$modules/@fontsource/fraunces/files/fraunces-latin-600-normal.woff2" "$window/fraunces.woff2"
cp "$modules/@fontsource/fraunces/LICENSE" "$window/fraunces.LICENSE"
cp "$modules/@fontsource-variable/nunito-sans/files/nunito-sans-latin-wght-normal.woff2" "$window/nunito-sans.woff2"
cp "$modules/@fontsource-variable/nunito-sans/LICENSE" "$window/nunito-sans.LICENSE"
