import * as THREE from "three";
import type { ConfigState } from "../data/machines";
import {
  DELTA_ARM_ANGLES_DEG,
  DELTA_D_YOKE,
  DELTA_PILLAR_ANGLES_DEG,
  DELTA_R_BASE,
  DELTA_Z_TOP,
  HEXAPOD_LEG_ANGLES_DEG,
  SCARA_J1_X,
  SCARA_L1,
  SCARA_L2,
  STEWART_BASE_ANGLES_DEG,
  STEWART_PLAT_ANGLES_DEG,
  STEWART_R_BASE,
  STEWART_R_PLAT,
  computeHexapodGaitOffset,
  solveDeltaIK,
  solveHexapodLegIK,
  solveScaraIK,
  solveStewartIK,
  type HexapodGait,
} from "./kinematics";
import { loadSTL, makeMesh } from "./stlCache";
import { createHardwareKit, makeVSlot2020Geometry, type AxisDir } from "./conveyorHardware";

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
    houseShell: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.68, metalness: 0.04 }),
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
  const dRev = "?v=20261219-deltav2";
  const ready = (async () => {
    const [topG, bicepG, rodG, effG, boxG, lidG] = await Promise.all([
      loadSTL(`${base}/DELTA_01_Top_Motor_Plate.stl${dRev}`),
      loadSTL(`${base}/DELTA_04_Bicep_Arm_x3.stl${dRev}`),
      loadSTL(`${base}/DELTA_05_Forearm_Rod_x6.stl${dRev}`),
      loadSTL(`${base}/DELTA_06_End_Effector_Platform.stl${dRev}`),
      loadSTL(`${base}/DELTA_10_Control_Box_Base.stl${dRev}`),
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
      // Red 25T aluminum servo horn (+Y matching servo body) + chrome 625ZZ counter-bearing (-Y)
      const horn = new THREE.Mesh(new THREE.BoxGeometry(24, 5, 8), redHornMat);
      horn.position.set(10, 14, 0);
      const bearing = new THREE.Mesh(new THREE.CylinderGeometry(8, 8, 5, 18), m.chrome);
      bearing.position.set(0, -14, 0);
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
  let jawG3: THREE.Mesh | null = null;
  let jawG4: THREE.Mesh | null = null;
  const base = "/models/dof6";
  const dof6Rev = "?v=20261219-dof6v2";
  const dof6Limits: ReadonlyArray<[number, number]> = [
    [-90, 90],  // J1 Base Yaw
    [0, 45],    // J2 Shoulder Pitch (certificeret kollisionsfri)
    [-75, 0],   // J3 Elbow Pitch (certificeret kollisionsfri)
    [-90, 90],  // J4 Forearm Roll
    [-75, 45],  // J5 Wrist Pitch (certificeret kollisionsfri)
    [-90, 90],  // J6 Tool Roll
  ];

  const ready = (async () => {
    const names = [
      "MB1", "MB1R", "MB2", "MB3", "MB4", "S1", "S2",
      "B1", "B2", "M1", "M2", "F1", "F2",
      "J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE",
    ];
    const geos = await Promise.all(names.map((n) => loadSTL(`${base}/${n}.stl${dof6Rev}`)));
    const map = Object.fromEntries(names.map((n, i) => [n, geos[i]]));

    // Static base + ESP32/PCA9685 electronics inside MB1 + smoked acrylic window + USB/6V cables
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
    // CAD-aligned J2 bearings: 625ZZ (+Z side) at z = -155.0, 6704ZZ (-Z side) at z = -205.25
    const j2BearingL = new THREE.Mesh(new THREE.CylinderGeometry(8, 8, 5, 20), m.brass);
    j2BearingL.rotation.x = Math.PI / 2;
    j2BearingL.position.set(-190, 0, -155.0);
    const j2BearingR = new THREE.Mesh(new THREE.CylinderGeometry(13.5, 13.5, 4, 20), m.brass);
    j2BearingR.rotation.x = Math.PI / 2;
    j2BearingR.position.set(-190, 0, -205.25);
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
    const j3Bearing = new THREE.Mesh(new THREE.CylinderGeometry(12, 12, 5, 18), m.brass);
    j3Bearing.rotation.x = Math.PI / 2;
    j3Bearing.position.set(-100, 0, -155.0);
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
    addRing(gJ2, [-190, 0, -155.0], [0, 0, 0], 26, "J2 Skulder", 1);
    addRing(gJ3, [-100, 0, -155.0], [0, 0, 0], 22, "J3 Albue", 2);
    addRing(gJ5, [-182.703, 35.5, -166.7], [0, 0, 0], 18, "J5 Pitch", 4);

    // Selected J6 Tool
    if (cfg.tool === "gripper") {
      const [g1, g2, g3, g4] = await Promise.all(
        ["G1", "G2", "G3", "G4"].map((n) => loadSTL(`${base}/${n}.stl${dof6Rev}`))
      );
      gJ6.add(makeMesh(g1, m.petgSky));
      gJ6.add(makeMesh(g2, m.petgNavy));
      jawG3 = makeMesh(g3, m.petgSky);
      jawG4 = makeMesh(g4, m.petgSky);
      gJ6.add(jawG3, jawG4);
    } else if (cfg.tool === "suction") {
      const sucG = await loadSTL(`${base}/DOF6_OPT_01_Suction_Cup_Tool.stl${dof6Rev}`);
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
      const penG = await loadSTL(`${base}/DOF6_OPT_02_Pen_Calibration_Tool.stl${dof6Rev}`);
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
    gripperOpen: number
  ) {
    const clamp = (v: number, [lo, hi]: [number, number]) => Math.max(lo, Math.min(hi, v));
    const q = deg.map((v, i) => clamp(v, dof6Limits[i]));
    const T1 = T_base.clone().multiply(makePivotMatrix([-190, -33, -182.5], "Y", q[0]));
    const T2 = T1.clone().multiply(makePivotMatrix([-190, 0, -182.5], "Z", q[1]));
    const T3 = T2.clone().multiply(makePivotMatrix([-100, 0, -182.5], "Z", q[2]));
    const T4 = T3.clone().multiply(makePivotMatrix([-152, 35.5, -182.5], "X", q[3]));
    const T5 = T4.clone().multiply(makePivotMatrix([-182.703, 35.5, -182.5], "Z", q[4]));
    const T6 = T5.clone().multiply(makePivotMatrix([-236, 35.617, -182.364], "X", q[5]));

    gBase.matrix.copy(T_base);
    gJ1.matrix.copy(T1);
    gJ2.matrix.copy(T2);
    gJ3.matrix.copy(T3);
    gJ4.matrix.copy(T4);
    gJ5.matrix.copy(T5);
    gJ6.matrix.copy(T6);

    // Animate G3 (+Z) and G4 (-Z) along G1 dovetail rail (0..+4.0 / 0..-4.0 mm)
    const openClamped = Math.max(0, Math.min(1, gripperOpen));
    const jawOffset = openClamped * 4.0;
    if (jawG3) jawG3.position.z = jawOffset;
    if (jawG4) jawG4.position.z = -jawOffset;

    if (vacRing) {
      (vacRing.material as THREE.MeshBasicMaterial).opacity = toolActive ? 0.9 : 0;
    }
  }

  updateJoints([15, 20, -30, 0, -15, 0], false, 0.5);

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

export type ConveyorPartGroupId =
  | "frame_base"
  | "frame_sides"
  | "bearings_axes"
  | "sprockets"
  | "motor_mount"
  | "belt"
  | "gantry_elec";

export interface ConveyorPartGroup {
  id: ConveyorPartGroupId;
  step: number;
  label: string;
  desc: string;
}

export const CONVEYOR_PART_GROUPS: readonly ConveyorPartGroup[] = [
  { id: "frame_base", step: 1, label: "2020-profiler & ben", desc: "To 2020-alu-profiler og printede støtteben udgør bundrammen." },
  { id: "frame_sides", step: 2, label: "Rammesider & samleplader", desc: "Venstre/højre rammesider, tværstivere og glidebund spændes fast på profilerne." },
  { id: "bearings_axes", step: 3, label: "Aksler, 608ZZ-lejer & strammere", desc: "Ø8-aksler presses i 608ZZ-lejer; strammerne giver kædespænding." },
  { id: "sprockets", step: 3, label: "Tandhjul (3-delte)", desc: "Drev-, tomgangs- og encoder-hjul monteres på akslerne." },
  { id: "motor_mount", step: 4, label: "Motorhus & NEMA 17", desc: "Motorhus og NEMA 17 kobles til drivakslen." },
  { id: "belt", step: 5, label: "Kædebånd & pucks", desc: "Kædeleddene samles til et lukket bånd om tandhjulene; pucks lægges på." },
  { id: "gantry_elec", step: 6, label: "Sensorportal, boks & diverter", desc: "Sensorportal, elektronikboks, sensorer og diverter færdiggør båndet." },
] as const;

const CONVEYOR_GROUP_STEP: Record<string, number> = Object.fromEntries(
  CONVEYOR_PART_GROUPS.map((g) => [g.id, g.step])
);

export interface ConveyorAssemblyView {
  maxStep: number;
  hiddenGroups: ReadonlySet<string>;
  explode: number;
  selectedGroup: string | null;
  /** Show screws, nuts, washers and T-nuts (default true). */
  showFasteners?: boolean;
}

export interface ConveyorHandle {
  root: THREE.Group;
  ready: Promise<void>;
  step: (dt: number, speedMmPerSec: number) => ConveyorSensorStatus;
  /** Meshes that may be picked (filled in when `ready` resolves). Check parents' visibility before use. */
  pickables: THREE.Object3D[];
  setAssemblyView: (opts: ConveyorAssemblyView) => void;
  /** Frees highlight clones, procedural hardware/V-slot geometries and scene-owned materials (call on teardown). */
  dispose: () => void;
}

export function buildConveyorScene(cfg: ConfigState["conveyor"]): ConveyorHandle {
  if (cfg.variant === "v2_gt2") {
    return buildConveyorV2Scene(cfg);
  }
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  const isHD = cfg.variant === "heavy_duty";
  const lenMm = cfg.length === "600" ? 600 : cfg.length === "450" ? 450 : 300;
  const CENTER_DIST = lenMm - 60; // 240 / 390 / 540 mm
  const MID_X = CENTER_DIST / 2;  // 120 / 195 / 270 mm
  const VSLOT_LEN = lenMm - 112;  // 188 / 338 / 488 mm
  const GANTRY_X = 120.0;         // Fixed upstream portal/electronics X=120.0 mm across 300/450/600 mm (matches firmware & manual!)
  // Center conveyor along X
  const asm = new THREE.Group();
  asm.position.set(-MID_X, 0, 0);
  cad.add(asm);

  // --- Assembly-guide tagging (partGroup / basePos / explodeVec) ---
  const parts: THREE.Object3D[] = [];
  const pickables: THREE.Object3D[] = [];
  let curG: ConveyorPartGroupId = "frame_base";
  let curV: THREE.Vector3 | null = null;
  const defaultVec = (g: ConveyorPartGroupId, o: THREE.Object3D): THREE.Vector3 => {
    const sy = o.position.y > 1 ? 1 : o.position.y < -1 ? -1 : 0;
    switch (g) {
      case "frame_base":
        return o.position.z < 30 ? new THREE.Vector3(0, 0, -120) : new THREE.Vector3(0, sy * 40, -60);
      case "frame_sides":
        return sy !== 0 ? new THREE.Vector3(0, sy * 100, 0) : new THREE.Vector3(0, 0, 45);
      case "bearings_axes":
        return new THREE.Vector3(0, sy * 150, 0);
      case "sprockets":
        return sy !== 0 ? new THREE.Vector3(0, sy * 80, 0) : new THREE.Vector3(0, 0, 60);
      case "motor_mount":
        return new THREE.Vector3(0, -110, 0);
      case "belt":
        return new THREE.Vector3(0, 0, 140);
      default:
        return new THREE.Vector3(0, 0, 130);
    }
  };
  const tagPart = <T extends THREE.Object3D>(o: T, g: ConveyorPartGroupId, vec?: THREE.Vector3 | null): T => {
    o.userData.partGroup = g;
    o.userData.basePos = o.position.clone();
    if (vec) o.userData.explodeVec = vec.clone();
    else if (!o.userData.explodeVec) o.userData.explodeVec = (curV ?? defaultVec(g, o)).clone();
    parts.push(o);
    return o;
  };
  const withVec = <T extends THREE.Object3D>(o: T, x: number, y: number, z: number): T => {
    o.userData.explodeVec = new THREE.Vector3(x, y, z);
    return o;
  };
  const put = (...objs: THREE.Object3D[]) => {
    for (const o of objs) {
      tagPart(o, curG);
      asm.add(o);
    }
  };

  const DECK_Z = 82;

  // --- Procedural COTS hardware (shared cached geometries, freed in dispose()) ---
  const kit = createHardwareKit(m);
  const ownedGeos: THREE.BufferGeometry[] = [];
  const ownedMats: THREE.Material[] = [];
  const stlGeos = new Set<THREE.BufferGeometry>(); // shared via stlCache -> must NEVER be disposed here
  let disposed = false;
  const loadSharedSTL = async (url: string) => {
    const g = await loadSTL(url);
    stlGeos.add(g);
    return g;
  };
  const nestedFasteners: THREE.Object3D[] = []; // fasteners parented to rotating sprocket groups
  let showFast = true;
  type V3 = [number, number, number];
  const DIRV: Record<AxisDir, V3> = { "+X": [1, 0, 0], "-X": [-1, 0, 0], "+Y": [0, 1, 0], "-Y": [0, -1, 0], "+Z": [0, 0, 1], "-Z": [0, 0, -1] };
  const opposite = (d: AxisDir): AxisDir => (d[0] === "+" ? "-" : "+") + d[1] as AxisDir;
  const WASHER: Record<"M3" | "M4", [number, number, number]> = { M3: [3.2, 7, 0.5], M4: [4.3, 9, 0.8] }; // ISO 7089 id, od, t
  /** Add a top-level fastener part: own step group + explode vector, positioned at `pos`. */
  const fast = <T extends THREE.Object3D>(o: T, g: ConveyorPartGroupId, pos: V3, vec: V3): T => {
    o.position.set(pos[0], pos[1], pos[2]);
    o.userData.isFastener = true;
    tagPart(o, g, new THREE.Vector3(vec[0], vec[1], vec[2]));
    asm.add(o);
    return o;
  };
  /** SHCS whose head seats at `pos` (optionally on an ISO 7089 washer), shank along `dir`. */
  const screw = (size: "M3" | "M4", len: number, dir: AxisDir, pos: V3, g: ConveyorPartGroupId, vec: V3, washer = false) => {
    let t = 0;
    if (washer) {
      const [id, od, th] = WASHER[size];
      t = th;
      fast(kit.makeWasher(id, od, th, opposite(dir)), g, pos, [vec[0], vec[1] * 0.9, vec[2]]);
    }
    const d = DIRV[dir];
    return fast(kit.makeSHCS(size, len, dir), g, [pos[0] - d[0] * t, pos[1] - d[1] * t, pos[2] - d[2] * t], vec);
  };
  const nutAt = (size: "M3" | "M4", outward: AxisDir, pos: V3, g: ConveyorPartGroupId, vec: V3) =>
    fast(kit.makeHexNut(size, outward), g, pos, vec);
  const tnutAt = (outward: AxisDir, pos: V3, g: ConveyorPartGroupId, vec: V3) => fast(kit.makeTNutM4(outward), g, pos, vec);

  const PITCH_MM = 15;
  const Z_TEETH = 12;
  const R_POLY = PITCH_MM / (2 * Math.sin(15 * DEG2RAD)); // 28.977775 mm
  const SPROCKET_BASE_RAD = 15 * DEG2RAD; // +15° B-Rep valley alignment with closed chain pins
  const R_PITCH_EXACT = 180 / (2 * Math.PI); // Exact 180.0 mm/rev belt pitch radius
  const ENCODER_PULSES_PER_MM = 20 / 180; // Real 20-slot encoder wheel at 180 mm/rev

  const driveGrp = new THREE.Group();
  driveGrp.position.set(0, 0, DECK_Z);
  driveGrp.rotation.y = SPROCKET_BASE_RAD;
  const idlerGrp = new THREE.Group();
  idlerGrp.position.set(CENTER_DIST, 0, DECK_Z);
  idlerGrp.rotation.y = SPROCKET_BASE_RAD;
  const encGrp = new THREE.Group();
  encGrp.position.set(CENTER_DIST, 52.5, DECK_Z);
  asm.add(driveGrp, idlerGrp, encGrp);
  tagPart(driveGrp, "sprockets");
  tagPart(idlerGrp, "sprockets");
  tagPart(encGrp, "sprockets");

  // Heavy-Duty 3:1 enclosed gearbox groups (SSOT: 17T pinion @ (0, -73.7, 39.5), 51T bull gear @ (0, -70.5, 82.0))
  const pinionGrp = new THREE.Group();
  pinionGrp.position.set(0.0, -73.7, 39.5);
  const bullGearGrp = new THREE.Group();
  bullGearGrp.position.set(0.0, -70.5, DECK_Z);
  if (isHD) {
    asm.add(pinionGrp, bullGearGrp);
    tagPart(pinionGrp, "motor_mount");
    tagPart(bullGearGrp, "motor_mount");
  }

  // Active MG996R Sorting Diverter pivot group (SSOT: CONV_OPT_05b @ fixed X=175.0, Y=-62.5, Z=134.0 matching firmware POS_DIVERTER_MM=175.0f!)
  const diverterX = 175.0;
  const DIVERTER_PIVOT_Y = -62.5;
  const DIVERTER_ARM_MM = 98.0; // CONV_OPT_05b pivot -> tip
  const DIVERTER_GATE_DEG = 65.0; // closed angled deflector gate (firmware DIVERTER_GATE_DEG, 1722 µs)
  const DIVERTER_CLOSE_AFTER_M12_MM = 5.0; // firmware DIVERTER_CLOSE_AFTER_M12_MM
  const DIVERTER_OPEN_AFTER_M12_MM = 320.0; // firmware DIVERTER_OPEN_AFTER_M12_MM (> 303 mm 2D Coulomb transport @ mu_w<=0.30)
  const DIVERTER_MU_WALL = 0.25; // smooth PLA-puck on PETG-arm sliding coefficient -> u_slide = cos65° - 0.25*sin65° = 0.196
  const PUCK_R_MM = 17.5;
  const diverterArmGrp = new THREE.Group();
  diverterArmGrp.position.set(diverterX, -62.5, 134.0);
  if (cfg.diverter) {
    asm.add(diverterArmGrp);
    tagPart(diverterArmGrp, "gantry_elec", new THREE.Vector3(0, -90, 0));
  }

  // Belt group: chain links + pucks move together (links/pucks get their local positions every step)
  const beltGrp = new THREE.Group();
  asm.add(beltGrp);
  tagPart(beltGrp, "belt");
  const linkGroups: THREE.Group[] = [];
  const N_LINKS = Math.round((2 * CENTER_DIST) / PITCH_MM + Z_TEETH); // 44 / 64 / 84 links
  for (let i = 0; i < N_LINKS; i++) {
    const g = new THREE.Group();
    beltGrp.add(g);
    linkGroups.push(g);
  }

  // 3 Real Puck containers in a 420 mm-spaced feeder stream (>= 320 mm FAT min. spacing on 300/450/600 mm!)
  const PUCK_STREAM_SPACING_MM = 420.0;
  const PUCK_STREAM_LOOP_MM = 3 * PUCK_STREAM_SPACING_MM; // 1260 mm cycle covering [-620, +640)
  const pucks = [
    { x: -305, streamX: -305, y: 0, color: "RØD", metal: false, trigDistMm: null as number | null, sAlongGate: null as number | null, inChute: false, grp: new THREE.Group(), mat: m.redPuck },
    { x: 115, streamX: 115, y: 0, color: "GRØN (METAL)", metal: true, trigDistMm: null as number | null, sAlongGate: null as number | null, inChute: false, grp: new THREE.Group(), mat: m.greenPuck },
    { x: 535, streamX: 535, y: 0, color: "BLÅ", metal: false, trigDistMm: null as number | null, sAlongGate: null as number | null, inChute: false, grp: new THREE.Group(), mat: m.bluePuck },
  ];
  for (const p of pucks) {
    p.grp.position.set(p.x, 0, isHD ? 115.6 : 114.2);
    p.grp.visible = p.x >= -12 && p.x <= CENTER_DIST + 12;
    beltGrp.add(p.grp);
  }

  // Exact CAD & Firmware sensor X positions matching CONV_07 built-in seats (TCS34725 @ X=110.0, M12 @ X=135.0, Diverter @ X=175.0)
  const irX = GANTRY_X;
  const tcsX = 110.0;
  const m12X = 135.0;
  const tofX = 212.0;
  const usX = 52.0;

  const irBeam = new THREE.Mesh(
    new THREE.CylinderGeometry(1.1, 1.1, 66, 8),
    new THREE.MeshBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0.55 })
  );
  irBeam.position.set(irX, 0, 122);
  asm.add(irBeam);
  tagPart(irBeam, "gantry_elec", new THREE.Vector3(0, 0, 130));

  let m12Led: THREE.MeshBasicMaterial | null = null;
  let tcsLed: THREE.MeshBasicMaterial | null = null;
  let tofBeam: THREE.Mesh | null = null;
  let usCone: THREE.MeshBasicMaterial | null = null;

  // Helper: procedural spur gear centered in XZ with thickness along Y (rotates about Y)
  const makeSpurGearMesh = (
    teeth: number,
    mod: number,
    thickness: number,
    boreR: number,
    mat: THREE.Material
  ) => {
    const rPitch = (teeth * mod) / 2;
    const rOut = rPitch + mod * 0.95;
    const rRoot = Math.max(boreR + 2.5, rPitch - mod * 1.15);
    const shape = new THREE.Shape();
    const stepA = (Math.PI * 2) / teeth;
    for (let i = 0; i < teeth; i++) {
      const a0 = i * stepA;
      const a1 = a0 + stepA * 0.18;
      const a2 = a0 + stepA * 0.32;
      const a3 = a0 + stepA * 0.52;
      const a4 = a0 + stepA * 0.66;
      const pts: [number, number][] = [
        [Math.cos(a0) * rRoot, Math.sin(a0) * rRoot],
        [Math.cos(a1) * rRoot, Math.sin(a1) * rRoot],
        [Math.cos(a2) * rOut, Math.sin(a2) * rOut],
        [Math.cos(a3) * rOut, Math.sin(a3) * rOut],
        [Math.cos(a4) * rRoot, Math.sin(a4) * rRoot],
      ];
      if (i === 0) shape.moveTo(pts[0][0], pts[0][1]);
      else shape.lineTo(pts[0][0], pts[0][1]);
      for (let k = 1; k < pts.length; k++) shape.lineTo(pts[k][0], pts[k][1]);
    }
    shape.closePath();
    const hole = new THREE.Path();
    hole.absarc(0, 0, boreR, 0, Math.PI * 2, true);
    shape.holes.push(hole);

    const geo = new THREE.ExtrudeGeometry(shape, {
      depth: thickness,
      bevelEnabled: true,
      bevelThickness: 0.6,
      bevelSize: 0.4,
      bevelSegments: 1,
    });
    geo.translate(0, 0, -thickness / 2);
    geo.rotateX(Math.PI / 2);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    return mesh;
  };

  const tryLoadSTL = async (url: string): Promise<THREE.BufferGeometry | null> => {
    try {
      return await loadSharedSTL(url);
    } catch {
      return null;
    }
  };

  // --- Assembly view (step slider, hide/show, explode, highlight) ---
  let view: ConveyorAssemblyView = { maxStep: 6, hiddenGroups: new Set<string>(), explode: 0, selectedGroup: null, showFasteners: true };
  let explodeAmt = 0;
  let subExplodeParts: { o: THREE.Object3D; base: THREE.Vector3; vec: THREE.Vector3 }[] = []; // sprocket pieces inside driveGrp/idlerGrp
  let beltHidden = false;
  let motion = 1; // soft pause factor for belt movement
  const highlightMats = new Map<THREE.Material, THREE.Material>();
  const HIGHLIGHT = new THREE.Color(0x38bdf8);

  function setMeshHighlight(mesh: THREE.Mesh, on: boolean) {
    const u = mesh.userData;
    if (on) {
      if (u.origMaterial) return;
      const mat = mesh.material as THREE.Material;
      const std = mat as THREE.MeshStandardMaterial;
      if (!("emissive" in std)) return;
      let hi = highlightMats.get(mat);
      if (!hi) {
        // Clone so shared materials (many meshes use m.petgSky etc.) don't all light up
        const c = mat.clone() as THREE.MeshStandardMaterial;
        c.emissive = HIGHLIGHT.clone();
        c.emissiveIntensity = 0.38;
        highlightMats.set(mat, c);
        hi = c;
      }
      u.origMaterial = mat;
      u.origEmissive = std.emissive.clone();
      u.origEmissiveIntensity = std.emissiveIntensity;
      mesh.material = hi;
    } else if (u.origMaterial) {
      mesh.material = u.origMaterial as THREE.Material;
      u.origMaterial = null;
    }
  }

  function applyView() {
    const o = view;
    explodeAmt = o.explode;
    showFast = o.showFasteners !== false;
    beltHidden = false;
    for (const f of nestedFasteners) f.visible = showFast;
    for (const sp of subExplodeParts) sp.o.position.copy(sp.base).addScaledVector(sp.vec, o.explode);
    for (const part of parts) {
      const g = part.userData.partGroup as string;
      const visible = (CONVEYOR_GROUP_STEP[g] ?? 99) <= o.maxStep && !o.hiddenGroups.has(g);
      if (g === "belt" && !visible) beltHidden = true;
      // Cables are rigid tubes bound to a single group; they cannot stretch between parts that
      // fly in different directions, so they are hidden while the model is exploded.
      const cableExploded = !!part.userData.isCable && o.explode > 0.02;
      part.userData.assemblyHidden = !visible || cableExploded;
      part.visible = part.userData.isCable
        ? visible && !cableExploded && part.userData.cablesOn !== false
        : visible && (showFast || !part.userData.isFastener);
      // Exact reset: explode 0 -> copy basePos verbatim (no accumulated float drift)
      part.position.copy(part.userData.basePos as THREE.Vector3);
      if (o.explode !== 0) part.position.addScaledVector(part.userData.explodeVec as THREE.Vector3, o.explode);
      const sel = o.selectedGroup === g;
      part.traverse((c) => {
        if ((c as THREE.Mesh).isMesh) setMeshHighlight(c as THREE.Mesh, sel);
      });
    }
  }

  function disposeHighlights() {
    for (const hi of highlightMats.values()) hi.dispose();
    highlightMats.clear();
  }

  function disposeAll() {
    disposed = true;
    disposeHighlights();
    kit.dispose();
    for (const g of ownedGeos) g.dispose();
    ownedGeos.length = 0;
    const stdMats = new Set<THREE.Material>(Object.values(m) as THREE.Material[]);
    const seenMats = new Set<THREE.Material>();
    const killMat = (mt: THREE.Material | THREE.Material[]) => {
      for (const x of Array.isArray(mt) ? mt : [mt]) {
        if (stdMats.has(x) || seenMats.has(x)) continue;
        seenMats.add(x);
        x.dispose();
      }
    };
    for (const mt of ownedMats) killMat(mt);
    ownedMats.length = 0;
    // Every procedural mesh / line / cable owns its geometry + (non-shared) material. STL geometries come from the
    // shared stlCache and must NOT be freed; the shared palette `m` is freed below, exactly once.
    root.traverse((o) => {
      const r = o as THREE.Mesh | THREE.LineSegments;
      if (!(r as THREE.Mesh).isMesh && !(r as THREE.LineSegments).isLineSegments) return;
      if (r.geometry && !stlGeos.has(r.geometry)) r.geometry.dispose();
      killMat(r.material);
    });
    for (const mt of stdMats) mt.dispose();
  }

  function setAssemblyView(opts: ConveyorAssemblyView) {
    view = { ...opts, hiddenGroups: new Set(opts.hiddenGroups) };
    applyView();
  }

  const base = "/models/conveyor";
  const ready = (async () => {
    const names = [
      "CONV_06_Chain_Link",
      "CONV_07_Sensor_Gantry",
      "CONV_08_Encoder_Wheel_20Slot",
      "CONV_09_Electronics_Box_ESP32",
      "CONV_10_Sorting_Chute_End",
      "CONV_11_Support_Leg_x2",
      "CONV_12_Workpiece_Puck_35mm",
      "CONV_13_Electronics_Box_Lid",
      "CONV_14_Tensioner_Slider_x2",
      "CONV_15_Cross_Brace_x2",
    ];
    // 17 flat-printable 0-support frame parts (absolute CAD X, outer face on Z = 0, 10 mm tall; same STLs as the 3MF plates)
    const flatBase = `${base}/flat_frames_0support`;
    const flatNames = [
      "CONV_01A_Frame_Side_L_Front_Flat",
      "CONV_01M_Frame_Side_L_Mid_150mm_Flat",
      "CONV_01B_Frame_Side_L_Rear_Flat",
      "CONV_02A_Frame_Side_R_Front_Flat",
      "CONV_02M_Frame_Side_R_Mid_150mm_Flat",
      "CONV_02B_Frame_Side_R_Rear_Flat",
      "CONV_01A_VSlot_Shelf",
      "CONV_01M_VSlot_Shelf",
      "CONV_01B_VSlot_Shelf",
      "CONV_02A_VSlot_Shelf",
      "CONV_02M_VSlot_Shelf",
      "CONV_02B_VSlot_Shelf",
      "CONV_02B_FC03_Bracket",
      "CONV_Lap_Splice_Plate",
      "CONV_Drive_Bearing_Retainer",
      "CONV_Idler_Tensioner_Retainer",
      "CONV_Frame_Dowel_Pin_3mm",
    ];
    // 0-support 2-piece openable motor mount + 3-piece split sprockets (print-orientation STLs, re-oriented below)
    const mmNames = ["CONV_03A_Motor_Cradle", "CONV_03B_Motor_Lid"];
    const spNames = [
      "CONV_04_Drive_Sprocket_12T_ToothDisc_L",
      "CONV_04_Drive_Sprocket_12T_CenterHub",
      "CONV_04_Drive_Sprocket_12T_ToothDisc_R",
      "CONV_05_Idler_Sprocket_12T_ToothDisc_L",
      "CONV_05_Idler_Sprocket_12T_CenterHub",
      "CONV_05_Idler_Sprocket_12T_ToothDisc_R",
      "CONV_Sprocket_Alignment_Pin_3mm",
    ];
    const [geos, flatGeos, mmGeos, spGeos] = await Promise.all([
      Promise.all(names.map((n) => loadSharedSTL(`${base}/${n}.stl`))),
      Promise.all(flatNames.map((n) => loadSharedSTL(`${flatBase}/${n}.stl`))),
      Promise.all(mmNames.map((n) => loadSharedSTL(`${base}/motor_mount_2pc/${n}.stl`))),
      Promise.all(spNames.map((n) => loadSharedSTL(`${base}/split_sprockets_2pc/${n}.stl`))),
    ]);
    const map = Object.fromEntries([...names.map((n, i) => [n, geos[i]]), ...flatNames.map((n, i) => [n, flatGeos[i]]), ...mmNames.map((n, i) => [n, mmGeos[i]]), ...spNames.map((n, i) => [n, spGeos[i]])]);

    // Print -> CAD-local re-orientation (verified on STL vertex bboxes; the shared cached geometry is never mutated).
    const bake = (geo: THREE.BufferGeometry, mtx: THREE.Matrix4) => {
      const g = geo.clone().applyMatrix4(mtx);
      ownedGeos.push(g);
      return g;
    };
    const rotX = (deg: number) => new THREE.Matrix4().makeRotationX(deg * DEG2RAD);
    const shiftZ = (z: number) => new THREE.Matrix4().makeTranslation(0, 0, z);

    curG = "frame_base";
    // 2x 2020 V-Slot Alu Rails (SSOT: 188 / 338 / 488 mm length, centered at MID_X)
    // Real 20x20 V-slot extrusion (4 slots, Ø5 bore) + crisp edge lines
    const railGeo = makeVSlot2020Geometry(VSLOT_LEN);
    const railEdges = new THREE.EdgesGeometry(railGeo, 32);
    const railEdgeMat = kit.makeEdgeMaterial();
    ownedGeos.push(railGeo, railEdges);
    for (const sy of [-36, 36]) {
      const rail = new THREE.Mesh(railGeo, m.alu);
      rail.position.set(MID_X, sy, 56);
      rail.castShadow = true;
      rail.add(new THREE.LineSegments(railEdges, railEdgeMat));
      put(rail);
    }

    const place = (geo: THREE.BufferGeometry, mat: THREE.Material, pos: [number, number, number], rot?: [number, number, number]) => {
      const mesh = makeMesh(geo, mat);
      mesh.position.set(pos[0], pos[1], pos[2]);
      if (rot) mesh.rotation.set(rot[0], rot[1], rot[2], "XYZ");
      put(mesh);
      return mesh;
    };

    curG = "frame_sides";
    // Real STL Rev L1 Cross-Braces seated in exact hex-truss windows (0.000 mm³ B-Rep verified!)
    place(map["CONV_15_Cross_Brace_x2"], m.petgSky, [65.0, 0.0, 82.0]);
    if (lenMm > 300 && isHD) {
      place(map["CONV_15_Cross_Brace_x2"], m.petgSky, [180.0, 0.0, 82.0]);
    }
    place(map["CONV_15_Cross_Brace_x2"], m.petgSky, [CENTER_DIST - 64.0, 0.0, 82.0]);

    // ---- Flat 0-support frame kit (1:1 with Pakke2_RammeSider_Venstre/Hoejre_0Support_PETG.3mf) ----
    // All 17 STLs keep absolute CAD X (01M/02M already span x = 120..270, so module j simply shifts by 150*j) and lie flat:
    //   plates: outer face on local Z = 0, inner face at Z = 10, local Y = CAD z (glide shelf up to |Y| = 25.15)
    //   -> Left  rx(-90deg) @ y = -32.5 (world y = cadY - 29),  Right rx(+90deg) @ y = +32.5.
    //   shelves/FC03: printed upside down (top face on Z = 0) -> rx(180deg) @ (y = +-29, z = DECK_Z - 8 / - 5.4).
    const midCount = lenMm === 600 ? 2 : lenMm === 450 ? 1 : 0;
    const rearX = 150 * midCount;
    const YS: Array<-1 | 1> = [-1, 1];
    const side = (sy: -1 | 1) => (sy < 0 ? "L" : "R");
    const plateRot = (sy: -1 | 1): [number, number, number] => [sy < 0 ? -Math.PI / 2 : Math.PI / 2, 0, 0];
    const flatPlate = (geo: THREE.BufferGeometry, sy: -1 | 1, xOff: number) =>
      withVec(place(geo, m.petgCharcoal, [xOff, sy * 32.5, DECK_Z], plateRot(sy)), 0, sy * 100, 0);
    for (const sy of YS) {
      const L = sy < 0;
      flatPlate(map[L ? "CONV_01A_Frame_Side_L_Front_Flat" : "CONV_02A_Frame_Side_R_Front_Flat"], sy, 0);
      for (let j = 0; j < midCount; j++) {
        flatPlate(map[L ? "CONV_01M_Frame_Side_L_Mid_150mm_Flat" : "CONV_02M_Frame_Side_R_Mid_150mm_Flat"], sy, 150 * j);
      }
      flatPlate(map[L ? "CONV_01B_Frame_Side_L_Rear_Flat" : "CONV_02B_Frame_Side_R_Rear_Flat"], sy, rearX);
    }

    // Separate V-slot shelves (glued + pinned + M3-clamped onto the outer rail face, bolted to the 2020 top slot)
    const shelfAt = (key: string, sy: -1 | 1, xOff: number) =>
      withVec(place(map[key], m.petgSlate, [xOff, sy * 29.0, DECK_Z - 8], [Math.PI, 0, 0]), 0, sy * 145, -18);
    for (const sy of YS) {
      const n = sy < 0 ? "01" : "02";
      shelfAt(`CONV_${n}A_VSlot_Shelf`, sy, 0);
      for (let j = 0; j < midCount; j++) shelfAt(`CONV_${n}M_VSlot_Shelf`, sy, 150 * j);
      shelfAt(`CONV_${n}B_VSlot_Shelf`, sy, rearX);
    }
    // FC-03 bracket (right rear only), dowelled to the outer face
    withVec(place(map["CONV_02B_FC03_Bracket"], m.petgSlate, [rearX, 29.0, DECK_Z - 5.4], [Math.PI, 0, 0]), 0, 150, -10);

    // Inner retainers (flat rings/plates on the inner rail face, Z = 0 against the rail): rx(-+90deg) @ |y| = 25.5
    for (const sy of YS) {
      withVec(place(map["CONV_Drive_Bearing_Retainer"], m.petgSky, [0, sy * 25.5, DECK_Z], plateRot(sy)), 0, sy * 60, 0);
      withVec(place(map["CONV_Idler_Tensioner_Retainer"], m.petgSky, [CENTER_DIST + 2.25, sy * 25.5, DECK_Z], plateRot(sy)), 0, sy * 60, 0);
    }

    // Lap splice plates at every joint (jx = 120 + 150 j). The plate lies on the inner rail face with its flat (Z = 0) side
    // against the rail and the 4 hex-nut pockets (open at local Z = 4.5) facing the belt centre, so bolts go in from outside.
    // Local Y = CAD z - 4.5 (must map to world +Z, holes at dy = -6.5 / +7.0 -> z = 80 / 93.5).
    //   Right: rx(+90deg) = (x,y,z)->(x,-z,y) @ y = +25.5 (world y = 25.5 - localZ)
    //   Left : basis (x,y,z)->(-x,z,y) (a proper rotation, det = +1; plate is X-symmetric) @ y = -25.5 (world y = -25.5 + localZ)
    // (rz(180deg)*rx(90deg) would put localZ = 4.5 against the rail, i.e. the nut pockets facing the rail -> not used.)
    const spliceBasisL = new THREE.Matrix4().makeBasis(new THREE.Vector3(-1, 0, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 1, 0));
    const spliceQL = new THREE.Quaternion().setFromRotationMatrix(spliceBasisL);
    for (let j = 0; j <= midCount; j++) {
      const jx = 120 + 150 * j;
      for (const sy of YS) {
        const sp = place(map["CONV_Lap_Splice_Plate"], m.petgSky, [jx, sy * 25.5, DECK_Z + 4.5], sy < 0 ? undefined : [Math.PI / 2, 0, 0]);
        if (sy < 0) sp.quaternion.copy(spliceQL);
        withVec(sp, 0, sy * 60, 0);
      }
    }

    // Poka-Yoke Ø3 x 5.4 dowel pins (printed PETG -> NOT fasteners, stay visible with "Skruer" off).
    // STL stands on +Z; rx(-90deg) lays it along +Y, so y = sy*32.5 - 2.7 centres it on the glue face (|Y| = 32.5, Z = 70 / 73.6).
    const dowel = (x: number, sy: -1 | 1, z: number) =>
      withVec(place(map["CONV_Frame_Dowel_Pin_3mm"], m.petgSky, [x, sy * 32.5 - 2.7, z], [-Math.PI / 2, 0, 0]), 0, sy * 122, -9);
    const shelfPinXs = [52, 102, ...Array.from({ length: midCount }, (_, j) => [162 + 150 * j, 228 + 150 * j]).flat(), 138 + rearX, 188 + rearX];
    const clampXs = [76, 86, ...Array.from({ length: midCount }, (_, j) => [184 + 150 * j, 218 + 150 * j]).flat(), 156 + rearX, 166 + rearX];
    for (const sy of YS) {
      for (const px of shelfPinXs) dowel(px, sy, DECK_Z - 12);
    }
    for (const dx of [-4, 4]) dowel(CENTER_DIST - 30.8 + dx, 1, DECK_Z - 8.4);
    curG = "bearings_axes";
    withVec(place(map["CONV_14_Tensioner_Slider_x2"], m.petgSky, [CENTER_DIST, -29, DECK_Z], [Math.PI, 0, 0]), 0, -105, 0);
    withVec(place(map["CONV_14_Tensioner_Slider_x2"], m.petgSky, [CENTER_DIST, 29, DECK_Z]), 0, 105, 0);

    let chainLinkGeo = map["CONV_06_Chain_Link"];

    // Ø8 shim (Ø8.2x11x1.5) + DIN 705 A8 stop collar retaining the drive shaft on the +Y side
    const addDriveRCollar = () => {
      const prevG = curG;
      curG = "bearings_axes";
      fast(kit.makeWasher(8.2, 11, 1.5, "+Y"), "bearings_axes", [0, 32.5, DECK_Z], [0, 165, 0]);
      const collar = kit.makeStopCollar();
      collar.position.set(0, 38.0, DECK_Z);
      withVec(collar, 0, 185, 0);
      put(collar);
      curG = prevG;
    };

    if (isHD) {
      // Heavy-Duty 3:1 Enclosed Gearbox (Rev L1) — 100% Real OpenCASCADE STLs at exact hd_assembly_transforms.json SSOT!
      const [hdHousingGeo, hdPinionGeo, hdBullGeo, hdChainGeo, hdSlideBedGeo, hdCoverGeo] = await Promise.all([
        tryLoadSTL(`${base}/CONV_HD_01_Geared_Motor_Housing.stl`),
        tryLoadSTL(`${base}/CONV_HD_02_Pinion_17T.stl`),
        tryLoadSTL(`${base}/CONV_HD_03_Bull_Gear_51T.stl`),
        tryLoadSTL(`${base}/CONV_HD_04_Heavy_Chain_Link.stl`),
        tryLoadSTL(`${base}/CONV_HD_05_Full_Slide_Bed.stl`),
        tryLoadSTL(`${base}/CONV_HD_06_Gearbox_Cover.stl`),
      ]);

      if (hdChainGeo) chainLinkGeo = hdChainGeo;

      curG = "motor_mount";
      // Inner shell CONV_HD_01 (SSOT: (0, -32.5, 82)) + 2× M4×20 mounting bolts
      if (hdHousingGeo) {
        place(hdHousingGeo, m.petgCharcoal, [0.0, -32.5, DECK_Z]);
      }
      // 2x ISO 4762 M4x20 + ISO 7089 washers into CONV_01 captive M4 nuts at X=+-25, Z=82 (head seat Y=-45.0, STL counterbore floor)
      for (const ex of [-25.0, 25.0]) {
        screw("M4", 20, "+Y", [ex, -45.0, DECK_Z], "motor_mount", [0, -150, 0], true);
      }

      // Outer protective cover CONV_HD_06 (SSOT: (0, -80.5, 82)) in smoked semi-translucent industrial PETG
      // so students see both the finger-safe enclosed housing + window AND the 17T:51T gears meshing inside!
      const hdCoverMat = new THREE.MeshPhysicalMaterial({
        color: 0x164a84,
        transparent: true,
        opacity: 0.74,
        roughness: 0.24,
        metalness: 0.1,
      });
      ownedMats.push(hdCoverMat);
      if (hdCoverGeo) {
        place(hdCoverGeo, hdCoverMat, [0.0, -80.5, DECK_Z]);
      }
      for (const [bx, bz] of [
        [-36.0, 16.0],
        [36.0, 16.0],
        [-15.0, -68.0],
        [15.0, -68.0],
      ] as [number, number][]) {
        // 4x ISO 4762 M3x16 (HD_06 -> HD_01 captive M3 nuts), head seat Y=-65.5 in the cover counterbore
        screw("M3", 16, "+Y", [bx, -65.3, DECK_Z + bz], "motor_mount", [0, -150, 0]);
      }
      // 4x ISO 4762 M3x10 NEMA 17 -> HD_06 flange on the 31x31 mm pattern (6.0 mm flange + 4.0 mm tap grip)
      for (const nx of [-15.5, 15.5]) {
        for (const nz of [-15.5, 15.5]) {
          screw("M3", 10, "-Y", [nx, -74.5, 39.5 + nz], "motor_mount", [0, -70, 0], true);
        }
      }

      // Vertical NEMA 17 on -Y face of CONV_HD_06 (SSOT: flange (0, -80.5, 39.5), body Y in [-120.5, -80.5], Ø5×24 shaft +Y to -56.5)
      const nemaCapFront = new THREE.Mesh(new THREE.BoxGeometry(42, 7, 42), m.alu);
      nemaCapFront.position.set(0, -84.0, 39.5);
      const nemaStator = new THREE.Mesh(new THREE.BoxGeometry(41.8, 26, 41.8), m.servoDark);
      nemaStator.position.set(0, -100.5, 39.5);
      const nemaCapBack = new THREE.Mesh(new THREE.BoxGeometry(42, 7, 42), m.alu);
      nemaCapBack.position.set(0, -117.0, 39.5);
      const nemaPilot = new THREE.Mesh(new THREE.CylinderGeometry(11, 11, 2, 20), m.alu);
      nemaPilot.position.set(0, -79.5, 39.5);
      const motorShaft = new THREE.Mesh(new THREE.CylinderGeometry(2.5, 2.5, 24, 16), m.chrome);
      motorShaft.position.set(0, -68.5, 39.5);
      put(nemaCapFront, nemaStator, nemaCapBack, nemaPilot, motorShaft);

      // Rotating real STL 17T safety-orange pinion + 51T industrial-blue bull gear (m=1.25, exact 1:-3 mesh at Rot(-90, 0, 0)!)
      if (hdPinionGeo) {
        const pm = makeMesh(hdPinionGeo, m.petgSky);
        pm.rotation.set(-90 * DEG2RAD, 0, 0, "XYZ");
        pinionGrp.add(pm);
      } else {
        pinionGrp.add(makeSpurGearMesh(17, 1.25, 15.2, 2.58, m.petgSky));
      }
      if (hdBullGeo) {
        const bm = makeMesh(hdBullGeo, m.petgNavy);
        bm.rotation.set(-90 * DEG2RAD, 0, 0, "XYZ");
        bullGearGrp.add(bm);
      } else {
        bullGearGrp.add(makeSpurGearMesh(51, 1.25, 12.0, 4.08, m.petgNavy));
      }

      curG = "bearings_axes";
      // Straddle-mounted Ø8×125 mm chrome drive shaft (Y in [-78.5, +46.5], center Y = -16.0) + 5th 608ZZ outboard bearing at Y = -75.3
      const driveShaftHD = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 125.0, 16), m.chrome);
      driveShaftHD.position.set(0, -16.0, DECK_Z);
      const outboard608 = kit.makeBearing608ZZ();
      outboard608.position.set(0, -75.3, DECK_Z);
      withVec(driveShaftHD, 0, -50, 0);
      withVec(outboard608, 0, -150, 0);
      put(driveShaftHD, outboard608);
      addDriveRCollar();
      curG = "frame_sides";

      // Real STL Full-Width Primary Load Slide Bed (SSOT: single CONV_HD_05 at X = 120.5, Y = 0, Z = 107.15, rot [180, 0, 0];
      // spans X in [35.5, 205.5], while side-rail glide shelves carry the rest at identical Z = 107.15 mm!)
      if (hdSlideBedGeo) {
        place(hdSlideBedGeo, m.petgCharcoal, [120.5, 0.0, 107.15], [Math.PI, 0, 0]);
      }

      curG = "motor_mount";
      put(
        makeCable([[0, -102, 19], [22, -72, 18], [56, -46, 18], [85, -34, 18]], 2.2, 0x111827)
      );
    } else {
      curG = "motor_mount";
      // 2-piece openable 0-support mount (CAD [0,-53,DECK_Z]); print->local: cradle Rx(-90)*Tz(-20.5), lid Tz(16)*Rx(180)
      const MM_Y = -53;
      place(bake(map["CONV_03A_Motor_Cradle"], rotX(-90).multiply(shiftZ(-20.5))), m.petgNavy, [0, MM_Y, DECK_Z]);
      const lidMesh = place(bake(map["CONV_03B_Motor_Lid"], shiftZ(16).multiply(rotX(180))), m.petgSky, [0, MM_Y, DECK_Z]);
      withVec(lidMesh, 0, -110, 75); // lid lifts +75 mm (+Z_cad) relative to the cradle -> exposes coupler + NEMA screws
      for (const sx of [-1, 1]) {
        // 2x M3x20 lid bolts (head on lid top z=+16, shank -Z) + captive M3 nuts in the cradle side slots (z in [-5.6,-3.2])
        screw("M3", 20, "-Z", [sx * 16.8, MM_Y, DECK_Z + 16.0], "motor_mount", [0, -110, 75]);
        nutAt("M3", "+Z", [sx * 16.8, MM_Y, DECK_Z - 5.6], "motor_mount", [0, -110, 0]);
      }
      // Realistic 2-tone NEMA 17 Motor (black stator + silver endcaps + 5x8 mm flex coupler)
      // NEMA 17 front face seated flush on the CONV_03 flange face (Y=-73.5): flange Y in [-73.5, -67] -> motor centre Y=-93.5 (matches assembly video)
      const nemaStator = new THREE.Mesh(new THREE.BoxGeometry(42, 24, 42), m.servoDark);
      nemaStator.position.set(0, -93.5, DECK_Z);
      const nemaCapFront = new THREE.Mesh(new THREE.BoxGeometry(42, 8, 42), m.alu);
      nemaCapFront.position.set(0, -77.5, DECK_Z);
      const nemaCapBack = new THREE.Mesh(new THREE.BoxGeometry(42, 8, 42), m.alu);
      nemaCapBack.position.set(0, -109.5, DECK_Z);
      const motorShaftStd = new THREE.Mesh(new THREE.CylinderGeometry(2.5, 2.5, 22, 16), m.chrome);
      motorShaftStd.position.set(0, -62.5, DECK_Z); // Ø5 motor shaft Y in [-73.5, -51.5] into the coupler
      const coupler = kit.makeCoupler5x8();
      coupler.position.set(0, -49, DECK_Z);
      put(nemaStator, nemaCapFront, nemaCapBack, motorShaftStd, coupler);
      // 4x ISO 4762 M3x10 + washers on the 31x31 mm NEMA 17 pattern (heads on the flange cavity face Y=-67)
      for (const mx of [-15.5, 15.5]) {
        for (const mz of [-15.5, 15.5]) {
          screw("M3", 10, "-Y", [mx, -67.0, DECK_Z + mz], "motor_mount", [0, -70, 0], true);
        }
      }
      // 2x ISO 4762 M4x20 + washers: CONV_03 motor ears -> CONV_01/02 captive M4 nuts at X=+-25
      // (CONV_03 ear outer face at world Y = -37.5)
      for (const ex of [-25.0, 25.0]) {
        screw("M4", 20, "+Y", [ex, -37.5, DECK_Z], "motor_mount", [0, -150, 0], true);
      }
      // Ø8 drive shaft Y in [-48.5, +44]: stops at the Ø8 bore bottom of the coupler (Y = -49), no overlap with the Ø5 motor shaft
      const driveShaftStd = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 92.5, 16), m.chrome);
      driveShaftStd.position.set(0, -2.25, DECK_Z);
      curG = "bearings_axes";
      put(withVec(driveShaftStd, 0, -50, 0));
      addDriveRCollar();
      curG = "motor_mount";
      put(
        makeCable([[0, -92, 60], [18, -80, 38], [55, -56, 24], [85, -38, 18]], 2.2, 0x111827)
      );
    }

    curG = "bearings_axes";
    // Idler Ø8 mm shaft + 4× frame 608ZZ bearings
    const idlerShaft = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 96, 16), m.chrome);
    idlerShaft.position.set(CENTER_DIST, 6, DECK_Z);
    put(withVec(idlerShaft, 0, 50, 0));
    for (const sx of [0, CENTER_DIST]) {
      for (const by of [-29, 29]) {
        const b608 = kit.makeBearing608ZZ();
        b608.position.set(sx, by, DECK_Z);
        put(b608);
      }
    }
    // Idler-side Ø8 shim + DIN 705 A8 stop collar (-Y)
    fast(kit.makeWasher(8.2, 11, 1.5, "-Y"), "bearings_axes", [CENTER_DIST, -32.5, DECK_Z], [0, -165, 0]);
    const collarIdl = kit.makeStopCollar();
    collarIdl.position.set(CENTER_DIST, -38.0, DECK_Z);
    withVec(collarIdl, 0, -185, 0);
    put(collarIdl);
    // CONV_14 tensioner: M3x16 pull screw + ISO 7089 washer through the rear end-wall (spotface boss face X = C + 30, Z = 0)
    for (const sy of [-1, 1]) {
      screw("M3", 16, "-X", [CENTER_DIST + 30, sy * 29, DECK_Z], "bearings_axes", [60, sy * 105, 0], true);
    }

    curG = "gantry_elec";
    curV = new THREE.Vector3(0, 0, -70);
    put(
      // W5500 Ethernet LAN + 12V/24V Power into CONV_09
      makeCable([[120, -48, 16], [120, -82, 12], [132, -118, 6]], 2.6, 0x2563eb),
      makeCable([[145, -48, 16], [156, -82, 12], [172, -112, 6]], 2.2, 0x111827)
    );

    curV = new THREE.Vector3(0, -90, 0);
    // Active MG996R Sorting Diverter (SSOT: CONV_OPT_05a/b/c real STLs + true 42.9 mm MG996R + 25T Alu Disc Horn)
    if (cfg.diverter) {
      const [divBaseGeo, divArmGeo, divChuteGeo] = await Promise.all([
        tryLoadSTL(`${base}/CONV_OPT_05a_Diverter_Base_MG996R.stl`),
        tryLoadSTL(`${base}/CONV_OPT_05b_Diverter_Arm.stl`),
        tryLoadSTL(`${base}/CONV_OPT_05c_Side_Exit_Chute.stl`),
      ]);

      if (divBaseGeo) {
        place(divBaseGeo, m.petgCharcoal, [diverterX, -46.0, 56.0]);
      }
      if (divChuteGeo) {
        withVec(place(divChuteGeo, m.petgNavy, [diverterX, 46.0, 56.0]), 0, 90, 0);
      }

      // True 40.7 x 19.7 x 42.9 mm MG996R servo body (SSOT: flange at Z=82.0, body Z in [55.5, 98.4], spline Z in [98.4, 104.0])
      const servoBody = new THREE.Mesh(new THREE.BoxGeometry(40.7, 19.7, 42.9), m.servoDark);
      servoBody.position.set(diverterX - 10.0, -62.5, 82.0 - 5.05);
      servoBody.castShadow = true;
      const servoFlange = new THREE.Mesh(new THREE.BoxGeometry(54.0, 19.7, 2.5), m.servoDark);
      servoFlange.position.set(diverterX - 10.0, -62.5, 82.0 + 1.25);
      const servoSpline = new THREE.Mesh(new THREE.CylinderGeometry(3.0, 3.0, 5.6, 16), m.brass);
      servoSpline.rotation.x = Math.PI / 2;
      servoSpline.position.set(diverterX, -62.5, 82.0 + 19.2);
      put(servoBody, servoFlange, servoSpline);
      // 4x ISO 4762 M3x12: MG996R flange (49.5 mm hole pitch) -> CONV_OPT_05a
      for (const hx of [-24.5, 24.5]) {
        for (const hy of [-5, 5]) {
          screw("M3", 12, "-Z", [diverterX - 10.0 + hx, -62.5 + hy, 84.5], "gantry_elec", [0, -90, 40]);
        }
      }
      // CONV_OPT_05a (-Y, 2x M4x8) / CONV_OPT_05c (+Y, 2x M4x10) -> 2020 outer slots with Series-20 M4 T-nuts
      // STL holes: 05a at X = 175 +-14 (counterbore floor |Y| = 48.3), 05c at X = 175 +-12 (outer wall face |Y| = 52)
      for (const hx of [-14.0, 14.0]) {
        screw("M4", 8, "+Y", [diverterX + hx, -48.3, 56], "gantry_elec", [0, -120, 0]);
        tnutAt("-Y", [diverterX + hx, -46, 56], "gantry_elec", [0, -37, -60]);
      }
      for (const hx of [-12.0, 12.0]) {
        screw("M4", 10, "-Y", [diverterX + hx, 52, 56], "gantry_elec", [0, 120, 0]);
        tnutAt("+Y", [diverterX + hx, 46, 56], "gantry_elec", [0, 37, -60]);
      }

      // 25T CNC Aluminium Disc Horn (Ø25.0 × 3.0 mm at Z in [104.0, 107.0] -> z_rel = -28.5 from pivot Z=134.0)
      // + 2× M3×20 socket cap bolts on BCD r = 7.0 mm rotating rigidly with CONV_OPT_05b_Diverter_Arm!
      const aluDiscHorn = new THREE.Mesh(new THREE.CylinderGeometry(12.5, 12.5, 3.0, 28), m.alu);
      aluDiscHorn.rotation.x = Math.PI / 2;
      aluDiscHorn.position.set(0, 0, -28.5);
      aluDiscHorn.castShadow = true;
      diverterArmGrp.add(aluDiscHorn);

      for (const hx of [-7.0, 7.0]) {
        const m3Head = new THREE.Mesh(new THREE.CylinderGeometry(2.75, 2.75, 3.0, 14), m.chrome);
        m3Head.rotation.x = Math.PI / 2;
        m3Head.position.set(hx, 0, -8.5); // Z_world = 125.5 inside counterbore (seat at Z=124.0)
        const m3Shank = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.5, 20.0, 12), m.chrome);
        m3Shank.rotation.x = Math.PI / 2;
        m3Shank.position.set(hx, 0, -20.0); // Z_world in [104.0, 124.0]
        diverterArmGrp.add(m3Head, m3Shank);
      }

      // Real STL Diverter Arm (SSOT: pivot at (175.0, -62.5, 134.0), base Rx(180°); closes 0° -> +65° as an angled
      // DEFLECTOR GATE (98 mm arm, tip at (216.4, +26.3)) — never a cross-belt fence)
      if (divArmGeo) {
        const armMesh = makeMesh(divArmGeo, m.petgSky);
        armMesh.rotation.set(Math.PI, 0, 0, "XYZ");
        diverterArmGrp.add(armMesh);
      }

      // Servo cable routed neatly down to CONV_09 electronics box
      put(
        makeCable(
          [
            [diverterX - 10, -72, 60],
            [diverterX - 10, -62, 42],
            [GANTRY_X + 28, -46, 24],
            [GANTRY_X + 12, -26, 18],
          ],
          1.7,
          0xf97316
        )
      );
    }

    curV = new THREE.Vector3(0, 80, 0);
    // Physical FC-03 Optical Fork Sensor straddling CONV_08 20-slot Encoder Wheel + cable
    const fc03 = new THREE.Mesh(new THREE.BoxGeometry(14, 18, 22), m.servoDark);
    fc03.position.set(CENTER_DIST + 14, 52.5, DECK_Z + 12);
    put(fc03);
    put(makeCable([[CENTER_DIST + 14, 52.5, DECK_Z], [CENTER_DIST - 20, 48, 42], [GANTRY_X + 50, 38, 22], [GANTRY_X + 28, 24, 18]], 1.6, 0x334155));

    curV = new THREE.Vector3(0, 0, 130);
    place(map["CONV_07_Sensor_Gantry"], m.petgNavy, [GANTRY_X, 0, 89.5]);
    // Physical IR emitter/receiver pods on CONV_07 gantry + cable to CONV_09
    for (const sy of [-31, 31]) {
      const irPod = new THREE.Mesh(new THREE.BoxGeometry(10, 10, 14), m.servoDark);
      irPod.position.set(GANTRY_X, sy, 122);
      put(irPod);
    }
    put(makeCable([[GANTRY_X, 34, 118], [GANTRY_X, 44, 72], [GANTRY_X, 38, 32], [GANTRY_X, 26, 18]], 1.6, 0x111827));
    curV = null;
    withVec(place(map["CONV_09_Electronics_Box_ESP32"], m.petgNavy, [GANTRY_X, 0, 0]), 0, 0, -70);
    withVec(place(map["CONV_13_Electronics_Box_Lid"], m.petgSky, [GANTRY_X, 0, 32.75]), 0, 0, -30);
    withVec(place(map["CONV_10_Sorting_Chute_End"], m.petgSlate, [CENTER_DIST + 36.5, 0, 94]), 70, 0, 50);
    curG = "frame_base";
    place(map["CONV_11_Support_Leg_x2"], m.petgCharcoal, [35, 0, 0]);
    place(map["CONV_11_Support_Leg_x2"], m.petgCharcoal, [CENTER_DIST - 35, 0, 0]);
    curG = "gantry_elec";

    if (cfg.plc24v) {
      const plc = new THREE.Mesh(new THREE.BoxGeometry(46, 22, 24), m.amber);
      plc.position.set(GANTRY_X, -64, 18);
      put(withVec(plc, 0, -90, 0));
    }

    // 3-piece split sprockets (print->local: L Rx(90)*Tz(5.8), Hub Rx(-90)*Tz(-5.8), R Rx(-90)*Tz(5.8)) + 3x Ø3 alignment pins
    // on R = 8.2 at 0/250/300 deg about the Y axle (pin print Z in [0,16.6] -> Y in [-8.3, 8.3]). All children of the rotating group.
    const SPLIT_Y = 5.8;
    const lMtx = rotX(90).multiply(shiftZ(SPLIT_Y));
    const hMtx = rotX(-90).multiply(shiftZ(-SPLIT_Y));
    const rMtx = rotX(-90).multiply(shiftZ(SPLIT_Y));
    const pinGeo = bake(map["CONV_Sprocket_Alignment_Pin_3mm"], new THREE.Matrix4().makeTranslation(0, -8.3, 0).multiply(rotX(-90)));
    const subExplode: { o: THREE.Object3D; base: THREE.Vector3; vec: THREE.Vector3 }[] = [];
    const addSplitSprocket = (grp: THREE.Group, tag: string) => {
      const pieces: [string, THREE.Matrix4, number][] = [
        ["ToothDisc_L", lMtx, -35],
        ["CenterHub", hMtx, 0],
        ["ToothDisc_R", rMtx, 35],
      ];
      for (const [piece, mtx, dy] of pieces) {
        const mesh = makeMesh(bake(map[`${tag}_${piece}`], mtx), m.petgSky);
        grp.add(mesh);
        subExplode.push({ o: mesh, base: mesh.position.clone(), vec: new THREE.Vector3(0, dy, 0) });
      }
      [0, 250, 300].forEach((angDeg, i) => {
        const a = angDeg * DEG2RAD;
        const pin = makeMesh(pinGeo, m.brass);
        pin.position.set(8.2 * Math.cos(a), 0, 8.2 * Math.sin(a));
        grp.add(pin);
        nestedFasteners.push(pin); // brass Ø3 pins are hardware -> follow the hardware toggle (visible state set in applyView)
        subExplode.push({ o: pin, base: pin.position.clone(), vec: new THREE.Vector3(0, i % 2 === 0 ? -18 : 18, 0) });
      });
    };
    addSplitSprocket(driveGrp, "CONV_04_Drive_Sprocket_12T");
    addSplitSprocket(idlerGrp, "CONV_05_Idler_Sprocket_12T");
    subExplodeParts = subExplode;
    // 2x DIN 916 M3x8 radial cup-point grub screws per sprocket + captive M3 nut in the hub trap (STL-verified:
    // axis (sin a, 0, cos a) at Y = -13.5 / a = -15 deg and Y = +13.5 / a = -105 deg; hub OD r = 12, nut trap r = 6.4..8.8).
    // Children of the sprocket group -> they rotate with it.
    const addClampSet = (grp: THREE.Group) => {
      for (const [gy, angDeg] of [[-13.5, -15], [13.5, -105]] as [number, number][]) {
        const a = angDeg * DEG2RAD;
        const d = new THREE.Vector3(Math.sin(a), 0, Math.cos(a));
        const parts3 = [
          { o: kit.makeGrubM3(8, "+Z"), r: 12.0, flip: true },
          { o: kit.makeHexNut("M3", "+Z"), r: 6.4, flip: false },
        ];
        for (const { o, r, flip } of parts3) {
          // grub: insertion direction = inwards (-d); nut: seating-face normal outwards (+d)
          o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), flip ? d.clone().negate() : d);
          o.position.set(d.x * r, gy, d.z * r);
          grp.add(o);
          nestedFasteners.push(o);
        }
      }
    };
    addClampSet(driveGrp);
    addClampSet(idlerGrp);

    // ===================== COTS fasteners matching CAD hole coordinates =====================
    const legX = [35, CENTER_DIST - 35];
    for (const lx of legX) {
      for (const sy of [-1, 1]) {
        const inward: AxisDir = sy < 0 ? "+Y" : "-Y";
        const outward: AxisDir = sy < 0 ? "-Y" : "+Y";
        // Step 1: CONV_11 clamp screw (head on leg wall at |Y|=50.8) + M4 T-nut in the outer 2020 slot (|Y|=46)
        screw("M4", 10, inward, [lx, sy * 50.8, 56], "frame_base", [0, sy * 55, -120]);
        tnutAt(outward, [lx, sy * 46, 56], "frame_base", [0, sy * 37, -60]);
        // bench-mount screws in the foot flanges (|Y|=58)
        screw("M4", 10, "-Z", [lx, sy * 58, 10], "frame_base", [0, 0, -80]);
      }
    }

    // Step 2: top-slot shelf screws (M4x10) + T-nuts. vslot_xs in the generator: 64/96 (01A/02A), 144+150j / 246+150j (mid),
    // 144/176 + 150*midCount (rear; 02B shelf ends at x = 200.5 so 176 is still inside). The shelf STL has plain Ø4.2 holes
    // (no counterbore): head seats on the shelf top (z = DECK_Z - 8 = 74), T-nut sits in the 2020 top slot under it (z = 66).
    const shelfX = [64, 96, ...Array.from({ length: midCount }, (_, j) => [144 + 150 * j, 246 + 150 * j]).flat(), 144 + 150 * midCount, 176 + 150 * midCount];
    for (const x of shelfX) {
      for (const sy of [-1, 1]) {
        screw("M4", 10, "-Z", [x, sy * 36, DECK_Z - 8], "frame_sides", [0, sy * 145, 40]);
        tnutAt("+Z", [x, sy * 36, 66], "frame_sides", [0, sy * 145, -40]);
      }
    }
    // Shelf clamp: M3x14 from the shelf outer face (|Y| = 40.2) through shelf + rail into a captive M3 nut in the hex pocket
    // (pocket floor |Y| = 28.5, opens on the inner face). z = DECK_Z - 11.2. 14 mm = head seat 40.2 -> tip 26.2 = nut end.
    // clampXs: 76/86 (front), 184/218 + 150j (mid), 156/166 + 150*midCount (rear).
    for (const x of clampXs) {
      for (const sy of [-1, 1]) {
        const inward: AxisDir = sy < 0 ? "+Y" : "-Y";
        screw("M3", 14, inward, [x, sy * 40.2, DECK_Z - 11.2], "frame_sides", [0, sy * 170, -18]);
        nutAt("M3", inward, [x, sy * 28.5, DECK_Z - 11.2], "frame_sides", [0, sy * 75, 0]);
      }
    }
    // Step-lap splice joints (X = 120 + 150 j): CONV_Lap_Splice_Plate has 4x M4 at dx = +-10 (z = 80 / 93.5). M4x12 head on the
    // outer rail face (|Y| = 32.5) -> rail (7) -> plate (floor 1.6, nut pocket floor at |Y| = 23.9); M4 nut seated on that floor.
    for (let j = 0; j <= midCount; j++) {
      const jx = 120 + 150 * j;
      for (const dx of [-10, 10]) {
        for (const sz of [80, 93.5]) {
          for (const sy of [-1, 1]) {
            const inward: AxisDir = sy < 0 ? "+Y" : "-Y";
            screw("M4", 12, inward, [jx + dx, sy * 32.5, sz], "frame_sides", [0, sy * 150, 0]);
            nutAt("M4", inward, [jx + dx, sy * 23.9, sz], "frame_sides", [0, sy * 60, 0]);
          }
        }
      }
    }
    // CONV_15 cross-braces are hex-locked into the rail windows (no side bolt holes in the CAD) -> no M3 screws here.
    if (isHD) {
      // HD_05 slide bed -> CONV_15: M4x20 + M4 nuts under the brace. Bed holes (STL) sit at X = 120.5 -/+ 55.5 = 65 / 176,
      // Y = +-12; counterbore floor at z = 94.05, brace underside z = 76.2. 176 only coincides with a brace on the 300 mm frame.
      for (const bx of lenMm === 300 ? [65.0, 176.0] : [65.0]) {
        for (const sy of [-1, 1]) {
          screw("M4", 20, "-Z", [bx, sy * 12, 94.05], "frame_sides", [0, 0, 85]);
          nutAt("M4", "-Z", [bx, sy * 12, 76.2], "frame_sides", [0, 0, 20]);
        }
      }
    }

    // Step 6: electronics box CONV_09 (4x M4x10 up from below into bottom-slot T-nuts), lid CONV_13 (4x M3x8), sensor gantry CONV_07
    for (const dx of [-65, 65]) {
      for (const sy of [-1, 1]) {
        screw("M4", 10, "+Z", [GANTRY_X + dx, sy * 36, 41.2], "gantry_elec", [0, 0, -110], true);
        tnutAt("-Z", [GANTRY_X + dx, sy * 36, 46], "gantry_elec", [0, sy * 40, -58]);
      }
    }
    // CONV_13 lid: 4x M3x8 in the counterbores at (+-66.5, +-22), floor z = 32.7
    for (const dx of [-66.5, 66.5]) {
      for (const sy of [-1, 1]) {
        screw("M3", 8, "-Z", [GANTRY_X + dx, sy * 22, 32.7], "gantry_elec", [0, 0, 10]);
      }
    }
    // CONV_07 gantry: legs bolt SIDEWAYS (Y) through the 4.8 mm walls (|Y| 46.2..51) at X = -11.5 / +7.5, Z = 56 into 2020 outer-slot T-nuts
    for (const gx of [GANTRY_X - 11.5, GANTRY_X + 7.5]) {
      for (const sy of [-1, 1]) {
        screw("M4", 10, sy < 0 ? "+Y" : "-Y", [gx, sy * 51, 56], "gantry_elec", [0, sy * 130, 60]);
        tnutAt(sy < 0 ? "-Y" : "+Y", [gx, sy * 46, 56], "gantry_elec", [0, sy * 37, -60]);
      }
    }

    encGrp.add(makeMesh(map["CONV_08_Encoder_Wheel_20Slot"], m.brass));

    for (const lg of linkGroups) {
      lg.add(makeMesh(chainLinkGeo, m.petgSlate));
    }
    for (const p of pucks) {
      p.grp.add(makeMesh(map["CONV_12_Workpiece_Puck_35mm"], p.mat));
    }

    // Standard Rev K2 sensors seated DIRECTLY into CONV_07's real molded pockets + optional V-Slot rail sensors!
    curV = new THREE.Vector3(0, 0, 200);
    if (cfg.sensors.inductiveM12) {
      // LJ12A3-4-Z/BX M12 threaded VERTICALLY right through CONV_07's built-in Ø12.2 mm bore at (X=135, Y=0, Z=152)!
      // Exact Z_spids = 135.60 mm on HD (134.20 mm on Std) = 2.00 mm air gap above the 18.0 mm puck top (133.60 / 132.20 mm)!
      const m12TipBottomZ = (isHD ? 115.6 : 114.2) + 18.0 + 2.0;
      const cyl = new THREE.Mesh(new THREE.CylinderGeometry(6.0, 6.0, 56, 20), m.chrome);
      cyl.rotation.x = Math.PI / 2;
      cyl.position.set(m12X, 0, m12TipBottomZ + 30.5);
      const tip = new THREE.Mesh(new THREE.CylinderGeometry(5.6, 5.6, 5, 20), m.amber);
      tip.rotation.x = Math.PI / 2;
      tip.position.set(m12X, 0, m12TipBottomZ + 2.5);
      const nutTop = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 4.5, 6), m.brass);
      nutTop.rotation.x = Math.PI / 2;
      nutTop.position.set(m12X, 0, m12TipBottomZ + 21.5);
      const nutBot = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 4.5, 6), m.brass);
      nutBot.rotation.x = Math.PI / 2;
      nutBot.position.set(m12X, 0, m12TipBottomZ + 6.5);
      put(cyl, tip, nutTop, nutBot);

      m12Led = new THREE.MeshBasicMaterial({ color: 0x334155 });
      const led = new THREE.Mesh(new THREE.SphereGeometry(4.2, 12, 12), m12Led);
      led.position.set(m12X, 0, m12TipBottomZ + 59.5);
      put(led);
      // Cable neatly routed from top of M12 barrel down CONV_07's +Y leg into CONV_09
      put(
        makeCable(
          [
            [m12X, 0, m12TipBottomZ + 60.5],
            [m12X, 26, m12TipBottomZ + 64.5],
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
      put(pcb, header);

      tcsLed = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.25 });
      const cone = new THREE.Mesh(new THREE.ConeGeometry(14, 24, 16), tcsLed);
      cone.rotation.x = Math.PI / 2;
      cone.position.set(tcsX, 0, 130);
      put(cone);
      // I2C cable neatly routed from TCS34725 across CONV_07 and down -Y leg into CONV_09
      put(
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

    curV = new THREE.Vector3(0, 80, 40);
    if (cfg.sensors.tofVl53) {
      // Optional CONV_OPT_03 mounted on vertical riser post bolted to +Y 2020 rail -> aims INWARD at puck height (Z = 123 mm)!
      const riser = new THREE.Mesh(new THREE.BoxGeometry(16, 12, 74), m.petgCharcoal);
      riser.position.set(tofX, 46, 86);
      put(riser);
      const g = await loadSharedSTL(`${base}/CONV_OPT_03_VL53L0X_ToF_Laser_Mount.stl`);
      place(g, m.petgNavy, [tofX, 46, 112], [0, 0, Math.PI]);
      const pcb = new THREE.Mesh(new THREE.BoxGeometry(18, 3.5, 14), m.violet);
      pcb.position.set(tofX, 34, 123);
      put(pcb);
      tofBeam = new THREE.Mesh(
        new THREE.CylinderGeometry(1.1, 1.1, 46, 8),
        new THREE.MeshBasicMaterial({ color: 0xf43f5e, transparent: true, opacity: 0.85 })
      );
      tofBeam.position.set(tofX, 11, 123);
      put(tofBeam);
      put(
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

    curV = new THREE.Vector3(0, -80, 40);
    if (cfg.sensors.ultrasonic) {
      // Optional CONV_OPT_04 mounted on vertical riser post bolted to -Y 2020 rail -> aims INWARD (+Y) at puck height (Z = 124 mm)!
      const riser = new THREE.Mesh(new THREE.BoxGeometry(18, 12, 74), m.petgCharcoal);
      riser.position.set(usX, -46, 86);
      put(riser);
      const g = await loadSharedSTL(`${base}/CONV_OPT_04_HCSR04_Ultrasonic_Mount.stl`);
      place(g, m.petgNavy, [usX, -46, 110], [0, 0, 0]);
      const pcb = new THREE.Mesh(
        new THREE.BoxGeometry(45, 3, 20),
        new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.4 })
      );
      pcb.position.set(usX, -34, 124);
      put(pcb);
      for (const dx of [-13, 13]) {
        const tx = new THREE.Mesh(new THREE.CylinderGeometry(7.6, 7.6, 10, 18), m.chrome);
        tx.position.set(usX + dx, -28, 124);
        put(tx);
      }
      usCone = new THREE.MeshBasicMaterial({ color: 0x818cf8, transparent: true, opacity: 0.2 });
      const cone = new THREE.Mesh(new THREE.ConeGeometry(16, 44, 16), usCone);
      cone.position.set(usX, -4, 124);
      put(cone);
      put(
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
    curV = null;

    for (const root of parts) {
      root.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh || o.userData.isCable) return;
        if ((mesh.material as THREE.Material).type === "MeshBasicMaterial") return;
        pickables.push(o);
      });
    }
    applyView();
    // teardown happened while STLs were still loading: free what was just built
    if (disposed) disposeAll();
  })();

  // Exact analytical shared-hinge closed-chain kinematics solver ported 1:1 from verify_conveyor_interferences.py!
  // Guarantees rigid ~15.0000 mm pin-to-pin pitch and 0.000 mm³ B-Rep neighbor overlap across ALL phases (0°..30°)!
  const mSpan = (N_LINKS - Z_TEETH) / 2;
  const eyeRadiusMm = isHD ? 3.4 : 3.03;
  const totalPerim = N_LINKS * PITCH_MM; // Exact 660.0 / 960.0 / 1260.0 mm
  let offsetMm = 0;
  let totalDistMm = 0;
  let pulses = 0;
  let diverterAngleDeg = 0;

  function solveClosedChainPins(phaseDeg: number): { pins: [number, number][]; dRad: number; phModRad: number } {
    const stepDeg = 360 / Z_TEETH; // 30°
    const kTooth = Math.floor((phaseDeg + 0.5 * stepDeg - 1e-9) / stepDeg);
    const phMod = phaseDeg - kTooth * stepDeg; // Symmetric (-15°, +15°] tooth-handoff wrapping
    const phRad = phMod * DEG2RAD;
    const angDrvTop = 0.5 * Math.PI - phRad;
    const p6x = R_POLY * Math.cos(angDrvTop);
    const p6z = DECK_Z + R_POLY * Math.sin(angDrvTop);
    const targetTopLen = mSpan * PITCH_MM;

    const topDistErr = (dR: number) => {
      const ang = angDrvTop - dR;
      const px = CENTER_DIST + R_POLY * Math.cos(ang);
      const pz = DECK_Z + R_POLY * Math.sin(ang);
      return Math.hypot(px - p6x, pz - p6z) - targetTopLen;
    };

    let dRad = 0;
    if (Math.abs(topDistErr(0)) >= 1e-11) {
      let lo = -0.35;
      let hi = 0.35;
      for (let it = 0; it < 56; it++) {
        const mid = 0.5 * (lo + hi);
        if (topDistErr(mid) < 0) lo = mid;
        else hi = mid;
      }
      dRad = 0.5 * (lo + hi);
    }

    const pins: [number, number][] = [];
    for (let k = 0; k < 7; k++) {
      const ang = (-90 - phMod - stepDeg * k) * DEG2RAD;
      pins.push([R_POLY * Math.cos(ang), DECK_Z + R_POLY * Math.sin(ang)]);
    }

    const angIdlTop = angDrvTop - dRad;
    const pTopEndX = CENTER_DIST + R_POLY * Math.cos(angIdlTop);
    const pTopEndZ = DECK_Z + R_POLY * Math.sin(angIdlTop);
    const zRailPinMin = 107.15 + eyeRadiusMm;
    for (let j = 1; j < mSpan; j++) {
      const t = j / mSpan;
      const px = p6x + t * (pTopEndX - p6x);
      let pz = p6z + t * (pTopEndZ - p6z);
      if (px >= 32.0 && px <= CENTER_DIST - 32.0 && pz < zRailPinMin) {
        pz = zRailPinMin;
      }
      pins.push([px, pz]);
    }

    for (let k = 0; k < 7; k++) {
      const ang = angIdlTop - k * stepDeg * DEG2RAD;
      pins.push([CENTER_DIST + R_POLY * Math.cos(ang), DECK_Z + R_POLY * Math.sin(ang)]);
    }

    const pBotStart = pins[pins.length - 1];
    const pBotEnd = pins[0];
    const vx = pBotEnd[0] - pBotStart[0];
    const vz = pBotEnd[1] - pBotStart[1];
    const chordLen = Math.hypot(vx, vz);
    const pRet = Math.max(PITCH_MM, chordLen / mSpan);

    if (mSpan * pRet <= chordLen + 1e-10) {
      for (let j = 1; j < mSpan; j++) {
        const t = j / mSpan;
        pins.push([pBotStart[0] + t * vx, pBotStart[1] + t * vz]);
      }
    } else {
      const ratio = chordLen / pRet;
      let loA = 1e-9;
      let hiA = Math.PI / mSpan - 1e-6;
      for (let it = 0; it < 64; it++) {
        const midA = 0.5 * (loA + hiA);
        if (Math.sin(mSpan * midA) / Math.sin(midA) > ratio) loA = midA;
        else hiA = midA;
      }
      const alpha = 0.5 * (loA + hiA);
      const rArc = pRet / (2 * Math.sin(alpha));
      const ux = vx / chordLen;
      const uz = vz / chordLen;
      const nxUp = uz;
      const nzUp = -ux;
      const midChordX = 0.5 * (pBotStart[0] + pBotEnd[0]);
      const midChordZ = 0.5 * (pBotStart[1] + pBotEnd[1]);
      const hCenter = rArc * Math.cos(mSpan * alpha);
      const cxArc = midChordX + hCenter * nxUp;
      const czArc = midChordZ + hCenter * nzUp;
      const th0 = Math.atan2(pBotStart[1] - czArc, pBotStart[0] - cxArc);
      const thEnd = Math.atan2(pBotEnd[1] - czArc, pBotEnd[0] - cxArc);
      let dth = ((thEnd - th0 + Math.PI) % (2 * Math.PI));
      if (dth < 0) dth += 2 * Math.PI;
      dth -= Math.PI;
      const stepTh = dth / mSpan;
      for (let j = 1; j < mSpan; j++) {
        const th = th0 + j * stepTh;
        pins.push([cxArc + rArc * Math.cos(th), czArc + rArc * Math.sin(th)]);
      }
    }

    return { pins, dRad, phModRad: phRad };
  }

  function placeChainLinks(sOffset: number) {
    const phaseDeg = (sOffset / PITCH_MM) * (360 / Z_TEETH);
    const { pins } = solveClosedChainPins(phaseDeg);
    for (let i = 0; i < N_LINKS; i++) {
      const [x0, z0] = pins[i];
      const [x1, z1] = pins[(i + 1) % N_LINKS];
      const dxSeg = x1 - x0;
      const dzSeg = z1 - z0;
      const seg = Math.hypot(dxSeg, dzSeg) || PITCH_MM;
      const ux = dxSeg / seg;
      const uz = dzSeg / seg;
      const nx = -uz;
      const nz = ux;
      // Coaxial press-fit bore alignment (+X_local = +7.5) + exact +1.20 mm outward hinge-to-origin offset from verify_conveyor_interferences.py:205!
      const shiftFwd = 0.5 * (seg - PITCH_MM);
      const mx = 0.5 * (x0 + x1) + shiftFwd * ux + 1.2 * nx;
      const mz = 0.5 * (z0 + z1) + shiftFwd * uz + 1.2 * nz;
      linkGroups[i].position.set(mx, 0, mz);
      linkGroups[i].rotation.y = -Math.atan2(uz, ux);
    }
  }
  placeChainLinks(0);

  function step(dt: number, speedMmPerSec: number): ConveyorSensorStatus {
    const moveTarget = explodeAmt > 0.01 || beltHidden ? 0 : 1;
    motion += (moveTarget - motion) * Math.min(1, dt * 6);
    if (Math.abs(motion - moveTarget) < 0.001) motion = moveTarget;
    const dx = speedMmPerSec * dt * motion;
    offsetMm = (offsetMm + dx + totalPerim * 10) % totalPerim;
    totalDistMm += dx;
    pulses += Math.abs(dx) * ENCODER_PULSES_PER_MM;

    // Exact 30°/link polygonal sprocket rotation synchronized with solveClosedChainPins + 15° B-Rep valley base phase!
    const rot = (totalDistMm / PITCH_MM) * (30 * DEG2RAD);
    driveGrp.rotation.y = SPROCKET_BASE_RAD + rot;
    idlerGrp.rotation.y = SPROCKET_BASE_RAD + rot;
    encGrp.rotation.y = rot;
    if (isHD) {
      bullGearGrp.rotation.y = rot;
      pinionGrp.rotation.y = -rot * 3;
    }

    placeChainLinks(offsetMm);

    let irBlocked = false;
    let metalDetected = false;
    let colorDetected = "Ingen";
    let tofHeightMm = 0;
    let ultrasonicDetected = false;
    let diverterTargetDeg = 0;

    for (const p of pucks) {
      const prevX = p.x;
      // Advance monotonic 420 mm-spaced feeder stream coordinate (maintains exact >= 420 mm > 320 mm spacing!)
      p.streamX += dx;
      const streamMin = -540.0;
      const streamMax = streamMin + PUCK_STREAM_LOOP_MM; // [-540, +720) covers [-12, 552] on 300/450/600 mm!
      let wrapped = false;
      if (p.streamX >= streamMax) {
        p.streamX -= PUCK_STREAM_LOOP_MM;
        wrapped = true;
      } else if (p.streamX < streamMin) {
        p.streamX += PUCK_STREAM_LOOP_MM;
        wrapped = true;
      }
      if (wrapped) {
        p.x = p.streamX;
        p.y = 0;
        p.trigDistMm = null;
        p.sAlongGate = null;
        p.inChute = false;
      }

      if (cfg.diverter && dx >= 0) {
        if (!p.inChute && p.sAlongGate === null) {
          p.x = p.streamX;
          // Inductive M12 trigger at X = 135.0 mm latches ONLY on metal pucks (firmware g_diverter_trig_pos_mm)
          if (p.metal && p.trigDistMm === null && prevX < m12X && p.x >= m12X) {
            p.trigDistMm = totalDistMm - (p.x - m12X);
          }
          // Physical contact against the diverter arm applies to ALL puck types whenever the arm extends across the belt!
          const onBelt = p.x >= -12 && p.x <= CENTER_DIST + 12;
          if (onBelt && diverterAngleDeg > 12) {
            const aCur = diverterAngleDeg * DEG2RAD;
            const rx = p.x - diverterX;
            const ry = p.y - DIVERTER_PIVOT_Y;
            const dSigned = rx * Math.sin(aCur) - ry * Math.cos(aCur);
            const sAlong = rx * Math.cos(aCur) + ry * Math.sin(aCur);
            if (dSigned > -PUCK_R_MM && sAlong > 0 && sAlong < DIVERTER_ARM_MM) {
              p.sAlongGate = sAlong;
              p.x = diverterX + sAlong * Math.cos(aCur) - PUCK_R_MM * Math.sin(aCur);
              p.y = DIVERTER_PIVOT_Y + sAlong * Math.sin(aCur) + PUCK_R_MM * Math.cos(aCur);
            }
          }
        } else if (p.sAlongGate !== null) {
          // 2D Coulomb steady-state transport along closed gate: u_slide = cos(a) - mu_w*sin(a)
          const aCur = Math.max(12, diverterAngleDeg) * DEG2RAD;
          const uSlide = Math.max(0.12, Math.cos(aCur) - DIVERTER_MU_WALL * Math.sin(aCur));
          p.sAlongGate += dx * uSlide;
          const sClamp = Math.min(DIVERTER_ARM_MM, p.sAlongGate);
          p.x = diverterX + sClamp * Math.cos(aCur) - PUCK_R_MM * Math.sin(aCur);
          p.y = DIVERTER_PIVOT_Y + sClamp * Math.sin(aCur) + PUCK_R_MM * Math.cos(aCur);
          if (p.sAlongGate >= DIVERTER_ARM_MM) {
            // Exact CAD arm-tip release at s = 98.0 mm -> (200.6, +33.7) onto 22° CONV_OPT_05c floor X in [162, 225]!
            p.sAlongGate = null;
            p.inChute = true;
          }
        } else if (p.inChute) {
          // Off the moving belt: descend down stationary 22° CONV_OPT_05c side exit chute at constant X ≈ 200.6 mm
          p.y = Math.min(82, p.y + dx * 0.95);
        }

        // Hold 65° gate closed over the exact firmware encoder window [5, 320] mm after M12 metal trigger!
        if (p.metal && p.trigDistMm !== null) {
          const distAfterM12 = totalDistMm - p.trigDistMm;
          if (distAfterM12 >= DIVERTER_CLOSE_AFTER_M12_MM && distAfterM12 <= DIVERTER_OPEN_AFTER_M12_MM) {
            diverterTargetDeg = Math.max(diverterTargetDeg, DIVERTER_GATE_DEG);
          }
        }
      } else {
        p.x = p.streamX;
        p.y = 0;
        p.trigDistMm = null;
        p.sAlongGate = null;
        p.inChute = false;
      }

      const onPhysicalBelt = p.x >= -12 && p.x <= CENTER_DIST + 12;
      p.grp.visible = onPhysicalBelt || p.sAlongGate !== null || p.inChute;

      const puckBaseZ = isHD ? 115.6 : 114.2;
      const zDrop = p.y > 26 ? (p.y - 26) * Math.tan(22 * DEG2RAD) : 0;
      p.grp.position.set(p.x, p.y, puckBaseZ - zDrop);

      if (p.grp.visible) {
        if (Math.abs(p.x - irX) < 18 && p.y < 18) irBlocked = true;
        if (cfg.sensors.inductiveM12 && p.metal && Math.abs(p.x - m12X) < 20 && p.y < 18) metalDetected = true;
        if (cfg.sensors.colorTcs && Math.abs(p.x - tcsX) < 20 && p.y < 18) colorDetected = p.color;
        if (cfg.sensors.tofVl53 && Math.abs(p.x - tofX) < 18 && p.y < 18) tofHeightMm = 18;
        if (cfg.sensors.ultrasonic && Math.abs(p.x - usX) < 22 && p.y < 18) ultrasonicDetected = true;
      }
    }

    if (cfg.diverter) {
      const alpha = Math.min(1, dt * 14);
      diverterAngleDeg += (diverterTargetDeg - diverterAngleDeg) * alpha;
      diverterArmGrp.rotation.z = diverterAngleDeg * DEG2RAD;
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
  return { root, ready, step, pickables, setAssemblyView, dispose: disposeAll };
}

function buildConveyorV2Scene(cfg: ConfigState["conveyor"]): ConveyorHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  const asm = new THREE.Group();
  asm.position.set(-240, 0, 0);
  cad.add(asm);

  const parts: THREE.Object3D[] = [];
  const pickables: THREE.Object3D[] = [];
  const kit = createHardwareKit(m);
  const ownedGeos: THREE.BufferGeometry[] = [];
  const ownedMats: THREE.Material[] = [];
  const stlGeos = new Set<THREE.BufferGeometry>();
  const highlightMats = new Map<THREE.Material, THREE.MeshStandardMaterial>();
  let disposed = false;

  let view: ConveyorAssemblyView = {
    maxStep: 6,
    hiddenGroups: new Set(),
    explode: 0,
    selectedGroup: null,
    showFasteners: true,
  };

  const groupOfV2 = (name: string): { g: ConveyorPartGroupId; vec: THREE.Vector3 } => {
    if (name.startsWith("V2_01")) return { g: "frame_base", vec: new THREE.Vector3(0, 0, -55) };
    if (name.startsWith("V2_08")) return { g: "frame_sides", vec: new THREE.Vector3(0, 0, 35) };
    if (name.startsWith("V2_02") || name.startsWith("V2_03") || name.startsWith("V2_16")) {
      const sy = name.includes("_L") || name.includes("03L") ? -1 : 1;
      return { g: "bearings_axes", vec: new THREE.Vector3(name.includes("02") ? -35 : 35, sy * 45, 20) };
    }
    if (name.startsWith("V2_04") || name.startsWith("V2_05") || name.startsWith("V2_15")) {
      const dx = name.startsWith("V2_04") ? -25 : 25;
      return { g: "sprockets", vec: new THREE.Vector3(dx, 0, 55) };
    }
    if (name.startsWith("V2_06") || name.startsWith("V2_07") || name.startsWith("V2_17")) {
      return { g: "motor_mount", vec: new THREE.Vector3(-35, -65, -25) };
    }
    if (name.startsWith("V2_10")) return { g: "gantry_elec", vec: new THREE.Vector3(0, 0, 90) };
    if (name.startsWith("V2_09")) {
      return { g: "gantry_elec", vec: new THREE.Vector3(0, 0, -70) };
    }
    return { g: "gantry_elec", vec: new THREE.Vector3(0, name.startsWith("V2_14") ? -65 : 0, 85) };
  };

  const matOfV2 = (name: string): THREE.Material => {
    if (name.startsWith("V2_04") || name.startsWith("V2_05") || name.startsWith("V2_15")) return m.amber;
    if (name.startsWith("V2_06") || name.startsWith("V2_07") || name.startsWith("V2_16") || name.startsWith("V2_17")) return m.petgSky;
    if (name.startsWith("V2_08")) return m.petgSlate;
    if (name.startsWith("V2_11") || name.startsWith("V2_12") || name.startsWith("V2_13") || name.startsWith("V2_14")) return m.petgNavy;
    return m.petgCharcoal;
  };

  const nestedFasteners: THREE.Object3D[] = [];

  const tagObj = <T extends THREE.Object3D>(o: T, g: ConveyorPartGroupId, vec: THREE.Vector3, isFastener = false): T => {
    o.userData.partGroup = g;
    o.userData.basePos = o.position.clone();
    o.userData.explodeVec = vec.clone();
    if (isFastener) o.userData.isFastener = true;
    parts.push(o);
    asm.add(o);
    return o;
  };

  const toMat4 = (rows: number[][]): THREE.Matrix4 => {
    const f = rows.flat();
    return new THREE.Matrix4().set(
      f[0], f[1], f[2], f[3],
      f[4], f[5], f[6], f[7],
      f[8], f[9], f[10], f[11],
      f[12], f[13], f[14], f[15]
    );
  };

  // Animated groups
  const linkGroups: THREE.Group[] = Array.from({ length: 76 }, () => {
    const g = new THREE.Group();
    tagObj(g, "belt", new THREE.Vector3(0, 0, 50));
    return g;
  });
  const drivePivotGrp = new THREE.Group();
  drivePivotGrp.position.set(0, 0, 92.0);
  tagObj(drivePivotGrp, "sprockets", new THREE.Vector3(-25, 0, 55));

  const idlerPivotGrp = new THREE.Group();
  idlerPivotGrp.position.set(480.0, 0, 92.0);
  tagObj(idlerPivotGrp, "sprockets", new THREE.Vector3(25, 0, 55));

  const gt2PulleyPivotGrp = new THREE.Group();
  gt2PulleyPivotGrp.position.set(2.0, -28.45, 28.28);
  tagObj(gt2PulleyPivotGrp, "motor_mount", new THREE.Vector3(0, -40, 35));

  const armPivotGrp = new THREE.Group();
  armPivotGrp.position.set(322.0, 74.2, 0);
  tagObj(armPivotGrp, "gantry_elec", new THREE.Vector3(0, 55, 75));

  const puckDefs: { color: THREE.Material; metal: boolean }[] = [
    { color: m.chrome, metal: true },
    { color: m.redPuck, metal: false },
    { color: m.bluePuck, metal: false },
  ];
  const pucks = puckDefs.map((d, idx) => {
    const grp = new THREE.Group();
    tagObj(grp, "belt", new THREE.Vector3(0, 0, 90));
    return {
      grp,
      mat: d.color,
      metal: d.metal,
      streamX: 60 + idx * 145,
      x: 60 + idx * 145,
      y: 0,
      chuteProgress: -1,
      metalLatched: false,
    };
  });

  const applyView = () => {
    const o = view;
    const showFast = o.showFasteners ?? true;
    for (const part of parts) {
      const g = part.userData.partGroup as string;
      const visible = (CONVEYOR_GROUP_STEP[g] ?? 99) <= o.maxStep && !o.hiddenGroups.has(g);
      part.visible = visible && (showFast || !part.userData.isFastener);
      part.position.copy(part.userData.basePos as THREE.Vector3);
      if (o.explode !== 0) part.position.addScaledVector(part.userData.explodeVec as THREE.Vector3, o.explode);
      const sel = o.selectedGroup === g;
      part.traverse((c) => {
        const mesh = c as THREE.Mesh;
        if (!mesh.isMesh) return;
        const orig = (mesh.userData.origMat as THREE.Material) ?? mesh.material;
        mesh.userData.origMat = orig;
        if (!sel) {
          mesh.material = orig;
        } else {
          let hi = highlightMats.get(orig);
          if (!hi) {
            hi = (orig as THREE.MeshStandardMaterial).clone();
            hi.emissive = new THREE.Color(0x38bdf8);
            hi.emissiveIntensity = 0.45;
            highlightMats.set(orig, hi);
          }
          mesh.material = hi;
        }
      });
    }
    for (const nf of nestedFasteners) {
      const g = (nf.userData.partGroup as string) ?? "gantry_elec";
      const visible = (CONVEYOR_GROUP_STEP[g] ?? 99) <= o.maxStep && !o.hiddenGroups.has(g);
      nf.visible = visible && showFast;
    }
  };

  const V2_CACHE_REV = "20261222-v2-safety";
  const ready = (async () => {
    const resp = await fetch(`/models/conveyor_v2/assembly_transforms_v2.json?v=${V2_CACHE_REV}`);
    const tfJson = (await resp.json()) as {
      parts: Record<
        string,
        {
          print_to_world: number[][];
          instances: { type: string; matrix: number[][] }[];
        }
      >;
    };

    const partNames = Object.keys(tfJson.parts);
    const [v2Stls, chainG, puckG] = await Promise.all([
      Promise.all(
        partNames.map(async (n) => {
          const g = await loadSTL(`/models/conveyor_v2/${n}.stl?v=${V2_CACHE_REV}`);
          stlGeos.add(g);
          return [n, g] as const;
        })
      ),
      loadSTL(`/models/conveyor/CONV_06_Chain_Link.stl?v=${V2_CACHE_REV}`).then((g) => {
        stlGeos.add(g);
        return g;
      }),
      loadSTL(`/models/conveyor/CONV_12_Workpiece_Puck_35mm.stl?v=${V2_CACHE_REV}`).then((g) => {
        stlGeos.add(g);
        return g;
      }),
    ]);

    const v2Map = Object.fromEntries(v2Stls);
    const armWorldMat = toMat4(tfJson.parts["V2_13_Diverter_Arm"].print_to_world);
    const armInvPivot = new THREE.Matrix4().makeTranslation(-322.0, -74.2, 0).multiply(armWorldMat);

    for (const [name, info] of Object.entries(tfJson.parts)) {
      const baseGeo = v2Map[name];
      const { g, vec } = groupOfV2(name);
      const baseMat = matOfV2(name);
      const wMat = toMat4(info.print_to_world);
      if (name === "V2_13_Diverter_Arm") {
        const gArm = baseGeo.clone().applyMatrix4(armInvPivot);
        ownedGeos.push(gArm);
        armPivotGrp.add(makeMesh(gArm, baseMat));
        continue;
      }
      for (const inst of info.instances) {
        const totalMat = toMat4(inst.matrix).multiply(wMat);
        const cloned = baseGeo.clone().applyMatrix4(totalMat);
        if (totalMat.determinant() < 0) {
          // Reverse face winding after mirror_y reflection
          const idxAttr = cloned.getIndex();
          if (idxAttr) {
            const arr = idxAttr.array;
            for (let i = 0; i < arr.length; i += 3) {
              const tmp = arr[i + 1];
              arr[i + 1] = arr[i + 2];
              arr[i + 2] = tmp;
            }
            idxAttr.needsUpdate = true;
          } else {
            const pos = cloned.getAttribute("position");
            for (let i = 0; i < pos.count; i += 3) {
              for (let k = 0; k < 3; k++) {
                const a = pos.array[(i + 1) * 3 + k];
                pos.array[(i + 1) * 3 + k] = pos.array[(i + 2) * 3 + k];
                pos.array[(i + 2) * 3 + k] = a;
              }
            }
            pos.needsUpdate = true;
          }
          cloned.computeVertexNormals();
        }
        const tx = inst.matrix[0][3];
        if (name.startsWith("V2_04") || (name === "V2_15_Sprocket_Pin_3mm" && tx < 200)) {
          cloned.translate(0, 0, -92.0);
          ownedGeos.push(cloned);
          drivePivotGrp.add(makeMesh(cloned, baseMat));
          continue;
        }
        if (name.startsWith("V2_05") || (name === "V2_15_Sprocket_Pin_3mm" && tx > 200)) {
          cloned.translate(-480.0, 0, -92.0);
          ownedGeos.push(cloned);
          idlerPivotGrp.add(makeMesh(cloned, baseMat));
          continue;
        }
        ownedGeos.push(cloned);
        const mesh = makeMesh(cloned, baseMat);
        tagObj(mesh, g, vec);
      }
    }

    // 2x 500 mm 20x20 V-Slot rails (X in [-10, 490], |Y|=46, Z=60)
    const railGeo = makeVSlot2020Geometry(500);
    const railEdges = new THREE.EdgesGeometry(railGeo, 32);
    const railEdgeMat = kit.makeEdgeMaterial();
    ownedGeos.push(railGeo, railEdges);
    for (const sy of [-46, 46]) {
      const rail = new THREE.Mesh(railGeo, m.alu);
      rail.position.set(240, sy, 60);
      rail.add(new THREE.LineSegments(railEdges, railEdgeMat));
      tagObj(rail, "frame_base", new THREE.Vector3(0, sy * 0.6, 0));
    }

    // COTS local frames and SSOT placements are generated by build_cots_v2.py.
    const cotsResponse = await fetch(`/models/conveyor_v2/cots/cots_manifest_v2.json?v=${V2_CACHE_REV}`);
    if (!cotsResponse.ok) throw new Error(`COTS manifest: HTTP ${cotsResponse.status}`);
    const cots = await cotsResponse.json() as {
      models: Record<string, { file: string; revision: string; color_regions?: { start: number; count: number; color: number }[] }>;
      instances: { model: string; position: [number, number, number]; rotation_deg: [number, number, number]; group: ConveyorPartGroupId; isFastener: boolean }[];
    };
    const cotsPairs = await Promise.all(Object.entries(cots.models).map(async ([name, info]) => {
      const geo = await loadSTL(`/models/conveyor_v2/cots/${info.file}?v=${info.revision}`);
      stlGeos.add(geo);
      if (info.color_regions?.length) {
        const colored = geo.clone();
        ownedGeos.push(colored);
        const colors = new Float32Array(colored.getAttribute("position").count * 3);
        for (const region of info.color_regions) {
          const color = new THREE.Color(region.color);
          for (let i = region.start; i < region.start + region.count; i++) color.toArray(colors, i * 3);
        }
        colored.setAttribute("color", new THREE.BufferAttribute(colors, 3));
        return [name, colored] as const;
      }
      return [name, geo] as const;
    }));
    if (disposed) return;
    const cotsGeometry = Object.fromEntries(cotsPairs);
    const cotsMaterials: Record<string, THREE.Material> = {};
    for (const [name, color] of Object.entries({ esp32: 0x18342b, w5500: 0x175c82, tmc2209: 0x76202d, lm2596s: 0x224e84, tcs34725: 0x572c82, wago221: 0xef8526, gt2_210: 0x191b21, mg996r: 0x343338, nema17: 0x53565b })) {
      const material = new THREE.MeshStandardMaterial({ color, roughness: 0.45, metalness: 0.2 });
      ownedMats.push(material);
      cotsMaterials[name] = material;
    }
    const coloredMaterial = new THREE.MeshStandardMaterial({ color: 0xffffff, vertexColors: true, roughness: 0.4, metalness: 0.3 });
    ownedMats.push(coloredMaterial);
    const wagoShellMaterial = new THREE.MeshPhysicalMaterial({ color: 0xdde8ee, transparent: true, opacity: 0.42, roughness: 0.2, depthWrite: false });
    ownedMats.push(wagoShellMaterial);
    const wagoShellCount = cots.models.wago221.color_regions?.[0]?.count ?? 0;
    const wagoShell = cotsGeometry.wago221.clone();
    wagoShell.setDrawRange(0, wagoShellCount);
    const wagoInternals = cotsGeometry.wago221.clone();
    wagoInternals.setDrawRange(wagoShellCount, Infinity);
    ownedGeos.push(wagoShell, wagoInternals);
    for (const inst of cots.instances) {
      const geometry = cotsGeometry[inst.model];
      const mesh: THREE.Object3D = inst.model === "wago221" ? new THREE.Group() : makeMesh(geometry, geometry.hasAttribute("color") ? coloredMaterial : cotsMaterials[inst.model] ?? m.chrome);
      if (inst.model === "wago221") mesh.add(makeMesh(wagoShell, wagoShellMaterial), makeMesh(wagoInternals, coloredMaterial));
      mesh.name = `COTS_${inst.model}`;
      mesh.rotation.set(...inst.rotation_deg.map(a => a * DEG2RAD) as [number, number, number]);

      const [ix, iy, iz] = inst.position;
      if (inst.model === "gt2_20t") {
        mesh.position.set(ix - 2.0, iy - (-28.45), iz - 28.28);
        gt2PulleyPivotGrp.add(mesh);
        continue;
      }
      if (inst.model === "horn25t" || (inst.model === "m3x20" && Math.abs(iy - 74.2) < 1 && Math.abs(ix - 322) < 15)) {
        mesh.position.set(ix - 322.0, iy - 74.2, iz);
        mesh.userData.partGroup = "gantry_elec";
        mesh.userData.isFastener = inst.isFastener;
        armPivotGrp.add(mesh);
        if (inst.isFastener) nestedFasteners.push(mesh);
        continue;
      }
      if ((inst.model === "m3x20" || inst.model === "washer_m3" || inst.model === "nut_m3") && Math.abs(iz - 92.0) < 20 && (ix < 100 || ix > 380)) {
        const isDrive = ix < 100;
        mesh.position.set(ix - (isDrive ? 0 : 480.0), iy, iz - 92.0);
        mesh.userData.partGroup = "sprockets";
        mesh.userData.isFastener = inst.isFastener;
        (isDrive ? drivePivotGrp : idlerPivotGrp).add(mesh);
        if (inst.isFastener) nestedFasteners.push(mesh);
        continue;
      }

      mesh.position.set(ix, iy, iz);
      const inBay = ["esp32", "w5500", "tmc2209", "lm2596s", "wago221"].includes(inst.model);
      tagObj(mesh, inst.group, inBay ? new THREE.Vector3(0, 0, -70) : new THREE.Vector3(0, inst.group === "gantry_elec" ? 20 : -40, 35), inst.isFastener);
    }

    for (const lg of linkGroups) lg.add(makeMesh(chainG, m.amber));
    for (const p of pucks) p.grp.add(makeMesh(puckG, p.mat));

    asm.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) pickables.push(o);
    });
    applyView();
  })();

  // Exact analytical closed-chain solver matching C_DIST=480, AXLE_Z=92, N_LINKS=76, DECK_TOP=117.5
  let offsetMm = 0;
  let diverterDeg = 0;
  const N_LINKS = 76;
  const Z_TEETH = 12;
  const PITCH_MM = 15.0;
  const M_SPAN = (N_LINKS - Z_TEETH) / 2; // 32
  const R_POLY = PITCH_MM / (2 * Math.sin(Math.PI / Z_TEETH)); // 28.97777479 mm
  const C_DIST = 480.0;
  const AXLE_Z = 92.0;
  const DECK_TOP_Z = 117.5;
  const EYE_RADIUS = 3.03;
  const SPROCKET_BASE_RAD = 15.0 * DEG2RAD;

  function solveClosedChainPinsV2(phaseDeg: number): [number, number][] {
    const stepDeg = 360 / Z_TEETH; // 30°
    const kTooth = Math.floor((phaseDeg + 0.5 * stepDeg - 1e-9) / stepDeg);
    const phMod = phaseDeg - kTooth * stepDeg;
    const phRad = phMod * DEG2RAD;
    const angDrvTop = 0.5 * Math.PI - phRad;
    const p6x = R_POLY * Math.cos(angDrvTop);
    const p6z = AXLE_Z + R_POLY * Math.sin(angDrvTop);
    const targetTopLen = M_SPAN * PITCH_MM;

    const topDistErr = (dR: number) => {
      const ang = angDrvTop - dR;
      const px = C_DIST + R_POLY * Math.cos(ang);
      const pz = AXLE_Z + R_POLY * Math.sin(ang);
      return Math.hypot(px - p6x, pz - p6z) - targetTopLen;
    };

    let dRad = 0;
    if (Math.abs(topDistErr(0)) >= 1e-11) {
      let lo = -0.35;
      let hi = 0.35;
      for (let it = 0; it < 56; it++) {
        const mid = 0.5 * (lo + hi);
        if (topDistErr(mid) < 0) lo = mid;
        else hi = mid;
      }
      dRad = 0.5 * (lo + hi);
    }

    const pins: [number, number][] = [];
    for (let k = 0; k < 7; k++) {
      const ang = (-90 - phMod - stepDeg * k) * DEG2RAD;
      pins.push([R_POLY * Math.cos(ang), AXLE_Z + R_POLY * Math.sin(ang)]);
    }

    const angIdlTop = angDrvTop - dRad;
    const pTopEndX = C_DIST + R_POLY * Math.cos(angIdlTop);
    const pTopEndZ = AXLE_Z + R_POLY * Math.sin(angIdlTop);
    const zRailPinMin = DECK_TOP_Z + EYE_RADIUS;
    for (let j = 1; j < M_SPAN; j++) {
      const t = j / M_SPAN;
      const px = p6x + t * (pTopEndX - p6x);
      let pz = p6z + t * (pTopEndZ - p6z);
      if (px >= 32.0 && px <= C_DIST - 32.0 && pz < zRailPinMin) pz = zRailPinMin;
      pins.push([px, pz]);
    }

    for (let k = 0; k < 7; k++) {
      const ang = angIdlTop - k * stepDeg * DEG2RAD;
      pins.push([C_DIST + R_POLY * Math.cos(ang), AXLE_Z + R_POLY * Math.sin(ang)]);
    }

    const pBotStart = pins[pins.length - 1];
    const pBotEnd = pins[0];
    const vx = pBotEnd[0] - pBotStart[0];
    const vz = pBotEnd[1] - pBotStart[1];
    const chordLen = Math.hypot(vx, vz);
    const pRet = Math.max(PITCH_MM, chordLen / M_SPAN);

    if (M_SPAN * pRet <= chordLen + 1e-10) {
      for (let j = 1; j < M_SPAN; j++) {
        const t = j / M_SPAN;
        pins.push([pBotStart[0] + t * vx, pBotStart[1] + t * vz]);
      }
    } else {
      const ratio = chordLen / pRet;
      let loA = 1e-9;
      let hiA = Math.PI / M_SPAN - 1e-6;
      for (let it = 0; it < 64; it++) {
        const midA = 0.5 * (loA + hiA);
        if (Math.sin(M_SPAN * midA) / Math.sin(midA) > ratio) loA = midA;
        else hiA = midA;
      }
      const alpha = 0.5 * (loA + hiA);
      const rArc = pRet / (2 * Math.sin(alpha));
      const ux = vx / chordLen;
      const uz = vz / chordLen;
      const nxUp = uz;
      const nzUp = -ux;
      const midChordX = 0.5 * (pBotStart[0] + pBotEnd[0]);
      const midChordZ = 0.5 * (pBotStart[1] + pBotEnd[1]);
      const hCenter = rArc * Math.cos(M_SPAN * alpha);
      const cxArc = midChordX + hCenter * nxUp;
      const czArc = midChordZ + hCenter * nzUp;
      const th0 = Math.atan2(pBotStart[1] - czArc, pBotStart[0] - cxArc);
      const thEnd = Math.atan2(pBotEnd[1] - czArc, pBotEnd[0] - cxArc);
      let dth = ((thEnd - th0 + Math.PI) % (2 * Math.PI));
      if (dth < 0) dth += 2 * Math.PI;
      dth -= Math.PI;
      const stepTh = dth / M_SPAN;
      for (let j = 1; j < M_SPAN; j++) {
        const th = th0 + j * stepTh;
        pins.push([cxArc + rArc * Math.cos(th), czArc + rArc * Math.sin(th)]);
      }
    }
    return pins;
  }

  function step(dt: number, speedMmPerSec: number): ConveyorSensorStatus {
    const dx = speedMmPerSec * dt;
    offsetMm += dx;
    const phaseDeg = (offsetMm / PITCH_MM) * (360 / Z_TEETH);
    const pins = solveClosedChainPinsV2(phaseDeg);
    for (let i = 0; i < N_LINKS; i++) {
      const [x0, z0] = pins[i];
      const [x1, z1] = pins[(i + 1) % N_LINKS];
      const dxSeg = x1 - x0;
      const dzSeg = z1 - z0;
      const seg = Math.hypot(dxSeg, dzSeg) || PITCH_MM;
      const ux = dxSeg / seg;
      const uz = dzSeg / seg;
      const nx = -uz;
      const nz = ux;
      const shiftFwd = 0.5 * (seg - PITCH_MM);
      const mx = 0.5 * (x0 + x1) + shiftFwd * ux + 1.2 * nx;
      const mz = 0.5 * (z0 + z1) + shiftFwd * uz + 1.2 * nz;
      const bp = linkGroups[i].userData.basePos as THREE.Vector3;
      bp.set(mx, 0, mz);
      linkGroups[i].position.copy(bp).addScaledVector(linkGroups[i].userData.explodeVec as THREE.Vector3, view.explode);
      linkGroups[i].rotation.set(0, -Math.atan2(uz, ux), 0);
    }

    const rotY = (offsetMm / PITCH_MM) * (30 * DEG2RAD);
    drivePivotGrp.rotation.y = SPROCKET_BASE_RAD + rotY;
    idlerPivotGrp.rotation.y = SPROCKET_BASE_RAD + rotY;
    gt2PulleyPivotGrp.rotation.y = 3.0 * rotY;

    let metalDetected = false;
    let colorDetected = "Ingen";
    let irBlocked = false;
    let gateTrigger = false;

    const beltPushDist = 29.2; // (333.29, 0) -> (346.52, -26.0)
    const chuteSlideDist = 72.0; // -26.0 -> -92.75 along -22 deg chute
    const slopeRad = 22.0 * DEG2RAD;
    const caSlope = Math.cos(slopeRad);
    const saSlope = Math.sin(slopeRad);

    for (const p of pucks) {
      p.streamX = (((p.streamX + dx + 20) % 520) + 520) % 520 - 20;
      if (p.chuteProgress >= 0) {
        p.chuteProgress += Math.max(Math.abs(dx), Math.abs(dt) * 40) * 1.15;
        if (p.chuteProgress <= beltPushDist) {
          const u = p.chuteProgress / beltPushDist;
          p.x = 333.29 + u * (346.52 - 333.29);
          p.y = -26.0 * u;
          p.grp.rotation.set(0, 0, 0);
          const bp = p.grp.userData.basePos as THREE.Vector3;
          bp.set(p.x, p.y, 124.7);
          if (p.y > -41.5) gateTrigger = true;
        } else {
          const s = p.chuteProgress - beltPushDist;
          p.x = 346.52;
          p.y = -26.0 - s * caSlope;
          const pz = 124.55 - s * saSlope;
          if (p.y > -41.5) gateTrigger = true;
          const tiltBlend = Math.min(1, s / 10.0);
          p.grp.rotation.set(22.0 * DEG2RAD * tiltBlend, 0, 0);
          const bp = p.grp.userData.basePos as THREE.Vector3;
          bp.set(p.x, p.y, pz);
          if (s >= chuteSlideDist) {
            p.chuteProgress = -1;
            p.metalLatched = false;
            p.y = 0;
          }
        }
      } else {
        p.x = p.streamX;
        p.y = 0;
        const bp = p.grp.userData.basePos as THREE.Vector3;
        bp.set(p.x, 0, 124.7);
        p.grp.rotation.set(0, 0, 0);
        if (Math.abs(p.x - 198) < 16) colorDetected = p.metal ? "Sølv (Metal)" : p.mat === m.redPuck ? "Rød" : "Blå";
        if (Math.abs(p.x - 222) < 16) {
          irBlocked = true;
          if (p.metal) {
            metalDetected = true;
            if (dx > 0) p.metalLatched = true;
          }
        }
        if (p.metalLatched && (p.x < 190 || dx < 0)) p.metalLatched = false;
        if (p.metalLatched && p.x >= 220 && p.x <= 345 && dx >= 0) {
          gateTrigger = true;
          if (p.x >= 333.29 && dx > 0) {
            p.chuteProgress = 0;
            p.x = 333.29;
            bp.set(p.x, 0, 124.7);
          }
        }
      }
      p.grp.position.copy(p.grp.userData.basePos as THREE.Vector3).addScaledVector(p.grp.userData.explodeVec as THREE.Vector3, view.explode);
      p.grp.visible = !view.hiddenGroups.has("belt") && view.maxStep >= 5;
    }

    diverterDeg += ((gateTrigger ? -65 : 0) - diverterDeg) * (1 - Math.exp(-8 * Math.max(0, dt)));
    armPivotGrp.rotation.set(0, 0, diverterDeg * DEG2RAD);

    return {
      encoderPulses: 0,
      irBlocked,
      metalDetected,
      colorDetected,
      tofHeightMm: 0,
      ultrasonicDetected: false,
    };
  }

  step(0, 0);
  return {
    root,
    ready,
    step,
    pickables,
    setAssemblyView(opts) {
      view = { ...opts, hiddenGroups: new Set(opts.hiddenGroups) };
      applyView();
    },
    dispose() {
      disposed = true;
      for (const hi of highlightMats.values()) hi.dispose();
      highlightMats.clear();
      kit.dispose();
      for (const g of ownedGeos) g.dispose();
      for (const mt of ownedMats) mt.dispose();
      for (const mt of Object.values(m) as THREE.Material[]) mt.dispose();
      void disposed;
    },
  };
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

  // Spinning 4010 Fan (CAD: HOUSE_04L at -115, 88, 130) + Glowing 27 Ohm Heater (HOUSE_12a at -118, 86, 64.6) + WS2812B Room Light
  const fanBlades = new THREE.Group();
  fanBlades.position.set(-115, 88, 130);
  for (let i = 0; i < 5; i++) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(16, 4, 4), m.petgSky);
    const a = (i * Math.PI * 2) / 5;
    b.position.set(Math.cos(a) * 8, Math.sin(a) * 8, 0);
    b.rotation.z = a;
    fanBlades.add(b);
  }
  asm.add(fanBlades);

  const heaterMat = new THREE.MeshStandardMaterial({
    color: 0xe2e8f0,
    emissive: 0x000000,
    emissiveIntensity: 0,
  });
  const heater = new THREE.Mesh(new THREE.BoxGeometry(50, 10.4, 10), heaterMat);
  heater.position.set(-118, 86, 64.6);
  asm.add(heater);

  const roomLight = new THREE.PointLight(0x38bdf8, 0.55, 320, 1.8);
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
    doorDeg += ((st.doorOpen ? 95 : 0) - doorDeg) * Math.min(1, dt * 8);
    winDeg += ((st.windowOpen ? 65 : 0) - winDeg) * Math.min(1, dt * 8);
    dampDeg += ((st.damperOpen ? 90 : 0) - dampDeg) * Math.min(1, dt * 8);

    doorGrp.matrix.copy(makePivotMatrix([168, 44, 53], "Z", -doorDeg));
    winGrp.matrix.copy(makePivotMatrix([-168, 78, 105], "Y", -winDeg));
    dampGrp.matrix.copy(makePivotMatrix([-115, 148.645, 209.266], "X", dampDeg));

    fanBlades.rotation.z -= (st.fanPwm / 100) * dt * 24;

    heaterMat.emissive.setHex(st.heaterOn ? 0xff4500 : 0x000000);
    heaterMat.emissiveIntensity = st.heaterOn ? 2.2 : 0;

    roomLight.color.setHex(st.rgbHex);
    roomLight.intensity = st.lightsOn ? 0.55 : 0;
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

