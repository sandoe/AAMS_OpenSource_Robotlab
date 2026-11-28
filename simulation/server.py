#!/usr/bin/env python3
"""
AAMS Open-Source Robotlab — Real-time MuJoCo + FastAPI + WebSocket Simulator Server
Kører 60 Hz kinematik, fysik og 3D-kollisionsdetektion (selvkollision, bordkollision,
krydskollision) for 6-DOF, Delta og Conveyor i én samlet Docker-container.
"""

from __future__ import annotations
import asyncio
import json
import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import mujoco
import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from stl_mechanics import CONV_STL_DIR, DELTA_STL_DIR, DOF6_STL_DIR, ExactSTLCollisionEngine

from cell_model import (
    CONV_DECK_Z,
    CONV_M12_X,
    CONV_TCS_X,
    CONV_X_END,
    CONV_X_START,
    DELTA_POS,
    DELTA_THETA_MAX,
    DELTA_THETA_MIN,
    DOF6_LIMITS,
    L_BICEP_MM,
    R_BASE_MM,
    R_EFF_MM,
    Z_TOP_MM,
    build_mjcf_xml,
    forward_kinematics_delta,
    solve_delta_ik_deg,
)


@dataclass
class Puck:
    id: int
    color: str  # "red", "green", "blue", "metal"
    x: float    # meter i verdenskoordinater
    y: float
    z: float
    metal: bool
    attached_to: Optional[str] = None  # None, "delta", "dof6"


