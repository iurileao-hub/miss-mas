#!/bin/sh
# Copies three.js and the two fonts into the window, so that no page ever asks a third party for anything.
# three.js no longer ships a small build, so this makes one with only the parts the window uses.
set -eu
three=0.188.0 esbuild=0.25.12
cd "$(git rev-parse --show-toplevel)/window/web"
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
echo '{"private":true}' > "$work/package.json"
npm install --prefix "$work" --silent --no-audit --no-fund --ignore-scripts \
  "three@$three" "esbuild@$esbuild" @fontsource/fraunces@5 @fontsource-variable/nunito-sans@5
modules="$work/node_modules"

rm -rf vendor; mkdir vendor
"$modules/.bin/esbuild" "$work/entry.js" --bundle --minify --format=esm --target=es2022 --legal-comments=inline \
  --outfile="vendor/three-$three.js" --log-level=warning
cp "$modules/three/LICENSE" "vendor/three-$three.LICENSE"
cp "$modules/@fontsource/fraunces/files/fraunces-latin-600-normal.woff2" vendor/fraunces.woff2
cp "$modules/@fontsource/fraunces/LICENSE" vendor/fraunces.LICENSE
cp "$modules/@fontsource-variable/nunito-sans/files/nunito-sans-latin-wght-normal.woff2" vendor/nunito-sans.woff2
cp "$modules/@fontsource-variable/nunito-sans/LICENSE" vendor/nunito-sans.LICENSE
