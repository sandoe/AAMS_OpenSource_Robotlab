import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/**
 * Procedural COTS hardware for the interactive conveyor (all dimensions in mm, CAD Z-up frame).
 *
 * Conventions
 *  - Screws: object origin = underside of the head (seating plane), `dir` = insertion direction
 *    (shank runs along +dir, head sits on the -dir side).
 *  - Nuts / washers / T-nuts: origin = seating face against the part, `dir` = outward normal
 *    (body extends along +dir).
 *  - Bearings / collars / coupler are centred at the origin with their axis along Y.
 *  - Geometries are cached per kit (shared between instances) and freed by `dispose()`.
 */

export type AxisDir = "+X" | "-X" | "+Y" | "-Y" | "+Z" | "-Z";

const AXIS_VEC: Record<AxisDir, THREE.Vector3> = {
  "+X": new THREE.Vector3(1, 0, 0),
  "-X": new THREE.Vector3(-1, 0, 0),
  "+Y": new THREE.Vector3(0, 1, 0),
  "-Y": new THREE.Vector3(0, -1, 0),
  "+Z": new THREE.Vector3(0, 0, 1),
  "-Z": new THREE.Vector3(0, 0, -1),
};
const Z_AXIS = new THREE.Vector3(0, 0, 1);

function orient(o: THREE.Object3D, dir: AxisDir) {
  o.quaternion.setFromUnitVectors(Z_AXIS, AXIS_VEC[dir]);
}

// ---------------------------------------------------------------------------
// 20x20 mm OpenBuilds-style V-slot profile
// ---------------------------------------------------------------------------

/** Outline of the +Y side, travelling right -> left (CCW overall), as [x, y] pairs. */
const VSLOT_SIDE: [number, number][] = [
  [8.5, 10.0], // end of corner chamfer
  [4.1, 10.0], // outer V mouth
  [3.1, 9.0], // 45° V-chamfer narrows to the 6.2 mm slot opening
  [3.1, 8.2], // neck (1.8 mm lip)
  [5.3, 8.2], // lip underside -> T-cavity (10.6 mm wide)
  [5.3, 7.0],
  [3.4, 4.2], // tapered cavity floor (5.8 mm deep)
  [-3.4, 4.2],
  [-5.3, 7.0],
  [-5.3, 8.2],
  [-3.1, 8.2],
  [-3.1, 9.0],
  [-4.1, 10.0],
  [-8.5, 10.0],
];

/** Extruded 2020 V-slot profile: extruded along X, centred at X = 0, spanning [-L/2, +L/2]. */
export function makeVSlot2020Geometry(lengthMm: number): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  let first = true;
  for (let side = 0; side < 4; side++) {
    const c = Math.cos((side * Math.PI) / 2);
    const s = Math.sin((side * Math.PI) / 2);
    for (const [x, y] of VSLOT_SIDE) {
      const px = Math.round((x * c - y * s) * 1e4) / 1e4;
      const py = Math.round((x * s + y * c) * 1e4) / 1e4;
      if (first) {
        shape.moveTo(px, py);
        first = false;
      } else {
        shape.lineTo(px, py);
      }
    }
  }
  shape.closePath();
  const bore = new THREE.Path();
  bore.absarc(0, 0, 2.5, 0, Math.PI * 2, true);
  shape.holes.push(bore);

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: lengthMm,
    bevelEnabled: false,
    curveSegments: 20,
  });
  geo.translate(0, 0, -lengthMm / 2);
  // profile (x, y) stays (Y, Z); extrusion axis Z -> X.  (x,y,z) -> (z, x, y) is a pure rotation.
  geo.applyMatrix4(
    new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0))
  );
  geo.computeVertexNormals();
  return geo;
}

// ---------------------------------------------------------------------------
// Hardware kit
// ---------------------------------------------------------------------------

export interface HardwareMaterials {
  chrome: THREE.Material;
  servoDark: THREE.Material;
  alu: THREE.Material;
  brass: THREE.Material;
}

export type MetricSize = "M3" | "M4";

const SCREW_DIMS: Record<MetricSize, { d: number; headD: number; headH: number; afHex: number; nutAF: number; nutH: number }> = {
  M3: { d: 3, headD: 5.5, headH: 3, afHex: 2.5, nutAF: 5.5, nutH: 2.4 },
  M4: { d: 4, headD: 7, headH: 4, afHex: 3, nutAF: 7, nutH: 3.2 },
};

