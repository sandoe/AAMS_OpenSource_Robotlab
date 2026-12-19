// Exact Clavel Delta Inverse Kinematics matching AAMS Pakke 3 (delta_params.yaml)
// Units: mm (converted to meters * 0.001 in Three.js)

export const DELTA_R_BASE = 75.0;
export const DELTA_R_EFF = 32.0;
export const DELTA_L_BICEP = 90.0;
export const DELTA_L_FOREARM = 225.0; // Extended 193 mm rod + 2x16 mm POS3 -> reaches floor pucks (Z_tcp=6 mm) AND conveyor!
export const DELTA_Z_TOP = 350.0;
export const DELTA_D_YOKE = 36.0;
export const DELTA_ARM_ANGLES_DEG = [0, 120, 240] as const;
export const DELTA_PILLAR_ANGLES_DEG = [60, 180, 300] as const;

export interface DeltaIKResult {
  valid: boolean;
  thetasRad: [number, number, number];
  elbows: [number, number, number][]; // [x, y, z] in robot mm (Z up)
  wrists: [number, number, number][];
}

/**
 * Solve Clavel Delta inverse kinematics for effector center (x, y, z) in robot mm (Z up, floor = 0).
 * Arm i is at angle phi_i in {0°, 120°, 240°}.
 * Positive theta_i pitches the bicep DOWNWARD from horizontal (same convention as firmware).
 */
export function solveDeltaIK(x: number, y: number, z: number): DeltaIKResult {
  const zRel = z - DELTA_Z_TOP; // negative (below top plate)
  const thetasRad: [number, number, number] = [0, 0, 0];
  const elbows: [number, number, number][] = [];
  const wrists: [number, number, number][] = [];

  for (let i = 0; i < 3; i++) {
    const phi = (DELTA_ARM_ANGLES_DEG[i] * Math.PI) / 180;
    const c = Math.cos(phi);
    const s = Math.sin(phi);

    // Transform effector position into arm-i local frame (u = radial outward, v = tangential)
    const uEff = x * c + y * s;
    const vEff = -x * s + y * c;

    // Wrist yoke center in arm-i local frame relative to shoulder joint at (R_BASE, 0, 0)
    const du = uEff + DELTA_R_EFF - DELTA_R_BASE;
    const dv = vEff;
    const dz = zRel;

    // Effective forearm projection length in the (u, z) plane
    const lForeSq = DELTA_L_FOREARM * DELTA_L_FOREARM - dv * dv;
    if (lForeSq <= 100) {
      return { valid: false, thetasRad, elbows, wrists };
    }

    // Elbow in local frame: (L_BICEP * cos(th), 0, -L_BICEP * sin(th))
    // Distance squared to (du, dz):
    // (du - L*cos)^2 + (dz + L*sin)^2 = lForeSq
    // => du*cos - dz*sin = (du^2 + dz^2 + L^2 - lForeSq) / (2*L)
    const rhs = (du * du + dz * dz + DELTA_L_BICEP * DELTA_L_BICEP - lForeSq) / (2 * DELTA_L_BICEP);
    const R = Math.hypot(du, -dz);
    if (R < 1e-6 || Math.abs(rhs / R) > 1.0) {
      return { valid: false, thetasRad, elbows, wrists };
    }

    const alpha = Math.atan2(-dz, du);
    const delta = Math.acos(Math.max(-1, Math.min(1, rhs / R)));
    // Choose the outward-elbow branch (theta = alpha - delta)
    let theta = alpha - delta;
    // Clamp to firmware-certified bicep swing limits [-5°, +82°]
    const minRad = (-5 * Math.PI) / 180;
    const maxRad = (82 * Math.PI) / 180;
    if (theta < minRad || theta > maxRad) {
      // Try alternate branch just in case
      const alt = alpha + delta;
      if (alt >= minRad && alt <= maxRad) {
        theta = alt;
      } else {
        return { valid: false, thetasRad, elbows, wrists };
      }
    }

    thetasRad[i] = theta;
    const eu = DELTA_R_BASE + DELTA_L_BICEP * Math.cos(theta);
    const ez = DELTA_Z_TOP - DELTA_L_BICEP * Math.sin(theta);
    elbows.push([eu * c, eu * s, ez]);

    const wu = uEff + DELTA_R_EFF;
    const wv = vEff;
    wrists.push([wu * c - wv * s, wu * s + wv * c, z]);
  }

  return { valid: true, thetasRad, elbows, wrists };
}