class RobotLabSimEngine:
    def __init__(self) -> None:
        self.xml = build_mjcf_xml()
        self.model = mujoco.MjModel.from_xml_string(self.xml)
        self.data = mujoco.MjData(self.model)
        self.lock = threading.Lock()

        # Joint-indekser i qpos
        self.qpos_idx = {
            name: int(self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, name)])
            for name in (
                "dof6_j1", "dof6_j2", "dof6_j3", "dof6_j4", "dof6_j5", "dof6_j6",
                "delta_j1", "delta_j2", "delta_j3",
                "delta_eff_x", "delta_eff_y", "delta_eff_z",
            )
        }

        self.reset()
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def reset(self) -> None:
        with self.lock:
            self.estop_active = False
            # 6-DOF mål og aktuel tilstand (grader)
            self.dof6_target = [0.0, 15.0, -25.0, 0.0, 10.0, 0.0]
            self.dof6_curr = list(self.dof6_target)
            self.dof6_gripper = 45.0

            # Delta mål og aktuel tilstand (grader + griber)
            self.delta_target = [0.0, 0.0, 0.0]
            self.delta_curr = [0.0, 0.0, 0.0]
            self.delta_gripper = 25.0  # åben

            # Conveyor tilstand
            self.conv_speed_mm_s = 0.0
            self.conv_stop_on_detect = False
            self.conv_travel_mm = 0.0
            self.conv_encoder_slots = 0
            self.sensor_rgb = "NONE"
            self.sensor_metal = False

            # Pucks på båndet
            self._next_puck_id = 1
            self.pucks: List[Puck] = [
                Puck(id=1, color="red", x=-0.115, y=0.0, z=CONV_DECK_Z + 0.009, metal=False),
                Puck(id=2, color="metal", x=-0.065, y=0.0, z=CONV_DECK_Z + 0.009, metal=True),
            ]
            self._next_puck_id = 3

            self.collisions: List[Dict[str, Any]] = []
            self.warnings: List[str] = []
            self._sync_mujoco_locked()

    def _clamp(self, val: float, lo: float, hi: float, label: str) -> float:
        if val < lo:
            self.warnings.append(f"{label}={val:.1f}° under grænse ({lo:.1f}°) — clamped")
            return lo
        if val > hi:
            self.warnings.append(f"{label}={val:.1f}° over grænse ({hi:.1f}°) — clamped")
            return hi
        return val

    def set_6dof_joints(self, joints: List[float], gripper: Optional[float] = None) -> Dict[str, Any]:
        if len(joints) != 6:
            raise ValueError("Forventede 6 ledvinkler [j1..j6]")
        with self.lock:
            self.warnings = []
            keys = ("j1", "j2", "j3", "j4", "j5", "j6")
            self.dof6_target = [
                self._clamp(float(v), *DOF6_LIMITS[k], f"6DOF.{k.upper()}")
                for v, k in zip(joints, keys)
            ]
            if gripper is not None:
                self.dof6_gripper = self._clamp(float(gripper), *DOF6_LIMITS["g1"], "6DOF.G1")
            return {"ok": True, "target_deg": self.dof6_target, "warnings": list(self.warnings)}

    def set_delta_joints(self, t1: float, t2: float, t3: float, gripper: Optional[float] = None) -> Dict[str, Any]:
        with self.lock:
            self.warnings = []
            self.delta_target = [
                self._clamp(float(t1), DELTA_THETA_MIN, DELTA_THETA_MAX, "DELTA.T1"),
                self._clamp(float(t2), DELTA_THETA_MIN, DELTA_THETA_MAX, "DELTA.T2"),
                self._clamp(float(t3), DELTA_THETA_MIN, DELTA_THETA_MAX, "DELTA.T3"),
            ]
            if gripper is not None:
                self.delta_gripper = max(25.0, min(85.0, float(gripper)))
            return {"ok": True, "target_deg": self.delta_target, "warnings": list(self.warnings)}

    def set_delta_xyz(self, x_mm: float, y_mm: float, z_eff_mm: float, gripper: Optional[float] = None) -> Dict[str, Any]:
        t1, t2, t3 = solve_delta_ik_deg(x_mm, y_mm, z_eff_mm)
        return self.set_delta_joints(t1, t2, t3, gripper)

    def set_conveyor(self, speed_mm_s: float, stop_on_detect: bool = False) -> Dict[str, Any]:
        with self.lock:
            self.conv_speed_mm_s = max(-150.0, min(150.0, float(speed_mm_s)))
            self.conv_stop_on_detect = bool(stop_on_detect)
            return {"ok": True, "speed_mm_s": self.conv_speed_mm_s, "stop_on_detect": self.conv_stop_on_detect}

    def spawn_puck(self, color: str = "red") -> Dict[str, Any]:
        color_l = color.lower()
        if color_l not in ("red", "green", "blue", "metal"):
            raise ValueError("Farve skal være red, green, blue eller metal")
        with self.lock:
            p = Puck(
                id=self._next_puck_id,
                color=color_l,
                x=CONV_X_START + 0.025,
                y=0.0,
                z=CONV_DECK_Z + 0.009,
                metal=(color_l == "metal"),
            )
            self._next_puck_id += 1
            self.pucks.append(p)
            return {"ok": True, "puck_id": p.id, "color": p.color}

    def set_estop(self, active: bool) -> Dict[str, Any]:
        with self.lock:
            self.estop_active = active
            if active:
                self.conv_speed_mm_s = 0.0
            return {"ok": True, "estop": self.estop_active}

    def _sync_mujoco_locked(self) -> None:
        # Opdatér 6-DOF qpos
        for i, jname in enumerate(("dof6_j1", "dof6_j2", "dof6_j3", "dof6_j4", "dof6_j5", "dof6_j6")):
            self.data.qpos[self.qpos_idx[jname]] = math.radians(self.dof6_curr[i])

        # Opdatér Delta overarme + analytisk end-effector position
        for i, jname in enumerate(("delta_j1", "delta_j2", "delta_j3")):
            self.data.qpos[self.qpos_idx[jname]] = math.radians(self.delta_curr[i])

        ex, ey, ez = forward_kinematics_delta(*self.delta_curr)
        self.data.qpos[self.qpos_idx["delta_eff_x"]] = ex / 1000.0
        self.data.qpos[self.qpos_idx["delta_eff_y"]] = ey / 1000.0
        self.data.qpos[self.qpos_idx["delta_eff_z"]] = (ez - 143.7) / 1000.0

        # Kør MuJoCo fremad-kinematik (inkl. 3D kollisionsdetektion)
        mujoco.mj_forward(self.model, self.data)

        # Udtræk alle aktive kontakter / kollisioner (penetration > 0.5 mm)
        found: List[Dict[str, Any]] = []
        for idx in range(self.data.ncon):
            c = self.data.contact[idx]
            pen_mm = -float(c.dist) * 1000.0
            if pen_mm <= 0.3:
                continue
            g1 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, c.geom1) or f"geom_{c.geom1}"
            g2 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, c.geom2) or f"geom_{c.geom2}"
            # Klassificér kollisionstype
            if "table_top" in (g1, g2):
                ctype = "BORDKOLLISION"
            elif g1.startswith("dof6_") and g2.startswith("dof6_"):
                ctype = "SELVKOLLISION (6-DOF)"
            elif g1.startswith("delta_") and g2.startswith("delta_"):
                ctype = "SELVKOLLISION (DELTA)"
            else:
                ctype = "KRYDSKOLLISION"
            found.append({
                "type": ctype,
                "geom1": g1,
                "geom2": g2,
                "penetration_mm": round(pen_mm, 2),
                "pos_mm": [round(float(v) * 1000.0, 1) for v in c.pos],
            })
        self.collisions = found

    def _loop(self) -> None:
        dt = 1.0 / 60.0
        max_deg_per_step = 110.0 * dt  # Realistisk servo-hastighed ~110 °/s
        while self._running:
            t0 = time.perf_counter()
            with self.lock:
                if not self.estop_active:
                    # Smooth ramp for 6-DOF og Delta
                    for i in range(6):
                        diff = self.dof6_target[i] - self.dof6_curr[i]
                        self.dof6_curr[i] += max(-max_deg_per_step, min(max_deg_per_step, diff))
                    for i in range(3):
                        diff = self.delta_target[i] - self.delta_curr[i]
                        self.delta_curr[i] += max(-max_deg_per_step * 1.4, min(max_deg_per_step * 1.4, diff))

                    # Flyt pucks på transportbåndet + tjek TCS34725 & M12 sensorer
                    dx_m = (self.conv_speed_mm_s * dt) / 1000.0
                    self.conv_travel_mm += abs(self.conv_speed_mm_s * dt)
                    self.conv_encoder_slots = int(self.conv_travel_mm / 9.0)

                    rgb_now = "NONE"
                    metal_now = False
                    for p in self.pucks:
                        if p.attached_to is None and CONV_X_START <= p.x <= CONV_X_END and abs(p.y) < 0.035:
                            p.x = min(CONV_X_END - 0.018, max(CONV_X_START + 0.018, p.x + dx_m))
                            if abs(p.x - CONV_TCS_X) < 0.018:
                                rgb_now = p.color.upper()
                            if abs(p.x - CONV_M12_X) < 0.018 and p.metal:
                                metal_now = True

                    self.sensor_rgb = rgb_now
                    self.sensor_metal = metal_now
                    if self.conv_stop_on_detect and (rgb_now != "NONE" or metal_now):
                        self.conv_speed_mm_s = 0.0

                self._sync_mujoco_locked()

            elapsed = time.perf_counter() - t0
            time.sleep(max(0.002, dt - elapsed))

    def get_snapshot(self) -> Dict[str, Any]:
        """Returnerer let JSON-pakke (~2 KB) til 3D Web-UI og Python-klienter."""
        with self.lock:
            ex, ey, ez = forward_kinematics_delta(*self.delta_curr)
            # Udtræk alle geom verdenspositioner og rotationer (3x3 -> flad 9-liste)
            geoms = []
            colliding_names = set()
            for c in self.collisions:
                colliding_names.add(c["geom1"])
                colliding_names.add(c["geom2"])

            for gid in range(self.model.ngeom):
                gname = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, gid) or f"g{gid}"
                gtype = int(self.model.geom_type[gid])
                size = [round(float(v), 4) for v in self.model.geom_size[gid]]
                pos = [round(float(v), 4) for v in self.data.geom_xpos[gid]]
                mat = [round(float(v), 4) for v in self.data.geom_xmat[gid]]
                rgba = [round(float(v), 2) for v in self.model.geom_rgba[gid]]
                geoms.append({
                    "name": gname,
                    "type": gtype,  # 2=sphere, 3=capsule, 5=cylinder, 6=box
                    "size": size,
                    "pos": pos,
                    "mat": mat,
                    "rgba": rgba,
                    "colliding": gname in colliding_names,
                })

            # Beregn de 6 Delta underarms-stænger (biceps albue -> end-effector) til visuel 3D
            delta_rods = []
            lx, ly, lz = DELTA_POS
            for i, th_deg in enumerate(self.delta_curr):
                alpha = math.radians(i * 120.0)
                th = math.radians(th_deg)
                r_el = (R_BASE_MM + L_BICEP_MM * math.cos(th)) / 1000.0
                z_el = (Z_TOP_MM - L_BICEP_MM * math.sin(th)) / 1000.0
                p1 = [round(lx + r_el * math.cos(alpha), 4), round(ly + r_el * math.sin(alpha), 4), round(lz + z_el, 4)]
                p2 = [
                    round(lx + ex / 1000.0 + (R_EFF_MM / 1000.0) * math.cos(alpha), 4),
                    round(ly + ey / 1000.0 + (R_EFF_MM / 1000.0) * math.sin(alpha), 4),
                    round(lz + ez / 1000.0, 4),
                ]
                delta_rods.append([p1, p2])

            return {
                "estop": self.estop_active,
                "dof6": {
                    "joints_deg": [round(v, 2) for v in self.dof6_curr],
                    "target_deg": [round(v, 2) for v in self.dof6_target],
                    "gripper_deg": round(self.dof6_gripper, 1),
                },
                "delta": {
                    "joints_deg": [round(v, 2) for v in self.delta_curr],
                    "xyz_mm": [round(ex, 1), round(ey, 1), round(ez, 1)],
                    "gripper_deg": round(self.delta_gripper, 1),
                    "rods": delta_rods,
                },
                "conveyor": {
                    "speed_mm_s": round(self.conv_speed_mm_s, 1),
                    "encoder_slots": self.conv_encoder_slots,
                    "sensor_rgb": self.sensor_rgb,
                    "sensor_metal": self.sensor_metal,
                },
                "pucks": [
                    {"id": p.id, "color": p.color, "pos": [round(p.x, 4), round(p.y, 4), round(p.z, 4)], "metal": p.metal}
                    for p in self.pucks
                ],
                "collisions": list(self.collisions),
                "warnings": list(self.warnings),
                "geoms": geoms,
            }


