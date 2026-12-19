import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import {
  Cable,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Layers,
  Maximize2,
  Moon,
  Orbit,
  Pause,
  Play,
  RotateCcw,
  Sliders,
  Sparkles,
  Sun,
  Wrench,
  X,
} from "lucide-react";
import type { ConfigState, MachineId } from "../data/machines";
import { setupWorkbenchEnvironment, type WorkbenchEnvHandle } from "../three/workbenchEnv";
import {
  buildAsrsScene,
  type AsrsHandle,
  buildConveyorScene,
  buildDeltaScene,
  buildDof6Scene,
  buildHexapodScene,
  buildHouseScene,
  buildScaraScene,
  buildStewartScene,
  CONVEYOR_PART_GROUPS,
  type ConveyorHandle,
  type ConveyorSensorStatus,
  type DeltaHandle,
  type Dof6Handle,
  type HexapodHandle,
  type HexapodWalkState,
  type HouseHandle,
  type HouseState,
  type ScaraHandle,
  type StewartHandle,
} from "../three/buildMachines";

interface Props {
  machineId: MachineId;
  config: ConfigState;
  fullscreen?: boolean;
  onOpenNewWindow?: () => void;
}

const DEFAULT_CONV_SENSORS: ConveyorSensorStatus = {
  encoderPulses: 0,
  irBlocked: false,
  metalDetected: false,
  colorDetected: "Ingen",
  tofHeightMm: 0,
  ultrasonicDetected: false,
};

function ConveyorSensorsHud({
  sensorsConfig,
  listenerRef,
}: {
  sensorsConfig: ConfigState["conveyor"]["sensors"];
  listenerRef: React.MutableRefObject<((s: ConveyorSensorStatus) => void) | null>;
}) {
  const [convSensors, setConvSensors] = useState<ConveyorSensorStatus>(DEFAULT_CONV_SENSORS);
  useEffect(() => {
    listenerRef.current = setConvSensors;
    return () => {
      listenerRef.current = null;
    };
  }, [listenerRef]);
  return (
    <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap gap-1.5">
      <span className="rounded-lg border border-white/15 bg-slate-950/80 px-2 py-1 text-[10px] font-mono text-slate-200 backdrop-blur-md">
        ENC: {convSensors.encoderPulses}
      </span>
      <span
        className={`rounded-lg border px-2 py-1 text-[10px] font-bold backdrop-blur-md ${
          convSensors.irBlocked
            ? "border-emerald-400/60 bg-emerald-500/25 text-emerald-200"
            : "border-white/15 bg-slate-950/80 text-slate-400"
        }`}
      >
        IR: {convSensors.irBlocked ? "EMNE" : "FRI"}
      </span>
      {sensorsConfig.inductiveM12 && (
        <span
          className={`rounded-lg border px-2 py-1 text-[10px] font-bold backdrop-blur-md ${
            convSensors.metalDetected
              ? "border-amber-400/70 bg-amber-500/30 text-amber-200"
              : "border-white/15 bg-slate-950/80 text-slate-400"
          }`}
        >
          M12 METAL: {convSensors.metalDetected ? "JA!" : "NEJ"}
        </span>
      )}
      {sensorsConfig.colorTcs && (
        <span className="rounded-lg border border-emerald-400/40 bg-slate-950/80 px-2 py-1 text-[10px] font-bold text-emerald-200 backdrop-blur-md">
          FARVE: {convSensors.colorDetected}
        </span>
      )}
      {sensorsConfig.tofVl53 && (
        <span className="rounded-lg border border-sky-400/40 bg-slate-950/80 px-2 py-1 text-[10px] font-bold text-sky-200 backdrop-blur-md">
          ToF: {convSensors.tofHeightMm > 0 ? `${convSensors.tofHeightMm} mm` : "Bånd"}
        </span>
      )}
      {sensorsConfig.ultrasonic && (
        <span className="rounded-lg border border-indigo-400/40 bg-slate-950/80 px-2 py-1 text-[10px] font-bold text-indigo-200 backdrop-blur-md">
          ULTRALYD: {convSensors.ultrasonicDetected ? "DETEKTERET" : "FRI"}
        </span>
      )}
    </div>
  );
}