// ============================================================================
// Exact Analytical 2-Link SCARA RRPR Inverse Kinematics (AAMS Pakke 5)
// ============================================================================
export const SCARA_L1 = 150.0;
export const SCARA_L2 = 130.0;
export const SCARA_J1_X = 62.0;
export const SCARA_MIN_REACH = 108.7; // Matches J2 limit -135..+30 deg (direct-drive coaxial J1/J2/J4)
export const SCARA_MAX_REACH = SCARA_L1 + SCARA_L2; // 280.0 mm
export const SCARA_Z_TCP_MIN = 32.0; // zCarriage = 72.0 mm (clears Ø19x25 mm 5x8 coupler)
export const SCARA_Z_TCP_MAX = 150.0; // zCarriage = 190.0 mm (clears SCARA_02 TopCap, 118 mm stroke)
export const SCARA_Z_CARRIAGE_OFFSET = 40.0; // zCarriage = zTcp + 40 -> [55, 215] mm

export interface ScaraIKResult {
  valid: boolean;
  theta1Rad: number;
  theta2Rad: number;
  theta4Rad: number;
  zCarriageMm: number;
  elbow: [number, number, number];
  wrist: [number, number, number];
}

/**
 * Analytical 2-link RRPR SCARA inverse kinematics in robot mm (Z up, floor = 0).
 * J1 shoulder pivot sits at (SCARA_J1_X, 0).
 * elbowRight=true selects the right-handed elbow branch (theta2 <= 0).
 */
export function solveScaraIK(
  x: number,
  y: number,
  zTcp: number,
  phiDeg: number,
  elbowRight: boolean
): ScaraIKResult {
  const fail: ScaraIKResult = {
    valid: false,
    theta1Rad: 0,
    theta2Rad: 0,
    theta4Rad: 0,
    zCarriageMm: SCARA_Z_TCP_MIN + SCARA_Z_CARRIAGE_OFFSET,
    elbow: [SCARA_J1_X + SCARA_L1, 0, 109],
    wrist: [x, y, zTcp],
  };

  if (zTcp < SCARA_Z_TCP_MIN - 0.01 || zTcp > SCARA_Z_TCP_MAX + 0.01) {
    return fail;
  }

  const dx = x - SCARA_J1_X;
  const dy = y;
  const rSq = dx * dx + dy * dy;
  const r = Math.sqrt(rSq);
  if (r < SCARA_MIN_REACH || r > SCARA_MAX_REACH - 0.01) {
    return fail;
  }

  const cosT2 = (rSq - SCARA_L1 * SCARA_L1 - SCARA_L2 * SCARA_L2) / (2 * SCARA_L1 * SCARA_L2);
  if (cosT2 < -1.0 || cosT2 > 1.0) {
    return fail;
  }

  const sinMag = Math.sqrt(Math.max(0, 1 - cosT2 * cosT2));
  const sign = elbowRight ? -1 : 1;
  const theta2Rad = Math.atan2(sign * sinMag, cosT2);

  const k1 = SCARA_L1 + SCARA_L2 * Math.cos(theta2Rad);
  const k2 = SCARA_L2 * Math.sin(theta2Rad);
  const theta1Rad = Math.atan2(dy, dx) - Math.atan2(k2, k1);

  const j1Lim = (125 * Math.PI) / 180;
  const j2Lim = (135 * Math.PI) / 180;
  if (Math.abs(theta1Rad) > j1Lim || Math.abs(theta2Rad) > j2Lim) {
    return fail;
  }

  // Normalize J4 wrist roll into [-PI, PI]
  let theta4Rad = (phiDeg * Math.PI) / 180 - theta1Rad - theta2Rad;
  while (theta4Rad > Math.PI) theta4Rad -= 2 * Math.PI;
  while (theta4Rad < -Math.PI) theta4Rad += 2 * Math.PI;

  const zCarriageMm = zTcp + SCARA_Z_CARRIAGE_OFFSET;
  const elbow: [number, number, number] = [
    SCARA_J1_X + SCARA_L1 * Math.cos(theta1Rad),
    SCARA_L1 * Math.sin(theta1Rad),
    zCarriageMm + 54,
  ];
  const wrist: [number, number, number] = [x, y, zTcp];

  return {
    valid: true,
    theta1Rad,
    theta2Rad,
    theta4Rad,
    zCarriageMm,
    elbow,
    wrist,
  };
}

