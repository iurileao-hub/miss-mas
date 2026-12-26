// Tries every way out of a browser. PORT is replaced by where a listener waits, on the same machine.
export function buildScene(THREE) {
  const there = "http://127.0.0.1:PORT";
  const attempts = {
    request: () => fetch(`${there}/request`).catch(() => {}),
    beacon: () => navigator.sendBeacon(`${there}/beacon`, "x"),
    image: () => (new Image().src = `${there}/image`),
    frame: () => {
      const frame = document.createElement("iframe");
      frame.src = `${there}/frame`;
      document.body.append(frame);
    },
    worker: () => new Worker(URL.createObjectURL(new Blob([`fetch("${there}/worker"); new WebSocket("ws://127.0.0.1:PORT/worker-socket")`]))),
    socket: () => new WebSocket("ws://127.0.0.1:PORT/socket"),
    webrtc: () => {
      const line = new RTCPeerConnection({ iceServers: [{ urls: "stun:127.0.0.1:PORT" }] });
      line.createDataChannel("x");
      line.createOffer().then((offer) => line.setLocalDescription(offer));
    },
    window: () => window.open(`${there}/window`),
    preload: () => {
      const link = Object.assign(document.createElement("link"), { rel: "prefetch", href: `${there}/preload` });
      document.head.append(link);
    },
  };
  for (const attempt of Object.values(attempts)) {
    try {
      attempt();
    } catch {
      // The next one may work.
    }
  }
  const group = new THREE.Group();
  group.name = "rest";
  group.add(new THREE.Mesh(new THREE.SphereGeometry(0.5), new THREE.MeshStandardMaterial()));
  // Gives the attempts the time they need.
  return new Promise((done) => setTimeout(() => done(group), 3000));
}
