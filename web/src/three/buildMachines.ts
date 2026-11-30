import * as THREE from "three";
import type { ConfigState } from "../data/machines";
import {
  DELTA_ARM_ANGLES_DEG,
  DELTA_D_YOKE,
  DELTA_PILLAR_ANGLES_DEG,
  DELTA_R_BASE,
  DELTA_Z_TOP,
  SCARA_J1_X,
  SCARA_L1,
  SCARA_L2,
  solveDeltaIK,
  solveScaraIK,
} from "./kinematics";
import { loadSTL, makeMesh } from "./stlCache";

const DEG2RAD = Math.PI / 180;

// Shared industrial PBR materials matching AAMS Cycles RTX 4060 studio palette
function createMaterials() {
  return {
    petgCharcoal: new THREE.MeshStandardMaterial({ color: 0x242a34, roughness: 0.44, metalness: 0.12 }),
    petgNavy: new THREE.MeshStandardMaterial({ color: 0x1b3e66, roughness: 0.36, metalness: 0.16 }),
    petgSky: new THREE.MeshStandardMaterial({ color: 0xf26a1b, roughness: 0.34, metalness: 0.10 }), // Safety Orange accents (grippers/encoder/tensioners)
    petgSlate: new THREE.MeshStandardMaterial({ color: 0xcbd2da, roughness: 0.42, metalness: 0.08 }), // Light-grey PETG chain links / chute contrast
    plaLight: new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.44, metalness: 0.06 }),
    alu: new THREE.MeshStandardMaterial({ color: 0xd8dde5, roughness: 0.22, metalness: 0.90 }),
    brass: new THREE.MeshStandardMaterial({ color: 0xd4a24c, roughness: 0.24, metalness: 0.88 }),
    chrome: new THREE.MeshStandardMaterial({ color: 0xe8edf3, roughness: 0.14, metalness: 0.96 }),
    servoDark: new THREE.MeshStandardMaterial({ color: 0x151922, roughness: 0.48, metalness: 0.22 }),
    amber: new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.32, metalness: 0.24 }),
    emerald: new THREE.MeshStandardMaterial({ color: 0x10b981, roughness: 0.34, metalness: 0.16 }),
    violet: new THREE.MeshStandardMaterial({ color: 0x8b5cf6, roughness: 0.34, metalness: 0.16 }),
    rubberBlue: new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.50, metalness: 0.06 }),
    woodBeam: new THREE.MeshStandardMaterial({ color: 0x9a6234, roughness: 0.72, metalness: 0.04 }),
    redPuck: new THREE.MeshStandardMaterial({ color: 0xe11d48, roughness: 0.34, metalness: 0.08 }),
    greenPuck: new THREE.MeshStandardMaterial({ color: 0x16a34a, roughness: 0.30, metalness: 0.48 }),
    bluePuck: new THREE.MeshStandardMaterial({ color: 0x2563eb, roughness: 0.34, metalness: 0.08 }),
    houseShell: new THREE.MeshStandardMaterial({ color: 0xe5e9f0, roughness: 0.52, metalness: 0.05 }),
    houseDoor: new THREE.MeshStandardMaterial({ color: 0x1b3e66, roughness: 0.38, metalness: 0.12 }),
    houseWin: new THREE.MeshPhysicalMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.48, roughness: 0.10, metalness: 0.08 }),
  };
}

/** Wrap a Z-up mm CAD group into Three.js Y-up meters */
function createCadRoot(): { root: THREE.Group; cad: THREE.Group } {
  const root = new THREE.Group();
  const cad = new THREE.Group();
  cad.rotation.x = -Math.PI / 2; // CAD +Z -> Three +Y, CAD +Y -> Three -Z
  cad.scale.setScalar(0.001); // mm -> meters
  root.add(cad);
  return { root, cad };
}

function makeCable(pts: [number, number, number][], radiusMm: number, colorHex: number): THREE.Mesh {
  const curve = new THREE.CatmullRomCurve3(pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)));
  const geo = new THREE.TubeGeometry(curve, 24, radiusMm, 8, false);
  const mat = new THREE.MeshStandardMaterial({ color: colorHex, roughness: 0.52, metalness: 0.08 });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true;
  mesh.userData.isCable = true;
  return mesh;
}

function makePivotMatrix(pivot: [number, number, number], axis: "X" | "Y" | "Z", deg: number): THREE.Matrix4 {
  const t1 = new THREE.Matrix4().makeTranslation(pivot[0], pivot[1], pivot[2]);
  const r = new THREE.Matrix4();
  const rad = deg * DEG2RAD;
  if (axis === "X") r.makeRotationX(rad);
  else if (axis === "Y") r.makeRotationY(rad);
  else r.makeRotationZ(rad);
  const t2 = new THREE.Matrix4().makeTranslation(-pivot[0], -pivot[1], -pivot[2]);
  return t1.multiply(r).multiply(t2);
}

// ============================================================================
// 1. REAL STL DELTA ROBOT (100% Real OpenCASCADE Meshes + Live 225mm IK!)
// ============================================================================
export interface DeltaHandle {
  root: THREE.Group;
  dragTarget: THREE.Mesh;
  ready: Promise<void>;
  updatePose: (x: number, y: number, z: number, toolActive: boolean, gripperOpen: number) => boolean;
  clearTrail: () => void;
}

