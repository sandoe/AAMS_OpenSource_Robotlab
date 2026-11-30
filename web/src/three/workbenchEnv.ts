import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export interface WorkbenchEnvHandle {
  group: THREE.Group;
  setDarkMode: (dark: boolean) => void;
  dispose: () => void;
}

/**
 * Clean dark-slate studio stage with RoomEnvironment IBL reflections,
 * crisp 2048x2048 soft shadows, subtle lab grid, and Day/Night lighting toggle.
 */
export function setupWorkbenchEnvironment(
  scene: THREE.Scene,
  renderer: THREE.WebGLRenderer
): WorkbenchEnvHandle {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = 0.85;

  const studioBg = new THREE.Color(0x0b1120);
  const nightBg = new THREE.Color(0x050811);
  scene.background = studioBg.clone();

  const group = new THREE.Group();
  scene.add(group);

  // Studio Three-Point Lighting + Crisp 2048x2048 Soft Shadows
  const hemi = new THREE.HemisphereLight(0xe2e8f0, 0x1e293b, 0.75);
  group.add(hemi);

  const key = new THREE.DirectionalLight(0xfff8f0, 1.95);
  key.position.set(0.65, 1.25, 0.75);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.near = 0.2;
  key.shadow.camera.far = 3.2;
  const d = 0.52;
  key.shadow.camera.left = -d;
  key.shadow.camera.right = d;
  key.shadow.camera.top = d;
  key.shadow.camera.bottom = -d;
  key.shadow.bias = -0.00035;
  key.shadow.normalBias = 0.012;
  group.add(key);

  const fill = new THREE.DirectionalLight(0xcbe4ff, 0.65);
  fill.position.set(-0.85, 0.7, 0.4);
  group.add(fill);

  const rim = new THREE.DirectionalLight(0x38bdf8, 0.75);
  rim.position.set(-0.4, 0.85, -0.85);
  group.add(rim);

  // Subtle Clean Lab Grid + Soft Shadow Receiver Plane
  const grid = new THREE.GridHelper(1.2, 24, 0x334155, 0x1e293b);
  grid.position.y = -0.001;
  group.add(grid);

  const floorPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(2.4, 2.4),
    new THREE.ShadowMaterial({ opacity: 0.42 })
  );
  floorPlane.rotation.x = -Math.PI / 2;
  floorPlane.receiveShadow = true;
  group.add(floorPlane);

  function setDarkMode(dark: boolean) {
    if (dark) {
      scene.background = nightBg.clone();
      scene.environmentIntensity = 0.24;
      hemi.intensity = 0.18;
      key.intensity = 0.42;
      fill.intensity = 0.2;
      rim.intensity = 1.05;
    } else {
      scene.background = studioBg.clone();
      scene.environmentIntensity = 0.85;
      hemi.intensity = 0.75;
      key.intensity = 1.95;
      fill.intensity = 0.65;
      rim.intensity = 0.75;
    }
  }

  function dispose() {
    envTex.dispose();
    pmrem.dispose();
  }

  return { group, setDarkMode, dispose };
}