// ============================================================================
// 6. REAL STL 18-DOF HEXAPOD ROBOT (MINI 18× MG90S + HEAVY 18× MG996R)
// ============================================================================
export interface HexapodWalkState {
  walking: boolean;
  gait: HexapodGait;
  speed: number; // cycles/sec (0.3..2.0)
  bodyHeight: number; // multiplier around nominal standZ (0.65..1.25)
  pitchDeg: number; // -15..+15 deg
  rollDeg: number; // -15..+15 deg
}

export interface HexapodHandle {
  root: THREE.Group;
  ready: Promise<void>;
  step: (dt: number, walkState: HexapodWalkState) => void;
}

export function buildHexapodScene(cfg: ConfigState["hexapod"]): HexapodHandle {
  if (cfg.variant === "carrier") {
    return buildHexapodCarrierScene(cfg);
  }
  if (cfg.variant === "tank") {
    return buildHexapodTankScene(cfg);
  }
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  const isHeavy = cfg.variant === "heavy";
  const tag = isHeavy ? "HEAVY" : "MINI";

  // Exact dimensions from generate_hexapod_occt_cad.py
  const rPivot = isHeavy ? 93.5 : 68.0;
  const rOuterLobe = isHeavy ? 105.5 : 77.5;
  const lCoxa = isHeavy ? 48.0 : 32.0;
  const lFemur = isHeavy ? 96.0 : 62.0;
  const lTibia = isHeavy ? 148.0 : 95.0;
  const tPlate = isHeavy ? 5.0 : 4.0;
  const hStandoff = isHeavy ? 42.0 : 26.0;
  const topZ = isHeavy ? 47.0 : 30.0;
  const standZ = isHeavy ? 105.0 : 68.0;
  const standR = isHeavy ? 235.0 : 152.0;
  const zMid = tPlate + hStandoff * 0.5; // 17 mm Mini / 26 mm Heavy

  const servoL = isHeavy ? 40.7 : 23.2;
  const servoW = isHeavy ? 20.4 : 12.6;
  const servoH = isHeavy ? 38.0 : 22.5;
  const servoShaftOff = isHeavy ? 10.0 : 5.8;
  const sensorH = isHeavy ? 36.0 : 28.0;
  const sensorD = isHeavy ? 22.0 : 18.0;

  // Main articulated body group (centered at mid-plane z=0, positioned at Z = zBody)
  const bodyGroup = new THREE.Group();
  bodyGroup.position.set(0, 0, standZ);
  cad.add(bodyGroup);

  // Create 6 articulated leg kinematic chains synchronously so animation works immediately
  interface LegChain {
    angRad: number;
    cosA: number;
    sinA: number;
    mountGroup: THREE.Group;
    coxaGroup: THREE.Group;
    femurGroup: THREE.Group;
    tibiaGroup: THREE.Group;
  }

  const legs: LegChain[] = HEXAPOD_LEG_ANGLES_DEG.map((angDeg) => {
    const angRad = angDeg * DEG2RAD;
    const cosA = Math.cos(angRad);
    const sinA = Math.sin(angRad);

    const mountGroup = new THREE.Group();
    mountGroup.position.set(rPivot * cosA, rPivot * sinA, 0);
    mountGroup.rotation.z = angRad;
    bodyGroup.add(mountGroup);

    const coxaGroup = new THREE.Group();
    mountGroup.add(coxaGroup);

    const femurGroup = new THREE.Group();
    femurGroup.position.set(lCoxa, 0, 0);
    coxaGroup.add(femurGroup);

    const tibiaGroup = new THREE.Group();
    tibiaGroup.position.set(lFemur, 0, 0);
    femurGroup.add(tibiaGroup);

    return { angRad, cosA, sinA, mountGroup, coxaGroup, femurGroup, tibiaGroup };
  });

  // Internal electronics (ESP32 + 2× PCA9685 + optional MPU6050)
  const pcbBlueMat = new THREE.MeshStandardMaterial({ color: 0x0e4d92, roughness: 0.38, metalness: 0.18 });
  const pcbDarkMat = new THREE.MeshStandardMaterial({ color: 0x162032, roughness: 0.42, metalness: 0.15 });
  const servoAccentMat = isHeavy ? m.servoDark : new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.42, metalness: 0.15 });

  const elecZ = -zMid + tPlate + 4.5;
  const espCx = isHeavy ? -22 : -10;
  const espBoard = new THREE.Mesh(new THREE.BoxGeometry(50, 26, 3.2), pcbDarkMat);
  espBoard.position.set(espCx, 0, elecZ);
  const espShield = new THREE.Mesh(new THREE.BoxGeometry(16, 14, 3.0), m.chrome);
  espShield.position.set(espCx - 12, 0, elecZ + 2.8);
  bodyGroup.add(espBoard, espShield);

  const pcaY = isHeavy ? 36 : 26;
  for (const sy of [-pcaY, pcaY]) {
    const pca = new THREE.Mesh(new THREE.BoxGeometry(60, 24, 3.0), pcbBlueMat);
    pca.position.set(0, sy, elecZ);
    const pins = new THREE.Mesh(new THREE.BoxGeometry(46, 7, 6.0), m.servoDark);
    pins.position.set(0, sy + (sy > 0 ? 5 : -5), elecZ + 4.0);
    bodyGroup.add(pca, pins);
  }

  if (cfg.imu) {
    const mpuX = isHeavy ? 36 : 24;
    const mpu = new THREE.Mesh(new THREE.BoxGeometry(16, 20, 2.4), pcbBlueMat);
    mpu.position.set(mpuX, 0, elecZ);
    const mpuLed = new THREE.Mesh(
      new THREE.BoxGeometry(3, 3, 1.5),
      new THREE.MeshBasicMaterial({ color: 0x22c55e })
    );
    mpuLed.position.set(mpuX + 4, 4, elecZ + 1.8);
    bodyGroup.add(mpu, mpuLed);
  }

  if (cfg.w5500) {
    const wx = isHeavy ? -56 : -38;
    const wBoard = new THREE.Mesh(new THREE.BoxGeometry(24, 22, 2.6), pcbBlueMat);
    wBoard.position.set(wx, 0, -zMid + topZ + tPlate + 2.0);
    const rj45 = new THREE.Mesh(new THREE.BoxGeometry(15, 14, 12), m.chrome);
    rj45.position.set(wx - 4, 0, -zMid + topZ + tPlate + 8.5);
    const ledG = new THREE.Mesh(new THREE.BoxGeometry(2.5, 2.5, 1.5), new THREE.MeshBasicMaterial({ color: 0x22c55e }));
    ledG.position.set(wx + 7, 5, -zMid + topZ + tPlate + 4.0);
    bodyGroup.add(wBoard, rj45, ledG);
  }

  if (cfg.plc24v) {
    const px = isHeavy ? 18 : 10;
    const py = isHeavy ? -42 : -28;
    const plcBoard = new THREE.Mesh(
      new THREE.BoxGeometry(34, 20, 2.4),
      new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.4, metalness: 0.12 })
    );
    plcBoard.position.set(px, py, -zMid + topZ + tPlate + 2.0);
    const term = new THREE.Mesh(new THREE.BoxGeometry(28, 7, 8), pcbBlueMat);
    term.position.set(px, py - 5, -zMid + topZ + tPlate + 6.5);
    bodyGroup.add(plcBoard, term);
  }

  // 18 physical servos (6 coxa + 6 femur + 6 tibia) + 625ZZ bearings on Heavy + routed cables
  HEXAPOD_LEG_ANGLES_DEG.forEach((angDeg, idx) => {
    const leg = legs[idx];
    const tangDir = angDeg === 45 || angDeg === 0 || angDeg === -135 ? 1 : -1;
    const offT = tangDir * servoShaftOff;

    // Coxa servo in bottom plate pocket
    const coxaSrv = new THREE.Mesh(new THREE.BoxGeometry(servoW, servoL, servoH), servoAccentMat);
    coxaSrv.position.set(0, offT, -zMid + tPlate - servoH * 0.28);
    coxaSrv.castShadow = true;
    leg.mountGroup.add(coxaSrv);

    // Opposing 625ZZ bearing in top chassis deck on Heavy
    if (isHeavy) {
      const brgTop = new THREE.Mesh(new THREE.CylinderGeometry(8.0, 8.0, 5.0, 20), m.chrome);
      brgTop.rotation.x = Math.PI / 2;
      brgTop.position.set(0, 0, -zMid + topZ + tPlate + 0.5);
      leg.mountGroup.add(brgTop);
    }

    // Femur servo inside coxa bracket
    const femurSrv = new THREE.Mesh(new THREE.BoxGeometry(servoL, servoH * 0.72, servoW), servoAccentMat);
    femurSrv.position.set(lCoxa - servoShaftOff, 0, 0);
    femurSrv.castShadow = true;
    leg.coxaGroup.add(femurSrv);

    // Tibia knee servo inside femur link
    const tibiaSrv = new THREE.Mesh(new THREE.BoxGeometry(servoL, servoH * 0.72, servoW), servoAccentMat);
    tibiaSrv.position.set(lFemur - servoShaftOff, 0, 0);
    tibiaSrv.castShadow = true;
    leg.femurGroup.add(tibiaSrv);

    // Chrome pivot pins at femur & knee
    const pinR = isHeavy ? 2.6 : 1.6;
    const pinLen = isHeavy ? 20 : 14;
    const hipPin = new THREE.Mesh(new THREE.CylinderGeometry(pinR, pinR, pinLen, 12), m.chrome);
    hipPin.position.set(lCoxa, 0, 0);
    leg.coxaGroup.add(hipPin);

    const kneePin = new THREE.Mesh(new THREE.CylinderGeometry(pinR, pinR, pinLen, 12), m.chrome);
    kneePin.position.set(lFemur, 0, 0);
    leg.femurGroup.add(kneePin);

    // Routed servo cable from coxa into central PCA9685 bay
    const targetY = idx < 3 ? pcaY : -pcaY;
    const lx = rPivot * leg.cosA;
    const ly = rPivot * leg.sinA;
    bodyGroup.add(
      makeCable(
        [
          [lx * 0.92, ly * 0.92, 0],
          [lx * 0.62, ly * 0.65, -2],
          [lx * 0.25, targetY * 0.85, elecZ + 3],
        ],
        isHeavy ? 1.8 : 1.3,
        idx % 2 === 0 ? 0x111827 : 0xd97706
      )
    );
  });

  // Async load all 7 real OpenCASCADE STL files for Mini or Heavy
  const base = "/models/hexapod";
  const ready = (async () => {
    const [botG, topG, soG, coxaG, femurG, tibiaG, headG] = await Promise.all([
      loadSTL(`${base}/HEX_${tag}_01_Chassis_Bottom.stl`),
      loadSTL(`${base}/HEX_${tag}_02_Chassis_Top.stl`),
      loadSTL(`${base}/HEX_${tag}_03_Chassis_Standoff_x6.stl`),
      loadSTL(`${base}/HEX_${tag}_04_Coxa_Bracket_x6.stl`),
      loadSTL(`${base}/HEX_${tag}_05_Femur_Link_x6.stl`),
      loadSTL(`${base}/HEX_${tag}_06_Tibia_Leg_x6.stl`),
      loadSTL(`${base}/HEX_${tag}_07_Front_Sensor_Head.stl`),
    ]);

    // 01: Chassis Bottom Plate
    const botMesh = makeMesh(botG, m.petgCharcoal);
    botMesh.position.set(0, 0, -zMid);
    bodyGroup.add(botMesh);

    // 02: Chassis Top Deck
    const topMesh = makeMesh(topG, m.petgNavy);
    topMesh.position.set(0, 0, -zMid + topZ);
    bodyGroup.add(topMesh);

    // 03: 6× Hexagonal Perimeter Standoffs
    const rSo = rPivot - servoW * 0.5 - (isHeavy ? 9.0 : 7.0);
    const soAngles = [22.5, -22.5, 90.0, -90.0, 157.5, -157.5];
    for (const a of soAngles) {
      const rad = a * DEG2RAD;
      const rUse = rSo + (Math.abs(a) === 90 ? 6.0 : 0.0);
      const soMesh = makeMesh(soG, m.petgSky);
      soMesh.position.set(rUse * Math.cos(rad), rUse * Math.sin(rad), -zMid + tPlate);
      bodyGroup.add(soMesh);
    }

    // 04/05/06: 6× Coxa, Femur, Tibia STLs
    for (const leg of legs) {
      leg.coxaGroup.add(makeMesh(coxaG, m.petgSky));
      leg.femurGroup.add(makeMesh(femurG, m.petgNavy));
      leg.tibiaGroup.add(makeMesh(tibiaG, m.petgCharcoal));
    }

    // 07: Front Sensor Head mounted on top deck +Y (90°) front nose — 90° open corridor between front legs (45° & 135°)!
    if (cfg.frontSensor !== "none") {
      const headGroup = new THREE.Group();
      headGroup.position.set(0, rOuterLobe * 0.90, -zMid + topZ + tPlate);
      headGroup.rotation.z = Math.PI / 2;
      headGroup.add(makeMesh(headG, m.petgSky));

      if (cfg.frontSensor === "ultrasonic") {
        // Twin chrome HC-SR04P ultrasonic transducer eyes (Ø16 mm, 26 mm spacing)
        const eyeZ = sensorH * 0.56;
        for (const ey of [-13, 13]) {
          const can = new THREE.Mesh(new THREE.CylinderGeometry(7.8, 7.8, 12, 24), m.chrome);
          can.rotation.z = Math.PI / 2;
          can.position.set(sensorD - 1.5, ey, eyeZ);
          const meshCap = new THREE.Mesh(new THREE.CylinderGeometry(6.2, 6.2, 1.5, 20), m.servoDark);
          meshCap.rotation.z = Math.PI / 2;
          meshCap.position.set(sensorD + 4.2, ey, eyeZ);
          headGroup.add(can, meshCap);
        }
      } else if (cfg.frontSensor === "tof") {
        // VL53L0X Laser Time-of-Flight emitter module in center visor window
        const tofZ = sensorH * 0.25;
        const tofPcb = new THREE.Mesh(new THREE.BoxGeometry(3.0, 14, 10), m.violet);
        tofPcb.position.set(sensorD - 3.5, 0, tofZ);
        const tofLens = new THREE.Mesh(
          new THREE.BoxGeometry(2.5, 6.5, 3.8),
          new THREE.MeshBasicMaterial({ color: 0xf43f5e })
        );
        tofLens.position.set(sensorD - 0.8, 0, tofZ);
        headGroup.add(tofPcb, tofLens);
      }

      bodyGroup.add(headGroup);
    }
  })();

  let cyclePhase = 0;
  const invQuat = new THREE.Quaternion();
  const footWorld = new THREE.Vector3();
  const footBody = new THREE.Vector3();

  function step(dt: number, walkState: HexapodWalkState) {
    if (walkState.walking) {
      cyclePhase = (cyclePhase + dt * walkState.speed) % 1;
    }

    const zBody = standZ * walkState.bodyHeight;
    const pitchRad = walkState.pitchDeg * DEG2RAD;
    const rollRad = walkState.rollDeg * DEG2RAD;

    // Subtle natural vertical body bob while walking
    const bob = walkState.walking ? Math.sin(cyclePhase * Math.PI * 4) * (isHeavy ? 2.5 : 1.6) : 0;
    bodyGroup.position.set(0, 0, zBody + bob);
    bodyGroup.rotation.set(rollRad, -pitchRad, 0, "ZYX");

    invQuat.copy(bodyGroup.quaternion).invert();

    const strideLen = walkState.walking ? (isHeavy ? 52 : 34) : 0;
    const liftHeight = walkState.walking ? (isHeavy ? 34 : 22) : 0;

    for (let i = 0; i < legs.length; i++) {
      const leg = legs[i];
      const gaitOff = walkState.walking
        ? computeHexapodGaitOffset(i, cyclePhase, walkState.gait, strideLen, liftHeight)
        : { dx: 0, dz: 0, inSwing: false };

      // World-frame foot target (striding forward along +Y toward the 90° front sensor head between the 45° & 135° front legs!)
      footWorld.set(standR * leg.cosA, standR * leg.sinA + gaitOff.dx, gaitOff.dz);

      // Transform into tilted chassis local frame
      footBody.copy(footWorld).sub(bodyGroup.position).applyQuaternion(invQuat);

      // Transform into leg-local frame (origin at coxa pivot, +X radial outward)
      const dxB = footBody.x - rPivot * leg.cosA;
      const dyB = footBody.y - rPivot * leg.sinA;
      const dzB = footBody.z;
      const lx = dxB * leg.cosA + dyB * leg.sinA;
      const ly = -dxB * leg.sinA + dyB * leg.cosA;
      const lz = dzB;

      const ik = solveHexapodLegIK(lx, ly, lz, lCoxa, lFemur, lTibia);
      leg.coxaGroup.rotation.z = ik.coxaRad;
      leg.femurGroup.rotation.y = -ik.femurRad;
      leg.tibiaGroup.rotation.y = ik.tibiaRad;
    }
  }

  // Set clean initial standing pose immediately
  step(0, { walking: false, gait: "tripod", speed: 1.0, bodyHeight: 1.0, pitchDeg: 0, rollDeg: 0 });

  return { root, ready, step };
}