/** Lathe about +Y (profile as [radius, y] CCW: outer wall bottom -> top, then back along the inside). */
function lathe(points: [number, number][], segments = 24): THREE.BufferGeometry {
  return new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), segments);
}

/** Convert a geometry built about +Y into one about +Z (y -> z). */
function yToZ(g: THREE.BufferGeometry): THREE.BufferGeometry {
  g.rotateX(Math.PI / 2);
  return g;
}

function strip(g: THREE.BufferGeometry): THREE.BufferGeometry {
  // mergeGeometries needs identical attribute sets / indexing
  const out = g.index ? g.toNonIndexed() : g;
  for (const k of Object.keys(out.attributes)) if (k !== "position" && k !== "normal" && k !== "uv") out.deleteAttribute(k);
  return out;
}

function hexShape(af: number, holeR: number): THREE.Shape {
  const R = af / Math.sqrt(3);
  const s = new THREE.Shape();
  for (let i = 0; i < 6; i++) {
    const a = (i * Math.PI) / 3;
    if (i === 0) s.moveTo(R * Math.cos(a), R * Math.sin(a));
    else s.lineTo(R * Math.cos(a), R * Math.sin(a));
  }
  s.closePath();
  const h = new THREE.Path();
  h.absarc(0, 0, holeR, 0, Math.PI * 2, true);
  s.holes.push(h);
  return s;
}