export function buildDeltaScene(cfg: ConfigState["delta"]): DeltaHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();

  const bicepGroups: THREE.Group[] = [];
  const forearmGroups: THREE.Group[] = [];
  const effGroup = new THREE.Group();
  cad.add(effGroup);

  // Draggable glowing TCP target sphere
  const dragTarget = new THREE.Mesh(
    new THREE.SphereGeometry(42, 20, 20),
    new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.16,
      wireframe: true,
    })
  );
  dragTarget.position.set(0, 0, -18);
  dragTarget.name = "DELTA_TCP_DRAG";
  effGroup.add(dragTarget);

  // Create arm containers immediately so IK works synchronously
  for (let i = 0; i < 3; i++) {
    const phi = DELTA_ARM_ANGLES_DEG[i] * DEG2RAD;
    const pivot = new THREE.Group();
    pivot.position.set(DELTA_R_BASE * Math.cos(phi), DELTA_R_BASE * Math.sin(phi), DELTA_Z_TOP);
    pivot.rotation.z = phi;
    cad.add(pivot);

    const bGrp = new THREE.Group();
    pivot.add(bGrp);
    bicepGroups.push(bGrp);

    for (let j = 0; j < 2; j++) {
      const fGrp = new THREE.Group();
      cad.add(fGrp);
      forearmGroups.push(fGrp);
    }
  }

  let fingerL: THREE.Group | null = null;
  let fingerR: THREE.Group | null = null;
  let activeGlowRing: THREE.Mesh | null = null;

  // Pen trail
  const trailPts: THREE.Vector3[] = [];
  const trailGeo = new THREE.BufferGeometry();
  cad.add(new THREE.Line(trailGeo, new THREE.LineBasicMaterial({ color: 0x38bdf8 })));

  // Async load all real OpenCASCADE STL parts
  const base = "/models/delta";
  const ready = (async () => {
    const [topG, bicepG, rodG, effG, boxG, lidG] = await Promise.all([
      loadSTL(`${base}/DELTA_01_Top_Motor_Plate.stl`),
      loadSTL(`${base}/DELTA_04_Bicep_Arm_x3.stl`),
      loadSTL(`${base}/DELTA_05_Forearm_Rod_x6.stl`),
      loadSTL(`${base}/DELTA_06_End_Effector_Platform.stl`),
      loadSTL(`${base}/DELTA_10_Control_Box_Base.stl`),
      loadSTL(`${base}/DELTA_11_Control_Box_Lid.stl`),
    ]);

    // DELTA_01 Top Plate
    const topMesh = makeMesh(topG, m.petgCharcoal);
    topMesh.position.set(0, 0, DELTA_Z_TOP);
    cad.add(topMesh);

    // Mount: 3x 2020 Alu Pillars + DELTA_02 Base OR Overhead Brackets + Beam
    if (cfg.mount === "alu2020") {
      const [baseG, pilG] = await Promise.all([
        loadSTL(`${base}/DELTA_02_Base_Sorting_Tray.stl`),
        loadSTL(`${base}/DELTA_03_Frame_Pillar_x3.stl`),
      ]);
      cad.add(makeMesh(baseG, m.petgCharcoal));
      for (const pang of DELTA_PILLAR_ANGLES_DEG) {
        const rad = pang * DEG2RAD;
        const pil = makeMesh(pilG, m.alu);
        pil.position.set(125 * Math.cos(rad), 125 * Math.sin(rad), 0);
        pil.rotation.z = rad;
        cad.add(pil);
      }
      // 3 sorting pucks in DELTA_02 bowls
      const bowls: [number, number, THREE.Material][] = [
        [-28, -8, m.redPuck],
        [6, -23, m.greenPuck],
        [40, -8, m.bluePuck],
      ];
      for (const [bx, by, bmat] of bowls) {
        const puck = new THREE.Mesh(new THREE.CylinderGeometry(17, 17, 16, 24), bmat);
        puck.rotation.x = Math.PI / 2;
        puck.position.set(bx, by, 14);
        puck.castShadow = true;
        cad.add(puck);
      }
      // Control Box at floor on 180° pillar
      const bMesh = makeMesh(boxG, m.petgNavy);
      bMesh.position.set(-195, 0, 0);
      bMesh.rotation.z = Math.PI / 2;
      const lMesh = makeMesh(lidG, m.petgSky);
      lMesh.position.set(-195, 0, 36.2);
      lMesh.rotation.z = Math.PI / 2;
      cad.add(bMesh, lMesh);
    } else {
      const [brkG, clipG] = await Promise.all([
        loadSTL(`${base}/DELTA_13_Overhead_Mount_Bracket_x3.stl`),
        loadSTL(`${base}/DELTA_14_ControlBox_Wall_Clip.stl`),
      ]);
      for (const pang of DELTA_PILLAR_ANGLES_DEG) {
        const rad = pang * DEG2RAD;
        const brk = makeMesh(brkG, m.amber);
        brk.position.set(125 * Math.cos(rad), 125 * Math.sin(rad), DELTA_Z_TOP);
        brk.rotation.order = "ZYX";
        brk.rotation.z = rad;
        brk.rotation.x = -Math.PI / 2;
        cad.add(brk);
      }
      // Overhead wood beam
      const beam = new THREE.Mesh(new THREE.BoxGeometry(360, 340, 26), m.woodBeam);
      beam.position.set(0, 0, DELTA_Z_TOP + 78);
      cad.add(beam);

      // Wall-mounted control box up near overhead beam
      const clip = makeMesh(clipG, m.amber);
      clip.position.set(-195, 0, DELTA_Z_TOP + 52);
      const bMesh = makeMesh(boxG, m.petgNavy);
      bMesh.position.set(-195, 0, DELTA_Z_TOP + 18);
      bMesh.rotation.z = Math.PI / 2;
      const lMesh = makeMesh(lidG, m.petgSky);
      lMesh.position.set(-195, 0, DELTA_Z_TOP + 54.2);
      lMesh.rotation.z = Math.PI / 2;
      cad.add(clip, bMesh, lMesh);
    }

    if (cfg.plc24v) {
      const plcZ = cfg.mount === "overhead" ? DELTA_Z_TOP + 36 : 18;
      const plc = new THREE.Mesh(new THREE.BoxGeometry(24, 56, 26), m.amber);
      plc.position.set(-195, 86, plcZ);
      cad.add(plc);
    }

    // 3x Real Bicep Arms + Physical MG996R Servos w/ Red 25T Horns + 625ZZ Bearings + Routed Cables!
    const boxZ = cfg.mount === "overhead" ? DELTA_Z_TOP + 36 : 22;
    const redHornMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.3, metalness: 0.72 });
    for (let i = 0; i < 3; i++) {
      bicepGroups[i].add(makeMesh(bicepG, m.petgNavy));
      // Red 25T aluminum servo horn + chrome 625ZZ counter-bearing at shoulder pivot
      const horn = new THREE.Mesh(new THREE.BoxGeometry(24, 5, 8), redHornMat);
      horn.position.set(10, -14, 0);
      const bearing = new THREE.Mesh(new THREE.CylinderGeometry(8, 8, 5, 18), m.chrome);
      bearing.position.set(0, 14, 0);
      bicepGroups[i].add(horn, bearing);

      const phi = DELTA_ARM_ANGLES_DEG[i] * DEG2RAD;
      // Physical MG996R shoulder servo body
      const srv = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 38), m.servoDark);
      srv.position.set(
        (DELTA_R_BASE - 8) * Math.cos(phi) - 14 * Math.sin(phi),
        (DELTA_R_BASE - 8) * Math.sin(phi) + 14 * Math.cos(phi),
        DELTA_Z_TOP + 2
      );
      srv.rotation.z = phi;
      srv.castShadow = true;
      cad.add(srv);

      // Servo cable routed from each servo to 180° pillar (-125, 0) and down/across to DELTA_10 (-160, 0, boxZ)
      const sx = (DELTA_R_BASE - 15) * Math.cos(phi);
      const sy = (DELTA_R_BASE - 15) * Math.sin(phi);
      const cableColors = [0x111827, 0xd97706, 0x334155];
      cad.add(
        makeCable(
          [
            [sx, sy, DELTA_Z_TOP + 6],
            [-75, sy * 0.45, DELTA_Z_TOP + 10],
            [-135, (i - 1) * 6, DELTA_Z_TOP - 8],
            [-138, (i - 1) * 6, (DELTA_Z_TOP + boxZ) * 0.5],
            [-152, (i - 1) * 8, boxZ + 12],
          ],
          2.0,
          cableColors[i]
        )
      );
    }
    // W5500 Ethernet LAN cable + 5V Power cable entering DELTA_10
    cad.add(
      makeCable([[-242, -20, boxZ + 14], [-275, -35, boxZ + 10], [-305, -55, Math.max(4, boxZ - 14)]], 2.6, 0x2563eb),
      makeCable([[-242, 20, boxZ + 14], [-275, 35, boxZ + 10], [-305, 50, Math.max(4, boxZ - 14)]], 2.4, 0x111827)
    );
    // Blue PU Vacuum Hose or Power Lead when Suction / Magnet is active
    if (cfg.tool === "suction") {
      cad.add(
        makeCable(
          [
            [0, 0, 155],
            [-28, 12, 235],
            [-110, 18, DELTA_Z_TOP - 20],
            [-165, 24, boxZ + 20],
          ],
          2.2,
          0x0ea5e9
        )
      );
    } else if (cfg.tool === "magnet") {
      cad.add(
        makeCable(
          [
            [0, 0, 155],
            [-24, -12, 235],
            [-110, -16, DELTA_Z_TOP - 20],
            [-165, -20, boxZ + 20],
          ],
          1.8,
          0xf59e0b
        )
      );
    }
    for (let k = 0; k < 6; k++) {
      forearmGroups[k].add(makeMesh(rodG, m.petgCharcoal));
      // Full chrome POS3 spherical rod-end shanks + brass swivel balls (0 mm air gap!)
      for (const zEnd of [0, 225]) {
        const sgn = zEnd === 0 ? 1 : -1;
        const eye = new THREE.Mesh(new THREE.CylinderGeometry(5.5, 5.5, 6, 16), m.chrome);
        eye.position.set(0, 0, zEnd);
        const ball = new THREE.Mesh(new THREE.SphereGeometry(4.2, 12, 12), m.brass);
        ball.position.set(0, 0, zEnd);
        const shank = new THREE.Mesh(new THREE.CylinderGeometry(3.2, 3.2, 16, 12), m.chrome);
        shank.rotation.x = Math.PI / 2;
        shank.position.set(0, 0, zEnd + sgn * 9);
        forearmGroups[k].add(eye, ball, shank);
      }
    }

    // Real DELTA_06 End-Effector
    effGroup.add(makeMesh(effG, m.petgCharcoal));

    // Real Selected Tool on DELTA_06
    if (cfg.tool === "gripper") {
      const [gbG, gfG] = await Promise.all([
        loadSTL(`${base}/DELTA_07_Mini_Parallel_Gripper_Body.stl`),
        loadSTL(`${base}/DELTA_08_Gripper_Fingers_L_R.stl`),
      ]);
      const body = makeMesh(gbG, m.petgNavy);
      body.position.set(0, 0, -3.6);
      effGroup.add(body);

      fingerL = new THREE.Group();
      const fLMesh = makeMesh(gfG, m.petgSky);
      fLMesh.rotation.z = Math.PI;
      fingerL.add(fLMesh);
      fingerL.position.set(-10, 0, -24.8);

      fingerR = new THREE.Group();
      fingerR.add(makeMesh(gfG, m.petgSky));
      fingerR.position.set(10, 0, -24.8);
      effGroup.add(fingerL, fingerR);
    } else if (cfg.tool === "suction") {
      const sucG = await loadSTL(`${base}/DELTA_12_Suction_Cup_Tool_Adapter.stl`);
      const adp = makeMesh(sucG, m.petgSky);
      adp.position.set(0, 0, -3.5);
      effGroup.add(adp);

      const cup = new THREE.Mesh(new THREE.CylinderGeometry(5, 13, 12, 24), m.rubberBlue);
      cup.rotation.x = Math.PI / 2;
      cup.position.set(0, 0, -27);
      effGroup.add(cup);

      activeGlowRing = new THREE.Mesh(
        new THREE.TorusGeometry(16, 2.2, 12, 28),
        new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.0 })
      );
      activeGlowRing.position.set(0, 0, -34);
      effGroup.add(activeGlowRing);
    } else if (cfg.tool === "magnet") {
      const magG = await loadSTL(`${base}/DELTA_15_Electromagnet_Tool_Adapter.stl`);
      const adp = makeMesh(magG, m.amber);
      adp.position.set(0, 0, -3.5);
      effGroup.add(adp);

      const coil = new THREE.Mesh(new THREE.CylinderGeometry(10, 10, 15, 24), m.chrome);
      coil.rotation.x = Math.PI / 2;
      coil.position.set(0, 0, -22);
      effGroup.add(coil);

      activeGlowRing = new THREE.Mesh(
        new THREE.TorusGeometry(17, 2.5, 12, 28),
        new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.0 })
      );
      activeGlowRing.position.set(0, 0, -31);
      effGroup.add(activeGlowRing);
    } else if (cfg.tool === "pen") {
      const penG = await loadSTL(`${base}/DELTA_16_Pen_Plotter_Tool_Adapter.stl`);
      const adp = makeMesh(penG, m.emerald);
      adp.position.set(0, 0, -3.5);
      effGroup.add(adp);

      const penBody = new THREE.Mesh(new THREE.CylinderGeometry(5.5, 5.5, 52, 16), m.servoDark);
      penBody.rotation.x = Math.PI / 2;
      penBody.position.set(0, 0, -18);
      const penTip = new THREE.Mesh(new THREE.ConeGeometry(4.5, 10, 16), m.petgSky);
      penTip.rotation.x = -Math.PI / 2;
      penTip.position.set(0, 0, -49);
      effGroup.add(penBody, penTip);
    }
  })();

  const zAxis = new THREE.Vector3(0, 0, 1);

  function updatePose(x: number, y: number, z: number, toolActive: boolean, gripperOpen: number) {
    const ik = solveDeltaIK(x, y, z);
    if (!ik.valid) return false;

    effGroup.position.set(x, y, z);

    for (let i = 0; i < 3; i++) {
      // Positive theta pitches bicep DOWN -> Ry(+theta) in CAD Z-up frame
      bicepGroups[i].rotation.y = ik.thetasRad[i];

      const phi = DELTA_ARM_ANGLES_DEG[i] * DEG2RAD;
      const tx = -Math.sin(phi);
      const ty = Math.cos(phi);
      const [ex, ey, ez] = ik.elbows[i];
      const [wx, wy, wz] = ik.wrists[i];

      for (let j = 0; j < 2; j++) {
        const sgn = j === 0 ? -1 : 1;
        const off = sgn * (DELTA_D_YOKE / 2);
        const pTop = new THREE.Vector3(ex + tx * off, ey + ty * off, ez);
        const pBot = new THREE.Vector3(wx + tx * off, wy + ty * off, wz);
        const dir = new THREE.Vector3().subVectors(pTop, pBot).normalize();
        const grp = forearmGroups[i * 2 + j];
        grp.position.copy(pBot);
        grp.quaternion.setFromUnitVectors(zAxis, dir);
      }
    }

    if (fingerL && fingerR) {
      const openMm = 6 + gripperOpen * 14;
      fingerL.position.x = -openMm;
      fingerR.position.x = openMm;
    }

    if (activeGlowRing) {
      (activeGlowRing.material as THREE.MeshBasicMaterial).opacity = toolActive ? 0.9 : 0.0;
    }

    if (cfg.tool === "pen" && toolActive) {
      const pt = new THREE.Vector3(x, y, z - 52);
      const last = trailPts[trailPts.length - 1];
      if (!last || last.distanceTo(pt) > 3) {
        trailPts.push(pt);
        if (trailPts.length > 350) trailPts.shift();
        trailGeo.setFromPoints(trailPts);
      }
    }

    return true;
  }

  updatePose(0, 0, 145, false, 0.55);

  return {
    root,
    dragTarget,
    ready,
    updatePose,
    clearTrail: () => {
      trailPts.length = 0;
      trailGeo.setFromPoints([]);
    },
  };
}