function attachCarrierDeckElectronics(
  bodyGroup: THREE.Group,
  cfg: ConfigState["hexapod"],
  m: ReturnType<typeof createMaterials>
) {
  const pcbBlueMat = new THREE.MeshStandardMaterial({ color: 0x0e4d92, roughness: 0.38, metalness: 0.18 });
  const pcbDarkMat = new THREE.MeshStandardMaterial({ color: 0x162032, roughness: 0.42, metalness: 0.15 });
  const pcbGreenMat = new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.4, metalness: 0.12 });

  // ESP32 DevKit on chassis ring deck (Z = 14 mm top of HEX_CARRIER_01)
  const espBoard = new THREE.Mesh(new THREE.BoxGeometry(50, 26, 3.2), pcbDarkMat);
  espBoard.position.set(0, -144, 16.5);
  const espShield = new THREE.Mesh(new THREE.BoxGeometry(16, 14, 3.0), m.chrome);
  espShield.position.set(-12, -144, 19.3);
  bodyGroup.add(espBoard, espShield);

  // 2× PCA9685 PWM drivers (or 1× PCA9685 + Stepper distribution on Tank)
  for (const ang of [120, 240]) {
    const rad = ang * DEG2RAD;
    const pca = new THREE.Mesh(new THREE.BoxGeometry(60, 24, 3.0), pcbBlueMat);
    pca.position.set(144 * Math.cos(rad), 144 * Math.sin(rad), 16.5);
    pca.rotation.z = rad + Math.PI / 2;
    bodyGroup.add(pca);
  }

  if (cfg.imu) {
    const mpu = new THREE.Mesh(new THREE.BoxGeometry(16, 20, 2.4), pcbBlueMat);
    mpu.position.set(0, 144, 16.2);
    const mpuLed = new THREE.Mesh(
      new THREE.BoxGeometry(3, 3, 1.5),
      new THREE.MeshBasicMaterial({ color: 0x22c55e })
    );
    mpuLed.position.set(4, 144, 18.0);
    bodyGroup.add(mpu, mpuLed);
  }

  if (cfg.w5500) {
    // W5500 SPI Ethernet LAN module at 60° on chassis deck
    const rad = 60 * DEG2RAD;
    const wGrp = new THREE.Group();
    wGrp.position.set(144 * Math.cos(rad), 144 * Math.sin(rad), 16.0);
    wGrp.rotation.z = rad;
    const wBoard = new THREE.Mesh(new THREE.BoxGeometry(28, 24, 2.6), pcbBlueMat);
    const rj45 = new THREE.Mesh(new THREE.BoxGeometry(16, 15, 13), m.chrome);
    rj45.position.set(5, 0, 7.2);
    const ledG = new THREE.Mesh(new THREE.BoxGeometry(2.5, 2.5, 1.5), new THREE.MeshBasicMaterial({ color: 0x22c55e }));
    ledG.position.set(-8, 6, 2.0);
    const ledY = new THREE.Mesh(new THREE.BoxGeometry(2.5, 2.5, 1.5), new THREE.MeshBasicMaterial({ color: 0xf59e0b }));
    ledY.position.set(-8, -6, 2.0);
    wGrp.add(wBoard, rj45, ledG, ledY);
    bodyGroup.add(wGrp);
  }

  if (cfg.plc24v) {
    // PC817 4-ch 24V->3.3V Optocoupler board at 300° on chassis deck
    const rad = 300 * DEG2RAD;
    const pGrp = new THREE.Group();
    pGrp.position.set(144 * Math.cos(rad), 144 * Math.sin(rad), 16.0);
    pGrp.rotation.z = rad;
    const pBoard = new THREE.Mesh(new THREE.BoxGeometry(24, 42, 2.4), pcbGreenMat);
    const term = new THREE.Mesh(new THREE.BoxGeometry(8, 34, 8), pcbBlueMat);
    term.position.set(6, 0, 5.0);
    for (let k = 0; k < 4; k++) {
      const ic = new THREE.Mesh(new THREE.BoxGeometry(5, 5, 3.5), m.servoDark);
      ic.position.set(-3, -12 + k * 8, 2.8);
      pGrp.add(ic);
    }
    pGrp.add(pBoard, term);
    bodyGroup.add(pGrp);
  }
}