export default function Interactive3DViewer({
  machineId,
  config,
  fullscreen = false,
  onOpenNewWindow,
}: Props) {
  const mountRef = useRef<HTMLDivElement>(null);
  const [hudOpen, setHudOpen] = useState(fullscreen);
  const [autoDemo, setAutoDemo] = useState(machineId === "conveyor" || machineId === "asrs");
  const [showcaseOrbit, setShowcaseOrbit] = useState(false);
  const [darkLab, setDarkLab] = useState(false);
  const [showCables, setShowCables] = useState(true);
  const [showFasteners, setShowFasteners] = useState(true);
  const [dragHint, setDragHint] = useState<string | null>(null);
  const [loadingStl, setLoadingStl] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Conveyor assembly guide (step slider, explode, hide/show parts, click-to-select)
  const [guideOn, setGuideOn] = useState(false);
  const [guideStep, setGuideStep] = useState(6);
  const [explodePct, setExplodePct] = useState(0);
  const [hiddenGroups, setHiddenGroups] = useState<ReadonlySet<string>>(new Set());
  const [selectedGroup, setSelectedGroup] = useState<string | null>(null);
  const convHRef = useRef<ConveyorHandle | null>(null);
  const guideOnRef = useRef(false);
  guideOnRef.current = guideOn;

  // Delta state (starts at Z_eff = 135 mm, reaches all the way down to Z_eff = 55 mm -> Z_tcp = 17 mm on floor pucks!)
  const [deltaPos, setDeltaPos] = useState<[number, number, number]>([0, 0, 135]);
  const [toolActive, setToolActive] = useState(false);
  const [gripperOpen, setGripperOpen] = useState(0.55);

  const [asrsSlot, setAsrsSlot] = useState(0);

  // SCARA state (J1 at X=62 mm, L1=150, L2=130, Z_tcp in [32, 150] mm -> z_carr [72, 190])
  const [scaraPos, setScaraPos] = useState<[number, number, number]>([245, 0, 85]);
  const [scaraPhi, setScaraPhi] = useState(0);
  const [scaraElbowRight, setScaraElbowRight] = useState(config.scara.elbowRight);

  // 6-DOF state (within certified collision-free bounds)
  const [dof6Joints, setDof6Joints] = useState<
    [number, number, number, number, number, number]
  >([15, 20, -30, 0, -15, 0]);

  // Conveyor state
  const [convSpeed, setConvSpeed] = useState(75); // mm/s
  const [convRunning, setConvRunning] = useState(true);
  const convSensorListenerRef = useRef<((s: ConveyorSensorStatus) => void) | null>(null);

  // House state
  const [houseState, setHouseState] = useState<HouseState>({
    doorOpen: false,
    windowOpen: false,
    damperOpen: false,
    fanPwm: 45,
    heaterOn: false,
    rgbHex: 0x38bdf8,
    lightsOn: true,
  });

  // Hexapod state (default walking ON; auto-switches to Wave gait on Carrier 3:1)
  const [hexWalk, setHexWalk] = useState<HexapodWalkState>({
    walking: true,
    gait: config.hexapod.variant === "carrier" ? "wave" : "tripod",
    speed: 1.0,
    bodyHeight: 1.0,
    pitchDeg: 0,
    rollDeg: 0,
  });

  useEffect(() => {
    if (config.hexapod.variant === "carrier") {
      setHexWalk((w) => (w.gait === "wave" ? w : { ...w, gait: "wave" }));
    } else if (config.hexapod.variant === "tank") {
      setHexWalk((w) => (w.gait === "tripod" ? w : { ...w, gait: "tripod" }));
    }
  }, [config.hexapod.variant]);

  // Stewart 6-DOF state (Bølge-Demo ON by default)
  const [stewartWave, setStewartWave] = useState(true);
  const [stewartPose, setStewartPose] = useState({
    x: 0,
    y: 0,
    z: 0,
    roll: 0,
    pitch: 0,
    yaw: 0,
  });

  // Refs synced to animation loop (avoid recreating WebGL scene on slider moves!)
  const stateRef = useRef({
    deltaPos,
    scaraPos,
    scaraPhi,
    scaraElbowRight,
    toolActive,
    gripperOpen,
    dof6Joints,
    convSpeed,
    convRunning,
    houseState,
    hexWalk,
    asrsSlot,
    stewartWave,
    stewartPose,
    autoDemo,
    showcaseOrbit,
    darkLab,
    showCables,
  });
  stateRef.current = {
    deltaPos,
    scaraPos,
    scaraPhi,
    scaraElbowRight,
    toolActive,
    gripperOpen,
    dof6Joints,
    convSpeed,
    convRunning,
    houseState,
    hexWalk,
    asrsSlot,
    stewartWave,
    stewartPose,
    autoDemo,
    showcaseOrbit,
    darkLab,
    showCables,
  };

  const resetCamRef = useRef<() => void>(() => {});
  const clearTrailRef = useRef<() => void>(() => {});
  const envRef = useRef<WorkbenchEnvHandle | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);

  useEffect(() => {
    envRef.current?.setDarkMode(darkLab);
  }, [darkLab]);

  useEffect(() => {
    sceneRef.current?.traverse((obj) => {
      if (obj.userData?.isCable) {
        obj.userData.cablesOn = showCables;
        obj.visible = showCables && !obj.userData.assemblyHidden;
      }
    });
  }, [showCables, loadingStl]);

  // Apply assembly-guide state to the conveyor (no-op reset to full/assembled view when guide is off)
  useEffect(() => {
    if (machineId !== "conveyor") return;
    convHRef.current?.setAssemblyView(
      guideOn
        ? {
            maxStep: guideStep,
            hiddenGroups,
            explode: explodePct / 100,
            showFasteners,
            selectedGroup:
              selectedGroup &&
              !hiddenGroups.has(selectedGroup) &&
              (CONVEYOR_PART_GROUPS.find((g) => g.id === selectedGroup)?.step ?? 99) <= guideStep
                ? selectedGroup
                : null,
          }
        : { maxStep: 6, hiddenGroups: new Set<string>(), explode: 0, selectedGroup: null, showFasteners }
    );
  }, [machineId, guideOn, guideStep, explodePct, hiddenGroups, selectedGroup, showFasteners, loadingStl]);

  // Rebuild 3D scene ONLY when machineId or physical config changes
  const configKey = JSON.stringify(
    machineId === "delta"
      ? config.delta
      : machineId === "scara"
      ? config.scara
      : machineId === "asrs"
      ? config.asrs
      : machineId === "stewart"
      ? config.stewart
      : machineId === "hexapod"
      ? config.hexapod
      : machineId === "dof6"
      ? config.dof6
      : machineId === "conveyor"
      ? config.conveyor
      : config.house
  );

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const width = container.clientWidth || 640;
    const height = container.clientHeight || 400;

    const scene = new THREE.Scene();
    sceneRef.current = scene;

    const camera = new THREE.PerspectiveCamera(40, width / height, 0.01, 20);
    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;

    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.065;
    controls.minDistance = 0.16;
    controls.maxDistance = 1.65;
    controls.maxPolarAngle = Math.PI * 0.495; // keep camera above oak workbench
    controls.autoRotateSpeed = 1.1;

    // Grounded AAMS Oak Workbench + Green Cutting Mat + RoomEnvironment Studio IBL + 2048px Shadows
    const workbenchEnv = setupWorkbenchEnvironment(scene, renderer);
    envRef.current = workbenchEnv;
    workbenchEnv.setDarkMode(stateRef.current.darkLab);

    // Build Selected Machine
    let deltaH: DeltaHandle | null = null;
    let scaraH: ScaraHandle | null = null;
    let asrsH: AsrsHandle | null = null;
    let stewartH: StewartHandle | null = null;
    let hexH: HexapodHandle | null = null;
    let dof6H: Dof6Handle | null = null;
    let convH: ConveyorHandle | null = null;
    let houseH: HouseHandle | null = null;

    const setDefaultCamera = () => {
      if (machineId === "delta") {
        camera.position.set(0.42, 0.36, 0.44);
        controls.target.set(0, 0.2, 0);
      } else if (machineId === "scara") {
        camera.position.set(0.44, 0.36, 0.42);
        controls.target.set(0.08, 0.14, 0);
      } else if (machineId === "asrs") {
        camera.position.set(0.58, 0.43, 0.65);
        controls.target.set(0, 0.17, 0);
      } else if (machineId === "stewart") {
        camera.position.set(0.32, 0.25, 0.34);
        controls.target.set(0, 0.10, 0);
      } else if (machineId === "hexapod") {
        if (config.hexapod.variant === "carrier" || config.hexapod.variant === "tank") {
          camera.position.set(0.76, 0.54, 0.78);
          controls.target.set(0, 0.18, 0);
        } else {
          const isHeavy = config.hexapod.variant === "heavy";
          const d = isHeavy ? 0.56 : 0.38;
          camera.position.set(d * 0.85, d * 0.62, d * 0.85);
          controls.target.set(0, isHeavy ? 0.08 : 0.055, 0);
        }
      } else if (machineId === "dof6") {
        camera.position.set(0.36, 0.34, 0.42);
        controls.target.set(0, 0.16, 0);
      } else if (machineId === "conveyor") {
        const d = config.conveyor.length === "600" ? 0.56 : 0.44;
        camera.position.set(d * 0.65, 0.3, d);
        controls.target.set(0, 0.08, 0);
      } else {
        camera.position.set(0.36, 0.28, 0.42);
        controls.target.set(0, 0.11, 0);
      }
      controls.update();
    };
    resetCamRef.current = setDefaultCamera;

    let alive = true;
    setLoadingStl(true);
    setLoadError(null);
    const onReady = (p: Promise<void>) => {
      p.then(() => alive && setLoadingStl(false)).catch((err: unknown) => {
        if (!alive) return;
        setLoadingStl(false);
        const msg = err instanceof Error ? err.message : "Kunne ikke indlæse 3D-model";
        setLoadError(msg);
      });
    };

    const onContextLost = (ev: Event) => {
      ev.preventDefault();
      if (alive) setLoadError("WebGL-kontekst mistet — genopretter...");
    };
    const onContextRestored = () => {
      if (alive) setLoadError(null);
    };
    renderer.domElement.addEventListener("webglcontextlost", onContextLost);
    renderer.domElement.addEventListener("webglcontextrestored", onContextRestored);

    if (machineId === "delta") {
      deltaH = buildDeltaScene(config.delta);
      scene.add(deltaH.root);
      clearTrailRef.current = deltaH.clearTrail;
      onReady(deltaH.ready);
    } else if (machineId === "scara") {
      scaraH = buildScaraScene(config.scara);
      scene.add(scaraH.root);
      clearTrailRef.current = scaraH.clearTrail;
      onReady(scaraH.ready);
    } else if (machineId === "asrs") {
      asrsH = buildAsrsScene(config.asrs);
      scene.add(asrsH.root);
      onReady(asrsH.ready);
    } else if (machineId === "stewart") {
      stewartH = buildStewartScene(config.stewart);
      scene.add(stewartH.root);
      onReady(stewartH.ready);
    } else if (machineId === "hexapod") {
      hexH = buildHexapodScene(config.hexapod);
      scene.add(hexH.root);
      onReady(hexH.ready);
    } else if (machineId === "dof6") {
      dof6H = buildDof6Scene(config.dof6);
      scene.add(dof6H.root);
      onReady(dof6H.ready);
    } else if (machineId === "conveyor") {
      convH = buildConveyorScene(config.conveyor);
      convHRef.current = convH;
      scene.add(convH.root);
      onReady(convH.ready);
    } else {
      houseH = buildHouseScene();
      scene.add(houseH.root);
      onReady(houseH.ready);
    }
    setDefaultCamera();

    // Direct 3D Raycast Dragging for Delta TCP, SCARA TCP & 6-DOF Joints
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const dragPlane = new THREE.Plane();
    const hitPoint = new THREE.Vector3();
    let draggingDelta = false;
    let draggingScara = false;
    let draggingDof6Joint: number | null = null;
    let dragStartX = 0;
    let dragStartVal = 0;

    const updatePointer = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
    };

    const onPointerDown = (ev: PointerEvent) => {
      updatePointer(ev);
      raycaster.setFromCamera(pointer, camera);

      if (deltaH) {
        const hits = raycaster.intersectObject(deltaH.dragTarget, false);
        if (hits.length > 0) {
          draggingDelta = true;
          controls.enabled = false;
          setAutoDemo(false);
          const camDir = new THREE.Vector3();
          camera.getWorldDirection(camDir);
          dragPlane.setFromNormalAndCoplanarPoint(camDir.negate(), hits[0].point);
          setDragHint("Trækker Delta TCP i 3D...");
          return;
        }
      }

      if (scaraH) {
        const hits = raycaster.intersectObject(scaraH.dragTarget, false);
        if (hits.length > 0) {
          draggingScara = true;
          controls.enabled = false;
          setAutoDemo(false);
          const camDir = new THREE.Vector3();
          camera.getWorldDirection(camDir);
          dragPlane.setFromNormalAndCoplanarPoint(camDir.negate(), hits[0].point);
          setDragHint("Trækker SCARA TCP i 3D...");
          return;
        }
      }

      if (dof6H) {
        const meshes = dof6H.jointHandles.map((j) => j.mesh);
        const hits = raycaster.intersectObjects(meshes, false);
        if (hits.length > 0) {
          const found = dof6H.jointHandles.find((j) => j.mesh === hits[0].object);
          if (found) {
            draggingDof6Joint = found.index;
            dragStartX = ev.clientX;
            dragStartVal = stateRef.current.dof6Joints[found.index];
            controls.enabled = false;
            setAutoDemo(false);
            setDragHint(`Drejer ${found.name} — træk vandret`);
          }
        }
      }
    };

    const onPointerMove = (ev: PointerEvent) => {
      if (draggingDelta && deltaH) {
        updatePointer(ev);
        raycaster.setFromCamera(pointer, camera);
        if (raycaster.ray.intersectPlane(dragPlane, hitPoint)) {
          // Convert Three.js Y-up meters back to robot Z-up mm
          const rx = Math.max(-72, Math.min(72, hitPoint.x * 1000));
          const ry = Math.max(-72, Math.min(72, -hitPoint.z * 1000));
          const rz = Math.max(55, Math.min(200, hitPoint.y * 1000 + 18));
          const rad = Math.hypot(rx, ry);
          const scale = rad > 72 ? 72 / rad : 1;
          const nx = Math.round(rx * scale);
          const ny = Math.round(ry * scale);
          const nz = Math.round(rz);
          if (deltaH.updatePose(nx, ny, nz, stateRef.current.toolActive, stateRef.current.gripperOpen)) {
            setDeltaPos([nx, ny, nz]);
          }
        }
        return;
      }

      if (draggingScara && scaraH) {
        updatePointer(ev);
        raycaster.setFromCamera(pointer, camera);
        if (raycaster.ray.intersectPlane(dragPlane, hitPoint)) {
          const rx = hitPoint.x * 1000;
          const ry = -hitPoint.z * 1000;
          const rz = Math.max(32, Math.min(150, hitPoint.y * 1000));
          const dx = rx - 62;
          const rad = Math.hypot(dx, ry);
          const clampedRad = Math.max(48, Math.min(276, rad));
          const scale = rad > 1e-3 ? clampedRad / rad : 1;
          const nx = Math.round(62 + dx * scale);
          const ny = Math.round(ry * scale);
          const nz = Math.round(rz);
          if (
            scaraH.updatePose(
              nx,
              ny,
              nz,
              stateRef.current.scaraPhi,
              stateRef.current.scaraElbowRight,
              stateRef.current.toolActive,
              stateRef.current.gripperOpen
            )
          ) {
            setScaraPos([nx, ny, nz]);
          }
        }
        return;
      }

      if (draggingDof6Joint !== null && dof6H) {
        const deltaDeg = (ev.clientX - dragStartX) * 0.6;
        const clamped = Math.max(-135, Math.min(135, Math.round(dragStartVal + deltaDeg)));
        setDof6Joints((prev) => {
          const next = [...prev] as [number, number, number, number, number, number];
          next[draggingDof6Joint!] = clamped;
          return next;
        });
      }
    };

    const onPointerUp = () => {
      if (draggingDelta || draggingScara || draggingDof6Joint !== null) {
        draggingDelta = false;
        draggingScara = false;
        draggingDof6Joint = null;
        controls.enabled = true;
        setDragHint(null);
      }
    };

    // Click-to-select conveyor part: only counts as a click if the pointer barely moved (so orbit/pan doesn't select)
    setSelectedGroup(null);
    let clickDown: { x: number; y: number; id: number } | null = null;
    const activePointers = new Set<number>();
    const onClickDown = (ev: PointerEvent) => {
      activePointers.add(ev.pointerId);
      // Only a lone primary-button/finger press can become a click (multi-touch pinch/rotate never selects)
      clickDown =
        activePointers.size === 1 && ev.isPrimary && ev.button === 0
          ? { x: ev.clientX, y: ev.clientY, id: ev.pointerId }
          : null;
    };
    const onClickCancel = (ev: PointerEvent) => {
      activePointers.delete(ev.pointerId);
      clickDown = null;
    };
    const isDeepVisible = (o: THREE.Object3D) => {
      for (let n: THREE.Object3D | null = o; n; n = n.parent) if (!n.visible) return false;
      return true;
    };
    const onClickUp = (ev: PointerEvent) => {
      const d = clickDown;
      clickDown = null;
      activePointers.delete(ev.pointerId);
      if (!d || d.id !== ev.pointerId || !convH || !guideOnRef.current) return;
      if (Math.hypot(ev.clientX - d.x, ev.clientY - d.y) >= 5) return;
      updatePointer(ev);
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(convH.pickables, false);
      for (const h of hits) {
        if (!isDeepVisible(h.object)) continue;
        let n: THREE.Object3D | null = h.object;
        while (n && !n.userData.partGroup) n = n.parent;
        if (n) {
          setSelectedGroup(n.userData.partGroup as string);
          return;
        }
      }
      setSelectedGroup(null);
    };
    renderer.domElement.addEventListener("pointerdown", onClickDown);
    renderer.domElement.addEventListener("pointerup", onClickUp);
    renderer.domElement.addEventListener("pointercancel", onClickCancel);

    renderer.domElement.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerUp);

    // Resize observer
    const ro = new ResizeObserver(() => {
      if (!container) return;
      const w = container.clientWidth || 640;
      const h = container.clientHeight || 400;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    ro.observe(container);

    // Animation loop
    let raf = 0;
    let inView = false;
    let lastT = performance.now();
    let demoT = 0;
    let sensorUiAccum = 0;

    const animate = (now: number) => {
      raf = 0;
      if (document.hidden || !inView || !alive) return;
      raf = requestAnimationFrame(animate);
      const dt = Math.min(0.05, (now - lastT) / 1000);
      lastT = now;
      const st = stateRef.current;

      if (deltaH) {
        if (st.autoDemo && !draggingDelta) {
          demoT += dt;
          // Cycle smoothly over the 3 pucks on DELTA_02: dip right down to Z_eff = 58 mm (Z_tcp = 20 mm) to grab each puck!
          const bowls: [number, number][] = [[-32, -10], [6, -28], [42, -10]];
          const phase = (demoT * 0.45) % 3;
          const idx = Math.floor(phase);
          const u = phase - idx; // 0..1 within one bowl visit
          const cur = bowls[idx];
          const nxt = bowls[(idx + 1) % 3];
          let x: number, y: number, z: number, grip: number;
          if (u < 0.35) {
            // Dip down onto puck
            const k = Math.sin((u / 0.35) * Math.PI);
            x = cur[0];
            y = cur[1];
            z = 148 - k * 90; // dips to Z_eff = 58 mm (Z_tcp = 20 mm — right on puck!)
            grip = u > 0.17 ? 0.15 : 0.85;
          } else {
            // Smooth transit arc to next puck
            const t = (u - 0.35) / 0.65;
            const s = t * t * (3 - 2 * t);
            x = cur[0] + (nxt[0] - cur[0]) * s;
            y = cur[1] + (nxt[1] - cur[1]) * s;
            z = 148 + Math.sin(t * Math.PI) * 28;
            grip = 0.85;
          }
          deltaH.updatePose(x, y, z, u < 0.35 && u > 0.12, grip);
        } else {
          deltaH.updatePose(
            st.deltaPos[0],
            st.deltaPos[1],
            st.deltaPos[2],
            st.toolActive,
            st.gripperOpen
          );
        }
      }

      if (scaraH) {
        if (st.autoDemo && !draggingScara) {
          demoT += dt;
          // Cycle smoothly across the 3 R/G/B pucks in SCARA_11 (R=195 mm from J1=(62,0) at -32°, 0°, +32°)
          const pucks: [number, number][] = [
            [227.4, -103.3],
            [257.0, 0.0],
            [227.4, 103.3],
          ];
          const phase = (demoT * 0.42) % 3;
          const idx = Math.floor(phase);
          const u = phase - idx;
          const cur = pucks[idx];
          const nxt = pucks[(idx + 1) % 3];
          let x: number, y: number, z: number, grip: number;
          if (u < 0.38) {
            const k = Math.sin((u / 0.38) * Math.PI);
            x = cur[0];
            y = cur[1];
            z = 115 - k * 97; // dips cleanly down to Z = 18 mm right onto puck!
            grip = u > 0.19 ? 0.12 : 0.85;
          } else {
            const t = (u - 0.38) / 0.62;
            const s = t * t * (3 - 2 * t);
            x = cur[0] + (nxt[0] - cur[0]) * s;
            y = cur[1] + (nxt[1] - cur[1]) * s;
            z = 115 + Math.sin(t * Math.PI) * 24;
            grip = 0.85;
          }
          scaraH.updatePose(x, y, z, st.scaraPhi, st.scaraElbowRight, u < 0.38 && u > 0.12, grip);
        } else {
          scaraH.updatePose(
            st.scaraPos[0],
            st.scaraPos[1],
            st.scaraPos[2],
            st.scaraPhi,
            st.scaraElbowRight,
            st.toolActive,
            st.gripperOpen
          );
        }
      }

      if (dof6H) {
        if (st.autoDemo && draggingDof6Joint === null) {
          demoT += dt;
          dof6H.updateJoints(
            [
              Math.sin(demoT * 0.9) * 55,
              22 + Math.sin(demoT * 1.3) * 18,
              -38 + Math.cos(demoT * 1.3) * 28,
              Math.sin(demoT * 1.7) * 45,
              -15 + Math.sin(demoT * 1.5) * 40,
              Math.sin(demoT * 2.0) * 60,
            ],
            st.toolActive,
            0.5 + 0.45 * Math.sin(demoT * 2.5)
          );
        } else {
          dof6H.updateJoints(st.dof6Joints, st.toolActive, st.gripperOpen);
        }
      }

      if (convH) {
        const spd = st.convRunning ? st.convSpeed : 0;
        const status = convH.step(dt, spd);
        sensorUiAccum += dt;
        if (sensorUiAccum > 0.12) {
          sensorUiAccum = 0;
          convSensorListenerRef.current?.(status);
        }
      }

      if (houseH) {
        houseH.step(dt, st.houseState);
      }

      if (hexH) {
        hexH.step(dt, st.hexWalk);
      }

      if (asrsH) asrsH.step(dt, st.autoDemo, st.asrsSlot);

      if (stewartH) {
        if (st.stewartWave) {
          demoT += dt;
          const wx = Math.sin(demoT * 0.7) * 10;
          const wy = Math.cos(demoT * 0.55) * 10;
          const wz = Math.sin(demoT * 1.15) * 14;
          const wRoll = Math.sin(demoT * 0.95) * 12;
          const wPitch = Math.cos(demoT * 0.8) * 11;
          const wYaw = Math.sin(demoT * 0.45) * 14;
          stewartH.updatePose(wx, wy, wz, wRoll, wPitch, wYaw);
        } else {
          const p = st.stewartPose;
          stewartH.updatePose(p.x, p.y, p.z, p.roll, p.pitch, p.yaw);
        }
      }

      controls.autoRotate =
        st.showcaseOrbit && !draggingDelta && !draggingScara && draggingDof6Joint === null;
      controls.update();
      renderer.render(scene, camera);
    };
    const syncAnimation = () => {
      if (document.hidden || !inView || !alive) {
        cancelAnimationFrame(raf);
        raf = 0;
      } else if (!raf) {
        lastT = performance.now();
        raf = requestAnimationFrame(animate);
      }
    };
    const observer = new IntersectionObserver(entries => {
      inView = entries.some(entry => entry.isIntersecting);
      syncAnimation();
    });
    observer.observe(container);
    document.addEventListener("visibilitychange", syncAnimation);

    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", syncAnimation);
      alive = false;
      cancelAnimationFrame(raf);
      ro.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onPointerDown);
      renderer.domElement.removeEventListener("pointerdown", onClickDown);
      renderer.domElement.removeEventListener("pointerup", onClickUp);
      renderer.domElement.removeEventListener("pointercancel", onClickCancel);
      renderer.domElement.removeEventListener("webglcontextlost", onContextLost);
      renderer.domElement.removeEventListener("webglcontextrestored", onContextRestored);
      convH?.dispose();
      convHRef.current = null;
      setSelectedGroup(null);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      window.removeEventListener("pointercancel", onPointerUp);
      // Dispose non-cached geometries and all materials owned by this scene to prevent GPU leaks
      const seenMat = new Set<THREE.Material>();
      const seenGeo = new Set<THREE.BufferGeometry>();
      scene.traverse((obj) => {
        const mesh = obj as THREE.Mesh;
        if (mesh.geometry && !mesh.geometry.userData?.isCachedStl && !seenGeo.has(mesh.geometry)) {
          seenGeo.add(mesh.geometry);
          mesh.geometry.dispose();
        }
        if (mesh.material) {
          const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
          for (const mat of mats) {
            if (!seenMat.has(mat)) {
              seenMat.add(mat);
              mat.dispose();
            }
          }
        }
      });
      workbenchEnv.dispose();
      envRef.current = null;
      sceneRef.current = null;
      controls.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [machineId, configKey]);

  const toolButtonLabel =
    machineId === "delta" || machineId === "scara"
      ? (machineId === "delta" ? config.delta.tool : config.scara.tool) === "suction"
        ? toolActive
          ? "Vakuum: TÆNDT"
          : "Tænd Vakuum"
        : (machineId === "delta" ? config.delta.tool : config.scara.tool) === "magnet"
        ? toolActive
          ? "Elektromagnet: TÆNDT"
          : "Tænd Elektromagnet"
        : (machineId === "delta" ? config.delta.tool : config.scara.tool) === "pen"
        ? toolActive
          ? "Tegn-spor: TÆNDT"
          : "Start Tegn-spor"
        : null
      : machineId === "dof6" && config.dof6.tool === "suction"
      ? toolActive
        ? "Vakuum: TÆNDT"
        : "Tænd Vakuum"
      : null;

  return (
    <div
      className={`relative flex flex-col overflow-hidden bg-[#0b1120] ${
        fullscreen ? "h-screen w-screen" : "h-full w-full"
      }`}
    >
      {/* WebGL Canvas */}
      <div
        ref={mountRef}
        aria-label={`Interaktiv 3D-model for ${machineId}`}
        className="h-full w-full cursor-grab active:cursor-grabbing"
      />

      {loadError && !loadingStl && (
        <div className="absolute inset-0 flex items-center justify-center bg-[#0b1120]/85 p-4 text-center backdrop-blur-sm">
          <div className="max-w-sm rounded-2xl border border-rose-500/40 bg-slate-950/95 px-4 py-3 text-xs text-rose-200 shadow-xl">
            <div className="font-bold text-rose-300">3D-visning utilgængelig</div>
            <p className="mt-1 opacity-90">{loadError}</p>
          </div>
        </div>
      )}

      {loadingStl && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-[#0b1120]/70 backdrop-blur-sm">
          <div className="flex items-center gap-2.5 rounded-2xl border border-sky-400/30 bg-slate-950/90 px-4 py-2.5 text-xs font-semibold text-sky-200 shadow-xl">
            <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-sky-400 border-t-transparent" />
            Indlæser ægte OpenCASCADE 3D-model...
          </div>
        </div>
      )}

      {/* Top Overlay Toolbar */}
      <div className="pointer-events-none absolute top-3 right-3 left-3 flex flex-wrap items-center justify-between gap-2">
        <div className="pointer-events-auto flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-400/35 bg-slate-950/80 px-3 py-1 text-[11px] font-bold text-sky-300 backdrop-blur-md">
            <Sparkles className="h-3 w-3" />
            {dragHint ??
              (machineId === "delta"
                ? "3D Interaktiv · Træk i kuglen eller drej 360°"
                : machineId === "scara"
                ? "3D Interaktiv · Træk i SCARA TCP eller kør Pick & Place Demo"
                : machineId === "asrs"
                ? "3D Interaktiv · AS/RS Rev E (100% printet reol) · X → Z → Y"
                : machineId === "stewart"
                ? "3D Interaktiv · 6-DOF Stewart Hexapod (Bølgekompensering & 6-Akset IK)"
                : machineId === "hexapod"
                ? "3D Interaktiv · 18-DOF Live Gangart, Kropshøjde & Pitch/Roll"
                : machineId === "dof6"
                ? "3D Interaktiv · Træk i messing-led eller drej 360°"
                : machineId === "conveyor"
                ? "3D Interaktiv · Live sensorer & bånd"
                : "3D Interaktiv · Styr dør, vindue, blæser & lys")}
          </span>
        </div>

        <div className="pointer-events-auto flex items-center gap-1.5">
          {machineId === "asrs" && (
            <label className="rounded-xl border border-violet-400/40 bg-slate-950/90 px-2 py-1 text-[11px] text-violet-200">
              Næste palle {" "}
              <select aria-label="AS/RS reolplads til næste cyklus" value={asrsSlot}
                onChange={(event) => setAsrsSlot(Number(event.target.value))}
                className="bg-slate-900 text-violet-200">
                {[0, 1, 2, 3, 5, 7].map((slot, index) => (
                  <option key={slot} value={index}>C{slot % 3 + 1} · L{Math.floor(slot / 3) + 1}</option>
                ))}
              </select>
            </label>
          )}
          {machineId === "stewart" && (
            <button
              type="button"
              onClick={() => setStewartWave((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md transition cursor-pointer ${
                stewartWave
                  ? "border-cyan-400/60 bg-cyan-500/20 text-cyan-200"
                  : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
              }`}
            >
              {stewartWave ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
              {stewartWave ? "Pause" : "Bølge-Demo"}
            </button>
          )}
          {machineId === "hexapod" && (
            <button
              type="button"
              onClick={() => setHexWalk((w) => ({ ...w, walking: !w.walking }))}
              className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md transition cursor-pointer ${
                hexWalk.walking
                  ? "border-emerald-400/50 bg-emerald-500/20 text-emerald-200"
                  : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
              }`}
            >
              {hexWalk.walking ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
              {hexWalk.walking ? "Pause" : "Gå"}
            </button>
          )}
          {(machineId === "delta" || machineId === "scara" || machineId === "dof6" || machineId === "asrs") && (
            <button
              type="button"
              onClick={() => setAutoDemo((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md transition cursor-pointer ${
                autoDemo
                  ? "border-emerald-400/50 bg-emerald-500/20 text-emerald-200"
                  : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
              }`}
            >
              {autoDemo ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
              Demo
            </button>
          )}

          <button
            type="button"
            onClick={() => setHudOpen((o) => !o)}
            className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md transition cursor-pointer ${
              hudOpen
                ? "border-sky-400/60 bg-sky-500/25 text-sky-200"
                : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
            }`}
          >
            <Sliders className="h-3 w-3" />
            Aktuatorer
          </button>

          <button
            type="button"
            onClick={() => setShowcaseOrbit((v) => !v)}
            title="Showcase auto-orbit (360° drejebord)"
            className={`inline-flex items-center justify-center rounded-xl border p-1.5 backdrop-blur-md transition cursor-pointer ${
              showcaseOrbit
                ? "border-sky-400/60 bg-sky-500/25 text-sky-200"
                : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
            }`}
          >
            <Orbit className="h-3.5 w-3.5" />
          </button>

          {machineId === "conveyor" && (
            <button
              type="button"
              onClick={() => setGuideOn((v) => !v)}
              title="Interaktiv samle-guide (trin, eksplosion, klik dele af/på)"
              aria-label="Samle-guide"
              aria-pressed={guideOn}
              className={`inline-flex items-center gap-1 rounded-xl border px-2.5 py-1 text-[11px] font-bold backdrop-blur-md transition cursor-pointer ${
                guideOn
                  ? "border-sky-400/60 bg-sky-500/25 text-sky-200"
                  : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
              }`}
            >
              <Layers className="h-3 w-3" />
              Samle-guide
            </button>
          )}

          {machineId === "conveyor" && (
            <button
              type="button"
              onClick={() => setShowFasteners((v) => !v)}
              title={showFasteners ? "Skjul skruer, møtrikker, T-nuts og skiver" : "Vis skruer, møtrikker, T-nuts og skiver"}
              aria-label="Skruer"
              aria-pressed={showFasteners}
              className={`inline-flex items-center gap-1 rounded-xl border px-2 py-1 text-[11px] font-bold backdrop-blur-md transition cursor-pointer ${
                showFasteners
                  ? "border-amber-400/60 bg-amber-500/20 text-amber-200"
                  : "border-white/15 bg-slate-950/80 text-slate-400 hover:border-sky-400/50"
              }`}
            >
              <Wrench className="h-3 w-3" />
              Skruer
            </button>
          )}

          <button
            type="button"
            onClick={() => setShowCables((v) => !v)}
            title={showCables ? "Skjul kabler" : "Vis kabler"}
            className={`inline-flex items-center justify-center rounded-xl border p-1.5 backdrop-blur-md transition cursor-pointer ${
              showCables
                ? "border-emerald-400/50 bg-emerald-500/20 text-emerald-200"
                : "border-white/15 bg-slate-950/80 text-slate-400 hover:border-sky-400/50"
            }`}
          >
            <Cable className="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            onClick={() => setDarkLab((v) => !v)}
            title={darkLab ? "Tænd værkstedslys" : "Sluk værkstedslys (nat-tilstand)"}
            className={`inline-flex items-center justify-center rounded-xl border p-1.5 backdrop-blur-md transition cursor-pointer ${
              darkLab
                ? "border-amber-400/60 bg-amber-500/25 text-amber-200"
                : "border-white/15 bg-slate-950/80 text-slate-200 hover:border-sky-400/50"
            }`}
          >
            {darkLab ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
          </button>

          <button
            type="button"
            onClick={() => resetCamRef.current()}
            title="Nulstil kamera"
            className="inline-flex items-center justify-center rounded-xl border border-white/15 bg-slate-950/80 p-1.5 text-slate-200 backdrop-blur-md transition hover:border-sky-400/50 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>

          {!fullscreen && onOpenNewWindow && (
            <button
              type="button"
              onClick={onOpenNewWindow}
              title="Åbn 3D-simulering i nyt fuldskærmsvindue"
              className="inline-flex items-center gap-1 rounded-xl border border-sky-400/50 bg-sky-500/20 px-2.5 py-1 text-[11px] font-bold text-sky-200 backdrop-blur-md transition hover:bg-sky-500/35 cursor-pointer"
            >
              <Maximize2 className="h-3 w-3" />
              Nyt vindue
            </button>
          )}
        </div>
      </div>

      {/* Conveyor Assembly Guide Panel (left side, clear of model centre) */}
      {machineId === "conveyor" && guideOn && (() => {
        const stepGroups = CONVEYOR_PART_GROUPS.filter((g) => g.step === guideStep);
        const sel = CONVEYOR_PART_GROUPS.find((g) => g.id === selectedGroup) ?? null;
        const toggleGroup = (id: string) =>
          setHiddenGroups((prev) => {
            const next = new Set(prev);
            if (next.has(id)) next.delete(id);
            else next.add(id);
            return next;
          });
        return (
          <>
            <div className="absolute top-14 left-3 z-20 max-h-[70%] w-60 overflow-y-auto rounded-2xl border border-white/15 bg-slate-950/90 p-3 text-xs text-slate-100 shadow-2xl backdrop-blur-xl">
              <div className="mb-2 flex items-center justify-between border-b border-white/10 pb-1.5">
                <span className="font-bold text-sky-300">Samle-guide</span>
                <button
                  type="button"
                  onClick={() => setGuideOn(false)}
                  title="Luk"
                  aria-label="Luk samle-guide"
                  className="rounded p-0.5 text-slate-400 hover:text-white cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>

              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold">Trin</span>
                <span className="font-mono text-sky-300">{guideStep} / 6</span>
              </div>
              <div className="mt-1 flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setGuideStep((s) => Math.max(1, s - 1))}
                  disabled={guideStep <= 1}
                  title="Forrige trin"
                  aria-label="Forrige trin"
                  className="rounded-lg border border-white/15 bg-slate-800 p-1 text-slate-100 hover:border-sky-400/60 disabled:opacity-35 cursor-pointer"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </button>
                <input
                  type="range"
                  min={1}
                  max={6}
                  step={1}
                  value={guideStep}
                  onChange={(e) => setGuideStep(Number(e.target.value))}
                  aria-label="Samletrin"
                  className="h-1.5 min-w-0 flex-1 accent-sky-400 cursor-pointer"
                />
                <button
                  type="button"
                  onClick={() => setGuideStep((s) => Math.min(6, s + 1))}
                  disabled={guideStep >= 6}
                  title="Næste trin"
                  aria-label="Næste trin"
                  className="rounded-lg border border-white/15 bg-slate-800 p-1 text-slate-100 hover:border-sky-400/60 disabled:opacity-35 cursor-pointer"
                >
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
              <p className="mt-1.5 leading-snug text-slate-300">
                {stepGroups.map((g) => (
                  <span key={g.id} className="block">
                    <b className="text-slate-100">{g.label}:</b> {g.desc}
                  </span>
                ))}
              </p>
              <button
                type="button"
                onClick={() => setGuideStep(6)}
                className={`mt-1.5 w-full rounded-lg border px-2 py-1 text-[11px] font-bold cursor-pointer ${
                  guideStep === 6
                    ? "border-sky-400/60 bg-sky-500/25 text-sky-200"
                    : "border-white/15 bg-slate-800 text-slate-100 hover:border-sky-400/60"
                }`}
              >
                Vis alle (Komplet)
              </button>

              <div className="mt-3 flex items-center justify-between text-[11px]">
                <span className="font-semibold">Eksplosion</span>
                <span className="flex items-center gap-1.5">
                  <span className="font-mono text-sky-300">{explodePct} %</span>
                  <button
                    type="button"
                    onClick={() => setExplodePct(0)}
                    disabled={explodePct === 0}
                    title="Nulstil eksplosion (0 %)"
                  aria-label="Nulstil eksplosion"
                    className="rounded border border-white/15 bg-slate-800 px-1 py-0.5 text-[10px] hover:border-sky-400/60 disabled:opacity-35 cursor-pointer"
                  >
                    <RotateCcw className="h-3 w-3" />
                  </button>
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={explodePct}
                onChange={(e) => setExplodePct(Number(e.target.value))}
                aria-label="Eksplosion"
                className="mt-1 h-1.5 w-full accent-sky-400 cursor-pointer"
              />

              <div className="mt-3 flex items-center justify-between text-[11px]">
                <span className="font-semibold">Klik dele af/på</span>
                {hiddenGroups.size > 0 && (
                  <button
                    type="button"
                    onClick={() => setHiddenGroups(new Set())}
                    className="rounded border border-sky-400/50 bg-sky-500/20 px-1.5 py-0.5 text-[10px] font-bold text-sky-200 cursor-pointer"
                  >
                    Vis alle
                  </button>
                )}
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {CONVEYOR_PART_GROUPS.map((g) => {
                  const hidden = hiddenGroups.has(g.id);
                  const future = g.step > guideStep;
                  return (
                    <button
                      type="button"
                      key={g.id}
                      onClick={() => toggleGroup(g.id)}
                      title={`Trin ${g.step}: ${g.label}${future ? " (endnu ikke samlet)" : ""}`}
                      aria-pressed={!hidden}
                      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold cursor-pointer ${
                        hidden
                          ? "border-white/10 bg-slate-900 text-slate-500 line-through"
                          : selectedGroup === g.id
                          ? "border-sky-300 bg-sky-500/30 text-sky-100"
                          : "border-white/20 bg-slate-800 text-slate-100 hover:border-sky-400/60"
                      } ${future && !hidden ? "opacity-55" : ""}`}
                    >
                      {hidden || future ? <EyeOff className="h-2.5 w-2.5" /> : <Eye className="h-2.5 w-2.5" />}
                      {g.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {sel && (
              <div className="absolute bottom-14 left-1/2 z-20 flex max-w-[92%] -translate-x-1/2 items-center gap-2 rounded-full border border-sky-400/50 bg-slate-950/92 py-1 pr-1.5 pl-3 text-[11px] text-slate-100 shadow-xl backdrop-blur-xl">
                <span className="truncate font-bold text-sky-200">{sel.label}</span>
                <button
                  type="button"
                  onClick={() => {
                    toggleGroup(sel.id);
                    setSelectedGroup(null);
                  }}
                  className="rounded-full border border-white/20 bg-slate-800 px-2 py-0.5 text-[10px] font-bold hover:border-sky-400/60 cursor-pointer"
                >
                  Skjul denne del
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedGroup(null)}
                  title="Fjern markering"
                  aria-label="Fjern markering"
                  className="rounded-full p-0.5 text-slate-300 hover:text-white cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
          </>
        );
      })()}

      {/* Live Conveyor Sensor Readout Bar (isolated component to avoid 8 Hz root re-renders) */}
      {machineId === "conveyor" && (
        <ConveyorSensorsHud
          sensorsConfig={config.conveyor.sensors}
          listenerRef={convSensorListenerRef}
        />
      )}

      {/* Interactive Actuator Control Panel (HUD) — hidden for ASRS (controlled from top bar) */}
      {hudOpen && machineId !== "asrs" && (
        <div className="absolute right-3 bottom-3 z-20 max-h-[75%] w-64 overflow-y-auto rounded-2xl border border-white/15 bg-slate-950/88 p-3.5 text-xs text-slate-100 shadow-2xl backdrop-blur-xl">
          <div className="mb-2.5 flex items-center justify-between border-b border-white/10 pb-2">
            <span className="font-bold text-sky-300">Aktuator-styring</span>
            <button
              type="button"
              onClick={() => setHudOpen(false)}
              className="rounded p-0.5 text-slate-400 hover:text-white cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>

          {machineId === "delta" && (
            <div className="space-y-2.5">
              {(["X", "Y", "Z"] as const).map((axis, idx) => (
                <div key={axis}>
                  <div className="flex justify-between text-[11px]">
                    <span>{axis}-position</span>
                    <span className="font-mono text-sky-300">{deltaPos[idx]} mm</span>
                  </div>
                  <input
                    type="range"
                    min={idx === 2 ? 55 : -68}
                    max={idx === 2 ? 200 : 68}
                    value={deltaPos[idx]}
                    onChange={(e) => {
                      setAutoDemo(false);
                      const v = Number(e.target.value);
                      setDeltaPos((p) => {
                        const n = [...p] as [number, number, number];
                        n[idx] = v;
                        return n;
                      });
                    }}
                    className="w-full accent-sky-400"
                  />
                </div>
              ))}

              {config.delta.tool === "gripper" ? (
                <div>
                  <div className="flex justify-between text-[11px]">
                    <span>SG90 Griber</span>
                    <span className="font-mono text-emerald-300">
                      {Math.round(gripperOpen * 100)} %
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={Math.round(gripperOpen * 100)}
                    onChange={(e) => setGripperOpen(Number(e.target.value) / 100)}
                    className="w-full accent-emerald-400"
                  />
                </div>
              ) : (
                toolButtonLabel && (
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => setToolActive((a) => !a)}
                      className={`flex-1 rounded-xl py-1.5 font-bold transition cursor-pointer ${
                        toolActive
                          ? "bg-emerald-500 text-slate-950"
                          : "bg-slate-800 text-slate-200 hover:bg-slate-700"
                      }`}
                    >
                      {toolButtonLabel}
                    </button>
                    {config.delta.tool === "pen" && (
                      <button
                        type="button"
                        onClick={() => clearTrailRef.current()}
                        className="rounded-xl bg-slate-800 px-2.5 py-1.5 text-[11px] hover:bg-slate-700 cursor-pointer"
                      >
                        Ryd
                      </button>
                    )}
                  </div>
                )
              )}
            </div>
          )}

          {machineId === "scara" && (
            <div className="space-y-2.5">
              {(
                [
                  ["X", 115, 330],
                  ["Y", -220, 220],
                  ["Z", 32, 150],
                ] as const
              ).map(([axis, minV, maxV], idx) => (
                <div key={axis}>
                  <div className="flex justify-between text-[11px]">
                    <span>{axis}-position</span>
                    <span className="font-mono text-violet-300">{scaraPos[idx]} mm</span>
                  </div>
                  <input
                    type="range"
                    min={minV}
                    max={maxV}
                    value={scaraPos[idx]}
                    onChange={(e) => {
                      setAutoDemo(false);
                      const v = Number(e.target.value);
                      setScaraPos((p) => {
                        const n = [...p] as [number, number, number];
                        n[idx] = v;
                        return n;
                      });
                    }}
                    className="w-full accent-violet-400"
                  />
                </div>
              ))}

              <div>
                <div className="flex justify-between text-[11px]">
                  <span>J4 Orientering (Phi)</span>
                  <span className="font-mono text-violet-300">{scaraPhi}°</span>
                </div>
                <input
                  type="range"
                  min={-180}
                  max={180}
                  value={scaraPhi}
                  onChange={(e) => {
                    setAutoDemo(false);
                    setScaraPhi(Number(e.target.value));
                  }}
                  className="w-full accent-violet-400"
                />
              </div>

              <button
                type="button"
                onClick={() => setScaraElbowRight((r) => !r)}
                className="flex w-full items-center justify-between rounded-xl border border-violet-400/35 bg-violet-500/15 px-2.5 py-1.5 text-[11px] font-bold text-violet-200 transition hover:bg-violet-500/25 cursor-pointer"
              >
                <span>IK Albue-konfiguration</span>
                <span>{scaraElbowRight ? "Højre" : "Venstre"}</span>
              </button>

              {config.scara.tool === "gripper" ? (
                <div>
                  <div className="flex justify-between text-[11px]">
                    <span>SG90 Parallelgriber</span>
                    <span className="font-mono text-emerald-300">
                      {Math.round(gripperOpen * 100)} %
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={Math.round(gripperOpen * 100)}
                    onChange={(e) => setGripperOpen(Number(e.target.value) / 100)}
                    className="w-full accent-emerald-400"
                  />
                </div>
              ) : (
                toolButtonLabel && (
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => setToolActive((a) => !a)}
                      className={`flex-1 rounded-xl py-1.5 font-bold transition cursor-pointer ${
                        toolActive
                          ? "bg-emerald-500 text-slate-950"
                          : "bg-slate-800 text-slate-200 hover:bg-slate-700"
                      }`}
                    >
                      {toolButtonLabel}
                    </button>
                    {config.scara.tool === "pen" && (
                      <button
                        type="button"
                        onClick={() => clearTrailRef.current()}
                        className="rounded-xl bg-slate-800 px-2.5 py-1.5 text-[11px] hover:bg-slate-700 cursor-pointer"
                      >
                        Ryd
                      </button>
                    )}
                  </div>
                )
              )}
            </div>
          )}

          {machineId === "stewart" && (
            <div className="space-y-2.5">
              <button
                type="button"
                onClick={() => setStewartWave((v) => !v)}
                className={`flex w-full items-center justify-center gap-1.5 rounded-xl py-1.5 font-bold transition cursor-pointer ${
                  stewartWave
                    ? "bg-rose-500/80 text-white hover:bg-rose-500"
                    : "bg-cyan-500 text-slate-950 hover:bg-cyan-400"
                }`}
              >
                {stewartWave ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                {stewartWave ? "Pause Bølge-Demo" : "Start Bølge-Demo"}
              </button>

              {(
                [
                  ["x", "X (Surge)", -26, 26, "mm"],
                  ["y", "Y (Sway)", -26, 26, "mm"],
                  ["z", "Z (Heave)", -22, 22, "mm"],
                  ["roll", "Roll (Krængning)", -16, 16, "°"],
                  ["pitch", "Pitch (Nik)", -16, 16, "°"],
                  ["yaw", "Yaw (Gir)", -22, 22, "°"],
                ] as const
              ).map(([key, label, minV, maxV, unit]) => (
                <div key={key}>
                  <div className="flex justify-between text-[11px]">
                    <span>{label}</span>
                    <span className="font-mono text-cyan-300">
                      {stewartPose[key]} {unit}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={minV}
                    max={maxV}
                    value={stewartPose[key]}
                    onChange={(e) => {
                      setStewartWave(false);
                      const v = Number(e.target.value);
                      setStewartPose((p) => ({ ...p, [key]: v }));
                    }}
                    className="w-full accent-cyan-400"
                  />
                </div>
              ))}

              <button
                type="button"
                onClick={() => {
                  setStewartWave(false);
                  setStewartPose({ x: 0, y: 0, z: 0, roll: 0, pitch: 0, yaw: 0 });
                }}
                className="w-full rounded-xl bg-slate-800 py-1 text-[11px] font-semibold text-slate-300 transition hover:bg-slate-700 cursor-pointer"
              >
                Nulstil 6-DOF (Neutral)
              </button>
            </div>
          )}

          {machineId === "hexapod" && (
            <div className="space-y-2.5">
              <button
                type="button"
                onClick={() => setHexWalk((w) => ({ ...w, walking: !w.walking }))}
                className={`flex w-full items-center justify-center gap-1.5 rounded-xl py-1.5 font-bold transition cursor-pointer ${
                  hexWalk.walking
                    ? "bg-rose-500/80 text-white hover:bg-rose-500"
                    : "bg-emerald-500 text-slate-950 hover:bg-emerald-400"
                }`}
              >
                {hexWalk.walking ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                {hexWalk.walking ? "Pause Gang" : "Start Gang"}
              </button>

              <div>
                <div className="mb-1 text-[11px] font-semibold text-slate-300">Gangart</div>
                <div className="grid grid-cols-3 gap-1">
                  {(
                    [
                      ["tripod", "Tripod"],
                      ["wave", "Wave"],
                      ["ripple", "Ripple"],
                    ] as const
                  ).map(([gaitId, label]) => (
                    <button
                      type="button"
                      key={gaitId}
                      onClick={() => setHexWalk((w) => ({ ...w, gait: gaitId }))}
                      className={`rounded-lg border px-2 py-1 text-[11px] font-bold transition cursor-pointer ${
                        hexWalk.gait === gaitId
                          ? "border-orange-400/70 bg-orange-500/25 text-orange-200"
                          : "border-white/10 bg-slate-800/80 text-slate-300 hover:border-white/25"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[11px]">
                  <span>Kropshøjde</span>
                  <span className="font-mono text-orange-300">
                    {Math.round(
                      (config.hexapod.variant === "carrier"
                        ? 235
                        : config.hexapod.variant === "heavy"
                        ? 105
                        : 68) * hexWalk.bodyHeight
                    )}{" "}
                    mm
                  </span>
                </div>
                <input
                  type="range"
                  min={68}
                  max={122}
                  value={Math.round(hexWalk.bodyHeight * 100)}
                  onChange={(e) =>
                    setHexWalk((w) => ({ ...w, bodyHeight: Number(e.target.value) / 100 }))
                  }
                  className="w-full accent-orange-400"
                />
              </div>

              <div>
                <div className="flex justify-between text-[11px]">
                  <span>Pitch (Nik)</span>
                  <span className="font-mono text-sky-300">{hexWalk.pitchDeg}°</span>
                </div>
                <input
                  type="range"
                  min={-14}
                  max={14}
                  value={hexWalk.pitchDeg}
                  onChange={(e) => setHexWalk((w) => ({ ...w, pitchDeg: Number(e.target.value) }))}
                  className="w-full accent-sky-400"
                />
              </div>

              <div>
                <div className="flex justify-between text-[11px]">
                  <span>Roll (Krængning)</span>
                  <span className="font-mono text-sky-300">{hexWalk.rollDeg}°</span>
                </div>
                <input
                  type="range"
                  min={-14}
                  max={14}
                  value={hexWalk.rollDeg}
                  onChange={(e) => setHexWalk((w) => ({ ...w, rollDeg: Number(e.target.value) }))}
                  className="w-full accent-sky-400"
                />
              </div>

              <button
                type="button"
                onClick={() =>
                  setHexWalk((w) => ({ ...w, bodyHeight: 1.0, pitchDeg: 0, rollDeg: 0 }))
                }
                className="w-full rounded-xl bg-slate-800 py-1 text-[11px] font-semibold text-slate-300 transition hover:bg-slate-700 cursor-pointer"
              >
                Nulstil krop (0° / 0°)
              </button>
            </div>
          )}

          {machineId === "dof6" && (
            <div className="space-y-2">
              {([
                ["J1 Base", -90, 90],
                ["J2 Skulder", 0, 45],
                ["J3 Albue", -75, 0],
                ["J4 Roll", -90, 90],
                ["J5 Pitch", -75, 45],
                ["J6 Tool", -90, 90],
              ] as ReadonlyArray<[string, number, number]>).map(
                ([label, minDeg, maxDeg], idx) => (
                  <div key={label}>
                    <div className="flex justify-between text-[11px]">
                      <span>{label}</span>
                      <span className="font-mono text-sky-300">{dof6Joints[idx]}°</span>
                    </div>
                    <input
                      type="range"
                      min={minDeg}
                      max={maxDeg}
                      value={dof6Joints[idx]}
                      onChange={(e) => {
                        setAutoDemo(false);
                        const v = Number(e.target.value);
                        setDof6Joints((p) => {
                          const n = [...p] as [number, number, number, number, number, number];
                          n[idx] = v;
                          return n;
                        });
                      }}
                      className="w-full accent-sky-400"
                    />
                  </div>
                )
              )}

              {config.dof6.tool === "gripper" ? (
                <div>
                  <div className="flex justify-between text-[11px]">
                    <span>Griber-kæber</span>
                    <span className="font-mono text-emerald-300">
                      {Math.round(gripperOpen * 100)} %
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={Math.round(gripperOpen * 100)}
                    onChange={(e) => setGripperOpen(Number(e.target.value) / 100)}
                    className="w-full accent-emerald-400"
                  />
                </div>
              ) : (
                toolButtonLabel && (
                  <button
                    type="button"
                    onClick={() => setToolActive((a) => !a)}
                    className={`w-full rounded-xl py-1.5 font-bold transition cursor-pointer ${
                      toolActive ? "bg-sky-400 text-slate-950" : "bg-slate-800 text-slate-200"
                    }`}
                  >
                    {toolButtonLabel}
                  </button>
                )
              )}
            </div>
          )}

          {machineId === "conveyor" && (
            <div className="space-y-2.5">
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => setConvRunning((r) => !r)}
                  className={`flex-1 rounded-xl py-1.5 font-bold cursor-pointer ${
                    convRunning ? "bg-rose-500/80 text-white" : "bg-emerald-500 text-slate-950"
                  }`}
                >
                  {convRunning ? "Stop Bånd" : "Start Bånd"}
                </button>
                <button
                  type="button"
                  onClick={() => setConvSpeed((s) => -s)}
                  className="rounded-xl bg-slate-800 px-3 py-1.5 font-semibold hover:bg-slate-700 cursor-pointer"
                >
                  Vend
                </button>
              </div>
              <div>
                <div className="flex justify-between text-[11px]">
                  <span>NEMA 17 Hastighed</span>
                  <span className="font-mono text-sky-300">{convSpeed} mm/s</span>
                </div>
                <input
                  type="range"
                  min={-140}
                  max={140}
                  value={convSpeed}
                  onChange={(e) => setConvSpeed(Number(e.target.value))}
                  className="w-full accent-sky-400"
                />
              </div>
            </div>
          )}

          {machineId === "house" && (
            <div className="space-y-2">
              {(
                [
                  ["doorOpen", "Hoveddør (0–95°)"],
                  ["windowOpen", "Stuevindue (0–65°)"],
                  ["damperOpen", "Tagspjæld (0–90°)"],
                  ["heaterOn", "Varmelegeme (60 % cap)"],
                  ["lightsOn", "WS2812B Rumlys"],
                ] as const
              ).map(([key, label]) => (
                <button
                  type="button"
                  key={key}
                  onClick={() =>
                    setHouseState((h) => ({ ...h, [key]: !h[key] }))
                  }
                  className={`flex w-full items-center justify-between rounded-xl px-2.5 py-1.5 font-semibold transition cursor-pointer ${
                    houseState[key]
                      ? "bg-sky-500/25 text-sky-200 border border-sky-400/40"
                      : "bg-slate-800/80 text-slate-400 border border-transparent"
                  }`}
                >
                  <span>{label}</span>
                  <span>{houseState[key] ? "ÅBEN / TÆNDT" : "LUKKET"}</span>
                </button>
              ))}
              <div>
                <div className="flex justify-between text-[11px]">
                  <span>4010 Blæser PWM</span>
                  <span className="font-mono text-sky-300">{houseState.fanPwm} %</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={houseState.fanPwm}
                  onChange={(e) =>
                    setHouseState((h) => ({ ...h, fanPwm: Number(e.target.value) }))
                  }
                  className="w-full accent-sky-400"
                />
              </div>
              <div className="flex items-center justify-between pt-1">
                <span className="text-[11px]">RGB Farve:</span>
                <div className="flex gap-1.5">
                  {[0x38bdf8, 0x22c55e, 0xf59e0b, 0xf43f5e, 0xa855f7].map((hex) => (
                    <button
                      type="button"
                      key={hex}
                      onClick={() => setHouseState((h) => ({ ...h, rgbHex: hex, lightsOn: true }))}
                      style={{ backgroundColor: `#${hex.toString(16).padStart(6, "0")}` }}
                      className={`h-4 w-4 rounded-full cursor-pointer ${
                        houseState.rgbHex === hex ? "ring-2 ring-white" : ""
                      }`}
                    />
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
