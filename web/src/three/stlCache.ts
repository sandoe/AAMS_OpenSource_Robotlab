import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";

const loader = new STLLoader();
const cache = new Map<string, Promise<THREE.BufferGeometry>>();

const STL_CACHE = "aams-stl-v2";
const GLOBAL_MODEL_REV = "20261219";

function withModelRev(url: string): string {
  if (url.startsWith("/models/") && !url.includes("?v=")) {
    return `${url}${url.includes("?") ? "&" : "?"}v=${GLOBAL_MODEL_REV}`;
  }
  return url;
}

function parseSTL(buffer: ArrayBuffer): THREE.BufferGeometry {
  const geo = loader.parse(buffer);
  geo.computeVertexNormals();
  geo.userData.isCachedStl = true;
  return geo;
}

// Firebase-rewrite (** → index.html) giver 200 + HTML for manglende filer: må hverken parses eller caches.
function validSTL(res: Response): boolean {
  return res.ok && !(res.headers.get("content-type") ?? "").includes("text/html");
}

async function openStorage(): Promise<Cache | null> {
  try { return typeof caches !== "undefined" ? await caches.open(STL_CACHE) : null; }
  catch { return null; } // Privat tilstand / ikke-sikker kontekst (HTTP).
}

function store(storage: Cache | null, url: string, res: Response): void {
  if (!storage) return;
  try { void storage.put(url, res).catch(() => {}); } catch { /* Valgfri cache. */ }
}

export function loadSTL(rawUrl: string): Promise<THREE.BufferGeometry> {
  const url = withModelRev(rawUrl);
  let p = cache.get(url);
  if (!p) {
    p = (async () => {
      const storage = await openStorage();
      if (storage) {
        try {
          const hit = await storage.match(url);
          if (hit) {
            const geo = parseSTL(await hit.arrayBuffer());
            // Stale-while-revalidate: hent ny udgave til næste besøg.
            void fetch(url, { cache: "no-cache" })
              .then(res => { if (validSTL(res)) store(storage, url, res); })
              .catch(() => {});
            return geo;
          }
        } catch { /* Utilgængelig eller korrupt cache: brug netværk. */ }
      }
      let res: Response;
      try { res = await fetch(url); }
      catch {
        // fetch fejlede (fx netværk/CSP): sidste forsøg via STLLoader's egen loader.
        return new Promise<THREE.BufferGeometry>((resolve, reject) => {
          loader.load(url, geo => { geo.computeVertexNormals(); geo.userData.isCachedStl = true; resolve(geo); }, undefined, reject);
        });
      }
      if (!validSTL(res)) throw new Error(`STL ${url}: HTTP ${res.status} ${res.headers.get("content-type") ?? ""}`.trim());
      const geo = parseSTL(await res.clone().arrayBuffer());
      store(storage, url, res); // Først efter vellykket parse → aldrig korrupte data i cachen.
      return geo;
    })().catch(error => { cache.delete(url); throw error; });
    cache.set(url, p);
  }
  return p;
}

export function makeMesh(
  geo: THREE.BufferGeometry,
  mat: THREE.Material,
  castShadow = true,
  receiveShadow = true
): THREE.Mesh {
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = castShadow;
  mesh.receiveShadow = receiveShadow;
  return mesh;
}