async function attachUnderBellyPayload(
  bodyGroup: THREE.Group,
  cfg: ConfigState["hexapod"],
  m: ReturnType<typeof createMaterials>,
  adapterG: THREE.BufferGeometry
): Promise<((t: number) => void) | null> {
  const base = "/models/hexapod";

  // Under-belly Payload A: Pakke 3 Delta on 3× 48 mm Drop-Standoffs (OMIT HEX_CARRIER_02 for open Ø264 mm center!)
  if (cfg.underPayload === "delta") {
    const dBase = "/models/delta";
    const [standoffG, dTopG, dBicepG, dRodG, dEffG, dGripBodyG, dGripFingerG] = await Promise.all([
      loadSTL(`${base}/HEX_CARRIER_07_Delta_Drop_Standoff_x3.stl`),
      loadSTL(`${dBase}/DELTA_01_Top_Motor_Plate.stl`),
      loadSTL(`${dBase}/DELTA_04_Bicep_Arm_x3.stl`),
      loadSTL(`${dBase}/DELTA_05_Forearm_Rod_x6.stl`),
      loadSTL(`${dBase}/DELTA_06_End_Effector_Platform.stl`),
      loadSTL(`${dBase}/DELTA_07_Mini_Parallel_Gripper_Body.stl`),
      loadSTL(`${dBase}/DELTA_08_Gripper_Fingers_L_R.stl`),
    ]);

    // 3× 48 mm Drop-Standoffs @ R=125 mm (60°, 180°, 300°): top at Z=0 (chassis bottom), bottom at Z=-48 mm
    for (const deg of [60, 180, 300]) {
      const rad = deg * DEG2RAD;
      const so = makeMesh(standoffG, m.petgSky);
      so.position.set(125.0 * Math.cos(rad), 125.0 * Math.sin(rad), -48.0);
      so.rotation.z = rad;
      bodyGroup.add(so);
    }

    // Hang DELTA_01 at Z = -48 mm (Z_DELTA_TOP = 330 - 48 = 282 mm above floor!)
    const deltaMount = new THREE.Group();
    deltaMount.position.set(0, 0, -48.0 - DELTA_Z_TOP);
    bodyGroup.add(deltaMount);

    const dTopMesh = makeMesh(dTopG, m.petgCharcoal);
    dTopMesh.position.set(0, 0, DELTA_Z_TOP);
    deltaMount.add(dTopMesh);

    const dBiceps: THREE.Group[] = [];
    const dForearms: THREE.Group[] = [];
    for (let i = 0; i < 3; i++) {
      const phi = DELTA_ARM_ANGLES_DEG[i] * DEG2RAD;
      const pivot = new THREE.Group();
      pivot.position.set(DELTA_R_BASE * Math.cos(phi), DELTA_R_BASE * Math.sin(phi), DELTA_Z_TOP);
      pivot.rotation.z = phi;
      deltaMount.add(pivot);

      const bGrp = new THREE.Group();
      bGrp.add(makeMesh(dBicepG, m.petgNavy));
      pivot.add(bGrp);
      dBiceps.push(bGrp);

      // Shoulder MG996R servo
      const srv = new THREE.Mesh(new THREE.BoxGeometry(40, 20, 38), m.servoDark);
      srv.position.set(
        (DELTA_R_BASE - 8) * Math.cos(phi) - 14 * Math.sin(phi),
        (DELTA_R_BASE - 8) * Math.sin(phi) + 14 * Math.cos(phi),
        DELTA_Z_TOP + 2
      );
      srv.rotation.z = phi;
      deltaMount.add(srv);

      for (let j = 0; j < 2; j++) {
        const fGrp = new THREE.Group();
        fGrp.add(makeMesh(dRodG, m.petgSlate));
        deltaMount.add(fGrp);
        dForearms.push(fGrp);
      }
    }

    const dEff = new THREE.Group();
    dEff.add(makeMesh(dEffG, m.petgCharcoal));
    const gBody = makeMesh(dGripBodyG, m.petgNavy);
    gBody.position.set(0, 0, -3.6);
    dEff.add(gBody);
    const fL = makeMesh(dGripFingerG, m.petgSky);
    fL.rotation.z = Math.PI;
    fL.position.set(-12, 0, -24.8);
    const fR = makeMesh(dGripFingerG, m.petgSky);
    fR.position.set(12, 0, -24.8);
    dEff.add(fL, fR);
    deltaMount.add(dEff);

    const zAxis = new THREE.Vector3(0, 0, 1);
    const updateDelta = (t: number) => {
      // Full collision-free vertical pick-and-place Z-stroke from floor (Z_tcp ~18 mm) up to conveyor clearance!
      const cycle = (t * 0.42) % 2;
      const idx = Math.floor(cycle);
      const u = cycle - idx;
      const pts: [number, number][] = [[-26, -12], [26, 12]];
      const cur = pts[idx];
      const nxt = pts[1 - idx];
      let dx: number, dy: number, dz: number, openFrac: number;
      if (u < 0.42) {
        const k = Math.sin((u / 0.42) * Math.PI);
        dx = cur[0];
        dy = cur[1];
        dz = 192 - k * 68; // sweeps down to dz=124 (Z_tcp ~18 mm) and back up to dz=192!
        openFrac = u > 0.21 ? 0.15 : 0.9;
      } else {
        const s = (u - 0.42) / 0.58;
        const sm = s * s * (3 - 2 * s);
        dx = cur[0] + (nxt[0] - cur[0]) * sm;
        dy = cur[1] + (nxt[1] - cur[1]) * sm;
        dz = 192 + Math.sin(s * Math.PI) * 10;
        openFrac = idx === 0 ? 0.15 : 0.9;
      }
      const ik = solveDeltaIK(dx, dy, dz);
      if (!ik.valid) return;
      dEff.position.set(dx, dy, dz);
      for (let i = 0; i < 3; i++) {
        dBiceps[i].rotation.y = ik.thetasRad[i];
        const phi = DELTA_ARM_ANGLES_DEG[i] * DEG2RAD;
        const tx = -Math.sin(phi);
        const ty = Math.cos(phi);
        const [ex, ey, ez] = ik.elbows[i];
        const [wx, wy, wz] = ik.wrists[i];
        for (let j = 0; j < 2; j++) {
          const off = (j === 0 ? -1 : 1) * (DELTA_D_YOKE / 2);
          const pTop = new THREE.Vector3(ex + tx * off, ey + ty * off, ez);
          const pBot = new THREE.Vector3(wx + tx * off, wy + ty * off, wz);
          const dir = new THREE.Vector3().subVectors(pTop, pBot).normalize();
          const grp = dForearms[i * 2 + j];
          grp.position.copy(pBot);
          grp.quaternion.setFromUnitVectors(zAxis, dir);
        }
      }
      const openMm = 8 + openFrac * 10;
      fL.position.x = -openMm;
      fR.position.x = openMm;
    };
    updateDelta(0);
    return updateDelta;
  }

  // For none / dof6 / stewart: mount HEX_CARRIER_02 belly adapter directly underneath chassis ring
  const adapterMesh = makeMesh(adapterG, m.petgNavy);
  adapterMesh.position.set(0, 0, -12.0);
  bodyGroup.add(adapterMesh);

  // Under-belly Payload B: Real Pakke 1 6-DOF Robotarm mounted inverted underneath HEX_CARRIER_02
  if (cfg.underPayload === "dof6") {
    const rBase = "/models/dof6";
    const names = [
      "MB1", "B1", "M1", "F1",
      "J4_RINNEGAN_ROLL", "J5_RINNEGAN_WRIST", "J6_QUICK_CHANGE",
      "G1", "G2", "G3", "G4",
    ];
    const geos = await Promise.all(names.map((n) => loadSTL(`${rBase}/${n}.stl`)));
    const map = Object.fromEntries(names.map((n, i) => [n, geos[i]]));

    const dof6Mount = new THREE.Group();
    dof6Mount.position.set(-38.5, 0, -12.0); // Compensate MB1 +38.5 mm X-offset so base centers over HEX_CARRIER_02 bosses
    dof6Mount.rotation.x = Math.PI;
    bodyGroup.add(dof6Mount);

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
      dof6Mount.add(g);
    }

    gBase.add(makeMesh(map["MB1"], m.petgCharcoal));
    gJ1.add(makeMesh(map["B1"], m.petgCharcoal));
    gJ2.add(makeMesh(map["M1"], m.petgNavy));
    gJ3.add(makeMesh(map["F1"], m.petgCharcoal));
    gJ4.add(makeMesh(map["J4_RINNEGAN_ROLL"], m.petgNavy));
    gJ5.add(makeMesh(map["J5_RINNEGAN_WRIST"], m.petgCharcoal));
    gJ6.add(makeMesh(map["J6_QUICK_CHANGE"], m.brass));
    gJ6.add(makeMesh(map["G1"], m.petgSky));
    gJ6.add(makeMesh(map["G2"], m.petgNavy));
    gJ6.add(makeMesh(map["G3"], m.petgSky));
    gJ6.add(makeMesh(map["G4"], m.petgSky));

    const updateDof6 = (t: number) => {
      const deg = [
        Math.sin(t * 0.7) * 35,
        -34 + Math.sin(t * 0.9) * 10,
        -86 + Math.cos(t * 0.9) * 12,
        Math.sin(t * 1.3) * 28,
        -28 + Math.sin(t * 1.1) * 12,
        Math.sin(t * 1.5) * 35,
      ];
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
    };
    updateDof6(0);
    return updateDof6;
  }

  // Top-Deck Payload C: Real Pakke 7 6-DOF Stewart Platform bolted UPRIGHT ON TOP of HEX_CARRIER_02 (6× M5 @ R=98.5 mm, recessed inside Ø264 mm ring)!
  if (cfg.underPayload === "stewart") {
    const sBase = "/models/stewart";
    const [baseG, platG, cylG, pisG, clevG] = await Promise.all([
      loadSTL(`${sBase}/STEW_01_Base_Plate.stl`),
      loadSTL(`${sBase}/STEW_02_Top_Platform.stl`),
      loadSTL(`${sBase}/STEW_05_UPS_Actuator_Cylinder_x6.stl`),
      loadSTL(`${sBase}/STEW_06_UPS_Actuator_Piston_x6.stl`),
      loadSTL(`${sBase}/STEW_07_Universal_Joint_Clevis_x12.stl`),
    ]);

    const stewMount = new THREE.Group();
    stewMount.position.set(0, 0, 0.0); // Upright on top face of HEX_CARRIER_02 (Z=0, inside Ø264 mm ring)!
    stewMount.rotation.x = 0;
    bodyGroup.add(stewMount);

    const piTitanium = new THREE.MeshStandardMaterial({ color: 0x3b4859, roughness: 0.34, metalness: 0.65 });
    stewMount.add(makeMesh(baseG, m.petgCharcoal));

    const platGroup = new THREE.Group();
    platGroup.add(makeMesh(platG, m.petgSky));
    stewMount.add(platGroup);

    // 6× lower clevises in STEW_01
    STEWART_BASE_ANGLES_DEG.forEach((angDeg) => {
      const bRad = angDeg * DEG2RAD;
      const clev = makeMesh(clevG, piTitanium);
      clev.position.set(STEWART_R_BASE * Math.cos(bRad), STEWART_R_BASE * Math.sin(bRad), 21.0);
      clev.rotation.z = bRad + Math.PI / 2;
      stewMount.add(clev);
    });

    // 6× upper clevises on STEW_02
    STEWART_PLAT_ANGLES_DEG.forEach((pDeg) => {
      const pRad = pDeg * DEG2RAD;
      const clev = makeMesh(clevG, piTitanium);
      clev.position.set(STEWART_R_PLAT * Math.cos(pRad), STEWART_R_PLAT * Math.sin(pRad), 0.0);
      clev.rotation.set(Math.PI, 0, pRad + Math.PI / 2, "ZXY");
      platGroup.add(clev);
    });

    const legGroups: THREE.Group[] = [];
    const pistonGroups: THREE.Group[] = [];
    for (let i = 0; i < 6; i++) {
      const lg = new THREE.Group();
      lg.add(makeMesh(cylG, piTitanium));
      const pg = new THREE.Group();
      pg.add(makeMesh(pisG, m.chrome));
      lg.add(pg);
      stewMount.add(lg);
      legGroups.push(lg);
      pistonGroups.push(pg);
    }

    const upZ = new THREE.Vector3(0, 0, 1);
    const vDir = new THREE.Vector3();
    const mRot = new THREE.Matrix4();

    const updateStewart = (t: number) => {
      // Live 6-DOF heave / roll / pitch wave-compensation underneath the walking carrier!
      const sx = Math.sin(t * 0.85) * 9;
      const sy = Math.cos(t * 0.7) * 9;
      const sz = Math.sin(t * 1.25) * 14;
      const sRoll = Math.sin(t * 1.1) * 11;
      const sPitch = Math.cos(t * 0.95) * 10;
      const sYaw = Math.sin(t * 0.55) * 12;

      const ik = solveStewartIK(sx, sy, sz, sRoll, sPitch, sYaw);
      platGroup.position.set(ik.platPos[0], ik.platPos[1], ik.platPos[2]);
      const r = ik.rotMat;
      mRot.set(r[0], r[1], r[2], 0, r[3], r[4], r[5], 0, r[6], r[7], r[8], 0, 0, 0, 0, 1);
      platGroup.quaternion.setFromRotationMatrix(mRot);

      for (let i = 0; i < 6; i++) {
        const b = ik.baseAnchors[i];
        const p = ik.platAnchors[i];
        const lg = legGroups[i];
        lg.position.set(b[0], b[1], b[2]);
        vDir.set(p[0] - b[0], p[1] - b[1], p[2] - b[2]);
        const len = vDir.length();
        if (len > 1e-3) {
          vDir.divideScalar(len);
          lg.quaternion.setFromUnitVectors(upZ, vDir);
        }
        pistonGroups[i].position.set(0, 0, Math.max(18.0, len - 76.0));
      }
    };
    updateStewart(0);
    return updateStewart;
  }

  return null;
}