export function createHardwareKit(m: HardwareMaterials) {
  const geos = new Map<string, THREE.BufferGeometry>();
  const ownedMats: THREE.Material[] = [];
  const cached = (key: string, make: () => THREE.BufferGeometry): THREE.BufferGeometry => {
    let g = geos.get(key);
    if (!g) {
      g = make();
      geos.set(key, g);
    }
    return g;
  };
  const mesh = (g: THREE.BufferGeometry, mat: THREE.Material) => {
    const mm = new THREE.Mesh(g, mat);
    mm.castShadow = true;
    return mm;
  };
  const fastener = <T extends THREE.Object3D>(o: T): T => {
    o.userData.isFastener = true;
    o.traverse((c) => (c.userData.isFastener = true));
    return o;
  };

  // ---- ISO 4762 socket head cap screw ---------------------------------------------------
  function makeSHCS(size: MetricSize, lengthMm: number, dir: AxisDir): THREE.Group {
    const dm = SCREW_DIMS[size];
    const k = dm.headH;
    const depth = k * 0.55;
    const metal = cached(`shcs-${size}-${lengthMm}`, () => {
      const rh = dm.headD / 2;
      const rs = (dm.afHex / Math.sqrt(3)) * 1.04; // socket recess radius
      // head occupies y in [-k, 0] (CCW profile: top face -> chamfer -> side -> underside), later y -> z
      const head = yToZ(
        lathe([
          [0.001, -(k - depth)],
          [rs, -(k - depth)],
          [rs, -k],
          [rh - 0.4, -k],
          [rh, -(k - 0.4)],
          [rh, 0],
          [dm.d / 2, 0],
        ])
      );
      const shank = yToZ(new THREE.CylinderGeometry(dm.d / 2, dm.d / 2, lengthMm, 14, 1).translate(0, lengthMm / 2, 0));
      return mergeGeometries([strip(head), strip(shank)], false)!;
    });
    const socket = cached(`shcs-socket-${size}`, () => {
      const rs = dm.afHex / Math.sqrt(3);
      const h = depth - 0.15;
      // dark hex key bottom: sits in the recess, top 0.15 mm below the head top face
      return yToZ(new THREE.CylinderGeometry(rs, rs, h, 6).translate(0, -k + 0.15 + h / 2, 0));
    });
    const g = new THREE.Group();
    g.add(mesh(metal, m.chrome), mesh(socket, m.servoDark));
    orient(g, dir);
    g.name = `SHCS_${size}x${lengthMm}`;
    return fastener(g);
  }

  // ---- ISO 4026/DIN 916 M3 cup-point grub screw (hex socket) ------------------------------
  // origin = outer (drive) end face, shank runs along +dir (inwards). Used for the radial sprocket set screws.
  function makeGrubM3(lengthMm: number, dir: AxisDir): THREE.Group {
    const body = cached(`grub-m3-${lengthMm}`, () => {
      const g = yToZ(new THREE.CylinderGeometry(1.5, 1.5, lengthMm, 12, 1).translate(0, lengthMm / 2, 0));
      return g;
    });
    const socket = cached("grub-m3-socket", () => yToZ(new THREE.CylinderGeometry(0.95, 0.95, 0.2, 6).translate(0, 0.1 - 0.05, 0)));
    const g = new THREE.Group();
    g.add(mesh(body, m.chrome), mesh(socket, m.servoDark));
    orient(g, dir);
    g.name = `Grub_M3x${lengthMm}`;
    return fastener(g);
  }

  // ---- Series-20 M4 T-nut (sliding, stepped) --------------------------------------------
  function makeTNutM4(outward: AxisDir): THREE.Group {
    const body = cached("tnut-m4", () => {
      // trapezoid cross-section (u = across slot, v = outward), extruded along rail axis X (10 mm)
      const sh = new THREE.Shape();
      sh.moveTo(-5.0, -1.9);
      sh.lineTo(5.0, -1.9);
      sh.lineTo(5.0, -3.0);
      sh.lineTo(3.9, -4.8);
      sh.lineTo(-3.9, -4.8);
      sh.lineTo(-5.0, -3.0);
      sh.closePath();
      const plate = new THREE.ExtrudeGeometry(sh, { depth: 10, bevelEnabled: false });
      plate.translate(0, 0, -5);
      plate.applyMatrix4(
        new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0))
      );
      const boss = new THREE.BoxGeometry(8, 5.6, 1.5).translate(0, 0, -1.15); // hammer neck inside 6.2 mm mouth
      return mergeGeometries([strip(plate), strip(boss)], false)!;
    });
    const hole = cached("tnut-m4-hole", () => yToZ(new THREE.CylinderGeometry(1.7, 1.7, 0.2, 14).translate(0, -0.45, 0)));
    const g = new THREE.Group();
    g.add(mesh(body, m.brass), mesh(hole, m.servoDark));
    orient(g, outward);
    g.name = "TNut_M4";
    return fastener(g);
  }

  // ---- ISO 4032 hex nut ---------------------------------------------------------------
  function makeHexNut(size: MetricSize, outward: AxisDir): THREE.Group {
    const dm = SCREW_DIMS[size];
    const geo = cached(`nut-${size}`, () => {
      const g = new THREE.ExtrudeGeometry(hexShape(dm.nutAF, dm.d / 2), { depth: dm.nutH, bevelEnabled: false, curveSegments: 12 });
      return g;
    });
    const g = new THREE.Group();
    g.add(mesh(geo, m.chrome));
    orient(g, outward);
    g.name = `HexNut_${size}`;
    return fastener(g);
  }

  // ---- Washer / shim --------------------------------------------------------------------
  function makeWasher(idMm: number, odMm: number, thickMm: number, outward: AxisDir): THREE.Group {
    const geo = cached(`washer-${idMm}-${odMm}-${thickMm}`, () => {
      const s = new THREE.Shape();
      s.absarc(0, 0, odMm / 2, 0, Math.PI * 2, false);
      const h = new THREE.Path();
      h.absarc(0, 0, idMm / 2, 0, Math.PI * 2, true);
      s.holes.push(h);
      return new THREE.ExtrudeGeometry(s, { depth: thickMm, bevelEnabled: false, curveSegments: 24 });
    });
    const g = new THREE.Group();
    g.add(mesh(geo, m.chrome));
    orient(g, outward);
    g.name = `Washer_${idMm}x${odMm}x${thickMm}`;
    return fastener(g);
  }

  // ---- 608ZZ bearing (axis = Y, centred) -----------------------------------------------
  function makeBearing608ZZ(): THREE.Group {
    const races = cached("b608-races", () => {
      const outer = lathe(
        [
          [10.7, -3.5],
          [11, -3.2],
          [11, 3.2],
          [10.7, 3.5],
          [9.7, 3.5],
          [9.7, -3.5],
          [10.7, -3.5],
        ],
        40
      );
      const inner = lathe(
        [
          [5.7, -3.5],
          [6, -3.2],
          [6, 3.2],
          [5.7, 3.5],
          [4.3, 3.5],
          [4, 3.2],
          [4, -3.2],
          [4.3, -3.5],
          [5.7, -3.5],
        ],
        32
      );
      return mergeGeometries([strip(outer), strip(inner)], false)!;
    });
    const shields = cached("b608-shields", () => {
      const mk = (y0: number, y1: number) =>
        strip(
          lathe(
            [
              [6.0, y0],
              [9.7, y0],
              [9.7, y1],
              [6.0, y1],
              [6.0, y0],
            ],
            32
          )
        );
      // recessed 0.4 mm below each race face (faces at y = +-3.5)
      return mergeGeometries([mk(-3.1, -2.6), mk(2.6, 3.1)], false)!;
    });
    const g = new THREE.Group();
    g.add(mesh(races, m.chrome), mesh(shields, m.alu));
    g.name = "Bearing_608ZZ";
    return g;
  }

  // ---- DIN 705 A8 stop collar (axis = Y, set screw on +Z) -------------------------------
  function makeStopCollar(): THREE.Group {
    const ring = cached("collar-a8", () =>
      lathe(
        [
          [7.6, -4],
          [8, -3.6],
          [8, 3.6],
          [7.6, 4],
          [4.0, 4],
          [4.0, -4],
          [7.6, -4],
        ],
        32
      )
    );
    const nub = cached("collar-a8-nub", () => new THREE.CylinderGeometry(2.4, 2.4, 2.2, 12).rotateX(Math.PI / 2).translate(0, 0, 8.6));
    const sock = cached("collar-a8-sock", () => new THREE.CylinderGeometry(1.2, 1.2, 0.2, 6).rotateX(Math.PI / 2).translate(0, 0, 9.7));
    const g = new THREE.Group();
    g.add(mesh(ring, m.alu), mesh(nub, m.chrome), mesh(sock, m.servoDark));
    g.name = "StopCollar_DIN705_A8";
    return g;
  }

  // ---- 5x8 mm flexible aluminium coupler Ø19x25 (axis = Y, Ø5 bore at -Y, Ø8 at +Y) -------
  function makeCoupler5x8(): THREE.Group {
    const body = cached("coupler-body", () =>
      lathe(
        [
          [9.0, -12.5],
          [9.5, -12.0],
          [9.5, -7.3],
          [9.1, -7.0],
          [9.1, -6.2],
          [9.5, -5.9],
          [9.5, 5.9],
          [9.1, 6.2],
          [9.1, 7.0],
          [9.5, 7.3],
          [9.5, 12.0],
          [9.0, 12.5],
          [4.05, 12.5],
          [4.05, 0],
          [2.5, 0],
          [2.5, -12.5],
          [9.0, -12.5],
        ],
        40
      )
    );
    const helix = cached("coupler-helix", () => {
      const pts: THREE.Vector3[] = [];
      const turns = 2.5;
      const n = 60;
      for (let i = 0; i <= n; i++) {
        const t = i / n;
        const a = t * turns * Math.PI * 2;
        pts.push(new THREE.Vector3(9.55 * Math.cos(a), -5.4 + t * 10.8, 9.55 * Math.sin(a)));
      }
      return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 120, 0.4, 6, false);
    });
    const screw = cached("coupler-grub", () => new THREE.CylinderGeometry(1.7, 1.7, 1.4, 10).rotateX(Math.PI / 2).translate(0, 0, 9.5));
    const g = new THREE.Group();
    g.add(mesh(body, m.alu), mesh(helix, m.servoDark));
    for (const y of [-9.4, 9.4]) {
      for (const a of [0, Math.PI / 2]) {
        // 4 radial clamp / grub screws (2 per clamp end, 90° apart); heads 0.7 mm proud of the Ø19 body
        const sc = mesh(screw, m.servoDark);
        sc.position.set(0, y, 0);
        sc.rotation.y = a;
        g.add(sc);
      }
    }
    g.name = "Coupler_5x8";
    return g;
  }

  /** Shared edge material for the V-slot line work. */
  function makeEdgeMaterial(): THREE.LineBasicMaterial {
    const mat = new THREE.LineBasicMaterial({ color: 0x0b1220, transparent: true, opacity: 0.4 });
    ownedMats.push(mat);
    return mat;
  }

  function dispose() {
    for (const g of geos.values()) g.dispose();
    geos.clear();
    for (const mm of ownedMats) mm.dispose();
    ownedMats.length = 0;
  }

  return {
    makeSHCS,
    makeGrubM3,
    makeTNutM4,
    makeHexNut,
    makeWasher,
    makeBearing608ZZ,
    makeStopCollar,
    makeCoupler5x8,
    makeEdgeMaterial,
    dispose,
  };
}

export type HardwareKit = ReturnType<typeof createHardwareKit>;
