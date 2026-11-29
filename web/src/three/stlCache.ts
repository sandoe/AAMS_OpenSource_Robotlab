import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";

const loader = new STLLoader();
const cache = new Map<string, Promise<THREE.BufferGeometry>>();

export function loadSTL(url: string): Promise<THREE.BufferGeometry> {
  let p = cache.get(url);
  if (!p) {
    p = new Promise<THREE.BufferGeometry>((resolve, reject) => {
      loader.load(
        url,
        (geo) => {
          geo.computeVertexNormals();
          resolve(geo);
        },
        undefined,
        reject
      );
    });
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