// ============================================================================
// 2. REAL STL 6-DOF ROBOT (20 Real OpenCASCADE Parts + J1..J6 Kinematics!)
// ============================================================================
export interface Dof6Handle {
  root: THREE.Group;
  jointHandles: { name: string; index: number; mesh: THREE.Mesh }[];
  ready: Promise<void>;
  updateJoints: (deg: [number, number, number, number, number, number], toolActive: boolean, gripperOpen: number) => void;
}

export function buildDof6Scene(cfg: ConfigState["dof6"]): Dof6Handle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  const jointHandles: { name: string; index: number; mesh: THREE.Mesh }[] = [];

  // Exact CAD-to-World base transform (from stl_mechanics.py):
  // T_base = Rx(90°) @ T(190, 76, 182.5)
  const T_base = new THREE.Matrix4()
    .makeRotationX(Math.PI / 2)
    .multiply(new THREE.Matrix4().makeTranslation(190, 76, 182.5));

  const gBase = new THREE.Group();
  const gJ1 = new THREE.Group();
  const gJ2 = new THREE.Group();
  const gJ3 = new THREE.Group();
  const gJ4 = new THREE.Group();
  const gJ5 = new THREE.Group();
  const gJ6 = new THREE.Group();
  for (const g of [gBase, gJ1, gJ2, gJ3, gJ4, gJ5, gJ6]) {
    g.matrixAutoUpdate = false;
    cad.add(g);
  }

  let vacRing: THREE.Mesh | null = null;
  const base = "/models/dof6";

  const ready = (async () => {
    const names = [
      "MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2",
      "B1", "B2", "M1", "M2", "F1", "F2",
      "J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE",
    ];
    const geos = await Promise.all(names.map((n) => loadSTL(`${base}/${n}.stl`)));
    const map = Object.fromEntries(names.map((n, i) => [n, geos[i]]));

    // Static base + ESP32/PCA9685 electronics inside MB1 + smoked acrylic window + USB/5V cables
    for (const n of ["MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2"]) {
      gBase.add(makeMesh(map[n], n.startsWith("MB") ? m.petgCharcoal : m.petgNavy));
    }
    const pcaPcb = new THREE.Mesh(
      new THREE.BoxGeometry(62, 4, 25),
      new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.42, metalness: 0.15 })
    );
    pcaPcb.position.set(-140, -64, -182.5);
    const espPcb = new THREE.Mesh(
      new THREE.BoxGeometry(52, 4, 28),
      new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.45, metalness: 0.15 })
    );
    espPcb.position.set(-140, -54, -182.5);
    const j1Servo = new THREE.Mesh(new THREE.BoxGeometry(40, 38, 20), m.servoDark);
    j1Servo.position.set(-190, -56, -182.5);
    const j2BearingL = new THREE.Mesh(new THREE.CylinderGeometry(14, 14, 7, 20), m.brass);
    j2BearingL.rotation.x = Math.PI / 2;
    j2BearingL.position.set(-190, 0, -148);
    const j2BearingR = j2BearingL.clone();
    j2BearingR.position.set(-190, 0, -217);
    gBase.add(pcaPcb, espPcb, j1Servo);
    gJ1.add(j2BearingL, j2BearingR);
    gBase.add(
      makeCable([[-250, -58, -182.5], [-290, -64, -195], [-330, -72, -210]], 2.5, 0x111827),
      makeCable([[-250, -58, -165], [-290, -64, -155], [-330, -72, -145]], 2.2, 0x2563eb)
    );
    if (cfg.plc24v) {
      const plc = new THREE.Mesh(new THREE.BoxGeometry(24, 28, 52), m.amber);
      plc.position.set(-100, -52, -182.5);
      gBase.add(plc);
    }

    // J1..J6 articulated links + physical servos + routed servo cable loom along upper arm & forearm
    for (const n of ["B1", "B2"]) gJ1.add(makeMesh(map[n], m.petgCharcoal));
    for (const n of ["M1", "M2"]) gJ2.add(makeMesh(map[n], m.petgNavy));
    const j3Bearing = new THREE.Mesh(new THREE.CylinderGeometry(12, 12, 6, 18), m.brass);
    j3Bearing.rotation.x = Math.PI / 2;
    j3Bearing.position.set(-100, 0, -155);
    gJ2.add(j3Bearing);
    gJ2.add(makeCable([[-185, -10, -162], [-150, 8, -158], [-108, 6, -162]], 2.2, 0x111827));
    for (const n of ["F1", "F2"]) gJ3.add(makeMesh(map[n], m.petgCharcoal));
    gJ3.add(makeCable([[-108, 6, -164], [-145, 24, -164], [-182, 34, -166]], 2.0, 0x111827));
    gJ4.add(makeMesh(map["J4_RINNEGAN_ROLL"], m.petgNavy));
    gJ5.add(makeMesh(map["J5_RINNEGAN_WRIST"], m.petgCharcoal));
    gJ6.add(makeMesh(map["J6_QUICK_CHANGE"], m.brass));

    // Interactive draggable joint indicator rings on J1, J2, J3, J5
    const addRing = (grp: THREE.Group, pos: [number, number, number], rot: [number, number, number], r: number, name: string, idx: number) => {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(r, 2.5, 10, 28), m.amber);
      ring.position.set(pos[0], pos[1], pos[2]);
      ring.rotation.set(rot[0], rot[1], rot[2]);
      grp.add(ring);
      jointHandles.push({ name, index: idx, mesh: ring });
    };
    addRing(gJ1, [-190, -33, -182.5], [Math.PI / 2, 0, 0], 56, "J1 Base", 0);
    addRing(gJ2, [-190, 0, -148], [0, 0, 0], 26, "J2 Skulder", 1);
    addRing(gJ3, [-100, 0, -155], [0, 0, 0], 22, "J3 Albue", 2);
    addRing(gJ5, [-182.7, 35.5, -162], [0, 0, 0], 18, "J5 Pitch", 4);

    // Selected J6 Tool
    if (cfg.tool === "gripper") {
      const [g1, g2, g3, g4] = await Promise.all(
        ["G1", "G2", "G3", "G4"].map((n) => loadSTL(`${base}/${n}.stl`))
      );
      gJ6.add(makeMesh(g1, m.petgSky));
      gJ6.add(makeMesh(g2, m.petgNavy));
      gJ6.add(makeMesh(g3, m.petgSky));
      gJ6.add(makeMesh(g4, m.petgSky));
    } else if (cfg.tool === "suction") {
      const sucG = await loadSTL(`${base}/DOF6_OPT_01_Suction_Cup_Tool.stl`);
      const toolGrp = new THREE.Group();
      toolGrp.position.set(-245, 35.617, -182.364);
      toolGrp.rotation.y = -Math.PI / 2;
      toolGrp.add(makeMesh(sucG, m.petgSky));
      const cup = new THREE.Mesh(new THREE.CylinderGeometry(5, 12, 12, 20), m.rubberBlue);
      cup.rotation.x = Math.PI / 2;
      cup.position.set(0, 0, 36);
      toolGrp.add(cup);
      vacRing = new THREE.Mesh(
        new THREE.TorusGeometry(15, 2.2, 12, 24),
        new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0 })
      );
      vacRing.position.set(0, 0, 44);
      toolGrp.add(vacRing);
      gJ6.add(toolGrp);
    } else {
      const penG = await loadSTL(`${base}/DOF6_OPT_02_Pen_Calibration_Tool.stl`);
      const toolGrp = new THREE.Group();
      toolGrp.position.set(-245, 35.617, -182.364);
      toolGrp.rotation.y = -Math.PI / 2;
      toolGrp.add(makeMesh(penG, m.emerald));
      const pen = new THREE.Mesh(new THREE.CylinderGeometry(5, 5, 52, 16), m.servoDark);
      pen.rotation.x = Math.PI / 2;
      pen.position.set(0, 0, 44);
      toolGrp.add(pen);
      gJ6.add(toolGrp);
    }
  })();

  function updateJoints(
    deg: [number, number, number, number, number, number],
    toolActive: boolean,
    _gripperOpen: number
  ) {
    const T1 = T_base.clone().multiply(makePivotMatrix([-190, -33, -182.5], "Y", deg[0]));
    const T2 = T1.clone().multiply(makePivotMatrix([-190, 0, -182.5], "Z", deg[1]));
    const T3 = T2.clone().multiply(makePivotMatrix([-100, 0, -182.5], "Z", deg[2]));
    const T4 = T3.clone().multiply(makePivotMatrix([-152, 35.5, -182.5], "X", deg[3]));
    const T5 = T4.clone().multiply(makePivotMatrix([-182.703, 35.5, -182.5], "Z", deg[4]));
    const T6 = T5.clone().multiply(makePivotMatrix([-236, 35.5, -182.5], "X", deg[5]));

    gBase.matrix.copy(T_base);
    gJ1.matrix.copy(T1);
    gJ2.matrix.copy(T2);
    gJ3.matrix.copy(T3);
    gJ4.matrix.copy(T4);
    gJ5.matrix.copy(T5);
    gJ6.matrix.copy(T6);

    if (vacRing) {
      (vacRing.material as THREE.MeshBasicMaterial).opacity = toolActive ? 0.9 : 0;
    }
  }

  updateJoints([15, -18, 28, 0, -15, 0], false, 0.5);

  return { root, jointHandles, ready, updateJoints };
}

