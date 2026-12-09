// Guarda uma cópia do sistema no aparelho para ele abrir mesmo sem internet
// (por exemplo, no tablet da linha). Não guarda nenhum dado do banco: as chamadas
// ao Supabase e à Cloudflare passam direto, sem cache.
//
// Página (index.html): busca sempre a versão nova na rede; se a rede falhar ou
// demorar mais de 4 segundos, abre a última cópia guardada. Assim toda mudança
// publicada no GitHub chega aos aparelhos na próxima abertura com internet.
// Fontes, ícones e imagens do manual: usa a cópia guardada e atualiza em seguida.
const BASE = new URL("./", self.location).pathname; // "/" no sistema, "/piloto/" no piloto
const CACHE = "jsp-qualidade-v2@" + BASE; // um cache por endereço: o sistema e o piloto não apagam a cópia um do outro
const INICIAIS = ["./", "fontes/ibm-plex-sans-latin-400-normal.woff2", "fontes/ibm-plex-sans-latin-500-normal.woff2",
  "fontes/ibm-plex-sans-latin-600-normal.woff2", "icones/icone-192.png", "manifest.webmanifest"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(INICIAIS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && (k.endsWith("@" + BASE) || !k.includes("@"))).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

function comPrazo(p, ms) {
  return new Promise((ok, falha) => { const t = setTimeout(() => falha(new Error("prazo")), ms); p.then(r => { clearTimeout(t); ok(r) }, e => { clearTimeout(t); falha(e) }) });
}

self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin || !url.pathname.startsWith(BASE)) return;
  if (url.pathname.startsWith(BASE + "piloto/")) return; // o piloto tem a própria cópia (piloto/sw.js)
  if (req.mode === "navigate") {
    const chave = new URL("./", self.location).href; // toda abertura usa a mesma cópia da página
    const daRede = fetch(req.url, { cache: "no-cache" }).then(r => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then(k => k.put(chave, c)) } return r });
    e.respondWith(comPrazo(daRede, 4000).catch(() => caches.match(chave).then(r => r || daRede)));
    return;
  }
  e.respondWith(caches.open(CACHE).then(k => k.match(req).then(guardado => {
    const daRede = fetch(req).then(r => { if (r.ok) k.put(req, r.clone()); return r });
    if (guardado) { e.waitUntil(daRede.catch(() => {})); return guardado }
    return daRede;
  })));
});
