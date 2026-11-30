import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export interface WorkbenchEnvHandle {
  group: THREE.Group;
  setDarkMode: (dark: boolean) => void;
  dispose: () => void;
}

/** Generate high-res procedural AAMS self-healing green cutting mat texture */
function createCuttingMatTexture(): THREE.CanvasTexture {
  const w = 2048;
  const h = 1400;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;

  // Classic matte teal-green self-healing mat base
  const grad = ctx.createRadialGradient(w * 0.5, h * 0.5, 100, w * 0.5, h * 0.5, w * 0.65);
  grad.addColorStop(0, "#1c6b4e");
  grad.addColorStop(1, "#14533c");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Subtle fine surface grain
  ctx.fillStyle = "rgba(255,255,255,0.015)";
  for (let i = 0; i < 6000; i++) {
    ctx.fillRect(Math.random() * w, Math.random() * h, 2, 2);
  }

  const pad = 80;
  const gx0 = pad;
  const gy0 = pad;
  const gw = w - pad * 2;
  const gh = h - pad * 2;
  const step = 32; // 10 mm grid

  // Fine 10 mm grid
  ctx.strokeStyle = "rgba(236, 253, 245, 0.22)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let x = gx0; x <= gx0 + gw; x += step) {
    ctx.moveTo(x, gy0);
    ctx.lineTo(x, gy0 + gh);
  }
  for (let y = gy0; y <= gy0 + gh; y += step) {
    ctx.moveTo(gx0, y);
    ctx.lineTo(gx0 + gw, y);
  }
  ctx.stroke();

  // Bold 50 mm major grid
  ctx.strokeStyle = "rgba(236, 253, 245, 0.48)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let x = gx0; x <= gx0 + gw; x += step * 5) {
    ctx.moveTo(x, gy0);
    ctx.lineTo(x, gy0 + gh);
  }
  for (let y = gy0; y <= gy0 + gh; y += step * 5) {
    ctx.moveTo(gx0, y);
    ctx.lineTo(gx0 + gw, y);
  }
  ctx.stroke();

  // Outer border frame
  ctx.strokeStyle = "rgba(236, 253, 245, 0.78)";
  ctx.lineWidth = 3.5;
  ctx.strokeRect(gx0, gy0, gw, gh);

  // Center protractor arcs & 30°/45°/60° reference lines
  const cx = w / 2;
  const cy = h / 2;
  ctx.strokeStyle = "rgba(236, 253, 245, 0.34)";
  ctx.lineWidth = 2;
  for (const r of [160, 280, 400]) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.setLineDash([8, 8]);
  for (const deg of [0, 30, 45, 60, 90, 120, 135, 150]) {
    const rad = (deg * Math.PI) / 180;
    ctx.beginPath();
    ctx.moveTo(cx - Math.cos(rad) * 440, cy - Math.sin(rad) * 440);
    ctx.lineTo(cx + Math.cos(rad) * 440, cy + Math.sin(rad) * 440);
    ctx.stroke();
  }
  ctx.setLineDash([]);

  // Ruler numbers along edges
  ctx.fillStyle = "rgba(236, 253, 245, 0.72)";
  ctx.font = "600 18px ui-monospace, SFMono-Regular, monospace";
  ctx.textAlign = "center";
  let cm = 0;
  for (let x = gx0; x <= gx0 + gw; x += step * 5) {
    ctx.fillText(`${cm}`, x, gy0 - 18);
    ctx.fillText(`${cm}`, x, gy0 + gh + 32);
    cm += 5;
  }

  // Brand silkscreen along front edge
  ctx.font = "700 22px system-ui, sans-serif";
  ctx.textAlign = "left";
  ctx.fillStyle = "rgba(236, 253, 245, 0.62)";
  ctx.fillText("AAMS OPEN-SOURCE ROBOTLAB  ·  A2 SELF-HEALING CUTTING MAT (METRIC mm)", gx0 + 16, gy0 + gh - 18);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/** Generate warm oak/birch workbench wood-grain texture */