function buildHexapodCarrierScene(cfg: ConfigState["hexapod"]): HexapodHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();

  // Exact Carrier v2 3:1 Geared Heavy Hexapod dimensions (Z_CHASSIS = 330 mm, L_TIBIA = 275 mm)
  const CARRIER_ANGLES_DEG = [30, 90, 150, 210, 270, 330] as const;
  const rPivot = 158.0;
  const lCoxa = 52.0;
  const lFemur = 115.0;
  const lTibia = 275.0;
  const Z_CHASSIS = 330.0;
  const standR = 320.0;
  const pinionX = 27.0;
  const pinionZ = 33.75;

  const bodyGroup = new THREE.Group();
  bodyGroup.position.set(0, 0, Z_CHASSIS);
  cad.add(bodyGroup);

  const ds3218Mat = new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.35, metalness: 0.45 });

  interface CarrierLeg {
    angRad: number;
    cosA: number;
    sinA: number;
    mountGroup: THREE.Group;
    coxaGroup: THREE.Group;
    pinionGroup: THREE.Group;
    femurGroup: THREE.Group;
    tibiaGroup: THREE.Group;
  }

  const legs: CarrierLeg[] = CARRIER_ANGLES_DEG.map((angDeg, idx) => {
    const angRad = angDeg * DEG2RAD;
    const cosA = Math.cos(angRad);
    const sinA = Math.sin(angRad);

    const mountGroup = new THREE.Group();
    mountGroup.position.set(rPivot * cosA, rPivot * sinA, 0);
    mountGroup.rotation.z = angRad;
    bodyGroup.add(mountGroup);

    // Tangential Coxa DS3218 270° servo seated in chassis arc pocket
    const tangDir = idx % 2 === 0 ? 1 : -1;
    const coxaSrv = new THREE.Mesh(new THREE.BoxGeometry(20.4, 40.7, 38.0), ds3218Mat);
    coxaSrv.position.set(0, tangDir * 10.0, -5.0);
    coxaSrv.castShadow = true;
    mountGroup.add(coxaSrv);

    const coxaGroup = new THREE.Group();
    mountGroup.add(coxaGroup);

    // 2× 608ZZ chrome bearings (8×22×7 mm) flanking the 42T geared femur pivot at (52, ±11.5, 0)
    for (const by of [-11.5, 11.5]) {
      const brg = new THREE.Mesh(new THREE.CylinderGeometry(11.0, 11.0, 7.0, 22), m.chrome);
      brg.position.set(lCoxa, by, 0);
      coxaGroup.add(brg);
    }
    const hipAxle = new THREE.Mesh(new THREE.CylinderGeometry(4.0, 4.0, 34.0, 14), m.chrome);
    hipAxle.position.set(lCoxa, 0, 0);
    coxaGroup.add(hipAxle);

    // DS3218 femur drive servo driving the 14T pinion at (27, 0, 33.75)
    const femurSrv = new THREE.Mesh(new THREE.BoxGeometry(40.7, 20.4, 38.0), ds3218Mat);
    femurSrv.position.set(pinionX - 8.0, 18.0, pinionZ);
    femurSrv.castShadow = true;
    coxaGroup.add(femurSrv);

    // 14T Pinion rotating group (axis along Y, rotates at -3× femur angle!)
    const pinionGroup = new THREE.Group();
    pinionGroup.position.set(pinionX, 0, pinionZ);
    coxaGroup.add(pinionGroup);

    const femurGroup = new THREE.Group();
    femurGroup.position.set(lCoxa, 0, 0);
    coxaGroup.add(femurGroup);

    // Knee DS3218 servo + chrome knee pin
    const kneeSrv = new THREE.Mesh(new THREE.BoxGeometry(40.7, 20.4, 38.0), ds3218Mat);
    kneeSrv.position.set(lFemur - 10.0, 0, 0);
    kneeSrv.castShadow = true;
    femurGroup.add(kneeSrv);

    const kneePin = new THREE.Mesh(new THREE.CylinderGeometry(3.0, 3.0, 24.0, 12), m.chrome);
    kneePin.position.set(lFemur, 0, 0);
    femurGroup.add(kneePin);

    const tibiaGroup = new THREE.Group();
    tibiaGroup.position.set(lFemur, 0, 0);
    femurGroup.add(tibiaGroup);

    return { angRad, cosA, sinA, mountGroup, coxaGroup, pinionGroup, femurGroup, tibiaGroup };
  });

  attachCarrierDeckElectronics(bodyGroup, cfg, m);

  let updatePayload: ((t: number) => void) | null = null;

  const base = "/models/hexapod";
  const ready = (async () => {
    const [arcG, adapterG, coxaG, pinionG, femurG, tibiaG] = await Promise.all([
      loadSTL(`${base}/HEX_CARRIER_01_Chassis_Arc_120deg_x3.stl`),
      loadSTL(`${base}/HEX_CARRIER_02_Belly_Adapter_Delta_6DOF.stl`),
      loadSTL(`${base}/HEX_CARRIER_03_Geared_Coxa_Box_x6.stl`),
      loadSTL(`${base}/HEX_CARRIER_04_Gear_14T_Pinion_x6.stl`),
      loadSTL(`${base}/HEX_CARRIER_05_Geared_Femur_42T_x6.stl`),
      loadSTL(`${base}/HEX_CARRIER_06_Tall_Tibia_275mm_x6.stl`),
    ]);

    // 3× 120° Chassis Arcs forming open-center Ø264 mm ring
    for (const deg of [0, 120, 240]) {
      const arcMesh = makeMesh(arcG, m.petgCharcoal);
      arcMesh.rotation.z = deg * DEG2RAD;
      bodyGroup.add(arcMesh);
    }

    // 6 Geared Legs with 275 mm Tall Tibias
    for (const leg of legs) {
      leg.coxaGroup.add(makeMesh(coxaG, m.petgCharcoal));
      const pMesh = makeMesh(pinionG, m.petgSky);
      pMesh.rotation.x = Math.PI / 2;
      pMesh.position.y = 5.0;
      leg.pinionGroup.add(pMesh);

      leg.femurGroup.add(makeMesh(femurG, m.petgNavy));
      leg.tibiaGroup.add(makeMesh(tibiaG, m.petgCharcoal));
    }

    updatePayload = await attachUnderBellyPayload(bodyGroup, cfg, m, adapterG);
  })();

  let cyclePhase = 0;
  let payloadT = 0;
  const invQuat = new THREE.Quaternion();
  const footWorld = new THREE.Vector3();
  const footBody = new THREE.Vector3();

  function step(dt: number, walkState: HexapodWalkState) {
    if (walkState.walking) {
      cyclePhase = (cyclePhase + dt * walkState.speed * 0.55) % 1;
      payloadT += dt;
    }

    const zBody = Z_CHASSIS * walkState.bodyHeight;
    const pitchRad = walkState.pitchDeg * DEG2RAD;
    const rollRad = walkState.rollDeg * DEG2RAD;

    const bob = walkState.walking ? Math.sin(cyclePhase * Math.PI * 2) * 1.8 : 0;
    bodyGroup.position.set(0, 0, zBody + bob);
    bodyGroup.rotation.set(rollRad, -pitchRad, 0, "ZYX");

    invQuat.copy(bodyGroup.quaternion).invert();

    const strideLen = walkState.walking ? 40 : 0;
    const liftHeight = walkState.walking ? 34 : 0;

    for (let i = 0; i < legs.length; i++) {
      const leg = legs[i];
      const gaitOff = walkState.walking
        ? computeHexapodGaitOffset(i, cyclePhase, walkState.gait, strideLen, liftHeight)
        : { dx: 0, dz: 0, inSwing: false };

      footWorld.set(standR * leg.cosA + gaitOff.dx, standR * leg.sinA, gaitOff.dz);
      footBody.copy(footWorld).sub(bodyGroup.position).applyQuaternion(invQuat);

      const dxB = footBody.x - rPivot * leg.cosA;
      const dyB = footBody.y - rPivot * leg.sinA;
      const dzB = footBody.z;
      const lx = dxB * leg.cosA + dyB * leg.sinA;
      const ly = -dxB * leg.sinA + dyB * leg.cosA;
      const lz = dzB;

      const ik = solveHexapodLegIK(lx, ly, lz, lCoxa, lFemur, lTibia);
      leg.coxaGroup.rotation.z = ik.coxaRad;
      leg.femurGroup.rotation.y = -ik.femurRad;
      leg.pinionGroup.rotation.y = 3.0 * ik.femurRad;
      leg.tibiaGroup.rotation.y = ik.tibiaRad;
    }

    if (updatePayload) updatePayload(payloadT);
  }

  step(0, { walking: false, gait: "wave", speed: 1.0, bodyHeight: 1.0, pitchDeg: 0, rollDeg: 0 });

  return { root, ready, step };
}

