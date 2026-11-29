import * as THREE from "three";
import type { ConfigState } from "../data/machines";
import {
  DELTA_ARM_ANGLES_DEG,
  DELTA_D_YOKE,
  DELTA_L_BICEP,
  DELTA_PILLAR_ANGLES_DEG,
  DELTA_R_BASE,
  DELTA_R_EFF,
  DELTA_Z_TOP,
  solveDeltaIK,
} from "./kinematics";

const MM = 0.001;
const toV3 = (x: number, y: number, z: number) => new THREE.Vector3(x * MM, z * MM, -y * MM);

// Shared studio PBR materials
function createMaterials() {
  return {
    petgDark: new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.45, metalness: 0.15 }),
    petgNavy: new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.4, metalness: 0.2 }),
    petgAccent: new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.35, metalness: 0.2 }),
    alu: new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.28, metalness: 0.85 }),
    brass: new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.3, metalness: 0.85 }),
    chrome: new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.15, metalness: 0.95 }),
    servoBody: new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.5, metalness: 0.2 }),
    pcbBlue: new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.4, metalness: 0.2 }),
    pcbGreen: new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.4, metalness: 0.2 }),
    pcbPurple: new THREE.MeshStandardMaterial({ color: 0x6d28d9, roughness: 0.4, metalness: 0.2 }),
    woodBeam: new THREE.MeshStandardMaterial({ color: 0x92400e, roughness: 0.75, metalness: 0.05 }),
    rubber: new THREE.MeshStandardMaterial({ color: 0x0ea5e9, roughness: 0.55, metalness: 0.05 }),
    plcAmber: new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.35, metalness: 0.25 }),
    penGreen: new THREE.MeshStandardMaterial({ color: 0x10b981, roughness: 0.35, metalness: 0.15 }),
    redPuck: new THREE.MeshStandardMaterial({ color: 0xef4444, roughness: 0.35, metalness: 0.1 }),
    greenPuck: new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.35, metalness: 0.65 }), // Metal core!
    bluePuck: new THREE.MeshStandardMaterial({ color: 0x3b82f6, roughness: 0.35, metalness: 0.1 }),
    glass: new THREE.MeshPhysicalMaterial({
      color: 0x93c5fd,
      transparent: true,
      opacity: 0.22,
      roughness: 0.1,
      metalness: 0.1,
    }),
  };
}

function orientCylinderBetween(mesh: THREE.Object3D, a: THREE.Vector3, b: THREE.Vector3) {
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  mesh.position.copy(a).addScaledVector(dir, 0.5);
  mesh.scale.set(1, len, 1);
  if (len > 1e-6) {
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  }
}

// ============================================================================
// 1. DELTA ROBOT (True Clavel IK + Draggable TCP + Live Tools & Overhead Mount)
// ============================================================================
export interface DeltaHandle {
  root: THREE.Group;
  dragTarget: THREE.Mesh;
  updatePose: (x: number, y: number, z: number, toolActive: boolean, gripperOpen: number) => boolean;
  clearTrail: () => void;
}

