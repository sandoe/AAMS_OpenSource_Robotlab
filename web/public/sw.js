const CACHE_NAME = "aams-robotlab-v2";

// Kun same-origin, 200 OK, "basic", ikke redirected og (for statiske filer) ikke SPA-fallback-HTML.
function cacheable(res, navigation) {
  if (!res || !res.ok || res.type !== "basic" || res.redirected) return false;
  const type = res.headers.get("content-type") || "";
  return navigation ? type.includes("text/html") : !type.includes("text/html");
}

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));

self.addEventListener("activate", event => event.waitUntil((async () => {
  try {
    const keys = await caches.keys();
    // Ryd kun egne gamle versioner; uafhængige caches (fx aams-stl-v1) bevares.
    await Promise.all(keys.filter(key => key.startsWith("aams-robotlab-") && key !== CACHE_NAME).map(key => caches.delete(key)));
  } catch { /* Cache Storage utilgængelig: ingen oprydning nødvendig. */ }
  await self.clients.claim();
})()));

self.addEventListener("fetch", event => {
  const { request } = event;
  if (request.method !== "GET" || request.headers.has("range")) return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  const navigation = request.mode === "navigate";
  const hashed = url.pathname.startsWith("/assets/");
  // /models/ håndteres af stlCache.ts (aams-stl-v1) → undgå dobbelt-lagring.
  if (!navigation && !hashed && !/^\/(renders|previews)\//.test(url.pathname)) return;

  event.respondWith((async () => {
    let cache = null;
    try { cache = await caches.open(CACHE_NAME); } catch { /* Fx privat tilstand. */ }
    const key = navigation ? "/" : request;
    const store = res => {
      if (cache && cacheable(res, navigation)) {
        event.waitUntil(cache.put(key, res.clone()).catch(() => {}));
      }
      return res;
    };
    const network = init => fetch(request, init).then(store);

    // Navigation/HTML: network-first, så nye deploys altid slår igennem; cache kun som offline-fallback.
    if (navigation) {
      try { return await network(); }
      catch {
        const hit = cache && await cache.match("/").catch(() => undefined);
        return hit || Response.error();
      }
    }

    const hit = cache && await cache.match(request).catch(() => undefined);
    if (hit) {
      // Content-hashede /assets/ er immutable → cache-first. Renders/previews har ingen versions-query
      // → stale-while-revalidate så opdaterede billeder dukker op ved næste besøg.
      if (!hashed) event.waitUntil(network({ cache: "no-cache" }).catch(() => {}));
      return hit;
    }
    try { return await network(); } catch { return Response.error(); }
  })());
});