# --- FastAPI App ---
app = FastAPI(title="AAMS Open-Source Robotlab Simulator (MuJoCo + Exact STL FCL + Three.js)")
sim = RobotLabSimEngine()
stl_engine = ExactSTLCollisionEngine()
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class Dof6Cmd(BaseModel):
    joints_deg: List[float]
    gripper_deg: Optional[float] = None


class DeltaXYZCmd(BaseModel):
    x_mm: float
    y_mm: float
    z_eff_mm: float
    gripper_deg: Optional[float] = None


class DeltaJointsCmd(BaseModel):
    t1_deg: float
    t2_deg: float
    t3_deg: float
    gripper_deg: Optional[float] = None


class ConveyorCmd(BaseModel):
    speed_mm_s: float
    stop_on_detect: bool = False


class PuckCmd(BaseModel):
    color: str = "red"


@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/state")
def api_state() -> Dict[str, Any]:
    return sim.get_snapshot()


@app.post("/api/dof6/joints")
def api_dof6_joints(cmd: Dof6Cmd) -> Dict[str, Any]:
    try:
        return sim.set_6dof_joints(cmd.joints_deg, cmd.gripper_deg)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/delta/xyz")
def api_delta_xyz(cmd: DeltaXYZCmd) -> Dict[str, Any]:
    try:
        return sim.set_delta_xyz(cmd.x_mm, cmd.y_mm, cmd.z_eff_mm, cmd.gripper_deg)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/delta/joints")