export function buildDeltaScene(cfg: ConfigState["delta"]): DeltaHandle {
  const m = createMaterials();
  const root = new THREE.Group();

  // Top plate (DELTA_01) at Z_TOP = 350 mm
  const topPlate = new THREE.Group();
  topPlate.position.copy(toV3(0, 0, DELTA_Z_TOP));
  root.add(topPlate);

  const hub = new THREE.Mesh(new THREE.CylinderGeometry(102 * MM, 102 * MM, 10 * MM, 6), m.petgDark);
  hub.castShadow = true;
  hub.receiveShadow = true;
  topPlate.add(hub);

  // 3 radial pillar arms at 60°, 180°, 300°
  for (const ang of DELTA_PILLAR_ANGLES_DEG) {
    const rad = (ang * Math.PI) / 180;
    const arm = new THREE.Mesh(new THREE.BoxGeometry(58 * MM, 12 * MM, 34 * MM), m.petgDark);
    arm.position.set(Math.cos(rad) * 114 * MM, 0, -Math.sin(rad) * 114 * MM);
    arm.rotation.y = rad;
    arm.castShadow = true;
    topPlate.add(arm);

    if (cfg.mount === "alu2020") {
      // 3x 2020 V-Slot Alu pillars down to Z = 0
      const pillar = new THREE.Mesh(new THREE.BoxGeometry(20 * MM, DELTA_Z_TOP * MM, 20 * MM), m.alu);
      pillar.position.copy(toV3(Math.cos(rad) * 125, Math.sin(rad) * 125, DELTA_Z_TOP / 2));
      pillar.rotation.y = rad;
      pillar.castShadow = true;
      pillar.receiveShadow = true;
      root.add(pillar);
    } else {
      // 3x DELTA_13 Overhead Mount Brackets rising +65 mm to an overhead wooden beam!
      const brk = new THREE.Mesh(new THREE.BoxGeometry(22 * MM, 68 * MM, 28 * MM), m.plcAmber);
      brk.position.copy(toV3(Math.cos(rad) * 134, Math.sin(rad) * 134, DELTA_Z_TOP + 32));
      brk.rotation.y = rad;
      brk.castShadow = true;
      root.add(brk);

      const flange = new THREE.Mesh(new THREE.BoxGeometry(36 * MM, 7 * MM, 40 * MM), m.plcAmber);
      flange.position.copy(toV3(Math.cos(rad) * 145, Math.sin(rad) * 145, DELTA_Z_TOP + 64));
      flange.rotation.y = rad;
      root.add(flange);
    }
  }

  if (cfg.mount === "overhead") {
    // Overhead beam / ceiling mount slab
    const beam = new THREE.Mesh(new THREE.BoxGeometry(340 * MM, 26 * MM, 320 * MM), m.woodBeam);
    beam.position.copy(toV3(0, 0, DELTA_Z_TOP + 80));
    beam.receiveShadow = true;
    root.add(beam);
  } else {
    // DELTA_02 Base Sorting Tray
    const base = new THREE.Mesh(new THREE.CylinderGeometry(118 * MM, 122 * MM, 14 * MM, 6), m.petgDark);
    base.position.copy(toV3(0, 0, 7));
    base.receiveShadow = true;
    root.add(base);
    // 3 sorting bowls
    const bowls: [number, number, THREE.Material][] = [
      [-32, -10, m.redPuck],
      [6, -28, m.greenPuck],
      [42, -10, m.bluePuck],
    ];
    for (const [bx, by, bmat] of bowls) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(20 * MM, 2.5 * MM, 10, 28), m.petgAccent);
      ring.rotation.x = Math.PI / 2;
      ring.position.copy(toV3(bx, by, 15));
      root.add(ring);
      const puck = new THREE.Mesh(new THREE.CylinderGeometry(16 * MM, 16 * MM, 14 * MM, 24), bmat);
      puck.position.copy(toV3(bx, by, 21));
      puck.castShadow = true;
      root.add(puck);
    }
  }

  // DELTA_10 Control Box on 180° side (at floor for alu2020, or up at overhead beam for overhead!)
  const boxZ = cfg.mount === "overhead" ? DELTA_Z_TOP + 45 : 22;
  const ctrlBox = new THREE.Mesh(new THREE.BoxGeometry(96 * MM, 36 * MM, 148 * MM), m.petgNavy);
  ctrlBox.position.copy(toV3(-188, 0, boxZ));
  ctrlBox.castShadow = true;
  root.add(ctrlBox);

  if (cfg.plc24v) {
    const plcMod = new THREE.Mesh(new THREE.BoxGeometry(24 * MM, 24 * MM, 58 * MM), m.plcAmber);
    plcMod.position.copy(toV3(-188, 86, boxZ));
    root.add(plcMod);
  }

  // 3 Shoulder servos + 625ZZ counter bearings at 0°, 120°, 240°
  const bicepGroups: THREE.Group[] = [];
  const forearmRods: THREE.Mesh[] = [];
  const jointBalls: THREE.Mesh[] = [];

  for (let i = 0; i < 3; i++) {
    const rad = (DELTA_ARM_ANGLES_DEG[i] * Math.PI) / 180;
    const servoPivot = new THREE.Group();
    servoPivot.position.copy(toV3(Math.cos(rad) * DELTA_R_BASE, Math.sin(rad) * DELTA_R_BASE, DELTA_Z_TOP));
    servoPivot.rotation.y = rad;
    root.add(servoPivot);

    const servo = new THREE.Mesh(new THREE.BoxGeometry(40 * MM, 36 * MM, 20 * MM), m.servoBody);
    servo.position.set(-10 * MM, 4 * MM, -16 * MM);
    servoPivot.add(servo);

    const bearing = new THREE.Mesh(new THREE.CylinderGeometry(8 * MM, 8 * MM, 6 * MM, 20), m.chrome);
    bearing.rotation.x = Math.PI / 2;
    bearing.position.set(0, 0, 14 * MM);
    servoPivot.add(bearing);

    // Bicep arm (rotates around local Z in Three.js)
    const bicepGroup = new THREE.Group();
    servoPivot.add(bicepGroup);

    const bicepBar = new THREE.Mesh(new THREE.BoxGeometry(DELTA_L_BICEP * MM, 13 * MM, 12 * MM), m.petgAccent);
    bicepBar.position.set((DELTA_L_BICEP / 2) * MM, 0, 0);
    bicepBar.castShadow = true;
    bicepGroup.add(bicepBar);

    const yoke = new THREE.Mesh(new THREE.BoxGeometry(10 * MM, 12 * MM, (DELTA_D_YOKE + 10) * MM), m.petgAccent);
    yoke.position.set(DELTA_L_BICEP * MM, 0, 0);
    bicepGroup.add(yoke);

    bicepGroups.push(bicepGroup);

    // 2 parallel forearm rods per arm (unit height=1, scaled dynamically)
    for (let j = 0; j < 2; j++) {
      const rod = new THREE.Mesh(new THREE.CylinderGeometry(3.2 * MM, 3.2 * MM, 1, 12), m.alu);
      rod.castShadow = true;
      root.add(rod);
      forearmRods.push(rod);

      const bTop = new THREE.Mesh(new THREE.SphereGeometry(5 * MM, 12, 12), m.brass);
      const bBot = new THREE.Mesh(new THREE.SphereGeometry(5 * MM, 12, 12), m.brass);
      root.add(bTop, bBot);
      jointBalls.push(bTop, bBot);
    }
  }

  // End-effector (DELTA_06) + Selected Tool
  const effGroup = new THREE.Group();
  root.add(effGroup);

  const effHex = new THREE.Mesh(new THREE.CylinderGeometry(34 * MM, 34 * MM, 9 * MM, 6), m.petgDark);
  effHex.castShadow = true;
  effGroup.add(effHex);

  // Draggable interactive glowing handle sphere right around effector
  const dragTarget = new THREE.Mesh(
    new THREE.SphereGeometry(42 * MM, 20, 20),
    new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.14,
      wireframe: true,
    })
  );
  dragTarget.position.set(0, -18 * MM, 0);
  dragTarget.name = "DELTA_TCP_DRAG";
  effGroup.add(dragTarget);

  // Tool geometry
  let fingerL: THREE.Mesh | null = null;
  let fingerR: THREE.Mesh | null = null;
  let activeGlowRing: THREE.Mesh | null = null;

  if (cfg.tool === "gripper") {
    const body = new THREE.Mesh(new THREE.BoxGeometry(42 * MM, 22 * MM, 30 * MM), m.petgNavy);
    body.position.set(0, -15 * MM, 0);
    effGroup.add(body);

    fingerL = new THREE.Mesh(new THREE.BoxGeometry(10 * MM, 26 * MM, 14 * MM), m.petgAccent);
    fingerR = new THREE.Mesh(new THREE.BoxGeometry(10 * MM, 26 * MM, 14 * MM), m.petgAccent);
    fingerL.position.set(-14 * MM, -36 * MM, 0);
    fingerR.position.set(14 * MM, -36 * MM, 0);
    effGroup.add(fingerL, fingerR);
  } else if (cfg.tool === "suction") {
    const flange = new THREE.Mesh(new THREE.BoxGeometry(40 * MM, 6 * MM, 26 * MM), m.petgAccent);
    flange.position.set(0, -7 * MM, 0);
    effGroup.add(flange);
    const boss = new THREE.Mesh(new THREE.CylinderGeometry(8 * MM, 6 * MM, 16 * MM, 16), m.petgAccent);
    boss.position.set(0, -16 * MM, 0);
    effGroup.add(boss);
    const cup = new THREE.Mesh(new THREE.CylinderGeometry(4 * MM, 13 * MM, 12 * MM, 20), m.rubber);
    cup.position.set(0, -28 * MM, 0);
    effGroup.add(cup);
    activeGlowRing = new THREE.Mesh(
      new THREE.TorusGeometry(16 * MM, 2.2 * MM, 12, 28),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.0 })
    );
    activeGlowRing.rotation.x = Math.PI / 2;
    activeGlowRing.position.set(0, -35 * MM, 0);
    effGroup.add(activeGlowRing);
  } else if (cfg.tool === "magnet") {
    const flange = new THREE.Mesh(new THREE.BoxGeometry(40 * MM, 6 * MM, 26 * MM), m.plcAmber);
    flange.position.set(0, -7 * MM, 0);
    effGroup.add(flange);
    const mag = new THREE.Mesh(new THREE.CylinderGeometry(11 * MM, 11 * MM, 16 * MM, 24), m.chrome);
    mag.position.set(0, -18 * MM, 0);
    effGroup.add(mag);
    activeGlowRing = new THREE.Mesh(
      new THREE.TorusGeometry(18 * MM, 2.5 * MM, 12, 28),
      new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.0 })
    );
    activeGlowRing.rotation.x = Math.PI / 2;
    activeGlowRing.position.set(0, -28 * MM, 0);
    effGroup.add(activeGlowRing);
  } else if (cfg.tool === "pen") {
    const flange = new THREE.Mesh(new THREE.BoxGeometry(40 * MM, 6 * MM, 26 * MM), m.penGreen);
    flange.position.set(0, -7 * MM, 0);
    effGroup.add(flange);
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(8 * MM, 8 * MM, 24 * MM, 18), m.penGreen);
    sleeve.position.set(0, -18 * MM, 0);
    effGroup.add(sleeve);
    const penBody = new THREE.Mesh(new THREE.CylinderGeometry(5.5 * MM, 5.5 * MM, 56 * MM, 16), m.servoBody);
    penBody.position.set(0, -18 * MM, 0);
    effGroup.add(penBody);
    const tip = new THREE.Mesh(new THREE.ConeGeometry(4.5 * MM, 10 * MM, 16), m.petgAccent);
    tip.rotation.x = Math.PI;
    tip.position.set(0, -51 * MM, 0);
    effGroup.add(tip);
  }

  // Pen drawing trail
  const trailPoints: THREE.Vector3[] = [];
  const trailGeo = new THREE.BufferGeometry();
  const trailLine = new THREE.Line(
    trailGeo,
    new THREE.LineBasicMaterial({ color: 0x38bdf8, linewidth: 2 })
  );
  root.add(trailLine);

  function updatePose(x: number, y: number, z: number, toolActive: boolean, gripperOpen: number) {
    const ik = solveDeltaIK(x, y, z);
    if (!ik.valid) return false;

    effGroup.position.copy(toV3(x, y, z));

    for (let i = 0; i < 3; i++) {
      // Positive theta pitches bicep DOWN -> negative rotation.z in local Three.js arm frame
      bicepGroups[i].rotation.z = -ik.thetasRad[i];

      const phi = (DELTA_ARM_ANGLES_DEG[i] * Math.PI) / 180;
      const tx = -Math.sin(phi);
      const ty = Math.cos(phi);
      const [ex, ey, ez] = ik.elbows[i];
      const [wx, wy, wz] = ik.wrists[i];

      for (let j = 0; j < 2; j++) {
        const sign = j === 0 ? -1 : 1;
        const off = sign * (DELTA_D_YOKE / 2);
        const pA = toV3(ex + tx * off, ey + ty * off, ez);
        const pB = toV3(wx + tx * off, wy + ty * off, wz);
        const idx = i * 2 + j;
        orientCylinderBetween(forearmRods[idx], pA, pB);
        jointBalls[idx * 2].position.copy(pA);
        jointBalls[idx * 2 + 1].position.copy(pB);
      }
    }

    if (fingerL && fingerR) {
      const spread = (8 + gripperOpen * 14) * MM;
      fingerL.position.x = -spread;
      fingerR.position.x = spread;
    }

    if (activeGlowRing) {
      const mat = activeGlowRing.material as THREE.MeshBasicMaterial;
      mat.opacity = toolActive ? 0.85 : 0.0;
    }

    if (cfg.tool === "pen" && toolActive) {
      const tipPos = toV3(x, y, z - 55);
      const last = trailPoints[trailPoints.length - 1];
      if (!last || last.distanceTo(tipPos) > 0.004) {
        trailPoints.push(tipPos);
        if (trailPoints.length > 300) trailPoints.shift();
        trailGeo.setFromPoints(trailPoints);
      }
    }

    return true;
  }

  updatePose(0, 0, 215, false, 0.5);

  return {
    root,
    dragTarget,
    updatePose,
    clearTrail: () => {
      trailPoints.length = 0;
      trailGeo.setFromPoints([]);
    },
  };
}

