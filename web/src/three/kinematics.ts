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
    // Clamp to physical bicep swing limits [-35°, +82°]
    const minRad = (-35 * Math.PI) / 180;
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
export const SCARA_MIN_REACH = 45.0;
export const SCARA_MAX_REACH = SCARA_L1 + SCARA_L2; // 280.0 mm
export const SCARA_Z_TCP_MIN = 15.0;
export const SCARA_Z_TCP_MAX = 175.0;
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
