#!/usr/bin/env python3
"""
AAMS Open-Source COTS STEP Library Fetcher & OpenCASCADE Verifier
=================================================================
Henter gratis, open-source `.step`-modeller fra officielle GitHub-biblioteker
(`adafruit/Adafruit_CAD_Parts` og `FreeCAD/FreeCAD-library`) til
`_shared/cots_library/step/`, verificerer dem i OpenCASCADE (`build123d`),
måler eksakt bounding-box (X x Y x Z mm) og skriver `manifest.yaml`.
"""

from __future__ import annotations

from pathlib import Path
import urllib.parse
import urllib.request
import yaml
import build123d as bd

LIB_DIR = Path(__file__).resolve().parent
STEP_DIR = LIB_DIR / "step"
MANIFEST_PATH = LIB_DIR / "manifest.yaml"

CATALOG = [
    ("esp32_devkit_v1", "mcu", "ESP32 DOIT DevKit V1", "FreeCAD/FreeCAD-library", "master",
     "Computing/SingleBoardComputers/ESP32/ESP32_DOIT_DevKit_v1/ESP32_DOIT_DevKit_V1.step", "CC-BY-3.0 / FreeCAD-library"),
    ("esp32_feather_v2", "mcu", "Adafruit ESP32 Feather V2", "adafruit/Adafruit_CAD_Parts", "main",
     "5400 ESP32 Feather V2/5400 ESP32 Feather V2.step", "MIT / CC-BY-SA"),
    ("arduino_uno", "mcu", "Arduino Uno (Freaduino Uno)", "FreeCAD/FreeCAD-library", "master",
     "Computing/SingleBoardComputers/Arduino/Freeaduino/freaduino-uno.step", "CC-BY-3.0 / FreeCAD-library"),
    ("arduino_nano_v3", "mcu", "Arduino Nano Rev 3.0", "FreeCAD/FreeCAD-library", "master",
     "Computing/SingleBoardComputers/Arduino/Arduino Nano Rev3/Nano-Rev3_0.step", "CC-BY-3.0 / FreeCAD-library"),
    ("arduino_mega", "mcu", "Arduino Mega 2560", "FreeCAD/FreeCAD-library", "master",
     "Computing/SingleBoardComputers/Arduino/Arduino Mega/arduino-mega.step", "CC-BY-3.0 / FreeCAD-library"),
    ("pca9685_16ch", "driver", "Adafruit PCA9685 16-Ch PWM Servo Driver", "adafruit/Adafruit_CAD_Parts", "main",
     "815 Servo Driver 16 Channel/815 Servo Driver 16 Channel.step", "MIT / CC-BY-SA"),
    ("lm2596s_buck", "power", "LM2596S Buck Converter Module (43x21 mm)", "FreeCAD/FreeCAD-library", "master",
     "Electrical Parts/DCDC/LM2596S_Buck_Module_43x21/LM2596S_Buck_Module_43x21.step", "CC-BY-3.0 / FreeCAD-library"),
    ("tmc2209_driver", "driver", "Adafruit TMC2209 Stepper Driver", "adafruit/Adafruit_CAD_Parts", "main",
     "6121 TMC2209 Driver/6121 TMC2209 Driver.step", "MIT / CC-BY-SA"),
    ("l298n_driver", "driver", "L298N Dual H-Bridge Motor Driver", "FreeCAD/FreeCAD-library", "master",
     "Electrical Parts/Motor Drivers/L298N/L298N.step", "CC-BY-3.0 / FreeCAD-library"),
    ("sg90_servo", "actuator", "SG90 / MG90S Micro Servo", "FreeCAD/FreeCAD-library", "master",
     "Electrical Parts/Servos/SG-90/Servo-sg90.step", "CC-BY-3.0 / FreeCAD-library"),
    ("sg90_horn_2arm", "actuator", "SG90 2-Arm Servo Horn", "FreeCAD/FreeCAD-library", "master",
     "Electrical Parts/Servos/SG-90/SG90-2-arms-horn.step", "CC-BY-3.0 / FreeCAD-library"),
    ("nema17_40mm", "actuator", "NEMA 17 Stepper Motor (40 mm body)", "FreeCAD/FreeCAD-library", "master",
     "Electrical Parts/Motors/Stepper/NEMA/Old/NEMA-17_Stepper_Motor_40mm.step", "CC-BY-3.0 / FreeCAD-library"),
    ("vl53l4cd_tof", "sensor", "Adafruit VL53L4CD Time-of-Flight Sensor", "adafruit/Adafruit_CAD_Parts", "main",
     "5396 VL53L4CD Sensor/5396 Adafruit VL53L4CD.step", "MIT / CC-BY-SA"),
    ("hcsr04_ultrasonic", "sensor", "HC-SR04 Ultrasonic Distance Sensor", "FreeCAD/FreeCAD-library", "master",
     "Sensors/Ultrasonic Sensors/HC-SR04.step", "CC-BY-3.0 / FreeCAD-library"),
    ("inductive_proximity", "sensor", "Inductive Proximity Sensor", "FreeCAD/FreeCAD-library", "master",
     "Electronics Parts/Inductors/Inductive_sensor/Inductive-Proximity-Sensor.step", "CC-BY-3.0 / FreeCAD-library"),
    ("endstop_microswitch", "sensor", "SPDT Horizontal Microswitch Endstop", "FreeCAD/FreeCAD-library", "master",
     "Electronics Parts/Switch/Limit switch/Microswitch_SPDT_Horizontal_L.step", "CC-BY-3.0 / FreeCAD-library"),
    ("estop_22mm", "safety", "22 mm Emergency Stop Mushroom Button", "FreeCAD/FreeCAD-library", "master",
     "Electrical Parts/Push buttons/Emergency stop mushroom head push-button - 22 mm.step", "CC-BY-3.0 / FreeCAD-library"),
    ("vslot_2020_50mm", "mechanics", "2020 V-Slot Aluminium Extrusion (50 mm)", "FreeCAD/FreeCAD-library", "master",
     "Mechanical Parts/Mountings/2020_V-slot_Al_extrusion/2020x50_V_slot_profile-Part.step", "CC-BY-3.0 / FreeCAD-library"),
    ("corner_2020", "mechanics", "2020 Aluminium Corner Bracket", "FreeCAD/FreeCAD-library", "master",
     "Mechanical Parts/Mountings/Corner/2020_corner_bracket-Corner.step", "CC-BY-3.0 / FreeCAD-library"),
    ("tnut_2020_m4", "mechanics", "2020 Slot-6 Sliding T-Nut M4", "FreeCAD/FreeCAD-library", "master",
     "Mechanical Parts/Fasteners/T-nuts/TNut_2020_Slot6_Sliding_M4.step", "CC-BY-3.0 / FreeCAD-library"),
    ("bearing_608zz", "mechanics", "608ZZ Ball Bearing (8x22x7 mm)", "FreeCAD/FreeCAD-library", "master",
     "Mechanical Parts/Bearings/608ZZ_Ball_Bearing.step", "CC-BY-3.0 / FreeCAD-library"),
    ("gt2_20t_pulley", "mechanics", "GT2 20T Pulley (5 mm bore)", "FreeCAD/FreeCAD-library", "master",
     "Mechanical Parts/Pulleys/GT2_20T_Smooth_5mm_Bore.step", "CC-BY-3.0 / FreeCAD-library"),
]