// ============================================================================
// 2. 6-DOF ROBOT (Articulated J1..J6 + Live J6 Tool + Mimic Master + 24V PLC)
// ============================================================================
export interface Dof6Handle {
  root: THREE.Group;
  jointHandles: { name: string; index: number; mesh: THREE.Mesh }[];
  updateJoints: (deg: [number, number, number, number, number, number], toolActive: boolean, gripperOpen: number) => void;
}

export function buildDof6Scene(cfg: ConfigState["dof6"]): Dof6Handle {
  const m = createMaterials();
  const root = new THREE.Group();
  const jointHandles: { name: string; index: number; mesh: THREE.Mesh }[] = [];

  // MB1 Base Box
  const baseBox = new THREE.Mesh(new THREE.CylinderGeometry(74 * MM, 80 * MM, 52 * MM, 32), m.petgDark);
  baseBox.position.set(0, 26 * MM, 0);
  baseBox.castShadow = true;
  baseBox.receiveShadow = true;
  root.add(baseBox);

  if (cfg.plc24v) {
    const plc = new THREE.Mesh(new THREE.BoxGeometry(24 * MM, 26 * MM, 54 * MM), m.plcAmber);
    plc.position.set(84 * MM, 24 * MM, 0);
    root.add(plc);
  }

  if (cfg.mimic) {
    // Mini 4-DOF Mimic Master Arm beside base
    const mimic = new THREE.Group();
    mimic.position.set(-145 * MM, 0, 45 * MM);
    const mBase = new THREE.Mesh(new THREE.CylinderGeometry(28 * MM, 32 * MM, 20 * MM, 20), m.petgNavy);
    mBase.position.y = 10 * MM;
    const mArm1 = new THREE.Mesh(new THREE.BoxGeometry(12 * MM, 65 * MM, 12 * MM), m.petgAccent);
    mArm1.position.set(0, 45 * MM, 0);
    mArm1.rotation.z = 0.25;
    const mArm2 = new THREE.Mesh(new THREE.BoxGeometry(10 * MM, 55 * MM, 10 * MM), m.petgAccent);
    mArm2.position.set(-22 * MM, 85 * MM, 0);
    mArm2.rotation.z = 1.1;
    mimic.add(mBase, mArm1, mArm2);
    root.add(mimic);
  }

  // J1 Turret (rotates Y)
  const j1 = new THREE.Group();
  j1.position.set(0, 52 * MM, 0);
  root.add(j1);

  const turret = new THREE.Mesh(new THREE.CylinderGeometry(58 * MM, 62 * MM, 38 * MM, 28), m.petgNavy);
  turret.position.y = 19 * MM;
  turret.castShadow = true;
  j1.add(turret);

  const j1Ring = new THREE.Mesh(new THREE.TorusGeometry(64 * MM, 3.5 * MM, 12, 32), m.brass);
  j1Ring.rotation.x = Math.PI / 2;
  j1Ring.position.y = 6 * MM;
  j1.add(j1Ring);
  jointHandles.push({ name: "J1 Base", index: 0, mesh: j1Ring });

  // Closed Torque-Box Shoulder (M1/M2)
  const shoulderBox = new THREE.Mesh(new THREE.BoxGeometry(56 * MM, 64 * MM, 62 * MM), m.petgDark);
  shoulderBox.position.y = 62 * MM;
  shoulderBox.castShadow = true;
  j1.add(shoulderBox);

  // J2 Shoulder Pitch (rotates Z)
  const j2 = new THREE.Group();
  j2.position.set(0, 82 * MM, 0);
  j1.add(j2);

  const j2Ring = new THREE.Mesh(new THREE.TorusGeometry(28 * MM, 3.5 * MM, 12, 24), m.brass);
  j2Ring.position.z = 33 * MM;
  j2.add(j2Ring);
  jointHandles.push({ name: "J2 Skulder", index: 1, mesh: j2Ring });

  // Solid PETG Upper Arm (135 mm)
  const upperArm = new THREE.Mesh(new THREE.BoxGeometry(30 * MM, 135 * MM, 34 * MM), m.petgAccent);
  upperArm.position.y = 67.5 * MM;
  upperArm.castShadow = true;
  j2.add(upperArm);

  // J3 Elbow Pitch (rotates Z)
  const j3 = new THREE.Group();
  j3.position.set(0, 135 * MM, 0);
  j2.add(j3);

  const j3Ring = new THREE.Mesh(new THREE.TorusGeometry(22 * MM, 3 * MM, 12, 24), m.brass);
  j3Ring.position.z = 22 * MM;
  j3.add(j3Ring);
  jointHandles.push({ name: "J3 Albue", index: 2, mesh: j3Ring });

  const elbowHousing = new THREE.Mesh(new THREE.CylinderGeometry(20 * MM, 20 * MM, 38 * MM, 20), m.petgDark);
  elbowHousing.rotation.x = Math.PI / 2;
  j3.add(elbowHousing);

  // J4 Forearm Roll (rotates Y along forearm)
  const j4 = new THREE.Group();
  j4.position.set(0, 15 * MM, 0);
  j3.add(j4);

  const forearm = new THREE.Mesh(new THREE.CylinderGeometry(16 * MM, 18 * MM, 105 * MM, 20), m.petgNavy);
  forearm.position.y = 52.5 * MM;
  forearm.castShadow = true;
  j4.add(forearm);

  const j4Ring = new THREE.Mesh(new THREE.TorusGeometry(20 * MM, 2.8 * MM, 12, 24), m.brass);
  j4Ring.rotation.x = Math.PI / 2;
  j4Ring.position.y = 52 * MM;
  j4.add(j4Ring);
  jointHandles.push({ name: "J4 Roll", index: 3, mesh: j4Ring });

  // J5 Wrist Pitch (rotates Z)
  const j5 = new THREE.Group();
  j5.position.set(0, 108 * MM, 0);
  j4.add(j5);

  const j5Ring = new THREE.Mesh(new THREE.TorusGeometry(18 * MM, 2.8 * MM, 12, 24), m.brass);
  j5Ring.position.z = 16 * MM;
  j5.add(j5Ring);
  jointHandles.push({ name: "J5 Pitch", index: 4, mesh: j5Ring });

  const wristYoke = new THREE.Mesh(new THREE.BoxGeometry(26 * MM, 32 * MM, 26 * MM), m.petgDark);
  wristYoke.position.y = 14 * MM;
  j5.add(wristYoke);

  // J6 Quick-Change Bayonet (rotates Y)
  const j6 = new THREE.Group();
  j6.position.set(0, 34 * MM, 0);
  j5.add(j6);

  const bayonet = new THREE.Mesh(new THREE.CylinderGeometry(15 * MM, 15 * MM, 14 * MM, 20), m.brass);
  bayonet.position.y = 7 * MM;
  j6.add(bayonet);
  jointHandles.push({ name: "J6 Tool-Roll", index: 5, mesh: bayonet });

  let jawL: THREE.Mesh | null = null;
  let jawR: THREE.Mesh | null = null;
  let vacRing: THREE.Mesh | null = null;

  if (cfg.tool === "gripper") {
    const gBody = new THREE.Mesh(new THREE.BoxGeometry(36 * MM, 18 * MM, 22 * MM), m.petgAccent);
    gBody.position.y = 22 * MM;
    j6.add(gBody);
    jawL = new THREE.Mesh(new THREE.BoxGeometry(7 * MM, 28 * MM, 12 * MM), m.petgDark);
    jawR = new THREE.Mesh(new THREE.BoxGeometry(7 * MM, 28 * MM, 12 * MM), m.petgDark);
    jawL.position.set(-12 * MM, 44 * MM, 0);
    jawR.position.set(12 * MM, 44 * MM, 0);
    j6.add(jawL, jawR);
  } else if (cfg.tool === "suction") {
    const body = new THREE.Mesh(new THREE.CylinderGeometry(10 * MM, 14 * MM, 22 * MM, 18), m.petgAccent);
    body.position.y = 24 * MM;
    j6.add(body);
    const cup = new THREE.Mesh(new THREE.CylinderGeometry(13 * MM, 5 * MM, 12 * MM, 20), m.rubber);
    cup.position.y = 40 * MM;
    j6.add(cup);
    vacRing = new THREE.Mesh(
      new THREE.TorusGeometry(15 * MM, 2.2 * MM, 12, 24),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.0 })
    );
    vacRing.rotation.x = Math.PI / 2;
    vacRing.position.y = 48 * MM;
    j6.add(vacRing);
  } else {
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(9 * MM, 13 * MM, 26 * MM, 18), m.penGreen);
    sleeve.position.y = 26 * MM;
    j6.add(sleeve);
    const pen = new THREE.Mesh(new THREE.CylinderGeometry(5 * MM, 5 * MM, 54 * MM, 16), m.servoBody);
    pen.position.y = 44 * MM;
    j6.add(pen);
    const tip = new THREE.Mesh(new THREE.ConeGeometry(4.5 * MM, 10 * MM, 16), m.petgAccent);
    tip.position.y = 76 * MM;
    j6.add(tip);
  }

  function updateJoints(
    deg: [number, number, number, number, number, number],
    toolActive: boolean,
    gripperOpen: number
  ) {
    const r = (d: number) => (d * Math.PI) / 180;
    j1.rotation.y = r(deg[0]);
    j2.rotation.z = r(deg[1]);
    j3.rotation.z = r(deg[2]);
    j4.rotation.y = r(deg[3]);
    j5.rotation.z = r(deg[4]);
    j6.rotation.y = r(deg[5]);

    if (jawL && jawR) {
      const sp = (6 + gripperOpen * 12) * MM;
      jawL.position.x = -sp;
      jawR.position.x = sp;
    }
    if (vacRing) {
      (vacRing.material as THREE.MeshBasicMaterial).opacity = toolActive ? 0.9 : 0.0;
    }
  }

  updateJoints([15, -24, -68, 0, -25, 0], false, 0.6);

  return { root, jointHandles, updateJoints };
}

