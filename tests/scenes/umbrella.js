// A small scene written by hand, to try the studio without an elf.
export function buildScene(THREE) {
  const group = new THREE.Group();
  const paint = (color, more = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.6, ...more });
  const part = (name) => {
    const child = new THREE.Group();
    child.name = name;
    group.add(child);
    return (geometry, material, x = 0, y = 0, z = 0) => {
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.set(x, y, z);
      child.add(mesh);
      return mesh;
    };
  };
  const rest = part("rest");
  rest(new THREE.CylinderGeometry(0.6, 0.55, 0.06, 40), paint(0xeef3fb), 0, -0.48, 0);
  const fridge = part("fridge");
  const doors = [0.52, 0.32].map((height, i) =>
    new THREE.RoundedBoxGeometry(0.5, height, 0.34, 2, 0.05).toNonIndexed().translate(0, i ? 0.27 : -0.16, 0),
  );
  fridge(THREE.mergeGeometries(doors), paint(0x9fd0c4), -0.1, -0.02, -0.12);
  fridge(new THREE.BoxGeometry(0.03, 0.2, 0.03), paint(0xd9dde3, { metalness: 0.9, roughness: 0.3 }), 0.1, 0.1, 0.07);
  const umbrella = part("umbrella");
  umbrella(new THREE.SphereGeometry(0.26, 24, 10, 0, Math.PI * 2, 0, Math.PI / 2), paint(0xc21f3a, { side: THREE.DoubleSide }), 0.26, 0.2, 0.2);
  umbrella(new THREE.CylinderGeometry(0.015, 0.015, 0.62, 8), paint(0x4a2d1c), 0.26, -0.12, 0.2);
  return group;
}