def api_delta_joints(cmd: DeltaJointsCmd) -> Dict[str, Any]:
    try:
        return sim.set_delta_joints(cmd.t1_deg, cmd.t2_deg, cmd.t3_deg, cmd.gripper_deg)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/conveyor")
def api_conveyor(cmd: ConveyorCmd) -> Dict[str, Any]:
    return sim.set_conveyor(cmd.speed_mm_s, cmd.stop_on_detect)


@app.post("/api/puck/spawn")
def api_spawn_puck(cmd: PuckCmd) -> Dict[str, Any]:
    try:
        return sim.spawn_puck(cmd.color)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/estop")
def api_estop(active: bool = True) -> Dict[str, Any]:
    return sim.set_estop(active)


@app.post("/api/reset")
def api_reset() -> Dict[str, Any]:
    sim.reset()
    return {"ok": True}


# --- Ægte 3D CAD STL-visning & eksakt FCL trekant-kollision ---
@app.get("/api/stl/{machine}/{filename}")
def api_get_stl(machine: str, filename: str) -> FileResponse:
    if "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".stl"):
        raise HTTPException(status_code=400, detail="Ugyldigt filnavn")
    dirs = {"conveyor": CONV_STL_DIR, "delta": DELTA_STL_DIR, "dof6": DOF6_STL_DIR}
    base = dirs.get(machine)
    if base is None:
        raise HTTPException(status_code=404, detail="Ukendt maskine")
    path = base / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"STL ikke fundet: {filename}")
    return FileResponse(str(path), media_type="application/octet-stream")