// ============================================================================
// 3. MODULAR CONVEYOR REV K2 (Live Belt + Pucks + Active Sensor Triggers!)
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
  step: (dt: number, speedMmPerSec: number) => ConveyorSensorStatus;
}

export function buildConveyorScene(cfg: ConfigState["conveyor"]): ConveyorHandle {
  const m = createMaterials();
  const root = new THREE.Group();
  const lenMm = Number(cfg.length); // 300 | 450 | 600
  const halfL = lenMm / 2;
  const beltY = 74 * MM;

  // 2x 2020 V-Slot Alu Rails + Side PETG Frames
  for (const side of [-1, 1]) {
    const zOff = side * 42 * MM;
    const rail = new THREE.Mesh(new THREE.BoxGeometry(lenMm * MM, 20 * MM, 20 * MM), m.alu);
    rail.position.set(0, 32 * MM, zOff);
    rail.castShadow = true;
    rail.receiveShadow = true;
    root.add(rail);

    const sideFrame = new THREE.Mesh(new THREE.BoxGeometry((lenMm + 16) * MM, 36 * MM, 8 * MM), m.petgDark);
    sideFrame.position.set(0, 62 * MM, side * 34 * MM);
    sideFrame.castShadow = true;
    root.add(sideFrame);

    // Support legs
    for (const lx of [-halfL + 35, halfL - 35]) {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(20 * MM, 26 * MM, 24 * MM), m.petgNavy);
      leg.position.set(lx * MM, 13 * MM, zOff);
      root.add(leg);
    }
  }

  // NEMA 17 Motor + Drive Sprocket + Idler + Encoder Wheel
  const nema = new THREE.Mesh(new THREE.BoxGeometry(42 * MM, 42 * MM, 42 * MM), m.servoBody);
  nema.position.set((-halfL + 22) * MM, 62 * MM, 78 * MM);
  nema.castShadow = true;
  root.add(nema);

  const driveSprocket = new THREE.Mesh(new THREE.CylinderGeometry(18 * MM, 18 * MM, 54 * MM, 12), m.petgAccent);
  driveSprocket.rotation.x = Math.PI / 2;
  driveSprocket.position.set((-halfL + 22) * MM, 62 * MM, 0);
  root.add(driveSprocket);

  const idlerSprocket = new THREE.Mesh(new THREE.CylinderGeometry(18 * MM, 18 * MM, 54 * MM, 12), m.petgAccent);
  idlerSprocket.rotation.x = Math.PI / 2;
  idlerSprocket.position.set((halfL - 22) * MM, 62 * MM, 0);
  root.add(idlerSprocket);

  const encoderWheel = new THREE.Mesh(new THREE.CylinderGeometry(16 * MM, 16 * MM, 4 * MM, 20), m.brass);
  encoderWheel.rotation.x = Math.PI / 2;
  encoderWheel.position.set((halfL - 22) * MM, 62 * MM, -44 * MM);
  root.add(encoderWheel);

  // CONV_09 Control Box (+ optional 24V PLC)
  const box = new THREE.Mesh(new THREE.BoxGeometry(118 * MM, 36 * MM, 74 * MM), m.petgNavy);
  box.position.set(0, 18 * MM, -94 * MM);
  box.castShadow = true;
  root.add(box);
  if (cfg.plc24v) {
    const plc = new THREE.Mesh(new THREE.BoxGeometry(44 * MM, 24 * MM, 22 * MM), m.plcAmber);
    plc.position.set(0, 18 * MM, -142 * MM);
    root.add(plc);
  }

  // Animated Belt Slats
  const numSlats = Math.floor(lenMm / 16);
  const slats: THREE.Mesh[] = [];
  for (let i = 0; i < numSlats; i++) {
    const slat = new THREE.Mesh(new THREE.BoxGeometry(13 * MM, 4 * MM, 52 * MM), m.petgDark);
    slat.receiveShadow = true;
    root.add(slat);
    slats.push(slat);
  }

  // Standard IR Gantry at X = -45 mm
  const irX = -45;
  const gantry = new THREE.Mesh(new THREE.BoxGeometry(16 * MM, 62 * MM, 84 * MM), m.petgNavy);
  gantry.position.set(irX * MM, 92 * MM, 0);
  // Make it look like an arch (hollow center via 2 posts + top bar)
  gantry.visible = false;
  for (const s of [-1, 1]) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(14 * MM, 58 * MM, 8 * MM), m.petgNavy);
    post.position.set(irX * MM, 90 * MM, s * 38 * MM);
    root.add(post);
  }
  const topBar = new THREE.Mesh(new THREE.BoxGeometry(14 * MM, 8 * MM, 84 * MM), m.petgNavy);
  topBar.position.set(irX * MM, 118 * MM, 0);
  root.add(topBar);
  const irBeam = new THREE.Mesh(
    new THREE.CylinderGeometry(1.2 * MM, 1.2 * MM, 72 * MM, 8),
    new THREE.MeshBasicMaterial({ color: 0xef4444, transparent: true, opacity: 0.55 })
  );
  irBeam.rotation.x = Math.PI / 2;
  irBeam.position.set(irX * MM, 88 * MM, 0);
  root.add(irBeam);

  // Optional Sensors mounted physically along the rail!
  let m12Led: THREE.MeshBasicMaterial | null = null;
  let tcsLed: THREE.MeshBasicMaterial | null = null;
  let tofBeam: THREE.Mesh | null = null;
  let usCone: THREE.MeshBasicMaterial | null = null;

  const m12X = 10;
  const tcsX = 52;
  const tofX = 94;
  const usX = -92;

  if (cfg.sensors.inductiveM12) {
    const brk = new THREE.Mesh(new THREE.BoxGeometry(24 * MM, 26 * MM, 36 * MM), m.plcAmber);
    brk.position.set(m12X * MM, 84 * MM, 44 * MM);
    root.add(brk);
    const body = new THREE.Mesh(new THREE.CylinderGeometry(6 * MM, 6 * MM, 44 * MM, 16), m.chrome);
    body.rotation.x = Math.PI / 2;
    body.position.set(m12X * MM, 88 * MM, 34 * MM);
    root.add(body);
    m12Led = new THREE.MeshBasicMaterial({ color: 0x334155 });
    const led = new THREE.Mesh(new THREE.SphereGeometry(4 * MM, 10, 10), m12Led);
    led.position.set(m12X * MM, 96 * MM, 54 * MM);
    root.add(led);
  }

  if (cfg.sensors.colorTcs) {
    const brk = new THREE.Mesh(new THREE.BoxGeometry(24 * MM, 46 * MM, 10 * MM), m.penGreen);
    brk.position.set(tcsX * MM, 96 * MM, -38 * MM);
    root.add(brk);
    const arm = new THREE.Mesh(new THREE.BoxGeometry(24 * MM, 8 * MM, 44 * MM), m.penGreen);
    arm.position.set(tcsX * MM, 118 * MM, -16 * MM);
    root.add(arm);
    const pcb = new THREE.Mesh(new THREE.BoxGeometry(20 * MM, 4 * MM, 20 * MM), m.pcbBlue);
    pcb.position.set(tcsX * MM, 112 * MM, 0);
    root.add(pcb);
    tcsLed = new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.25 });
    const cone = new THREE.Mesh(new THREE.ConeGeometry(16 * MM, 32 * MM, 16), tcsLed);
    cone.position.set(tcsX * MM, 94 * MM, 0);
    root.add(cone);
  }

  if (cfg.sensors.tofVl53) {
    const brk = new THREE.Mesh(new THREE.BoxGeometry(22 * MM, 46 * MM, 10 * MM), m.petgAccent);
    brk.position.set(tofX * MM, 96 * MM, 38 * MM);
    root.add(brk);
    const arm = new THREE.Mesh(new THREE.BoxGeometry(22 * MM, 8 * MM, 42 * MM), m.petgAccent);
    arm.position.set(tofX * MM, 118 * MM, 18 * MM);
    root.add(arm);
    const pcb = new THREE.Mesh(new THREE.BoxGeometry(18 * MM, 4 * MM, 14 * MM), m.pcbPurple);
    pcb.position.set(tofX * MM, 112 * MM, 0);
    root.add(pcb);
    tofBeam = new THREE.Mesh(
      new THREE.CylinderGeometry(1.1 * MM, 1.1 * MM, 36 * MM, 8),
      new THREE.MeshBasicMaterial({ color: 0xf43f5e, transparent: true, opacity: 0.75 })
    );
    tofBeam.position.set(tofX * MM, 94 * MM, 0);
    root.add(tofBeam);
  }

  if (cfg.sensors.ultrasonic) {
    const brk = new THREE.Mesh(new THREE.BoxGeometry(46 * MM, 28 * MM, 12 * MM), m.pcbBlue);
    brk.position.set(usX * MM, 92 * MM, -42 * MM);
    root.add(brk);
    for (const dx of [-13, 13]) {
      const cyl = new THREE.Mesh(new THREE.CylinderGeometry(7.5 * MM, 7.5 * MM, 12 * MM, 16), m.chrome);
      cyl.rotation.x = Math.PI / 2;
      cyl.position.set((usX + dx) * MM, 92 * MM, -32 * MM);
      root.add(cyl);
    }
    usCone = new THREE.MeshBasicMaterial({ color: 0x818cf8, transparent: true, opacity: 0.12 });
    const cone = new THREE.Mesh(new THREE.ConeGeometry(22 * MM, 44 * MM, 16), usCone);
    cone.rotation.x = -Math.PI / 2;
    cone.position.set(usX * MM, 90 * MM, -6 * MM);
    root.add(cone);
  }

  // 3 Traveling Pucks (Red plast, Green METAL-CORE, Blue plast)
  const pucks = [
    { x: -halfL + 40, color: "RØD", hex: 0xef4444, metal: false, mesh: new THREE.Mesh(new THREE.CylinderGeometry(16 * MM, 16 * MM, 18 * MM, 24), m.redPuck) },
    { x: 0, color: "GRØN (METAL)", hex: 0x22c55e, metal: true, mesh: new THREE.Mesh(new THREE.CylinderGeometry(16 * MM, 16 * MM, 18 * MM, 24), m.greenPuck) },
    { x: halfL - 55, color: "BLÅ", hex: 0x3b82f6, metal: false, mesh: new THREE.Mesh(new THREE.CylinderGeometry(16 * MM, 16 * MM, 18 * MM, 24), m.bluePuck) },
  ];
  for (const p of pucks) {
    p.mesh.castShadow = true;
    root.add(p.mesh);
  }

  let beltOffset = 0;
  let pulses = 0;

  function step(dt: number, speedMmPerSec: number): ConveyorSensorStatus {
    const dx = speedMmPerSec * dt;
    beltOffset = (beltOffset + dx + lenMm * 10) % lenMm;
    pulses += Math.abs(dx) * 0.45;

    const rotDelta = (dx / 18.0);
    driveSprocket.rotation.z -= rotDelta;
    idlerSprocket.rotation.z -= rotDelta;
    encoderWheel.rotation.z -= rotDelta;

    // Position slats
    const span = lenMm - 36;
    for (let i = 0; i < slats.length; i++) {
      const pos = ((i * (span / slats.length) + beltOffset) % span) - span / 2;
      slats[i].position.set(pos * MM, beltY, 0);
    }

    // Move pucks & evaluate live sensors
    let irBlocked = false;
    let metalDetected = false;
    let colorDetected = "Ingen";
    let tofHeightMm = 0;
    let ultrasonicDetected = false;

    for (const p of pucks) {
      p.x += dx;
      if (p.x > halfL - 20) p.x = -halfL + 20;
      if (p.x < -halfL + 20) p.x = halfL - 20;
      p.mesh.position.set(p.x * MM, beltY + 11 * MM, 0);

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
        colorDetected.startsWith("RØD") ? 0xef4444 : colorDetected.startsWith("GRØN") ? 0x22c55e : colorDetected.startsWith("BLÅ") ? 0x3b82f6 : 0x38bdf8
      );
    }
    if (tofBeam) {
      const h = tofHeightMm > 0 ? 18 * MM : 36 * MM;
      tofBeam.scale.set(1, h / (36 * MM), 1);
      tofBeam.position.y = (112 - (tofHeightMm > 0 ? 9 : 18)) * MM;
    }
    if (usCone) usCone.opacity = ultrasonicDetected ? 0.55 : 0.12;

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
  return { root, step };
}

