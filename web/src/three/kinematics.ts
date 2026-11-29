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