// ============================================================================
// 3. REAL STL MODULAR CONVEYOR REV K2 (All 14 Real Parts + 44 Chain Links + Sensors!)
// ============================================================================
export interface ConveyorSensorStatus {
  encoderPulses: number;
  irBlocked: boolean;
  metalDetected: boolean;
  colorDetected: string;
  tofHeightMm: number;
  ultrasonicDetected: boolean;
}

export interface ConveyorHandle {
  root: THREE.Group;
  ready: Promise<void>;
  step: (dt: number, speedMmPerSec: number) => ConveyorSensorStatus;
}

export function buildConveyorScene(cfg: ConfigState["conveyor"]): ConveyorHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  // Center conveyor along X (center_dist = 240 -> shift -120)
  const asm = new THREE.Group();
  asm.position.set(-120, 0, 0);
  cad.add(asm);

  const CENTER_DIST = 240;
  const DECK_Z = 82;
  const R_POLY = 15 / (2 * Math.sin(15 * DEG2RAD)); // 28.978 mm

  const driveGrp = new THREE.Group();
  driveGrp.position.set(0, 0, DECK_Z);
  const idlerGrp = new THREE.Group();
  idlerGrp.position.set(CENTER_DIST, 0, DECK_Z);
  const encGrp = new THREE.Group();
  encGrp.position.set(CENTER_DIST, 52.5, DECK_Z);
  asm.add(driveGrp, idlerGrp, encGrp);

  const linkGroups: THREE.Group[] = [];
  const N_LINKS = 44;
  for (let i = 0; i < N_LINKS; i++) {
    const g = new THREE.Group();
    asm.add(g);
    linkGroups.push(g);
  }

  // 3 Real Puck containers
  const pucks = [
    { x: 25, color: "RØD", metal: false, grp: new THREE.Group(), mat: m.redPuck },
    { x: 115, color: "GRØN (METAL)", metal: true, grp: new THREE.Group(), mat: m.greenPuck },
    { x: 205, color: "BLÅ", metal: false, grp: new THREE.Group(), mat: m.bluePuck },
  ];
  for (const p of pucks) asm.add(p.grp);

  // Exact CAD sensor X positions matching CONV_07 built-in seats (TCS34725 @ X=110, M12 @ X=135)
  const irX = 120;
  const tcsX = 110;
  const m12X = 135;
  const tofX = 192;
  const usX = 52;

  const irBeam = new THREE.Mesh(
    new THREE.CylinderGeometry(1.1, 1.1, 66, 8),
    new THREE.MeshBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0.55 })
  );
  irBeam.position.set(irX, 0, 122);
  asm.add(irBeam);

  let m12Led: THREE.MeshBasicMaterial | null = null;
  let tcsLed: THREE.MeshBasicMaterial | null = null;
  let tofBeam: THREE.Mesh | null = null;
  let usCone: THREE.MeshBasicMaterial | null = null;

  const base = "/models/conveyor";
  const ready = (async () => {
    const names = [
      "CONV_01_Frame_Side_L",
      "CONV_02_Frame_Side_R",
      "CONV_03_Motor_Mount",
      "CONV_04_Drive_Sprocket_12T",
      "CONV_05_Idler_Sprocket_12T",
      "CONV_06_Chain_Link",
      "CONV_07_Sensor_Gantry",
      "CONV_08_Encoder_Wheel_20Slot",
      "CONV_09_Electronics_Box_ESP32",
      "CONV_10_Sorting_Chute_End",
      "CONV_11_Support_Leg_x2",
      "CONV_12_Workpiece_Puck_35mm",
      "CONV_13_Electronics_Box_Lid",
      "CONV_14_Tensioner_Slider_x2",
    ];
    const geos = await Promise.all(names.map((n) => loadSTL(`${base}/${n}.stl`)));
    const map = Object.fromEntries(names.map((n, i) => [n, geos[i]]));

    // 2x 2020 V-Slot Alu Rails
    for (const sy of [-36, 36]) {
      const rail = new THREE.Mesh(new THREE.BoxGeometry(200, 20, 20), m.alu);
      rail.position.set(120, sy, 56);
      rail.castShadow = true;
      asm.add(rail);
    }

    const place = (geo: THREE.BufferGeometry, mat: THREE.Material, pos: [number, number, number], rot?: [number, number, number]) => {
      const mesh = makeMesh(geo, mat);
      mesh.position.set(pos[0], pos[1], pos[2]);
      if (rot) mesh.rotation.set(rot[0], rot[1], rot[2]);
      asm.add(mesh);
      return mesh;
    };

    place(map["CONV_01_Frame_Side_L"], m.petgCharcoal, [0, -29, DECK_Z]);
    place(map["CONV_02_Frame_Side_R"], m.petgCharcoal, [0, 29, DECK_Z]);
    place(map["CONV_14_Tensioner_Slider_x2"], m.petgSky, [CENTER_DIST, -29, DECK_Z], [Math.PI, 0, 0]);
    place(map["CONV_14_Tensioner_Slider_x2"], m.petgSky, [CENTER_DIST, 29, DECK_Z]);
    place(map["CONV_03_Motor_Mount"], m.petgNavy, [0, -53, DECK_Z]);
    // Realistic 2-tone NEMA 17 Motor (black stator + silver endcaps + 5x8 mm flex coupler) + Ø8 mm shafts + 608ZZ bearings
    const nemaStator = new THREE.Mesh(new THREE.BoxGeometry(42, 24, 42), m.servoDark);
    nemaStator.position.set(0, -84, DECK_Z);
    const nemaCapFront = new THREE.Mesh(new THREE.BoxGeometry(42, 8, 42), m.alu);
    nemaCapFront.position.set(0, -68, DECK_Z);
    const nemaCapBack = new THREE.Mesh(new THREE.BoxGeometry(42, 8, 42), m.alu);
    nemaCapBack.position.set(0, -100, DECK_Z);
    const coupler = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 25, 20), m.alu);
    coupler.position.set(0, -49, DECK_Z);
    asm.add(nemaStator, nemaCapFront, nemaCapBack, coupler);
    for (const sx of [0, CENTER_DIST]) {
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 96, 16), m.chrome);
      shaft.position.set(sx, sx === 0 ? -4 : 6, DECK_Z);
      asm.add(shaft);
      for (const by of [-29, 29]) {
        const b608 = new THREE.Mesh(new THREE.CylinderGeometry(11, 11, 7, 18), m.chrome);
        b608.position.set(sx, by, DECK_Z);
        asm.add(b608);
      }
    }
    asm.add(
      makeCable([[0, -82, 60], [18, -76, 38], [55, -56, 24], [85, -38, 18]], 2.2, 0x111827),
      // W5500 Ethernet LAN + 12V/24V Power into CONV_09
      makeCable([[120, -48, 16], [120, -82, 12], [132, -118, 6]], 2.6, 0x2563eb),
      makeCable([[145, -48, 16], [156, -82, 12], [172, -112, 6]], 2.2, 0x111827)
    );

    // Physical FC-03 Optical Fork Sensor straddling CONV_08 20-slot Encoder Wheel + cable
    const fc03 = new THREE.Mesh(new THREE.BoxGeometry(14, 18, 22), m.servoDark);
    fc03.position.set(CENTER_DIST + 14, 52.5, DECK_Z + 12);
    asm.add(fc03);
    asm.add(makeCable([[CENTER_DIST + 14, 52.5, DECK_Z], [220, 48, 42], [170, 38, 22], [148, 24, 18]], 1.6, 0x334155));

    place(map["CONV_07_Sensor_Gantry"], m.petgNavy, [120, 0, 89.5]);
    // Physical IR emitter/receiver pods on CONV_07 gantry + cable to CONV_09
    for (const sy of [-31, 31]) {
      const irPod = new THREE.Mesh(new THREE.BoxGeometry(10, 10, 14), m.servoDark);
      irPod.position.set(120, sy, 122);
      asm.add(irPod);
    }
    asm.add(makeCable([[120, 34, 118], [120, 44, 72], [120, 38, 32], [120, 26, 18]], 1.6, 0x111827));
    place(map["CONV_09_Electronics_Box_ESP32"], m.petgNavy, [120, 0, 0]);
    place(map["CONV_13_Electronics_Box_Lid"], m.petgSky, [120, 0, 32.75]);
    place(map["CONV_10_Sorting_Chute_End"], m.petgSlate, [276.5, 0, 94]);
    place(map["CONV_11_Support_Leg_x2"], m.petgCharcoal, [35, 0, 0]);
    place(map["CONV_11_Support_Leg_x2"], m.petgCharcoal, [205, 0, 0]);

    if (cfg.plc24v) {
      const plc = new THREE.Mesh(new THREE.BoxGeometry(46, 22, 24), m.amber);
      plc.position.set(120, -64, 18);
      asm.add(plc);
    }

    driveGrp.add(makeMesh(map["CONV_04_Drive_Sprocket_12T"], m.petgSky));
    idlerGrp.add(makeMesh(map["CONV_05_Idler_Sprocket_12T"], m.petgSky));
    encGrp.add(makeMesh(map["CONV_08_Encoder_Wheel_20Slot"], m.brass));

    for (const lg of linkGroups) {
      lg.add(makeMesh(map["CONV_06_Chain_Link"], m.petgSlate));
    }
    for (const p of pucks) {
      p.grp.add(makeMesh(map["CONV_12_Workpiece_Puck_35mm"], p.mat));
    }

    // Standard Rev K2 sensors seated DIRECTLY into CONV_07's real molded pockets + optional V-Slot rail sensors!
    if (cfg.sensors.inductiveM12) {
      // LJ12A3-4-Z/BX M12 threaded VERTICALLY right through CONV_07's built-in Ø12.2 mm bore at (X=135, Y=0, Z=152)!
      const cyl = new THREE.Mesh(new THREE.CylinderGeometry(6.0, 6.0, 56, 20), m.chrome);
      cyl.rotation.x = Math.PI / 2;
      cyl.position.set(m12X, 0, 162);
      const tip = new THREE.Mesh(new THREE.CylinderGeometry(5.6, 5.6, 5, 20), m.amber);
      tip.rotation.x = Math.PI / 2;
      tip.position.set(m12X, 0, 134);
      const nutTop = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 4.5, 6), m.brass);
      nutTop.rotation.x = Math.PI / 2;
      nutTop.position.set(m12X, 0, 155.5);
      const nutBot = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 4.5, 6), m.brass);
      nutBot.rotation.x = Math.PI / 2;
      nutBot.position.set(m12X, 0, 140.5);
      asm.add(cyl, tip, nutTop, nutBot);

      m12Led = new THREE.MeshBasicMaterial({ color: 0x334155 });
      const led = new THREE.Mesh(new THREE.SphereGeometry(4.2, 12, 12), m12Led);
      led.position.set(m12X, 0, 191);
      asm.add(led);
      // Cable neatly routed from top of M12 barrel down CONV_07's +Y leg into CONV_09
      asm.add(
        makeCable(
          [
            [m12X, 0, 192],
            [m12X, 26, 198],
            [m12X, 49, 156],
            [m12X, 50, 96],
            [m12X, 42, 42],
            [130, 26, 18],
          ],
          1.8,
          0x111827
        )
      );
    }

    if (cfg.sensors.colorTcs) {
      // TCS34725 RGB PCB seated FLUSH on CONV_07's built-in square pad at (X=110, Y=0, Z=152)!
      const pcb = new THREE.Mesh(
        new THREE.BoxGeometry(20.4, 20.4, 2.6),
        new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.4, metalness: 0.15 })
      );
      pcb.position.set(tcsX, 0, 153.2);
      const header = new THREE.Mesh(new THREE.BoxGeometry(4, 16, 6), m.servoDark);
      header.position.set(tcsX - 7, 0, 157);
      asm.add(pcb, header);

      tcsLed = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.25 });
      const cone = new THREE.Mesh(new THREE.ConeGeometry(14, 24, 16), tcsLed);
      cone.rotation.x = Math.PI / 2;
      cone.position.set(tcsX, 0, 130);
      asm.add(cone);
      // I2C cable neatly routed from TCS34725 across CONV_07 and down -Y leg into CONV_09
      asm.add(
        makeCable(
          [
            [tcsX - 7, 0, 159],
            [tcsX - 7, -34, 160],
            [tcsX - 7, -50, 138],
            [tcsX - 7, -50, 86],
            [tcsX, -42, 38],
            [110, -26, 18],
          ],
          1.6,
          0x10b981
        )
      );
    }

    if (cfg.sensors.tofVl53) {
      // Optional CONV_OPT_03 mounted on vertical riser post bolted to +Y 2020 rail -> aims INWARD at puck height (Z = 123 mm)!
      const riser = new THREE.Mesh(new THREE.BoxGeometry(16, 12, 74), m.petgCharcoal);
      riser.position.set(tofX, 46, 86);
      asm.add(riser);
      const g = await loadSTL(`${base}/CONV_OPT_03_VL53L0X_ToF_Laser_Mount.stl`);
      place(g, m.petgNavy, [tofX, 46, 112], [0, 0, Math.PI]);
      const pcb = new THREE.Mesh(new THREE.BoxGeometry(18, 3.5, 14), m.violet);
      pcb.position.set(tofX, 34, 123);
      asm.add(pcb);
      tofBeam = new THREE.Mesh(
        new THREE.CylinderGeometry(1.1, 1.1, 46, 8),
        new THREE.MeshBasicMaterial({ color: 0xf43f5e, transparent: true, opacity: 0.85 })
      );
      tofBeam.position.set(tofX, 11, 123);
      asm.add(tofBeam);
      asm.add(
        makeCable(
          [
            [tofX, 38, 123],
            [tofX, 52, 112],
            [tofX, 52, 62],
            [162, 44, 28],
            [142, 26, 18],
          ],
          1.5,
          0x0ea5e9
        )
      );
    }

    if (cfg.sensors.ultrasonic) {
      // Optional CONV_OPT_04 mounted on vertical riser post bolted to -Y 2020 rail -> aims INWARD (+Y) at puck height (Z = 124 mm)!
      const riser = new THREE.Mesh(new THREE.BoxGeometry(18, 12, 74), m.petgCharcoal);
      riser.position.set(usX, -46, 86);
      asm.add(riser);
      const g = await loadSTL(`${base}/CONV_OPT_04_HCSR04_Ultrasonic_Mount.stl`);
      place(g, m.petgNavy, [usX, -46, 110], [0, 0, 0]);
      const pcb = new THREE.Mesh(
        new THREE.BoxGeometry(45, 3, 20),
        new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.4 })
      );
      pcb.position.set(usX, -34, 124);
      asm.add(pcb);
      for (const dx of [-13, 13]) {
        const tx = new THREE.Mesh(new THREE.CylinderGeometry(7.6, 7.6, 10, 18), m.chrome);
        tx.position.set(usX + dx, -28, 124);
        asm.add(tx);
      }
      usCone = new THREE.MeshBasicMaterial({ color: 0x818cf8, transparent: true, opacity: 0.2 });
      const cone = new THREE.Mesh(new THREE.ConeGeometry(16, 44, 16), usCone);
      cone.position.set(usX, -4, 124);
      asm.add(cone);
      asm.add(
        makeCable(
          [
            [usX, -38, 124],
            [usX, -52, 112],
            [usX, -52, 60],
            [86, -44, 26],
            [104, -26, 18],
          ],
          1.5,
          0x8b5cf6
        )
      );
    }
  })();

  // Closed stadium path helper for 44 chain links
  const perimTop = CENTER_DIST;
  const perimArc = Math.PI * R_POLY;
  const totalPerim = 2 * perimTop + 2 * perimArc;
  let offsetMm = 0;
  let pulses = 0;

  function sampleStadium(s: number): { x: number; z: number; ang: number } {
    const u = ((s % totalPerim) + totalPerim) % totalPerim;
    if (u < perimTop) {
      return { x: u, z: DECK_Z + R_POLY, ang: 0 };
    }
    if (u < perimTop + perimArc) {
      const a = (u - perimTop) / R_POLY; // 0..pi
      return {
        x: CENTER_DIST + R_POLY * Math.sin(a),
        z: DECK_Z + R_POLY * Math.cos(a),
        ang: a,
      };
    }
    if (u < 2 * perimTop + perimArc) {
      const d = u - (perimTop + perimArc);
      return { x: CENTER_DIST - d, z: DECK_Z - R_POLY, ang: Math.PI };
    }
    const a = (u - (2 * perimTop + perimArc)) / R_POLY;
    return {
      x: -R_POLY * Math.sin(a),
      z: DECK_Z - R_POLY * Math.cos(a),
      ang: Math.PI + a,
    };
  }

  function step(dt: number, speedMmPerSec: number): ConveyorSensorStatus {
    const dx = speedMmPerSec * dt;
    offsetMm = (offsetMm + dx + totalPerim * 10) % totalPerim;
    pulses += Math.abs(dx) * 0.45;

    const rot = offsetMm / R_POLY;
    driveGrp.rotation.y = rot;
    idlerGrp.rotation.y = rot;
    encGrp.rotation.y = rot;

    const stepS = totalPerim / N_LINKS;
    for (let i = 0; i < N_LINKS; i++) {
      const p = sampleStadium(i * stepS + offsetMm);
      linkGroups[i].position.set(p.x, 0, p.z);
      linkGroups[i].rotation.y = p.ang;
    }

    let irBlocked = false;
    let metalDetected = false;
    let colorDetected = "Ingen";
    let tofHeightMm = 0;
    let ultrasonicDetected = false;

    for (const p of pucks) {
      p.x += dx;
      if (p.x > CENTER_DIST + 10) p.x = -10;
      if (p.x < -10) p.x = CENTER_DIST + 10;
      p.grp.position.set(p.x, 0, 114.2);

      if (Math.abs(p.x - irX) < 18) irBlocked = true;
      if (cfg.sensors.inductiveM12 && p.metal && Math.abs(p.x - m12X) < 20) metalDetected = true;
      if (cfg.sensors.colorTcs && Math.abs(p.x - tcsX) < 20) colorDetected = p.color;
      if (cfg.sensors.tofVl53 && Math.abs(p.x - tofX) < 18) tofHeightMm = 18;
      if (cfg.sensors.ultrasonic && Math.abs(p.x - usX) < 22) ultrasonicDetected = true;
    }

    (irBeam.material as THREE.MeshBasicMaterial).color.setHex(irBlocked ? 0x22c55e : 0xef4444);
    if (m12Led) m12Led.color.setHex(metalDetected ? 0xf59e0b : 0x334155);
    if (tcsLed) {
      tcsLed.opacity = colorDetected !== "Ingen" ? 0.65 : 0.2;
      tcsLed.color.setHex(
        colorDetected.startsWith("RØD")
          ? 0xef4444
          : colorDetected.startsWith("GRØN")
          ? 0x22c55e
          : colorDetected.startsWith("BLÅ")
          ? 0x3b82f6
          : 0x38bdf8
      );
    }
    if (tofBeam) {
      tofBeam.scale.set(1, tofHeightMm > 0 ? 0.5 : 1.0, 1);
    }
    if (usCone) usCone.opacity = ultrasonicDetected ? 0.55 : 0.14;

    return {
      encoderPulses: Math.floor(pulses),
      irBlocked,
      metalDetected,
      colorDetected,
      tofHeightMm,
      ultrasonicDetected,
    };
  }

  step(0, 0);
  return { root, ready, step };
}

