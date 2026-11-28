# AAMS Open-Source Robotlab — 3D Simulator i Docker (MuJoCo + Three.js Web-UI)

100 % open-source 3D-simulator til **6-DOF Robotarm (Rev I)**, **Modulært Kæde-Transportbånd (Rev K1)** og **Clavel Delta Robot (Rev H)** i én samlet arbejdsstation.

- **Ingen server-GPU nødvendig** — MuJoCo beregner kinematik, fysik og **3D-kollisioner** (selvkollision, bordkollision og krydskollision) i Docker.
- **Let web-tilgang** — åbn `http://localhost:8095` i enhver browser; browseren tegner kun lette 3D-transforms fra serveren (minimal belastning på PC'en).
- **Styr direkte fra din egen Python-kode** — med 0 eksterne afhængigheder via `aams_sim_client.py`.

## 1. Start simulatoren i Docker (1 kommando)
```bash
cd simulation
docker compose up --build -d
```
Åbn derefter **`http://localhost:8095`** i browseren.

## 2. Kør demo eller kollisionstest fra Python
```bash
python3 examples/demo_cell_control.py
python3 examples/test_collisions.py
```

## 3. Skriv din egen Python-styring
```python
from aams_sim_client import AAMSRobotLabSim

sim = AAMSRobotLabSim("http://localhost:8095")
sim.reset()

# Styr alle 3 maskiner
sim.set_conveyor(speed_mm_s=50.0, stop_on_detect=False)
sim.set_delta_xyz(x_mm=0.0, y_mm=0.0, z_eff_mm=130.0, gripper=25.0)
sim.set_6dof_joints(j1=30, j2=20, j3=-35, j4=0, j5=15, j6=0)

# Tjek om bevægelsen ramte bordet, båndet eller sig selv!
collisions = sim.wait_and_check(1.5)
print("Kollisioner:", collisions)
```

## 4. Stop simulatoren igen
```bash
docker compose down
```