// ============================================================================
// 4. IOT SMART HOUSE (Interactive Door, Window, Damper, Fan, Heater, RGB!)
// ============================================================================
export interface HouseState {
  doorOpen: boolean;
  windowOpen: boolean;
  damperOpen: boolean;
  fanPwm: number; // 0..100
  heaterOn: boolean;
  rgbHex: number;
  lightsOn: boolean;
}

export interface HouseHandle {
  root: THREE.Group;
  step: (dt: number, st: HouseState) => void;
}

export function buildHouseScene(): HouseHandle {
  const m = createMaterials();
  const root = new THREE.Group();

  // Base floor + tech basement
  const floor = new THREE.Mesh(new THREE.BoxGeometry(280 * MM, 28 * MM, 200 * MM), m.petgDark);
  floor.position.y = 14 * MM;
  floor.receiveShadow = true;
  root.add(floor);

  // Back & side walls (open cutaway front so you see all 6 rooms!)
  const backWall = new THREE.Mesh(new THREE.BoxGeometry(280 * MM, 130 * MM, 8 * MM), m.petgNavy);
  backWall.position.set(0, 93 * MM, -96 * MM);
  root.add(backWall);

  for (const sx of [-136, 0, 136]) {
    const wall = new THREE.Mesh(new THREE.BoxGeometry(8 * MM, 130 * MM, 196 * MM), m.petgNavy);
    wall.position.set(sx * MM, 93 * MM, 0);
    root.add(wall);
  }

  // Translucent front facade + roof
  const roofL = new THREE.Mesh(new THREE.BoxGeometry(155 * MM, 8 * MM, 210 * MM), m.glass);
  roofL.position.set(-68 * MM, 184 * MM, 0);
  roofL.rotation.z = 0.36;
  const roofR = new THREE.Mesh(new THREE.BoxGeometry(155 * MM, 8 * MM, 210 * MM), m.glass);
  roofR.position.set(68 * MM, 184 * MM, 0);
  roofR.rotation.z = -0.36;
  root.add(roofL, roofR);

  // 1. Hinged Front Door (Servo)
  const doorPivot = new THREE.Group();
  doorPivot.position.set(-90 * MM, 28 * MM, 96 * MM);
  const door = new THREE.Mesh(new THREE.BoxGeometry(44 * MM, 84 * MM, 6 * MM), m.petgAccent);
  door.position.set(22 * MM, 42 * MM, 0);
  doorPivot.add(door);
  root.add(doorPivot);

  // 2. Tilting Living Room Window (Servo)
  const winPivot = new THREE.Group();
  winPivot.position.set(68 * MM, 110 * MM, 96 * MM);
  const win = new THREE.Mesh(new THREE.BoxGeometry(64 * MM, 44 * MM, 5 * MM), m.glass);
  win.position.set(0, -22 * MM, 0);
  winPivot.add(win);
  root.add(winPivot);

  // 3. Roof Damper (Servo)
  const damperPivot = new THREE.Group();
  damperPivot.position.set(0, 212 * MM, 0);
  const damper = new THREE.Mesh(new THREE.BoxGeometry(48 * MM, 6 * MM, 48 * MM), m.plcAmber);
  damperPivot.add(damper);
  root.add(damperPivot);

  // 4. 4010 Axial Fan (Spinning blades)
  const fanGroup = new THREE.Group();
  fanGroup.position.set(-68 * MM, 112 * MM, -88 * MM);
  const fanFrame = new THREE.Mesh(new THREE.BoxGeometry(42 * MM, 42 * MM, 10 * MM), m.servoBody);
  fanGroup.add(fanFrame);
  const blades = new THREE.Group();
  for (let i = 0; i < 5; i++) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(16 * MM, 4 * MM, 4 * MM), m.petgAccent);
    const a = (i * Math.PI * 2) / 5;
    b.position.set(Math.cos(a) * 9 * MM, Math.sin(a) * 9 * MM, 4 * MM);
    b.rotation.z = a;
    blades.add(b);
  }
  fanGroup.add(blades);
  root.add(fanGroup);

  // 5. Ceramic Heater Resistor (Glows orange when ON)
  const heaterMat = new THREE.MeshStandardMaterial({
    color: 0xe2e8f0,
    emissive: 0x000000,
    emissiveIntensity: 0,
    roughness: 0.4,
  });
  const heater = new THREE.Mesh(new THREE.BoxGeometry(44 * MM, 16 * MM, 16 * MM), heaterMat);
  heater.position.set(68 * MM, 38 * MM, -65 * MM);
  root.add(heater);

  // 6. WS2812B RGB Strip + Real PointLight
  const rgbMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
  const rgbStrip = new THREE.Mesh(new THREE.BoxGeometry(240 * MM, 5 * MM, 8 * MM), rgbMat);
  rgbStrip.position.set(0, 148 * MM, -86 * MM);
  root.add(rgbStrip);

  const roomLight = new THREE.PointLight(0x38bdf8, 0.8, 0.5);
  roomLight.position.set(0, 130 * MM, 0);
  root.add(roomLight);

  let doorAng = 0;
  let winAng = 0;
  let dampAng = 0;

  function step(dt: number, st: HouseState) {
    const targetDoor = st.doorOpen ? -Math.PI * 0.55 : 0;
    const targetWin = st.windowOpen ? -Math.PI * 0.35 : 0;
    const targetDamp = st.damperOpen ? Math.PI * 0.42 : 0;

    doorAng += (targetDoor - doorAng) * Math.min(1, dt * 8);
    winAng += (targetWin - winAng) * Math.min(1, dt * 8);
    dampAng += (targetDamp - dampAng) * Math.min(1, dt * 8);

    doorPivot.rotation.y = doorAng;
    winPivot.rotation.x = winAng;
    damperPivot.rotation.z = dampAng;

    blades.rotation.z -= (st.fanPwm / 100) * dt * 22;

    heaterMat.emissive.setHex(st.heaterOn ? 0xff4500 : 0x000000);
    heaterMat.emissiveIntensity = st.heaterOn ? 1.8 : 0;

    rgbMat.color.setHex(st.lightsOn ? st.rgbHex : 0x1e293b);
    roomLight.color.setHex(st.rgbHex);
    roomLight.intensity = st.lightsOn ? 1.4 : 0;
  }

  return { root, step };
}