// ============================================================================
// 4. REAL STL IOT SMART HOUSE (21-Part OpenCASCADE Shell + Real Hinged Door/Window/Damper!)
// ============================================================================
export interface HouseState {
  doorOpen: boolean;
  windowOpen: boolean;
  damperOpen: boolean;
  fanPwm: number;
  heaterOn: boolean;
  rgbHex: number;
  lightsOn: boolean;
}

export interface HouseHandle {
  root: THREE.Group;
  ready: Promise<void>;
  step: (dt: number, st: HouseState) => void;
}

export function buildHouseScene(): HouseHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  // Center house around Y=0 (Y in [0, 180] -> shift -90)
  const asm = new THREE.Group();
  asm.position.set(0, -90, 0);
  cad.add(asm);

  const doorGrp = new THREE.Group();
  doorGrp.matrixAutoUpdate = false;
  const winGrp = new THREE.Group();
  winGrp.matrixAutoUpdate = false;
  const dampGrp = new THREE.Group();
  dampGrp.matrixAutoUpdate = false;
  asm.add(doorGrp, winGrp, dampGrp);

  // Spinning 4010 Fan + Glowing Heater + WS2812B Room Light
  const fanBlades = new THREE.Group();
  fanBlades.position.set(-115, 174, 145);
  for (let i = 0; i < 5; i++) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(16, 4, 4), m.petgSky);
    const a = (i * Math.PI * 2) / 5;
    b.position.set(Math.cos(a) * 8, 0, Math.sin(a) * 8);
    b.rotation.y = a;
    fanBlades.add(b);
  }
  asm.add(fanBlades);

  const heaterMat = new THREE.MeshStandardMaterial({
    color: 0xe2e8f0,
    emissive: 0x000000,
    emissiveIntensity: 0,
  });
  const heater = new THREE.Mesh(new THREE.BoxGeometry(36, 14, 14), heaterMat);
  heater.position.set(-85, 130, 56);
  asm.add(heater);

  const roomLight = new THREE.PointLight(0x38bdf8, 1.0, 0.55);
  roomLight.position.set(0, 90, 105);
  asm.add(roomLight);

  const base = "/models/house";
  const ready = (async () => {
    const [shellG, doorG, winG, dampG] = await Promise.all([
      loadSTL(`${base}/HOUSE_STATIC_SHELL.stl`),
      loadSTL(`${base}/HOUSE_DOOR.stl`),
      loadSTL(`${base}/HOUSE_WINDOW.stl`),
      loadSTL(`${base}/HOUSE_DAMPER.stl`),
    ]);
    asm.add(makeMesh(shellG, m.houseShell));
    doorGrp.add(makeMesh(doorG, m.houseDoor));
    winGrp.add(makeMesh(winG, m.houseWin));
    dampGrp.add(makeMesh(dampG, m.amber));
  })();

  let doorDeg = 0;
  let winDeg = 0;
  let dampDeg = 0;

  function step(dt: number, st: HouseState) {
    doorDeg += ((st.doorOpen ? 85 : 0) - doorDeg) * Math.min(1, dt * 8);
    winDeg += ((st.windowOpen ? 52 : 0) - winDeg) * Math.min(1, dt * 8);
    dampDeg += ((st.damperOpen ? 75 : 0) - dampDeg) * Math.min(1, dt * 8);

    doorGrp.matrix.copy(makePivotMatrix([168, 44, 53], "Z", -doorDeg));
    winGrp.matrix.copy(makePivotMatrix([-168, 78, 105], "Y", -winDeg));
    dampGrp.matrix.copy(makePivotMatrix([-115, 148.645, 209.266], "X", dampDeg));

    fanBlades.rotation.y -= (st.fanPwm / 100) * dt * 24;

    heaterMat.emissive.setHex(st.heaterOn ? 0xff4500 : 0x000000);
    heaterMat.emissiveIntensity = st.heaterOn ? 2.2 : 0;

    roomLight.color.setHex(st.rgbHex);
    roomLight.intensity = st.lightsOn ? 1.6 : 0;
  }

  step(0, {
    doorOpen: false,
    windowOpen: false,
    damperOpen: false,
    fanPwm: 45,
    heaterOn: false,
    rgbHex: 0x38bdf8,
    lightsOn: true,
  });

  return { root, ready, step };
}