// ============================================================================
// Exact Analytical 3-DOF Hexapod Leg IK & Gait Generator (AAMS Pakke 6)
// ============================================================================
export const HEXAPOD_LEG_ANGLES_DEG = [45, 0, -45, 135, 180, -135] as const;

export type HexapodGait = "tripod" | "wave" | "ripple";

export interface HexapodLegIKResult {
  valid: boolean;
  /** Coxa yaw angle around +Z (rad) */
  coxaRad: number;
  /** Femur pitch angle UP from horizontal (rad); apply as rotation.y = -femurRad in Z-up frame */
  femurRad: number;
  /** Tibia relative rotation around +Y from perpendicular-down rest pose (rad); apply as rotation.y = tibiaRad */
  tibiaRad: number;
}

/**
 * Analytical 3-DOF Hexapod leg IK in leg-local frame (origin at coxa pivot, +X outward, +Z up).
 * Matches HEX_MINI / HEX_HEAVY OpenCASCADE STL conventions:
 *  - Coxa pivots around +Z at (0,0,0), femur pivot at (+lCoxa, 0, 0)
 *  - Femur extends along +X to (+lFemur, 0, 0)
 *  - Tibia hangs along -Z to (0, 0, -lTibia) at tibiaRad = 0
 */
export function solveHexapodLegIK(
  x: number,
  y: number,
  z: number,
  lCoxa: number,
  lFemur: number,
  lTibia: number
): HexapodLegIKResult {
  const coxaRad = Math.atan2(y, x);
  const rHoriz = Math.hypot(x, y);
  const u = rHoriz - lCoxa;
  const v = z;

  const minReach = Math.abs(lFemur - lTibia) + 2.0;
  const maxReach = lFemur + lTibia - 1.5;
  let d = Math.hypot(u, v);
  let valid = true;

  let uUse = u;
  let vUse = v;
  if (d > maxReach) {
    const s = maxReach / d;
    uUse *= s;
    vUse *= s;
    d = maxReach;
    valid = false;
  } else if (d < minReach) {
    const s = d > 1e-4 ? minReach / d : 1;
    uUse *= s;
    vUse *= s;
    d = minReach;
    valid = false;
  }

  const cosA = Math.max(
    -1,
    Math.min(1, (lFemur * lFemur + d * d - lTibia * lTibia) / (2 * lFemur * d))
  );
  const cosB = Math.max(
    -1,
    Math.min(1, (lFemur * lFemur + lTibia * lTibia - d * d) / (2 * lFemur * lTibia))
  );

  // Elbow-up spider stance: femur pitches upward above hip-to-foot chord
  const femurRad = Math.atan2(vUse, uUse) + Math.acos(cosA);
  // Tibia hangs at -Z (90° below femur) when tibiaRad = 0
  const tibiaRad = Math.PI / 2 - Math.acos(cosB);

  return { valid, coxaRad, femurRad, tibiaRad };
}

/**
 * Compute smooth foot stride offset (dxForward, dzLift) for leg 0..5 at normalized cycle phase [0, 1).
 * Supports Tripod (3+3, 50% duty), Wave (1 leg at a time, 83% duty), and Ripple (2 legs, 67% duty).
 */
export function computeHexapodGaitOffset(
  legIdx: number,
  cyclePhase: number,
  gait: HexapodGait,
  strideLenMm: number,
  liftHeightMm: number
): { dx: number; dz: number; inSwing: boolean } {
  // Leg order: 0=FR(45°), 1=MR(0°), 2=RR(-45°), 3=FL(135°), 4=ML(180°), 5=RL(-135°)
  let phaseOffset = 0;
  let swingFraction = 0.5;

  if (gait === "tripod") {
    // Group A: FR(0), RR(2), ML(4); Group B: FL(3), MR(1), RL(5)
    phaseOffset = legIdx === 0 || legIdx === 2 || legIdx === 4 ? 0.0 : 0.5;
    swingFraction = 0.48;
  } else if (gait === "wave") {
    // 6-beat sequential wave: one leg lifts at a time (maximum stability)
    const order = [0, 4, 2, 3, 1, 5];
    phaseOffset = (order.indexOf(legIdx) / 6) % 1;
    swingFraction = 1 / 6;
  } else {
    // Ripple gait: 3 overlapping pairs (2 legs in swing at once)
    const offsets = [0.0, 0.333, 0.667, 0.5, 0.833, 0.167];
    phaseOffset = offsets[legIdx] ?? 0;
    swingFraction = 0.333;
  }

  const p = (((cyclePhase + phaseOffset) % 1) + 1) % 1;
  if (p < swingFraction) {
    // Swing phase: foot lifts in smooth sinusoidal arc from -stride/2 to +stride/2
    const u = p / swingFraction; // 0..1
    const smoothU = u - Math.sin(2 * Math.PI * u) / (2 * Math.PI);
    const dx = (-0.5 + smoothU) * strideLenMm;
    const dz = Math.sin(Math.PI * u) * liftHeightMm;
    return { dx, dz, inSwing: true };
  } else {
    // Stance phase: foot planted on ground, sweeps linearly backward from +stride/2 to -stride/2
    const u = (p - swingFraction) / (1 - swingFraction); // 0..1
    const dx = (0.5 - u) * strideLenMm;
    return { dx, dz: 0, inSwing: false };
  }
}

