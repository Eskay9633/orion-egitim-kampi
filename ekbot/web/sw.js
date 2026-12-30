/* Signal Bot service worker.
   Uygulama kabuğu önbelleğe alınır, piyasa verisi her zaman
   ağdan gelir. Ağ yoksa son görünüm korunur. */

const VERSION = "signal-bot-v12";

const SHELL = [
    "/",
    "/static/app.css",
    "/static/app.js",
    "/static/mobile.css",
    "/static/market-ui.js",
    "/manifest.webmanifest",
    "/static/icons/icon-192.png",
    "/static/icons/icon-512.png",
];

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches
            .open(VERSION)
            .then((cache) => cache.addAll(SHELL))
            .then(() => self.skipWaiting())
            .catch(() => self.skipWaiting())
    );
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches
            .keys()
            .then((keys) =>
                Promise.all(
                    keys
                        .filter((key) => key !== VERSION)
                        .map((key) => caches.delete(key))
                )
            )
            .then(() => self.clients.claim())
    );
});

self.addEventListener("fetch", (event) => {
    const request = event.request;

    if (request.method !== "GET") {
        return;
    }

    const url = new URL(request.url);

    if (url.origin !== self.location.origin) {
        return;
    }

    // Piyasa verisi asla önbellekten sunulmaz.
    if (url.pathname.startsWith("/api/")) {
        return;
    }

    event.respondWith(
        fetch(request)
            .then((response) => {
                const copy = response.clone();

                caches
                    .open(VERSION)
                    .then((cache) => cache.put(request, copy))
                    .catch(() => {});

                return response;
            })
            .catch(() =>
                caches
                    .match(request)
                    .then((cached) => cached || caches.match("/"))
            )
    );
});
