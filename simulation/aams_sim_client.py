#!/usr/bin/env python3
"""
AAMS Open-Source Robotlab — Python-klient til Docker 3D-simulatoren (MuJoCo + Three.js)
Kræver INGEN eksterne pip-pakker (bruger kun Python standardbiblioteket).

Eksempel:
    from aams_sim_client import AAMSRobotLabSim
    sim = AAMSRobotLabSim("http://localhost:8095")
    sim.set_conveyor(50.0)
    sim.set_delta_xyz(0, 0, 125)
    sim.set_6dof_joints(30, 20, -30, 0, 15, 0)
    print(sim.get_collisions())
"""

from __future__ import annotations
import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


class AAMSRobotLabSim:
    def __init__(self, base_url: str = "http://localhost:8095", timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _req(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Simulator fejl ({exc.code}) på {path}: {body}") from exc

    def get_state(self) -> Dict[str, Any]:
        return self._req("GET", "/api/state")

    def get_collisions(self) -> List[Dict[str, Any]]:
        return self.get_state().get("collisions", [])

    def set_6dof_joints(
        self,
        j1: float, j2: float, j3: float,
        j4: float = 0.0, j5: float = 0.0, j6: float = 0.0,
        gripper: Optional[float] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {"joints_deg": [j1, j2, j3, j4, j5, j6]}
        if gripper is not None:
            body["gripper_deg"] = gripper
        return self._req("POST", "/api/dof6/joints", body)

    def set_delta_xyz(
        self, x_mm: float, y_mm: float, z_eff_mm: float, gripper: Optional[float] = None
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {"x_mm": x_mm, "y_mm": y_mm, "z_eff_mm": z_eff_mm}
        if gripper is not None:
            body["gripper_deg"] = gripper
        return self._req("POST", "/api/delta/xyz", body)

    def set_delta_joints(
        self, t1: float, t2: float, t3: float, gripper: Optional[float] = None
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {"t1_deg": t1, "t2_deg": t2, "t3_deg": t3}
        if gripper is not None:
            body["gripper_deg"] = gripper
        return self._req("POST", "/api/delta/joints", body)

    def set_conveyor(self, speed_mm_s: float, stop_on_detect: bool = False) -> Dict[str, Any]:
        return self._req("POST", "/api/conveyor", {
            "speed_mm_s": speed_mm_s,
            "stop_on_detect": stop_on_detect,
        })

    def spawn_puck(self, color: str = "red") -> Dict[str, Any]:
        return self._req("POST", "/api/puck/spawn", {"color": color})

    def estop(self, active: bool = True) -> Dict[str, Any]:
        return self._req("POST", f"/api/estop?active={'true' if active else 'false'}", {})

    def reset(self) -> Dict[str, Any]:
        return self._req("POST", "/api/reset", {})

    def wait_and_check(self, seconds: float, step_s: float = 0.1) -> List[Dict[str, Any]]:
        """Venter mens robotterne bevæger sig og opsamler alle kollisioner undervejs."""
        seen: Dict[str, Dict[str, Any]] = {}
        t_end = time.monotonic() + seconds
        while time.monotonic() < t_end:
            for c in self.get_collisions():
                key = f"{c['type']}:{c['geom1']}:{c['geom2']}"
                if key not in seen or c["penetration_mm"] > seen[key]["penetration_mm"]:
                    seen[key] = c
            time.sleep(step_s)
        return list(seen.values())