// ============================================================================
// Exact Closed-Form 6-DOF Stewart Platform IK (AAMS Pakke 7: 6-UPS & 6-RUS)
// ============================================================================
export const STEWART_R_BASE = 92.0;
export const STEWART_R_PLAT = 72.0;
export const STEWART_H_NEUTRAL = 202.0; // Base pivot Z=34 + z_home 155 + plat offset 13 (top underside = 202.0 mm)
export const STEWART_BASE_ANGLES_DEG = [-11, 11, 109, 131, 229, 251] as const;
export const STEWART_PLAT_ANGLES_DEG = [46, 74, 166, 194, 286, 314] as const;
export const STEWART_PAIRING = [5, 0, 1, 2, 3, 4] as const; // B0->P5, B1->P0, B2->P1, B3->P2, B4->P3, B5->P4
export const STEWART_Z_BASE_JOINT = 34.0; // STEW_01 pocket Z=21 + STEW_07 clevis cross-pin Z=13
export const STEWART_Z_PLAT_JOINT_OFFSET = -13.0; // Underside STEW_07 clevis pin 13 mm below STEW_02 bottom face
export const STEWART_RUS_CRANK_LEN = 30.0;
export const STEWART_RUS_ROD_LEN = 148.0;
export const STEWART_UPS_MIN_LEN = 130.0;
export const STEWART_UPS_MAX_LEN = 195.0;

export interface StewartIKResult {
  valid: boolean;
  /** Platform bottom-face center in robot mm (Z up) */
  platPos: [number, number, number];
  /** 3x3 row-major rotation matrix R = Rz(yaw) * Ry(pitch) * Rx(roll) */
  rotMat: [
    number, number, number,
    number, number, number,
    number, number, number
  ];
  /** 6 base joint anchors in robot mm */
  baseAnchors: [number, number, number][];
  /** 6 transformed platform joint anchors in robot mm (paired with baseAnchors[i]) */
  platAnchors: [number, number, number][];
  /** 6 prismatic leg lengths (mm) between baseAnchors[i] and platAnchors[i] */
  legLengths: [number, number, number, number, number, number];
  /** 6-RUS servo crank angles (rad) from horizontal */
  rusCrankAnglesRad: [number, number, number, number, number, number];
  /** 6-RUS crank tip positions in robot mm */
  rusCrankTips: [number, number, number][];
}

/**
 * Exact closed-form 6-DOF Stewart Platform inverse kinematics.
 * Pose (x, y, z) in mm relative to neutral (0, 0, STEWART_H_NEUTRAL),
 * angles (rollDeg, pitchDeg, yawDeg) in degrees (ZYX Euler).
 */