// ============================================================================
// 5. REAL STL 4-AXIS SCARA ROBOT (Pakke 5 · RRPR + Live Analytical IK!)
// ============================================================================
export interface ScaraHandle {
  root: THREE.Group;
  dragTarget: THREE.Mesh;
  ready: Promise<void>;
  updatePose: (
    x: number,
    y: number,
    z: number,
    phiDeg: number,
    elbowRight: boolean,
    toolActive: boolean,
    gripperOpen: number
  ) => boolean;
  clearTrail: () => void;
}

export function buildScaraScene(cfg: ConfigState["scara"]): ScaraHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  const isHD = cfg.variant === "heavy_duty";
  const zCarrH = isHD ? 64 : 54;
  const l1H = isHD ? 42 : 32;
  const l2H = isHD ? 36 : 28;
  const redHornMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.3, metalness: 0.72 });
  const dsRedAnodizedMat = new THREE.MeshStandardMaterial({ color: 0xb91c1c, roughness: 0.24, metalness: 0.84 });
  const mgnSealGreenMat = new THREE.MeshStandardMaterial({ color: 0x059669, roughness: 0.42, metalness: 0.14 });
  const darkGrooveMat = new THREE.MeshStandardMaterial({ color: 0x1e2430, roughness: 0.6, metalness: 0.3 });

  // Helper: Red/Black anodized DS3218 20 kg servo (40 x 20 x 40.5 mm)
  const makeDS3218 = (x: number, y: number, z: number): THREE.Group => {
    const g = new THREE.Group();
    const mid = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 22), dsRedAnodizedMat);
    mid.castShadow = true;
    const topCap = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 9.5), m.servoDark);
    topCap.position.z = 15.75;
    topCap.castShadow = true;
    const botCap = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 9), m.servoDark);
    botCap.position.z = -15.5;
    const ears = new THREE.Mesh(new THREE.BoxGeometry(54, 20, 3), m.servoDark);
    ears.position.z = 10;
    g.add(mid, topCap, botCap, ears);
    g.position.set(x, y, z);
    return g;
  };

  // Helper: Chrome 608ZZ ball bearing (OD 22 mm, ID 8 mm, H 7 mm) aligned along Z
  const make608ZZ = (x: number, y: number, z: number): THREE.Group => {
    const g = new THREE.Group();
    const outer = new THREE.Mesh(new THREE.CylinderGeometry(11, 11, 7, 22), m.chrome);
    outer.rotation.x = Math.PI / 2;
    outer.castShadow = true;
    const seal = new THREE.Mesh(new THREE.CylinderGeometry(8.8, 8.8, 7.2, 20), m.servoDark);
    seal.rotation.x = Math.PI / 2;
    const inner = new THREE.Mesh(new THREE.CylinderGeometry(5.6, 5.6, 7.4, 18), m.chrome);
    inner.rotation.x = Math.PI / 2;
    g.add(outer, seal, inner);
    g.position.set(x, y, z);
    return g;
  };

  // Kinematic hierarchy: cad -> zCarriageGroup -> j1Group -> j2Group -> j4Group
  const zCarriageGroup = new THREE.Group();
  cad.add(zCarriageGroup);

  const j1Group = new THREE.Group();
  j1Group.position.set(SCARA_J1_X, 0, zCarrH); // Seated flush on top of SCARA_03 (Z=54) / SCARA_HD_03 (Z=64)
  zCarriageGroup.add(j1Group);

  const j2Group = new THREE.Group();
  j2Group.position.set(SCARA_L1, 0, -l2H); // Underslung cleanly beneath SCARA_04 / SCARA_HD_04
  j1Group.add(j2Group);

  const j4Group = new THREE.Group();
  j4Group.position.set(SCARA_L2, 0, 0);
  j2Group.add(j4Group);

  // Draggable glowing TCP target sphere
  const dragTarget = new THREE.Mesh(
    new THREE.SphereGeometry(36, 20, 20),
    new THREE.MeshBasicMaterial({
      color: 0xa855f7,
      transparent: true,
      opacity: 0.18,
      wireframe: true,
    })
  );
  dragTarget.position.set(0, 0, isHD ? -64 : -56);
  dragTarget.name = "SCARA_TCP_DRAG";
  j4Group.add(dragTarget);

  // Pen trail
  const trailPts: THREE.Vector3[] = [];
  const trailGeo = new THREE.BufferGeometry();
  cad.add(new THREE.Line(trailGeo, new THREE.LineBasicMaterial({ color: 0xa855f7 })));

  // --------------------------------------------------------------------------
  // Static COTS Hardware (Column, Leadscrew, NEMA 17, Coupler, Top 608ZZ, Pucks, Cables)
  // --------------------------------------------------------------------------
  // 1. Brushed 300 mm 2020 V-Slot Aluminum Column at (0, 0), Z = 0..300
  const colBody = new THREE.Mesh(new THREE.BoxGeometry(20, 20, 300), m.alu);
  colBody.position.set(0, 0, 150);
  colBody.castShadow = true;
  colBody.receiveShadow = true;
  cad.add(colBody);
  for (const [gx, gy, gw, gd] of [
    [0, 10.05, 6, 0.3],
    [0, -10.05, 6, 0.3],
    [10.05, 0, 0.3, 6],
    [-10.05, 0, 0.3, 6],
  ]) {
    const slot = new THREE.Mesh(new THREE.BoxGeometry(gw, gd, 298), darkGrooveMat);
    slot.position.set(gx, gy, 150);
    cad.add(slot);
  }

  // 1b. Heavy Duty: Gleaming Chrome MGN12H 300 mm Linear Steel Rail bolted to rear (-X) of 2020 column
  if (isHD) {
    const mgnRail = new THREE.Mesh(new THREE.BoxGeometry(8, 12, 300), m.chrome);
    mgnRail.position.set(-14, 0, 150);
    mgnRail.castShadow = true;
    mgnRail.receiveShadow = true;
    cad.add(mgnRail);

    // M3 mounting counterbore screw heads every 25 mm along the MGN12 rail
    for (let rz = 12.5; rz < 295; rz += 25) {
      const bolt = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 2.6, 1.2, 12), m.servoDark);
      bolt.rotation.z = Math.PI / 2;
      bolt.position.set(-18.1, 0, rz);
      cad.add(bolt);
    }

    // Stainless MGN12H carriage block + signature green end-seals attached to zCarriageGroup
    const mgnBlockGrp = new THREE.Group();
    const blockBody = new THREE.Mesh(new THREE.BoxGeometry(10, 27, 36), m.chrome);
    blockBody.castShadow = true;
    const sealTop = new THREE.Mesh(new THREE.BoxGeometry(10.4, 27.4, 4.8), mgnSealGreenMat);
    sealTop.position.z = 20.4;
    const sealBot = new THREE.Mesh(new THREE.BoxGeometry(10.4, 27.4, 4.8), mgnSealGreenMat);
    sealBot.position.z = -20.4;
    mgnBlockGrp.add(blockBody, sealTop, sealBot);
    mgnBlockGrp.position.set(-18.5, 0, zCarrH * 0.5);
    zCarriageGroup.add(mgnBlockGrp);
  }

  // 2. Two-tone NEMA 17 Stepper Motor (42x42x40 mm) seated in SCARA_01 pocket at (26, 0, 0..40)
  const nemaCore = new THREE.Mesh(new THREE.BoxGeometry(42, 42, 22), m.servoDark);
  nemaCore.position.set(26, 0, 20);
  const nemaBot = new THREE.Mesh(new THREE.BoxGeometry(42, 42, 9), m.alu);
  nemaBot.position.set(26, 0, 4.5);
  const nemaTop = new THREE.Mesh(new THREE.BoxGeometry(42, 42, 9), m.alu);
  nemaTop.position.set(26, 0, 35.5);
  const nemaShaft = new THREE.Mesh(new THREE.CylinderGeometry(2.5, 2.5, 22, 16), m.chrome);
  nemaShaft.rotation.x = Math.PI / 2;
  nemaShaft.position.set(26, 0, 50);
  cad.add(nemaCore, nemaBot, nemaTop, nemaShaft);

  // 3. 5x8 mm Flexible Aluminum Coupler at (26, 0, 58)
  const coupler = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 25, 20), m.alu);
  coupler.rotation.x = Math.PI / 2;
  coupler.position.set(26, 0, 58);
  coupler.castShadow = true;
  cad.add(coupler);

  // 4. 250 mm Chrome T8 Leadscrew at (26, 0, Z = 55..305)
  const leadscrew = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 250, 20), m.chrome);
  leadscrew.rotation.x = Math.PI / 2;
  leadscrew.position.set(26, 0, 180);
  leadscrew.castShadow = true;
  cad.add(leadscrew);

  // 5. Top 608ZZ Leadscrew Bearing in SCARA_02 (Z = 298.8..306)
  cad.add(make608ZZ(26, 0, 302.3));

  // 6. T8 Brass Flange Nut + J1 2x 608ZZ Bearings + J1 Servo (MG996R or DS3218 20kg) on zCarriageGroup
  const t8Flange = new THREE.Mesh(new THREE.CylinderGeometry(11, 11, 3.5, 20), m.brass);
  t8Flange.rotation.x = Math.PI / 2;
  t8Flange.position.set(26, 0, zCarrH - 2);
  const t8NutBody = new THREE.Mesh(new THREE.CylinderGeometry(5.1, 5.1, 14, 16), m.brass);
  t8NutBody.rotation.x = Math.PI / 2;
  t8NutBody.position.set(26, 0, zCarrH - 8);
  const j1Shaft = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, zCarrH + 8, 16), m.chrome);
  j1Shaft.rotation.x = Math.PI / 2;
  j1Shaft.position.set(SCARA_J1_X, 0, zCarrH * 0.5 + 3);
  const j1Servo: THREE.Object3D = isHD
    ? makeDS3218(50, 31, 28)
    : (() => {
        const s = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 38), m.servoDark);
        s.position.set(50, 29, 23);
        s.castShadow = true;
        return s;
      })();
  const j1Horn = new THREE.Mesh(new THREE.BoxGeometry(24, 6, 4), redHornMat);
  j1Horn.position.set(59, isHD ? 31 : 29, isHD ? 51 : 44);
  zCarriageGroup.add(
    t8Flange,
    t8NutBody,
    j1Shaft,
    make608ZZ(SCARA_J1_X, 0, 3.6),
    make608ZZ(SCARA_J1_X, 0, zCarrH - 3.6),
    j1Servo,
    j1Horn
  );

  // 7. J2 2x 608ZZ Bearings + J2 Servo (MG996R or DS3218 20kg) w/ Red 25T Horn on j1Group
  const j2Shaft = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, l1H + 10, 16), m.chrome);
  j2Shaft.rotation.x = Math.PI / 2;
  j2Shaft.position.set(SCARA_L1, 0, l1H * 0.5 - 4);
  const j2Servo: THREE.Object3D = isHD
    ? makeDS3218(108, 0, 28)
    : (() => {
        const s = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 38), m.servoDark);
        s.position.set(108, 0, 23);
        s.castShadow = true;
        return s;
      })();
  const j2Horn = new THREE.Mesh(new THREE.BoxGeometry(24, 6, 4), redHornMat);
  j2Horn.position.set(118, 0, isHD ? 51 : 44);
  j1Group.add(
    j2Shaft,
    make608ZZ(SCARA_L1, 0, 3.6),
    make608ZZ(SCARA_L1, 0, l1H - 3.6),
    j2Servo,
    j2Horn
  );

  // 8. J4 Wrist Servo (SG90 or MG996R in HD) + Chrome J4 Quill Shaft on j2Group / j4Group
  const j4Servo = new THREE.Mesh(
    isHD ? new THREE.BoxGeometry(36, 18, 32) : new THREE.BoxGeometry(23, 12.5, 22),
    m.servoDark
  );
  j4Servo.position.set(isHD ? 96 : 100, 0, isHD ? 20 : 16);
  j4Servo.castShadow = true;
  j2Group.add(j4Servo, make608ZZ(SCARA_L2, 0, 3.6), make608ZZ(SCARA_L2, 0, l2H - 3.6));

  const j4Quill = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, l2H + 24, 16), m.chrome);
  j4Quill.rotation.x = Math.PI / 2;
  j4Quill.position.set(0, 0, isHD ? 8 : 4);
  j4Group.add(j4Quill);

  // 9. Optional 24 V PLC PC817 Module on SCARA_09 +Y wall
  if (cfg.plc24v) {
    const plc = new THREE.Mesh(new THREE.BoxGeometry(48, 18, 24), m.amber);
    plc.position.set(-126, 52, 20);
    plc.castShadow = true;
    cad.add(plc);
  }

  // 10. 3x R/G/B Sorting Pucks seated in SCARA_11 pockets (R=195 mm from J1=(62,0) at -32°, 0°, +32°)
  const puckSpecs: [number, THREE.Material][] = [
    [-32, m.redPuck],
    [0, m.greenPuck],
    [32, m.bluePuck],
  ];
  for (const [angDeg, pmat] of puckSpecs) {
    const rad = angDeg * DEG2RAD;
    const puck = new THREE.Mesh(new THREE.CylinderGeometry(17, 17, 16, 24), pmat);
    puck.rotation.x = Math.PI / 2;
    puck.position.set(SCARA_J1_X + 195 * Math.cos(rad), 195 * Math.sin(rad), 14);
    puck.castShadow = true;
    puck.receiveShadow = true;
    cad.add(puck);
  }

  // 11. Routed 3D Cables (userData.isCable = true)
  cad.add(
    // NEMA 17 stepper lead into SCARA_09
    makeCable(
      [
        [48, 0, 8],
        [45, -38, 10],
        [-30, -52, 12],
        [-110, -44, 18],
      ],
      2.2,
      0x111827
    ),
    // Servo umbilical harness from SCARA_09 up behind 2020 column (clears MGN12H rail in HD)
    makeCable(
      [
        [-115, -40, 22],
        [-65, -26, 52],
        [isHD ? -30 : -18, isHD ? -22 : -14, 140],
        [isHD ? -24 : -14, 22, 175],
        [36, 32, isHD ? 165 : 155],
      ],
      2.4,
      0xd97706
    ),
    // 12V Power cable entering SCARA_09 -X wall
    makeCable(
      [
        [-184, -20, 16],
        [-218, -32, 10],
        [-248, -48, 4],
      ],
      2.4,
      0x111827
    )
  );
  if (cfg.w5500) {
    cad.add(
      makeCable(
        [
          [-98, -43, 18],
          [-112, -82, 12],
          [-140, -118, 4],
        ],
        2.6,
        0x2563eb
      )
    );
  }

  let fingerL: THREE.Group | null = null;
  let fingerR: THREE.Group | null = null;
  let activeGlowRing: THREE.Mesh | null = null;

  // Async load all 11 real OpenCASCADE SCARA STLs (+ Heavy Duty / Delta tool STLs when selected)
  const base = "/models/scara";
  const deltaBase = "/models/delta";
  const ready = (async () => {
    const [
      baseG,
      topCapG,
      zCarrG,
      l1G,
      l2G,
      flangeG,
      boxG,
      lidG,
      trayG,
    ] = await Promise.all([
      loadSTL(`${base}/SCARA_01_Base_Pedestal.stl`),
      loadSTL(`${base}/SCARA_02_Column_Top_Cap.stl`),
      loadSTL(
        isHD
          ? `${base}/SCARA_HD_03_Z_Carriage_MGN12H.stl`
          : `${base}/SCARA_03_Z_Carriage_Shoulder.stl`
      ),
      loadSTL(
        isHD
          ? `${base}/SCARA_HD_04_Upper_Arm_L1_Heavy.stl`
          : `${base}/SCARA_04_Upper_Arm_L1.stl`
      ),
      loadSTL(
        isHD
          ? `${base}/SCARA_HD_05_Forearm_L2_Heavy.stl`
          : `${base}/SCARA_05_Forearm_L2.stl`
      ),
      loadSTL(`${base}/SCARA_06_Wrist_Tool_Flange.stl`),
      loadSTL(`${base}/SCARA_09_Electronics_Box_Base.stl`),
      loadSTL(`${base}/SCARA_10_Electronics_Box_Lid.stl`),
      loadSTL(`${base}/SCARA_11_Workpiece_Sorting_Base.stl`),
    ]);

    // SCARA_01 Base Pedestal at floor (Z = 0..46)
    cad.add(makeMesh(baseG, m.petgCharcoal));

    // SCARA_02 Column Top Cap seated on 300 mm 2020 column (Z = 284..306)
    const topCapMesh = makeMesh(topCapG, m.petgCharcoal);
    topCapMesh.position.set(0, 0, 284);
    cad.add(topCapMesh);

    // SCARA_03 / SCARA_HD_03 Z-Carriage Shoulder
    zCarriageGroup.add(makeMesh(zCarrG, m.petgNavy));

    // SCARA_04 / SCARA_HD_04 Upper Arm L1
    j1Group.add(makeMesh(l1G, m.petgNavy));

    // SCARA_05 / SCARA_HD_05 Forearm L2
    j2Group.add(makeMesh(l2G, m.petgCharcoal));

    // SCARA_06 Wrist Tool Flange (32x18 mm bottom flange at local Z = -31.5)
    const flangeMesh = makeMesh(flangeG, m.petgCharcoal);
    flangeMesh.position.set(0, 0, -31.5);
    j4Group.add(flangeMesh);

    // SCARA_09 & SCARA_10 Electronics Box flush against SCARA_01 rear bosses (X = -68)
    const boxMesh = makeMesh(boxG, m.petgNavy);
    boxMesh.position.set(-126, 0, 0);
    const lidMesh = makeMesh(lidG, m.petgSky);
    lidMesh.position.set(-126, 0, 39);
    lidMesh.rotation.x = Math.PI; // inner lip faces down into box
    cad.add(boxMesh, lidMesh);

    // SCARA_11 Workpiece Sorting Base centered on J1 (62, 0, 0)
    const trayMesh = makeMesh(trayG, m.petgCharcoal);
    trayMesh.position.set(SCARA_J1_X, 0, 0);
    cad.add(trayMesh);

    // Selected Tool bolted flush onto SCARA_06 32x18 mm flange (Z = -31.5)
    if (cfg.tool === "gripper") {
      const [gbG, gfG] = await Promise.all([
        loadSTL(
          isHD
            ? `${base}/SCARA_HD_07_Heavy_Gripper_MG996R.stl`
            : `${base}/SCARA_07_Mini_Parallel_Gripper_Body.stl`
        ),
        loadSTL(`${base}/SCARA_08_Gripper_Fingers_L_R.stl`),
      ]);
      const gBody = makeMesh(gbG, m.petgSky);
      // Standard SCARA_07 is h=22 (top at -31.5 -> Z=-53.5); HD_07 is h=34 (top at -31.5 -> Z=-65.5)
      gBody.position.set(0, 0, isHD ? -65.5 : -53.5);
      j4Group.add(gBody);

      const fingerZ = isHD ? -58.5 : -46.5;
      fingerL = new THREE.Group();
      const fLMesh = makeMesh(gfG, m.petgSky);
      fLMesh.rotation.x = Math.PI; // jaws point down
      fLMesh.rotation.z = Math.PI; // teeth face inward
      fingerL.add(fLMesh);
      fingerL.position.set(-12, 0, fingerZ);

      fingerR = new THREE.Group();
      const fRMesh = makeMesh(gfG, m.petgSky);
      fRMesh.rotation.x = Math.PI; // jaws point down
      fingerR.add(fRMesh);
      fingerR.position.set(12, 0, fingerZ);
      j4Group.add(fingerL, fingerR);
    } else if (cfg.tool === "suction") {
      const sucG = await loadSTL(`${deltaBase}/DELTA_12_Suction_Cup_Tool_Adapter.stl`);
      const adp = makeMesh(sucG, m.petgSky);
      adp.position.set(0, 0, -31.5);
      j4Group.add(adp);

      const cup = new THREE.Mesh(new THREE.CylinderGeometry(5, 13, 12, 24), m.rubberBlue);
      cup.rotation.x = Math.PI / 2;
      cup.position.set(0, 0, -55);
      j4Group.add(cup);

      activeGlowRing = new THREE.Mesh(
        new THREE.TorusGeometry(16, 2.2, 12, 28),
        new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.0 })
      );
      activeGlowRing.position.set(0, 0, -62);
      j4Group.add(activeGlowRing);
    } else if (cfg.tool === "magnet") {
      const magG = await loadSTL(`${deltaBase}/DELTA_15_Electromagnet_Tool_Adapter.stl`);
      const adp = makeMesh(magG, m.amber);
      adp.position.set(0, 0, -31.5);
      j4Group.add(adp);

      const coil = new THREE.Mesh(new THREE.CylinderGeometry(10, 10, 15, 24), m.chrome);
      coil.rotation.x = Math.PI / 2;
      coil.position.set(0, 0, -50);
      j4Group.add(coil);

      activeGlowRing = new THREE.Mesh(
        new THREE.TorusGeometry(17, 2.5, 12, 28),
        new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.0 })
      );
      activeGlowRing.position.set(0, 0, -59);
      j4Group.add(activeGlowRing);
    } else if (cfg.tool === "pen") {
      const penG = await loadSTL(`${deltaBase}/DELTA_16_Pen_Plotter_Tool_Adapter.stl`);
      const adp = makeMesh(penG, m.emerald);
      adp.position.set(0, 0, -31.5);
      j4Group.add(adp);

      const penBody = new THREE.Mesh(new THREE.CylinderGeometry(5.5, 5.5, 50, 16), m.servoDark);
      penBody.rotation.x = Math.PI / 2;
      penBody.position.set(0, 0, -45);
      const penTip = new THREE.Mesh(new THREE.ConeGeometry(4.5, 10, 16), m.petgSky);
      penTip.rotation.x = -Math.PI / 2;
      penTip.position.set(0, 0, -75);
      j4Group.add(penBody, penTip);
    }
  })();

  function updatePose(
    x: number,
    y: number,
    z: number,
    phiDeg: number,
    elbowRight: boolean,
    toolActive: boolean,
    gripperOpen: number
  ): boolean {
    const ik = solveScaraIK(x, y, z, phiDeg, elbowRight);
    if (!ik.valid) return false;

    zCarriageGroup.position.z = ik.zCarriageMm;
    j1Group.rotation.z = ik.theta1Rad;
    j2Group.rotation.z = ik.theta2Rad;
    j4Group.rotation.z = ik.theta4Rad;

    if (fingerL && fingerR) {
      const openMm = 6 + gripperOpen * 12;
      fingerL.position.x = -openMm;
      fingerR.position.x = openMm;
    }

    if (activeGlowRing) {
      (activeGlowRing.material as THREE.MeshBasicMaterial).opacity = toolActive ? 0.9 : 0.0;
    }

    if (cfg.tool === "pen" && toolActive) {
      const pt = new THREE.Vector3(x, y, Math.max(2, z - 12));
      const last = trailPts[trailPts.length - 1];
      if (!last || last.distanceTo(pt) > 3) {
        trailPts.push(pt);
        if (trailPts.length > 350) trailPts.shift();
        trailGeo.setFromPoints(trailPts);
      }
    }

    return true;
  }

  updatePose(245, 0, 85, 0, cfg.elbowRight, false, 0.55);

  return {
    root,
    dragTarget,
    ready,
    updatePose,
    clearTrail: () => {
      trailPts.length = 0;
      trailGeo.setFromPoints([]);
    },
  };
}