function buildHexapodTankScene(cfg: ConfigState["hexapod"]): HexapodHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();

  // Tank T8-Spindel: 6× NEMA 17 + T8×2 vertical leadscrew legs + 6× horizontal swing servos (10–15 kg payload)
  const TANK_ANGLES_DEG = [30, 90, 150, 210, 270, 330] as const;
  const rPivot = 158.0;
  const lSwingArm = 105.0; // Pivot to vertical Z-tower center (matches CAD L_SWING = 105 mm)
  const leadscrewOffset = 26.0; // Leadscrew radial offset from 2020 rail center (matches CAD = 26 mm)
  const Z_CHASSIS = 330.0;

  const bodyGroup = new THREE.Group();
  bodyGroup.position.set(0, 0, Z_CHASSIS);
  cad.add(bodyGroup);

  interface TankLeg {
    idx: number;
    mountGroup: THREE.Group;
    swingGroup: THREE.Group;
    towerGroup: THREE.Group;
    sliderGroup: THREE.Group;
    leadscrewMesh: THREE.Mesh;
  }

  const legs: TankLeg[] = TANK_ANGLES_DEG.map((angDeg, idx) => {
    const angRad = angDeg * DEG2RAD;
    const cosA = Math.cos(angRad);
    const sinA = Math.sin(angRad);

    const mountGroup = new THREE.Group();
    mountGroup.position.set(rPivot * cosA, rPivot * sinA, 0);
    mountGroup.rotation.z = angRad;
    bodyGroup.add(mountGroup);

    // 1× horizontal swing servo per leg (6 total, MG996R / DS3218) seated in chassis ring
    const innerSrv = new THREE.Mesh(new THREE.BoxGeometry(20.4, 40.7, 38.0), m.servoDark);
    innerSrv.position.set(0, (idx % 2 === 0 ? 1 : -1) * 10.0, -5.0);
    innerSrv.castShadow = true;
    mountGroup.add(innerSrv);

    // Horizontal swing arm group (rotates around Z for forward/backward stride!)
    const swingGroup = new THREE.Group();
    mountGroup.add(swingGroup);

    // Vertical Z-Tower mounted at outer end of swing arm
    const towerGroup = new THREE.Group();
    towerGroup.position.set(lSwingArm, 0, 0);
    swingGroup.add(towerGroup);

    // NEMA 17 Stepper motor on top of Z-Tower
    const nemaBody = new THREE.Mesh(new THREE.BoxGeometry(42, 42, 40), m.servoDark);
    nemaBody.position.set(leadscrewOffset, 0, 52.0);
    nemaBody.castShadow = true;
    const nemaCap = new THREE.Mesh(new THREE.BoxGeometry(42.4, 42.4, 6), m.alu);
    nemaCap.position.set(leadscrewOffset, 0, 34.0);
    const coupler = new THREE.Mesh(new THREE.CylinderGeometry(9.5, 9.5, 22, 18), m.alu);
    coupler.rotation.x = Math.PI / 2;
    coupler.position.set(leadscrewOffset, 0, 18.0);
    towerGroup.add(nemaBody, nemaCap, coupler);

    // 2020 Aluminum V-Slot vertical rail (280 mm tall)
    const rail2020 = new THREE.Mesh(new THREE.BoxGeometry(20, 20, 280), m.alu);
    rail2020.position.set(0, 0, -130.0);
    rail2020.castShadow = true;
    towerGroup.add(rail2020);

    // Stainless T8×2 Leadscrew (280 mm long, runs parallel to 2020 rail at X=+26 mm)
    const leadscrewMesh = new THREE.Mesh(new THREE.CylinderGeometry(4.0, 4.0, 285, 16), m.chrome);
    leadscrewMesh.rotation.x = Math.PI / 2;
    leadscrewMesh.position.set(leadscrewOffset, 0, -130.0);
    towerGroup.add(leadscrewMesh);

    // Lower 608ZZ chrome bearing inside endcap
    const lowerBrg = new THREE.Mesh(new THREE.CylinderGeometry(11.0, 11.0, 7.0, 20), m.chrome);
    lowerBrg.rotation.x = Math.PI / 2;
    lowerBrg.position.set(leadscrewOffset, 0, -271.0);
    towerGroup.add(lowerBrg);

    // Vertical Leadscrew Foot Slider group (translates along Z on the T8×2 leadscrew!)
    const sliderGroup = new THREE.Group();
    sliderGroup.position.set(0, 0, -265.0); // Foot tip is at local Z = -65 -> -265 - 65 = -330 (floor!)
    towerGroup.add(sliderGroup);

    // Brass T8 anti-backlash nut accent on slider
    const brassNut = new THREE.Mesh(new THREE.CylinderGeometry(11.0, 11.0, 10.0, 18), m.brass);
    brassNut.rotation.x = Math.PI / 2;
    brassNut.position.set(leadscrewOffset, 0, 16.0);
    sliderGroup.add(brassNut);

    return { idx, mountGroup, swingGroup, towerGroup, sliderGroup, leadscrewMesh };
  });

  attachCarrierDeckElectronics(bodyGroup, cfg, m);

  let updatePayload: ((t: number) => void) | null = null;

  const base = "/models/hexapod";
  const ready = (async () => {
    const [arcG, adapterG, towerG, endCapG, sliderG, swingArmG] = await Promise.all([
      loadSTL(`${base}/HEX_CARRIER_01_Chassis_Arc_120deg_x3.stl`),
      loadSTL(`${base}/HEX_CARRIER_02_Belly_Adapter_Delta_6DOF.stl`),
      loadSTL(`${base}/HEX_TANK_01_Vertical_Z_Tower_x6.stl`),
      loadSTL(`${base}/HEX_TANK_01b_Lower_608ZZ_EndCap_x6.stl`),
      loadSTL(`${base}/HEX_TANK_02_Leadscrew_Foot_Slider_x6.stl`),
      loadSTL(`${base}/HEX_TANK_03_Horizontal_Swing_Arm_x6.stl`),
    ]);

    // 3× 120° Open-Center Chassis Arcs
    for (const deg of [0, 120, 240]) {
      const arcMesh = makeMesh(arcG, m.petgCharcoal);
      arcMesh.rotation.z = deg * DEG2RAD;
      bodyGroup.add(arcMesh);
    }

    // 6× Tank T8-Spindel Legs
    for (const leg of legs) {
      const armMesh = makeMesh(swingArmG, m.petgNavy);
      armMesh.position.set(0, 0, -14.0);
      leg.swingGroup.add(armMesh);

      const tMesh = makeMesh(towerG, m.petgCharcoal);
      tMesh.position.set(0, 0, -14.0);
      leg.towerGroup.add(tMesh);

      const capMesh = makeMesh(endCapG, m.petgSky);
      capMesh.position.set(0, 0, -280.0);
      leg.towerGroup.add(capMesh);

      const sMesh = makeMesh(sliderG, m.petgNavy);
      leg.sliderGroup.add(sMesh);
    }

    updatePayload = await attachUnderBellyPayload(bodyGroup, cfg, m, adapterG);
  })();

  let cyclePhase = 0;
  let payloadT = 0;

  function step(dt: number, walkState: HexapodWalkState) {
    if (walkState.walking) {
      cyclePhase = (cyclePhase + dt * walkState.speed * 0.65) % 1;
      payloadT += dt;
    }

    const zBody = Z_CHASSIS * walkState.bodyHeight;
    const pitchRad = walkState.pitchDeg * DEG2RAD;
    const rollRad = walkState.rollDeg * DEG2RAD;

    bodyGroup.position.set(0, 0, zBody);
    bodyGroup.rotation.set(rollRad, -pitchRad, 0, "ZYX");

    // Respect selected gait (tripod / wave / ripple) on T8 leadscrews + 6× horizontal swing arms
    const liftMm = walkState.walking ? 44.0 : 0.0;
    const swingAmpRad = walkState.walking ? 13.0 * DEG2RAD : 0.0;
    const baseSliderZ = -zBody + 65.0; // Keeps foot tip flush on floor Z=0 during stance!

    for (let i = 0; i < legs.length; i++) {
      const leg = legs[i];
      const sideSign = i < 3 ? 1 : -1;

      let zLift = 0;
      let swingAngle = 0;
      if (walkState.walking) {
        let phaseOffset = 0;
        let swingFraction = 0.5;
        if (walkState.gait === "tripod") {
          phaseOffset = i % 2 === 0 ? 0.0 : 0.5;
          swingFraction = 0.48;
        } else if (walkState.gait === "wave") {
          phaseOffset = (i / 6) % 1;
          swingFraction = 1 / 6;
        } else {
          // Ripple gait: 2 legs in swing at once
          const rippleOffsets = [0.0, 0.5, 0.333, 0.833, 0.667, 0.167];
          phaseOffset = rippleOffsets[i] ?? 0;
          swingFraction = 0.333;
        }
        const p = (((cyclePhase + phaseOffset) % 1) + 1) % 1;
        if (p < swingFraction) {
          // Swing phase: vertical Z lift via NEMA 17 + T8 leadscrew, then swing forward
          const u = p / swingFraction;
          const smoothU = u - Math.sin(2 * Math.PI * u) / (2 * Math.PI);
          zLift = Math.sin(u * Math.PI) * liftMm;
          swingAngle = (-1 + 2 * smoothU) * swingAmpRad * sideSign;
        } else {
          // Stance phase: firmly locked on floor (0 W holding heat!), smooth backward sweep
          const u = (p - swingFraction) / (1 - swingFraction);
          zLift = 0;
          swingAngle = (1 - 2 * u) * swingAmpRad * sideSign;
        }
      }

      leg.sliderGroup.position.z = Math.max(-285.0, Math.min(-95.0, baseSliderZ + zLift));
      leg.swingGroup.rotation.z = swingAngle;
      // Rotate T8 leadscrew proportionally to vertical Z lift (2 mm pitch = 1 full rev per 2 mm!)
      leg.leadscrewMesh.rotation.y = (zLift / 2.0) * Math.PI * 2;
    }

    if (updatePayload) updatePayload(payloadT);
  }

  step(0, { walking: false, gait: "tripod", speed: 1.0, bodyHeight: 1.0, pitchDeg: 0, rollDeg: 0 });

  return { root, ready, step };
}