@app.get("/api/stl_scene/cell")
def api_stl_cell(
    conv_phase_deg: float = 0.0,
    delta_x: float = 0.0, delta_y: float = 0.0, delta_z: float = 205.0,
    j1: float = 0.0, j2: float = 10.0, j3: float = -15.0,
    j4: float = 0.0, j5: float = 10.0, j6: float = 0.0,
    puck_mode: str = "conveyor",
    puck_x: float = 25.0, puck_y: float = 0.0, puck_z: float = 114.0,
    check: bool = True,
) -> Dict[str, Any]:
    try:
        return stl_engine.full_cell_scene(
            conv_phase_deg=conv_phase_deg,
            delta_x=delta_x, delta_y=delta_y, delta_z=delta_z,
            j1=j1, j2=j2, j3=j3, j4=j4, j5=j5, j6=j6,
            puck_mode=puck_mode, puck_x=puck_x, puck_y=puck_y, puck_z=puck_z,
            check_collisions=check,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/stl_scene/conveyor")
def api_stl_conveyor(phase_deg: float = 0.0, dc_mm: float = 0.0, check: bool = True) -> Dict[str, Any]:
    return stl_engine.conveyor_scene(phase_deg=phase_deg, dc_mm=dc_mm, check_collisions=check)


@app.get("/api/stl_scene/delta")
def api_stl_delta(
    x_mm: float = 0.0, y_mm: float = 0.0, z_eff_mm: float = 143.7,
    grip_open_mm: float = 16.0, check: bool = True
) -> Dict[str, Any]:
    try:
        return stl_engine.delta_scene(x_mm=x_mm, y_mm=y_mm, z_eff_mm=z_eff_mm, grip_open_mm=grip_open_mm, check_collisions=check)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            snap = await asyncio.to_thread(sim.get_snapshot)
            await ws.send_text(json.dumps(snap))
            await asyncio.sleep(1.0 / 30.0)
    except (WebSocketDisconnect, RuntimeError):
        pass