export function solveStewartIK(
  x: number,
  y: number,
  z: number,
  rollDeg: number,
  pitchDeg: number,
  yawDeg: number,
  hNeutralOverride?: number
): StewartIKResult {
  const hNeutral = hNeutralOverride ?? STEWART_H_NEUTRAL;
  const deg2rad = Math.PI / 180;
  const rx = rollDeg * deg2rad;
  const ry = pitchDeg * deg2rad;
  const rz = yawDeg * deg2rad;

  const cx = Math.cos(rx), sx = Math.sin(rx);
  const cy = Math.cos(ry), sy = Math.sin(ry);
  const cz = Math.cos(rz), sz = Math.sin(rz);

  // R = Rz(yaw) * Ry(pitch) * Rx(roll)
  const r00 = cz * cy;
  const r01 = cz * sy * sx - sz * cx;
  const r02 = cz * sy * cx + sz * sx;
  const r10 = sz * cy;
  const r11 = sz * sy * sx + cz * cx;
  const r12 = sz * sy * cx - cz * sx;
  const r20 = -sy;
  const r21 = cy * sx;
  const r22 = cy * cx;

  const px0 = x;
  const py0 = y;
  const pz0 = hNeutral + z;

  const baseAnchors: [number, number, number][] = [];
  const platAnchors: [number, number, number][] = [];
  const legLengths: [number, number, number, number, number, number] = [0, 0, 0, 0, 0, 0];
  const rusCrankAnglesRad: [number, number, number, number, number, number] = [0, 0, 0, 0, 0, 0];
  const rusCrankTips: [number, number, number][] = [];

  let valid = true;

  for (let i = 0; i < 6; i++) {
    const bRad = STEWART_BASE_ANGLES_DEG[i] * deg2rad;
    const bx = STEWART_R_BASE * Math.cos(bRad);
    const by = STEWART_R_BASE * Math.sin(bRad);
    const bz = STEWART_Z_BASE_JOINT;
    baseAnchors.push([bx, by, bz]);

    const pIdx = STEWART_PAIRING[i];
    const pRad = STEWART_PLAT_ANGLES_DEG[pIdx] * deg2rad;
    const plx = STEWART_R_PLAT * Math.cos(pRad);
    const ply = STEWART_R_PLAT * Math.sin(pRad);
    const plz = STEWART_Z_PLAT_JOINT_OFFSET;

    // World platform anchor: P_w = T + R * p_local
    const pwx = px0 + r00 * plx + r01 * ply + r02 * plz;
    const pwy = py0 + r10 * plx + r11 * ply + r12 * plz;
    const pwz = pz0 + r20 * plx + r21 * ply + r22 * plz;
    platAnchors.push([pwx, pwy, pwz]);

    const lx = pwx - bx;
    const ly = pwy - by;
    const lz = pwz - bz;
    const len = Math.hypot(lx, ly, lz);
    legLengths[i] = len;

    if (len < STEWART_UPS_MIN_LEN || len > STEWART_UPS_MAX_LEN) {
      valid = false;
    }

    // 6-RUS exact crank angle: servo arm swings in vertical tangential plane at angle beta_i
    // Mirrored pairs alternate crank outward direction: even i (-1), odd i (+1)
    const dirSign = i % 2 === 0 ? -1 : 1;
    const tx = -Math.sin(bRad) * dirSign;
    const ty = Math.cos(bRad) * dirSign;

    // Crank tip C(a) = B + L_c * (cos(a)*t + sin(a)*z_hat)
    // |P_w - C(a)|^2 = L_r^2
    // => 2 * L_c * ((L·t)*cos(a) + L_z*sin(a)) = |L|^2 + L_c^2 - L_r^2
    const lDotT = lx * tx + ly * ty;
    const e = 2 * STEWART_RUS_CRANK_LEN * lz;
    const f = 2 * STEWART_RUS_CRANK_LEN * lDotT;
    const g = len * len + STEWART_RUS_CRANK_LEN * STEWART_RUS_CRANK_LEN - STEWART_RUS_ROD_LEN * STEWART_RUS_ROD_LEN;
    const amp = Math.hypot(e, f);

    let alpha = 0;
    if (amp > 1e-5) {
      const ratio = g / amp;
      if (Math.abs(ratio) <= 1.0) {
        alpha = Math.asin(ratio) - Math.atan2(f, e);
      } else {
        alpha = Math.asin(Math.max(-1, Math.min(1, ratio))) - Math.atan2(f, e);
        valid = false;
      }
    }
    // Clamp to physical servo swing [-75°, +75°]
    const lim = 75 * deg2rad;
    if (alpha < -lim || alpha > lim) {
      alpha = Math.max(-lim, Math.min(lim, alpha));
      valid = false;
    }
    rusCrankAnglesRad[i] = alpha;

    const cwx = bx + STEWART_RUS_CRANK_LEN * Math.cos(alpha) * tx;
    const cwy = by + STEWART_RUS_CRANK_LEN * Math.cos(alpha) * ty;
    const cwz = bz + STEWART_RUS_CRANK_LEN * Math.sin(alpha);
    rusCrankTips.push([cwx, cwy, cwz]);
  }

  return {
    valid,
    platPos: [px0, py0, pz0],
    rotMat: [r00, r01, r02, r10, r11, r12, r20, r21, r22],
    baseAnchors,
    platAnchors,
    legLengths,
    rusCrankAnglesRad,
    rusCrankTips,
  };
}