def main() -> None:
    STEP_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "version": 1,
        "description": "AAMS Open-Source Verified COTS STEP Component Library (OpenCASCADE BBox verified)",
        "parts": {},
    }
    for pid, cat, name, repo, br, rpath, lic in CATALOG:
        url = f"https://raw.githubusercontent.com/{repo}/{br}/{urllib.parse.quote(rpath)}"
        dest = STEP_DIR / f"{pid}.step"
        if not dest.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "AAMS-COTS-Fetcher"})
            with urllib.request.urlopen(req, timeout=30) as r:
                dest.write_bytes(r.read())
        shape = bd.import_step(str(dest))
        bb = shape.bounding_box()
        dims = [round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)]
        size_kb = round(dest.stat().st_size / 1024.0, 1)
        manifest["parts"][pid] = {
            "name": name,
            "category": cat,
            "file": f"step/{pid}.step",
            "size_kb": size_kb,
            "bbox_mm": {"x": dims[0], "y": dims[1], "z": dims[2]},
            "source_repo": repo,
            "source_path": rpath,
            "license": lic,
        }
        print(f"  [OK] {pid:22s} ({size_kb:6.1f} KB) | BBox = {dims[0]:6.2f} x {dims[1]:6.2f} x {dims[2]:6.2f} mm")

    MANIFEST_PATH.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    n_parts = len(manifest["parts"])
    print(f"\nDONE! Verified {n_parts} STEP models -> {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