function createWoodTexture(): THREE.CanvasTexture {
  const w = 1024;
  const h = 1024;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;

  ctx.fillStyle = "#c89d6c";
  ctx.fillRect(0, 0, w, h);

  // Subtle plank bands + wood grain fibers
  for (let p = 0; p < 8; p++) {
    const py = (p * h) / 8;
    const tone = (p % 2 === 0 ? 1 : -1) * (4 + (p % 3) * 3);
    ctx.fillStyle = `rgb(${200 + tone}, ${157 + tone}, ${108 + tone})`;
    ctx.fillRect(0, py, w, h / 8);
    ctx.fillStyle = "rgba(92, 60, 30, 0.16)";
    ctx.fillRect(0, py, w, 2);
  }

  for (let i = 0; i < 420; i++) {
    const y = Math.random() * h;
    ctx.strokeStyle = i % 3 === 0 ? "rgba(110, 72, 36, 0.12)" : "rgba(245, 222, 188, 0.10)";
    ctx.lineWidth = 1 + Math.random() * 2.5;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.bezierCurveTo(w * 0.33, y + (Math.random() - 0.5) * 14, w * 0.66, y + (Math.random() - 0.5) * 14, w, y);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 2);
  tex.anisotropy = 8;
  return tex;
}

/** Generate crisp live SCADA / Modbus TCP lab monitor screen texture */
function createMonitorScreenTexture(): THREE.CanvasTexture {
  const w = 512;
  const h = 320;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d")!;

  ctx.fillStyle = "#091426";
  ctx.fillRect(0, 0, w, h);

  // Top bar
  ctx.fillStyle = "#0ea5e9";
  ctx.fillRect(0, 0, w, 34);
  ctx.fillStyle = "#04101f";
  ctx.font = "700 16px ui-monospace, monospace";
  ctx.fillText("AAMS ROBOTLAB · MODBUS TCP / SCADA MONITOR", 14, 22);

  // Panels
  ctx.strokeStyle = "#1e40af";
  ctx.lineWidth = 2;
  ctx.strokeRect(14, 48, 232, 130);
  ctx.strokeRect(260, 48, 238, 130);
  ctx.strokeRect(14, 192, 484, 112);

  ctx.fillStyle = "#38bdf8";
  ctx.font = "700 13px ui-monospace, monospace";
  ctx.fillText("CONTROLLER STATUS", 24, 68);
  ctx.fillText("MODBUS TCP REGISTERS", 270, 68);
  ctx.fillText("LIVE TELEMETRY STREAM", 24, 212);

  ctx.fillStyle = "#e2e8f0";
  ctx.font = "12px ui-monospace, monospace";
  ctx.fillText("MCU:   ESP32-WROOM-32", 24, 92);
  ctx.fillText("LINK:  W5500 100BASE-TX", 24, 112);
  ctx.fillStyle = "#34d399";
  ctx.fillText("STATE: READY · 0 FAULTS", 24, 132);
  ctx.fillStyle = "#fbbf24";
  ctx.fillText("PSU:   24.0V / 5.0V OK", 24, 152);

  ctx.fillStyle = "#cbd5e1";
  ctx.fillText("40001  CMD_MODE    0x0001", 270, 92);
  ctx.fillText("40002  SPEED_MM    0x004B", 270, 112);
  ctx.fillText("40003  POS_Z_MM    0x0087", 270, 132);
  ctx.fillText("40004  SENSOR_IO   0x0003", 270, 152);

  // Waveform sparkline
  ctx.strokeStyle = "#22d3ee";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  for (let i = 0; i <= 40; i++) {
    const px = 28 + (i / 40) * 456;
    const py = 260 + Math.sin(i * 0.45) * 18 + Math.cos(i * 0.9) * 8;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.stroke();

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Set up SOTA studio IBL (RoomEnvironment), warm/cool studio lights,
 * grounded oak workbench + green self-healing cutting mat + tactile lab props.
 */
export function setupWorkbenchEnvironment(
  scene: THREE.Scene,
  renderer: THREE.WebGLRenderer
): WorkbenchEnvHandle {
  // 1. Real Studio IBL Reflections (makes Alu, Brass, Chrome & PETG look tactile!)
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = 0.82;

  const dayBg = new THREE.Color(0x232730);
  const nightBg = new THREE.Color(0x090d16);
  scene.background = dayBg.clone();
  scene.fog = new THREE.Fog(0x232730, 1.8, 5.2);

  const group = new THREE.Group();
  scene.add(group);

  // 2. Studio Three-Point Lighting + Crisp 2048x2048 Soft Shadows
  const hemi = new THREE.HemisphereLight(0xf8fafc, 0x334155, 0.72);
  group.add(hemi);

  const key = new THREE.DirectionalLight(0xfff5e8, 2.05);
  key.position.set(0.65, 1.25, 0.75);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.near = 0.2;
  key.shadow.camera.far = 3.2;
  const d = 0.56;
  key.shadow.camera.left = -d;
  key.shadow.camera.right = d;
  key.shadow.camera.top = d;
  key.shadow.camera.bottom = -d;
  key.shadow.bias = -0.00035;
  key.shadow.normalBias = 0.012;
  group.add(key);

  const fill = new THREE.DirectionalLight(0xcbe4ff, 0.75);
  fill.position.set(-0.85, 0.7, 0.4);
  group.add(fill);

  const rim = new THREE.DirectionalLight(0x38bdf8, 0.55);
  rim.position.set(-0.35, 0.9, -0.9);
  group.add(rim);

  // 3. Warm Wood Workbench Tabletop (top surface at Y = -0.0035 m)
  const woodTex = createWoodTexture();
  const deskMat = new THREE.MeshStandardMaterial({
    map: woodTex,
    roughness: 0.62,
    metalness: 0.04,
  });
  const desk = new THREE.Mesh(new THREE.BoxGeometry(1.55, 0.036, 0.98), deskMat);
  desk.position.set(0, -0.0215, -0.04);
  desk.receiveShadow = true;
  group.add(desk);

  // Dark steel workbench legs/frame edge
  const legMat = new THREE.MeshStandardMaterial({ color: 0x1e222b, roughness: 0.55, metalness: 0.5 });
  const frameBar = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.03, 0.92), legMat);
  frameBar.position.set(0, -0.054, -0.04);
  group.add(frameBar);

  // 4. Green Self-Healing Cutting Mat (top surface flush at Y = 0.000 m!)
  const matTex = createCuttingMatTexture();
  const cuttingMat = new THREE.Mesh(
    new THREE.BoxGeometry(0.76, 0.0035, 0.54),
    new THREE.MeshStandardMaterial({
      map: matTex,
      roughness: 0.78,
      metalness: 0.02,
    })
  );
  cuttingMat.position.set(0, -0.00175, 0);
  cuttingMat.receiveShadow = true;
  group.add(cuttingMat);

  // 5. Tactile Grounded Lab Props (positioned cleanly outside machine footprint)
  const chromeMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.16, metalness: 0.94 });
  const handleBlue = new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.38, metalness: 0.1 });
  const rubberBlack = new THREE.MeshStandardMaterial({ color: 0x181c24, roughness: 0.72, metalness: 0.08 });

  // 5a. Hex Screwdriver resting on front-right of wood desk
  const driver = new THREE.Group();
  const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.012, 0.085, 16), handleBlue);
  handle.rotation.z = Math.PI / 2;
  handle.castShadow = true;
  const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.0118, 0.0118, 0.038, 16), rubberBlack);
  grip.rotation.z = Math.PI / 2;
  grip.position.x = -0.012;
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.0022, 0.0022, 0.095, 10), chromeMat);
  shaft.rotation.z = Math.PI / 2;
  shaft.position.x = 0.088;
  shaft.castShadow = true;
  driver.add(handle, grip, shaft);
  driver.position.set(0.46, 0.009, 0.14);
  driver.rotation.y = -0.58;
  group.add(driver);

  // 5b. Magnetic stainless screw dish + scattered M3 bolts
  const dish = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.036, 0.008, 28), chromeMat);
  dish.position.set(0.49, 0.0005, -0.02);
  dish.castShadow = true;
  dish.receiveShadow = true;
  group.add(dish);

  const boltGeo = new THREE.CylinderGeometry(0.0022, 0.0022, 0.014, 8);
  const boltOffsets: [number, number, number][] = [
    [0.48, 0.007, -0.03],
    [0.50, 0.007, -0.01],
    [0.49, 0.007, -0.015],
    [0.43, -0.001, 0.21],
    [0.45, -0.001, 0.23],
  ];
  for (let i = 0; i < boltOffsets.length; i++) {
    const [bx, by, bz] = boltOffsets[i];
    const bolt = new THREE.Mesh(boltGeo, chromeMat);
    bolt.position.set(bx, by, bz);
    bolt.rotation.z = Math.PI / 2;
    bolt.rotation.y = i * 1.1;
    bolt.castShadow = true;
    group.add(bolt);
  }

  // 5c. Compact angled AAMS SCADA / Modbus Lab Monitor at back-right of desk
  const screenTex = createMonitorScreenTexture();
  const monGroup = new THREE.Group();
  const bezelMat = new THREE.MeshStandardMaterial({ color: 0x161a22, roughness: 0.42, metalness: 0.35 });
  const monBody = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.20, 0.014), bezelMat);
  monBody.position.set(0, 0.15, 0);
  monBody.castShadow = true;
  const screenMat = new THREE.MeshStandardMaterial({
    map: screenTex,
    emissive: new THREE.Color(0xffffff),
    emissiveMap: screenTex,
    emissiveIntensity: 0.72,
    roughness: 0.18,
  });
  const monScreen = new THREE.Mesh(new THREE.PlaneGeometry(0.30, 0.182), screenMat);
  monScreen.position.set(0, 0.15, 0.0075);
  const monNeck = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.08, 0.016), bezelMat);
  monNeck.position.set(0, 0.04, -0.01);
  const monFoot = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.008, 0.08), bezelMat);
  monFoot.position.set(0, 0.001, 0.0);
  monFoot.castShadow = true;
  monGroup.add(monBody, monScreen, monNeck, monFoot);
  monGroup.position.set(0.45, -0.003, -0.28);
  monGroup.rotation.y = -0.42;
  group.add(monGroup);

  // 5d. Lab Power Strip at back-left with glowing red switch
  const stripGroup = new THREE.Group();
  const stripBody = new THREE.Mesh(
    new THREE.BoxGeometry(0.21, 0.026, 0.052),
    new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.45, metalness: 0.08 })
  );
  stripBody.position.set(0, 0.01, 0);
  stripBody.castShadow = true;
  const redSwitch = new THREE.Mesh(
    new THREE.BoxGeometry(0.022, 0.008, 0.014),
    new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xef4444,
      emissiveIntensity: 1.4,
      roughness: 0.3,
    })
  );
  redSwitch.position.set(-0.078, 0.024, 0);
  stripGroup.add(stripBody, redSwitch);
  stripGroup.position.set(-0.47, -0.003, -0.24);
  stripGroup.rotation.y = 0.28;
  group.add(stripGroup);

  function setDarkMode(dark: boolean) {
    if (dark) {
      scene.background = nightBg.clone();
      scene.fog = new THREE.Fog(0x090d16, 1.6, 4.8);
      scene.environmentIntensity = 0.22;
      hemi.intensity = 0.16;
      key.intensity = 0.35;
      fill.intensity = 0.18;
      rim.intensity = 0.95;
      screenMat.emissiveIntensity = 1.15;
    } else {
      scene.background = dayBg.clone();
      scene.fog = new THREE.Fog(0x232730, 1.8, 5.2);
      scene.environmentIntensity = 0.82;
      hemi.intensity = 0.72;
      key.intensity = 2.05;
      fill.intensity = 0.75;
      rim.intensity = 0.55;
      screenMat.emissiveIntensity = 0.72;
    }
  }

  function dispose() {
    envTex.dispose();
    pmrem.dispose();
    woodTex.dispose();
    matTex.dispose();
    screenTex.dispose();
  }

  return { group, setDarkMode, dispose };
}