// ============================================================================
// 7. REAL STL 6-DOF STEWART PLATFORM (PAKKE 7 — 6-UPS LINEAR & 6-RUS SERVO)
// ============================================================================
export interface StewartHandle {
  root: THREE.Group;
  ready: Promise<void>;
  updatePose: (
    x: number,
    y: number,
    z: number,
    rollDeg: number,
    pitchDeg: number,
    yawDeg: number
  ) => boolean;
}

export function buildStewartScene(cfg: ConfigState["stewart"]): StewartHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  const isLinear = cfg.mode === "linear_ups";

  // PI-style brushed satin aluminum & industrial titanium materials for 6-UPS mode
  const piBrushedAlu = new THREE.MeshStandardMaterial({
    color: 0xc8d0da,
    roughness: 0.24,
    metalness: 0.84,
  });
  const piTitanium = new THREE.MeshStandardMaterial({
    color: 0x2a323e,
    roughness: 0.28,
    metalness: 0.72,
  });

  const baseMat = isLinear ? piBrushedAlu : m.petgCharcoal;
  const platMat = isLinear ? piBrushedAlu : m.petgNavy;
  const coverMat = isLinear ? piTitanium : m.petgSlate;

  // Articulated top platform group
  const platGroup = new THREE.Group();
  cad.add(platGroup);

  // Per-leg kinematic containers created synchronously so updatePose works immediately
  const upsLegGroups: THREE.Group[] = [];
  const upsPistonGroups: THREE.Group[] = [];
  const rusCrankGroups: THREE.Group[] = [];
  const rusStrutGroups: THREE.Group[] = [];
  const rusUpperBallMeshes: THREE.Mesh[] = [];

  for (let i = 0; i < 6; i++) {
    if (isLinear) {
      const legGrp = new THREE.Group();
      cad.add(legGrp);
      upsLegGroups.push(legGrp);

      const pistonGrp = new THREE.Group();
      legGrp.add(pistonGrp);
      upsPistonGroups.push(pistonGrp);
    } else {
      const crankGrp = new THREE.Group();
      cad.add(crankGrp);
      rusCrankGroups.push(crankGrp);

      const strutGrp = new THREE.Group();
      cad.add(strutGrp);
      rusStrutGroups.push(strutGrp);

      // Lower POS3 spherical ball joint (brass ring + chrome ball) at strut origin (crank tip)
      const loBall = new THREE.Mesh(new THREE.SphereGeometry(4.2, 16, 16), m.chrome);
      const loCollar = new THREE.Mesh(new THREE.CylinderGeometry(5.2, 5.2, 5.0, 16), m.brass);
      loCollar.rotation.x = Math.PI / 2;
      const loShank = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.4, 14.0, 12), m.chrome);
      loShank.rotation.x = Math.PI / 2;
      loShank.position.set(0, 0, 9.0);
      strutGrp.add(loBall, loCollar, loShank);

      // Upper POS3 spherical ball joint + 16 mm chrome shank bridging Z=132..148 mm (0 mm air gap!)
      const hiBall = new THREE.Mesh(new THREE.SphereGeometry(4.2, 16, 16), m.chrome);
      const hiCollar = new THREE.Mesh(new THREE.CylinderGeometry(5.2, 5.2, 5.0, 16), m.brass);
      hiCollar.rotation.x = Math.PI / 2;
      const hiShank = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.4, 18.0, 12), m.chrome);
      hiShank.rotation.x = Math.PI / 2;
      hiShank.position.set(0, 0, -9.0);
      hiBall.add(hiCollar, hiShank);
      hiBall.position.set(0, 0, 148.0);
      strutGrp.add(hiBall);
      rusUpperBallMeshes.push(hiBall);
    }
  }

  // Electronics inside STEW_01 central bay (visible through STEW_08 vents)
  const pcbBlue = new THREE.MeshStandardMaterial({ color: 0x0e4d92, roughness: 0.38, metalness: 0.18 });
  const pcbDark = new THREE.MeshStandardMaterial({ color: 0x162032, roughness: 0.42, metalness: 0.15 });
  const espPcb = new THREE.Mesh(new THREE.BoxGeometry(48, 24, 3.0), pcbDark);
  espPcb.position.set(0, 24, 9.0);
  const pcaPcb = new THREE.Mesh(new THREE.BoxGeometry(56, 19, 3.0), pcbBlue);
  pcaPcb.position.set(0, -22, 9.0);
  cad.add(espPcb, pcaPcb);

  if (cfg.imu) {
    const mpu = new THREE.Mesh(new THREE.BoxGeometry(16, 20, 2.5), pcbBlue);
    mpu.position.set(0, 0, 9.5);
    const mpuLed = new THREE.Mesh(
      new THREE.BoxGeometry(3.2, 3.2, 1.8),
      new THREE.MeshBasicMaterial({ color: 0x22c55e })
    );
    mpuLed.position.set(4, 0, 11.2);
    cad.add(mpu, mpuLed);
  }

  if (cfg.w5500) {
    // W5500 RJ45 Ethernet jack at rear cable exit slot (-X, 180 deg)
    const rj45 = new THREE.Mesh(new THREE.BoxGeometry(18, 16, 13), m.chrome);
    rj45.position.set(-78, 0, 11.5);
    rj45.castShadow = true;
    const rjLed = new THREE.Mesh(
      new THREE.BoxGeometry(2.0, 3.0, 2.0),
      new THREE.MeshBasicMaterial({ color: 0xf59e0b })
    );
    rjLed.position.set(-87.2, 4.5, 14.5);
    cad.add(rj45, rjLed);
  }

  // In 6-RUS mode: add 6× detailed MG996R servo housings + underside brass anchor studs + cables
  if (!isLinear) {
    STEWART_BASE_ANGLES_DEG.forEach((angDeg, idx) => {
      const bRad = angDeg * DEG2RAD;
      const bx = STEWART_R_BASE * Math.cos(bRad);
      const by = STEWART_R_BASE * Math.sin(bRad);
      const dirSign = idx % 2 === 0 ? -1 : 1;

      const srvGrp = new THREE.Group();
      srvGrp.position.set(bx, by, 21.0);
      srvGrp.rotation.z = bRad;

      // MG996R body seated radially inward behind the shaft
      const body = new THREE.Mesh(new THREE.BoxGeometry(20.0, 40.0, 28.0), m.servoDark);
      body.position.set(-14.0, -dirSign * 9.0, 14.0);
      body.castShadow = true;
      const flange = new THREE.Mesh(new THREE.BoxGeometry(20.0, 52.0, 2.6), m.servoDark);
      flange.position.set(-14.0, -dirSign * 9.0, 21.0);
      const spline = new THREE.Mesh(new THREE.CylinderGeometry(3.2, 3.2, 8.0, 16), m.brass);
      spline.rotation.z = Math.PI / 2;
      spline.position.set(-1.5, 0, 13.0);
      srvGrp.add(body, flange, spline);
      cad.add(srvGrp);

      // Servo wire into base bay
      cad.add(
        makeCable(
          [
            [bx * 0.80, by * 0.80, 26],
            [bx * 0.66, by * 0.66, 20],
            [bx * 0.45, by * 0.45, 16],
          ],
          1.4,
          idx % 2 === 0 ? 0x111827 : 0xd97706
        )
      );
    });

    // Underside platform mounting studs for POS3 ball joints
    STEWART_PLAT_ANGLES_DEG.forEach((pDeg) => {
      const pRad = pDeg * DEG2RAD;
      const stud = new THREE.Mesh(new THREE.CylinderGeometry(3.2, 4.2, 13.0, 14), m.brass);
      stud.rotation.x = Math.PI / 2;
      stud.position.set(STEWART_R_PLAT * Math.cos(pRad), STEWART_R_PLAT * Math.sin(pRad), -6.5);
      platGroup.add(stud);
    });
  } else {
    // 6-UPS: sleek curved white actuator cables from each cylinder gland into base plate
    STEWART_BASE_ANGLES_DEG.forEach((angDeg) => {
      const bRad = angDeg * DEG2RAD;
      const cosA = Math.cos(bRad);
      const sinA = Math.sin(bRad);
      const bx = STEWART_R_BASE * cosA;
      const by = STEWART_R_BASE * sinA;
      cad.add(
        makeCable(
          [
            [bx + cosA * 12, by + sinA * 12, 52],
            [bx + cosA * 22, by + sinA * 22, 38],
            [bx + cosA * 14, by + sinA * 14, 24],
            [bx * 0.72, by * 0.72, 19],
          ],
          1.6,
          0xf1f5f9
        )
      );
    });
  }

  // Async load real binary OpenCASCADE STL models from /models/stewart/
  const base = "/models/stewart";
  const ready = (async () => {
    const [baseG, platG, coverG] = await Promise.all([
      loadSTL(`${base}/STEW_01_Base_Plate.stl`),
      loadSTL(`${base}/STEW_02_Top_Platform.stl`),
      loadSTL(`${base}/STEW_08_Base_Electronics_Cover.stl`),
    ]);

    cad.add(makeMesh(baseG, baseMat));

    const coverMesh = makeMesh(coverG, coverMat);
    coverMesh.position.set(0, 0, 18.0);
    cad.add(coverMesh);

    platGroup.add(makeMesh(platG, platMat));

    if (isLinear) {
      const [cylG, pisG, clevG] = await Promise.all([
        loadSTL(`${base}/STEW_05_UPS_Actuator_Cylinder_x6.stl`),
        loadSTL(`${base}/STEW_06_UPS_Actuator_Piston_x6.stl`),
        loadSTL(`${base}/STEW_07_Universal_Joint_Clevis_x12.stl`),
      ]);

      // 6× lower clevises seated in STEW_01 base pockets (Z = 21 mm)
      STEWART_BASE_ANGLES_DEG.forEach((angDeg) => {
        const bRad = angDeg * DEG2RAD;
        const clev = makeMesh(clevG, piTitanium);
        clev.position.set(STEWART_R_BASE * Math.cos(bRad), STEWART_R_BASE * Math.sin(bRad), 21.0);
        clev.rotation.z = bRad + Math.PI / 2;
        cad.add(clev);

        // Chrome M3 cross-pin
        const pin = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.6, 20.0, 12), m.chrome);
        pin.position.set(STEWART_R_BASE * Math.cos(bRad), STEWART_R_BASE * Math.sin(bRad), 34.0);
        pin.rotation.z = bRad + Math.PI / 2;
        cad.add(pin);
      });

      // 6× upper inverted clevises mounted on STEW_02 underside
      STEWART_PLAT_ANGLES_DEG.forEach((pDeg) => {
        const pRad = pDeg * DEG2RAD;
        const px = STEWART_R_PLAT * Math.cos(pRad);
        const py = STEWART_R_PLAT * Math.sin(pRad);
        const clev = makeMesh(clevG, piTitanium);
        clev.position.set(px, py, 0.0);
        clev.rotation.set(Math.PI, 0, pRad + Math.PI / 2, "ZXY");
        platGroup.add(clev);

        const pin = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.6, 20.0, 12), m.chrome);
        pin.position.set(px, py, -13.0);
        pin.rotation.z = pRad + Math.PI / 2;
        platGroup.add(pin);
      });

      // 6× telescopic cylinders (STEW_05) + chrome pistons (STEW_06)
      for (let i = 0; i < 6; i++) {
        upsLegGroups[i].add(makeMesh(cylG, piTitanium));
        upsPistonGroups[i].add(makeMesh(pisG, m.chrome));
      }
    } else {
      const [crankG, rodG] = await Promise.all([
        loadSTL(`${base}/STEW_03_Servo_Crank_Arm_x6.stl`),
        loadSTL(`${base}/STEW_04_RUS_Strut_Rod_x6.stl`),
      ]);

      for (let i = 0; i < 6; i++) {
        const crankMesh = makeMesh(crankG, m.petgSky);
        crankMesh.position.set(0, 0, -4.0); // center 8 mm hub thickness on joint plane
        rusCrankGroups[i].add(crankMesh);

        const rodMesh = makeMesh(rodG, m.petgSlate);
        rodMesh.position.set(0, 0, 16.0); // offset by 16 mm for lower POS3 ball joint
        rusStrutGroups[i].add(rodMesh);
      }
    }
  })();

  // Reusable scratch math objects (zero GC allocations per animation frame)
  const upZ = new THREE.Vector3(0, 0, 1);
  const vDir = new THREE.Vector3();
  const vX = new THREE.Vector3();
  const vY = new THREE.Vector3();
  const vZ = new THREE.Vector3();
  const mRot = new THREE.Matrix4();

  function updatePose(
    x: number,
    y: number,
    z: number,
    rollDeg: number,
    pitchDeg: number,
    yawDeg: number
  ): boolean {
    const ik = solveStewartIK(x, y, z, rollDeg, pitchDeg, yawDeg, isLinear ? 155.0 : undefined);

    // Position & orient top platform
    platGroup.position.set(ik.platPos[0], ik.platPos[1], ik.platPos[2]);
    const r = ik.rotMat;
    mRot.set(
      r[0], r[1], r[2], 0,
      r[3], r[4], r[5], 0,
      r[6], r[7], r[8], 0,
      0, 0, 0, 1
    );
    platGroup.quaternion.setFromRotationMatrix(mRot);

    for (let i = 0; i < 6; i++) {
      const b = ik.baseAnchors[i];
      const p = ik.platAnchors[i];

      if (isLinear) {
        const lg = upsLegGroups[i];
        lg.position.set(b[0], b[1], b[2]);
        vDir.set(p[0] - b[0], p[1] - b[1], p[2] - b[2]);
        const len = vDir.length();
        if (len > 1e-3) {
          vDir.divideScalar(len);
          lg.quaternion.setFromUnitVectors(upZ, vDir);
        }
        // STEW_06 upper clevis eye is at local Z = 76 mm -> telescope piston to exact leg length
        upsPistonGroups[i].position.set(0, 0, Math.max(18.0, len - 76.0));
      } else {
        const c = ik.rusCrankTips[i];
        const bRad = STEWART_BASE_ANGLES_DEG[i] * DEG2RAD;

        // Orient crankGroup: +X along (crankTip - baseAnchor), +Z along radial outward servo shaft
        const cg = rusCrankGroups[i];
        cg.position.set(b[0], b[1], b[2]);
        vX.set(c[0] - b[0], c[1] - b[1], c[2] - b[2]).normalize();
        vZ.set(Math.cos(bRad), Math.sin(bRad), 0);
        vY.crossVectors(vZ, vX).normalize();
        vZ.crossVectors(vX, vY).normalize();
        mRot.makeBasis(vX, vY, vZ);
        cg.quaternion.setFromRotationMatrix(mRot);

        // Aim strutGroup from crank tip to platform anchor
        const sg = rusStrutGroups[i];
        sg.position.set(c[0], c[1], c[2]);
        vDir.set(p[0] - c[0], p[1] - c[1], p[2] - c[2]);
        const dist = vDir.length();
        if (dist > 1e-3) {
          vDir.divideScalar(dist);
          sg.quaternion.setFromUnitVectors(upZ, vDir);
        }
        rusUpperBallMeshes[i].position.set(0, 0, dist);
      }
    }

    return ik.valid;
  }

  // Initialize neutral pose immediately
  updatePose(0, 0, 0, 0, 0, 0);

  return { root, ready, updatePose };
}

// ============================================================================
// ============================================================================
// 8. AS/RS 3×3 HIGH-BAY WAREHOUSE — Rev E (100% 3D-Printed Rack & Base + Hybrid Ø8 mm)
//    (CAD Z-up, mm). 1:1 med machines/08_asrs_warehouse/_generator/generate_asrs_occt_cad.py
//    Referencepose i STL'er: X_c = 140, Z_fork_top = 150, Y_fork = 28.
//    3-lags gate PASS: 0 svævende, 0 gennemboringer, 0 sweep-kollisioner.
// ============================================================================
export interface AsrsHandle {
  root: THREE.Group;
  ready: Promise<void>;
  step: (dt: number, running: boolean, slot: number) => void;
}

export function buildAsrsScene(cfg: ConfigState["asrs"]): AsrsHandle {
  const m = createMaterials();
  const { root, cad } = createCadRoot();
  // Centre the 420 × 282 mm Rev E footprint on the workbench.
  cad.position.set(-0.210, 0, 0.140);

  // Moving groups offset relative to nominal STL export pose (X=140, Z_fork_top=150, Y_fork=28)
  const mast = new THREE.Group(); // follows X
  const lift = new THREE.Group(); // follows X + Z
  const fork = new THREE.Group(); // follows X + Z + Y
  cad.add(mast);
  mast.add(lift);
  lift.add(fork);

  const chainMat = new THREE.MeshStandardMaterial({
    color: cfg.igusChain ? 0x171b20 : 0x303640, roughness: cfg.igusChain ? .32 : .48,
  });
  const chainAccent = new THREE.MeshStandardMaterial({color: 0x59616a, roughness: .36});
  const chainGroups = [new THREE.Group(), new THREE.Group()];
  cad.add(...chainGroups);
  // Reuse a bounded pool: no geometry allocation during animation.
  const pool = chainGroups.map(group => Array.from({length: 80}, () => {
    const link = new THREE.Group();
    for (const side of [-6,6]) {
      const wall = makeMesh(new THREE.BoxGeometry(1,2,14), chainMat);
      wall.position.y = side; link.add(wall);
    }
    for (const h of [-6,6]) {
      const bar = makeMesh(new THREE.BoxGeometry(2,10,2), chainAccent);
      bar.position.set(1,0,h); link.add(bar);
    }
    group.add(link); return link;
  }));
  const updateChain = (axis: number, cx: number, ztop: number) => {
    const vertical = axis === 1;
    const start = vertical ? 62 : 52;
    const end = vertical ? ztop-10 : cx;
    const radius = 17;
    const crown = ((vertical ? 250 : 346)+start+end-Math.PI*radius)/2;
    const points: THREE.Vector2[] = [];
    const run = (a: number,b: number,v: number,skip: boolean) => {
      const count = Math.max(1,Math.ceil(Math.abs(b-a)/8));
      for(let j=skip?1:0;j<=count;j++) points.push(new THREE.Vector2(a+(b-a)*j/count,v));
    };
    run(start,crown,radius,false);
    for(let j=1;j<=16;j++) points.push(new THREE.Vector2(crown+radius*Math.sin(Math.PI*j/16),radius*Math.cos(Math.PI*j/16)));
    run(crown,end,-radius,true);
    pool[axis].forEach((link,j) => {
      link.visible=j<points.length-1;
      if(!link.visible) return;
      const p=points[j], q=points[j+1], d=q.clone().sub(p), length=d.length();
      const tangent=vertical ? new THREE.Vector3(0,d.y/length,d.x/length) : new THREE.Vector3(d.x/length,d.y/length,0);
      const normal=vertical ? new THREE.Vector3(1,0,0) : new THREE.Vector3(0,0,1);
      const cross=new THREE.Vector3().crossVectors(normal,tangent);
      link.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(tangent,cross,normal));
      link.position.set(...(vertical ? [cx-22,p.y,p.x] : [p.x,p.y+99,23]) as [number,number,number]);
      for(let k=0;k<2;k++) {
        const wall=link.children[k]; wall.scale.x=length; wall.position.x=length/2;
      }
    });
  };

  // Harnesses follow the same chain centreline as the CAD and Blender scene.
  const harnessGroup = new THREE.Group(); cad.add(harnessGroup);
  const wireColors = [0xcc0405,0x080a0c,0x0844dd,0x05aa25,0xedb805];
  const harnessMeshes: THREE.Mesh[] = [];
  const harnessMaterials = wireColors.map(color => new THREE.MeshStandardMaterial({color, roughness:.42}));
  let harnessPose = '';
  const updateHarness = (cx:number, zt:number, yf:number) => {
    const key = `${Math.round(cx)},${Math.round(zt)},${Math.round(yf)}`;
    if(key===harnessPose) return; harnessPose=key;
    const chain = (start:number,end:number,length:number,vertical:boolean):number[][] => {
      const r=17,c=(length+start+end-Math.PI*r)/2;
      const count=Math.max(1,Math.ceil(Math.abs(c-start)/8));
      const pts=Array.from({length:count+1},(_,i)=>[start+(c-start)*i/count,r]);
      for(let j=1;j<=32;j++) pts.push([c+r*Math.sin(Math.PI*j/32),r*Math.cos(Math.PI*j/32)]);
      const tail=Math.max(1,Math.ceil(Math.abs(c-end)/8));
      for(let j=1;j<=tail;j++) pts.push([c+(end-c)*j/tail,-r]);
      return pts.map(([u,v])=>vertical?[cx-22,v,u]:[u,v+99,23]);
    };
    const source=[[62,258,24],[62,258,19],[28,250,19],[28,150,19],[44,130,23],[52,116,23]];
    const xp=chain(52,cx,346,false);
    const bridge=[[cx,82,23],[cx-35,70,23],[cx-35,17,45],[cx-22,17,62]];
    const trunk=[...source,...xp.slice(1),...bridge.slice(1),...chain(62,zt-10,250,true).slice(1)];
    const routes=[
      [...source.slice(0,4),[12,145,20],[-48,145,20],[-48,42,48],[-44,42,48]],
      [...source.slice(0,4),[12,145,20],[12,12,20],[26,12,19]],
      [...source.slice(0,4),[28,140,19],[394,140,19],[394,12,19],[384,12,19]],
      [...source.slice(0,3),[390,250,19],[390,175,19],[390,175,115],[372,175,115]],
      [...trunk,[cx,-17,zt-10],[cx+28,28,zt-10],[cx+28,80,zt-24],[cx+23,103,zt-24]],
      [...trunk,[cx,-17,zt-10],[cx-24,28,zt-7],[cx-24,63,zt+3],[cx-22,63,zt+3]],
      [...trunk,[cx,-17,zt-10],[cx+25,28,zt-7],[cx+25,155,zt+3],[cx+14,155,zt+3]],
      [...trunk,[cx,-17,zt-10],[cx+26,28,zt-7],[cx+26,130,zt-7],[cx+14,155+yf,zt-5],[cx,155+yf,zt+1]],
      [...source,...xp.slice(1),...bridge,[cx-34,17,80],[cx-34,17,350],[cx,17,370],[cx,42,368]],
      [...source,...xp.slice(1),...bridge,[cx-30,30,55]],
      [...source,...xp.slice(1),...bridge,[cx-34,17,80],[cx-34,17,327],[cx-30,30,327]],
    ];
    let idx=0;
    const seen=new Set<string>();
    const uniqueRoutes:number[][][]=[];
    for(const points of routes) {
      let chunk:number[][]=[];
      for(let j=0;j<points.length-1;j++) {
        const key=JSON.stringify([points[j],points[j+1]]);
        if(seen.has(key)) {if(chunk.length) uniqueRoutes.push(chunk); chunk=[];}
        else {if(!chunk.length) chunk=[points[j]]; chunk.push(points[j+1]);seen.add(key);}
      }
      if(chunk.length) uniqueRoutes.push(chunk);
    }
    for(const points of uniqueRoutes) for(let k=0;k<5;k++) {
      const curve=new THREE.CatmullRomCurve3(points.map(([x,y,z])=>new THREE.Vector3(x,y+(k-2)*1.8,z)),false,'centripetal');
      const geo=new THREE.TubeGeometry(curve,Math.max(64,points.length*4),.8,6,false);
      if(!harnessMeshes[idx]) { const mesh=makeMesh(geo,harnessMaterials[k]); harnessMeshes.push(mesh); harnessGroup.add(mesh); }
      else { harnessMeshes[idx].geometry.dispose(); harnessMeshes[idx].geometry=geo; }
      idx++;
    }
  };
  updateHarness(140,150,28);
  const detailBox=(parent:THREE.Object3D,pos:number[],size:number[],mat:THREE.Material)=>{
    const mesh=makeMesh(new THREE.BoxGeometry(...size as [number,number,number]),mat);
    mesh.position.set(...pos as [number,number,number]); parent.add(mesh);return mesh;
  };
  const nylon=new THREE.MeshStandardMaterial({color:0xe6e1d0,roughness:.4});
  for(const z of [118,134]) detailBox(lift,[140,103,z],[42,42,4],m.alu);
  detailBox(lift,[163,103,126],[5,9,5],nylon);
  for(const [parent,pos] of [[cad,[-44,42,48]],[mast,[140,42,368]]] as [THREE.Group,number[]][]) detailBox(parent,pos,[5,10,5],nylon);
  for(const x of [62,82]) detailBox(cad,[x,258,23],[12,12,10],m.servoDark);
  for(const [parent,pos] of [[cad,[26,12,19]],[cad,[384,12,19]],[cad,[372,175,115]],[mast,[110,30,55]],[mast,[110,30,327]],[lift,[118,63,153]],[lift,[154,155,153]],[fork,[140,183,151]]] as [THREE.Group,number[]][]) detailBox(parent,pos,[10,6,6],m.servoDark);


  const COLS = [60, 140, 220];
  const LEVELS = [80, 155, 230];
  const IO_X = 340;
  const IO_Z = 114.2;
  const STROKE = 66;    // Y_fork = 0..66 mm (retracted Y=72..162, extended Y=138..228)
  const ENTRY = -5.0;   // fork_top = rest - 5 mm (clears 9 mm pallet tunnel)
  const RAISE = 1.0;    // fork_top = rest + 1 mm (lifts pallet +6 mm off shelf fingers)
  const PALLET_RACK_Y0 = 174; // pallet sits Y=[174, 230] in rack & I/O
  const PALLET_RETRACT_Y0 = 108; // pallet sits Y=[108, 164] on retracted fork

  const pallets: THREE.Group[] = [];
  const occupiedSlots = [0, 1, 2, 3, 5, 7];
  const slotPos = (slot: number) => ({ x: COLS[slot % 3], z: LEVELS[Math.floor(slot / 3)] });

  const loadParts = async () => {
    const staticSpecs: Array<[string, THREE.Material]> = [
      ["ASRS_E17_XChain_Fixed_Anchor", chainMat],
      ["ASRS_E01_Crane_Base_L", m.petgCharcoal],
      ["ASRS_E02_Crane_Base_R", m.petgCharcoal],
      ["ASRS_E03_Rack_Base_L", m.petgCharcoal],
      ["ASRS_E04_Rack_Base_R", m.petgCharcoal],
      ["ASRS_E05L_Rack_Col1", m.petgNavy],
      ["ASRS_E05L_Rack_Col2", m.petgNavy],
      ["ASRS_E05L_Rack_Col3", m.petgNavy],
      ["ASRS_E05U_Rack_Col1", m.petgNavy],
      ["ASRS_E05U_Rack_Col2", m.petgNavy],
      ["ASRS_E05U_Rack_Col3", m.petgNavy],
      ["ASRS_E06_IO_Station", m.emerald],
      ["ASRS_E07_X_Motor_Mount", m.petgSlate],
      ["ASRS_E08_X_Idler_Mount", m.petgSlate],
      ["ASRS_E13_EBox_Body", m.alu],
      ["ASRS_E14_EBox_Lid", m.petgSlate],
      ["NEMA17_X", m.servoDark],
      ["X_Rod_Front", m.chrome],
      ["X_Rod_Back", m.chrome],
    ];
    const mastSpecs: Array<[string, THREE.Material]> = [
      ["ASRS_E18_XChain_Moving_Anchor", chainMat],
      ["ASRS_E19_ZChain_Fixed_Anchor", chainMat],
      ["ASRS_E09_X_Carriage", m.petgSlate],
      ["Z_Rod_Left", m.chrome],
      ["Z_Rod_Right", m.chrome],
      ["Z_Leadscrew_T8x2", m.chrome],
      ["ASRS_E11_Z_Top_Cap", m.petgSlate],
      ["NEMA17_Z", m.servoDark],
    ];
    const liftSpecs: Array<[string, THREE.Material]> = [
      ["ASRS_E20_ZChain_Moving_Anchor", chainMat],
      ["ASRS_E12_Z_Carriage", m.petgSlate],
      ["ASRS_E15_Fork_Tray", m.petgSlate],
      ["NEMA17_Y_Fork", m.servoDark],
    ];
    const forkSpecs: Array<[string, THREE.Material]> = [
      ["ASRS_E16_Fork_Blade", m.petgSky],
    ];

    const allSpecs = [...staticSpecs, ...mastSpecs, ...liftSpecs, ...forkSpecs];
    const [geoms, palletGeo, puckGeo] = await Promise.all([
      Promise.all(allSpecs.map(([name]) => loadSTL(`/models/asrs/${name}.stl`))),
      loadSTL("/models/asrs/Pallet_IO.stl"),
      loadSTL("/models/asrs/Puck_IO.stl"),
    ]);

    let idx = 0;
    const attach = (specs: Array<[string, THREE.Material]>, parent: THREE.Object3D) => {
      for (const [, mat] of specs) {
        parent.add(makeMesh(geoms[idx++], mat));
      }
    };
    attach(staticSpecs, cad);
    attach(mastSpecs, mast);
    attach(liftSpecs, lift);
    attach(forkSpecs, fork);

    // Center pallet + puck geometry on clones (never mutate cached STL BufferGeometry in-place!)
    const centeredPalletGeo = palletGeo.clone();
    centeredPalletGeo.userData.isCachedStl = false;
    centeredPalletGeo.translate(-IO_X, -PALLET_RACK_Y0, -IO_Z);
    const centeredPuckGeo = puckGeo.clone();
    centeredPuckGeo.userData.isCachedStl = false;
    centeredPuckGeo.translate(-IO_X, -PALLET_RACK_Y0, -IO_Z);

    occupiedSlots.forEach((slot, i) => {
      const grp = new THREE.Group();
      const sp = slotPos(slot);
      grp.position.set(sp.x, PALLET_RACK_Y0, sp.z);
      grp.add(makeMesh(centeredPalletGeo, m.alu));
      grp.add(makeMesh(centeredPuckGeo, [m.redPuck, m.bluePuck, m.greenPuck][i % 3]));
      cad.add(grp);
      pallets.push(grp);
    });

    if (cfg.tofSlotCheck) {
      const tof = makeMesh(new THREE.BoxGeometry(16, 5, 10), m.emerald);
      tof.position.set(140, 164, 154);
      lift.add(tof);
    }

    step(0, false, 0);
  };

  // Sequential X -> Z -> Y pick-and-return cycle across all 9 slots + I/O
  let phase = 0;
  let elapsed = 0;
  let selected = 0;
  let x = IO_X;
  let z = IO_Z + ENTRY;
  let y = 0;
  let start = [x, z, y];

  const buildPoses = (cx: number, rest: number) => {
    const io = IO_Z;
    // Strict sequential single-axis X -> Z -> Y interlock (zero simultaneous X/Z or Z/Y moves!)
    return [
      [cx, io + ENTRY, 0],          // 0 X to target column (fork retracted)
      [cx, rest + ENTRY, 0],        // 1 Z to target level (fork retracted)
      [cx, rest + ENTRY, STROKE],   // 2 Y extend fork under pallet
      [cx, rest + RAISE, STROKE],   // 3 Z lift pallet off shelf fingers
      [cx, rest + RAISE, 0],        // 4 Y retract pallet into aisle
      [IO_X, rest + RAISE, 0],      // 5 X to I/O column
      [IO_X, io + RAISE, 0],        // 6 Z to I/O level
      [IO_X, io + RAISE, STROKE],   // 7 Y extend onto I/O
      [IO_X, io + ENTRY, STROKE],   // 8 Z lower onto I/O fingers
      [IO_X, io + ENTRY, 0],        // 9 Y retract empty
      [IO_X, io + ENTRY, STROKE],   // 10 Y re-insert under I/O pallet
      [IO_X, io + RAISE, STROKE],   // 11 Z lift from I/O
      [IO_X, io + RAISE, 0],        // 12 Y retract into aisle
      [cx, io + RAISE, 0],          // 13 X back to slot column
      [cx, rest + RAISE, 0],        // 14 Z back to slot level
      [cx, rest + RAISE, STROKE],   // 15 Y extend into slot
      [cx, rest + ENTRY, STROKE],   // 16 Z deposit on shelf fingers
      [cx, rest + ENTRY, 0],        // 17 Y retract empty
      [IO_X, rest + ENTRY, 0],      // 18 X return to I/O column
      [IO_X, io + ENTRY, 0],        // 19 Z return home at I/O
    ];
  };

  const step = (dt: number, running: boolean, slot: number) => {
    if (phase === 0 && elapsed === 0) selected = Math.max(0, Math.min(5, Math.floor(slot)));
    const source = slotPos(occupiedSlots[selected]);
    const poses = buildPoses(source.x, source.z);
    const target = poses[phase];
    const duration = Math.max(
      0.45,
      Math.abs(target[0] - start[0]) / 85,
      Math.abs(target[1] - start[1]) / 8, // Realistic T8x2 @ 4 rev/s = 8 mm/s (matches firmware & calc_strength.py)
      Math.abs(target[2] - start[2]) / 45,
    );
    if (running) elapsed = Math.min(duration, elapsed + Math.max(0, dt));
    const u = elapsed / duration;
    const s = u * u * (3 - 2 * u);
    [x, z, y] = target.map((val, i) => start[i] + (val - start[i]) * s);

    // Offset relative to nominal STL pose (xc=140, z_fork_top=150, y_fork=28)
    mast.position.x = x - 140;
    lift.position.z = z - 150;
    fork.position.y = y - 28;
    updateHarness(x,z,y);
    updateChain(0,140+mast.position.x,150+lift.position.z);
    updateChain(1,140+mast.position.x,150+lift.position.z);

    const carried = (phase >= 3 && phase <= 7) || (phase >= 11 && phase <= 15);
    const pallet = pallets[selected];
    if (pallet) {
      if (carried) {
        pallet.position.set(x, PALLET_RETRACT_Y0 + y, z - RAISE + 6.0);
      } else if (phase >= 8 && phase <= 10) {
        pallet.position.set(IO_X, PALLET_RACK_Y0, IO_Z);
      } else {
        pallet.position.set(source.x, PALLET_RACK_Y0, source.z);
      }
    }

    if (running && elapsed >= duration) {
      start = [...target];
      elapsed = 0;
      phase = (phase + 1) % poses.length;
    }
  };

  step(0, false, 0);
  const ready = loadParts();
  return { root, ready, step };
}
