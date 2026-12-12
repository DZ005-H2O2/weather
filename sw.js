// 날씨 추이 Pro - 앱 화면(HTML·아이콘)과 글꼴만 캐시. 날씨 데이터는 앱이 localStorage 로 관리.
const CACHE = 'wx-pro-shell-v3.70';
const FONT_CACHE = 'wx-pro-fonts-v1';            // 앱 버전이 올라가도 지우지 않음
const CHAR_CACHE = 'wx-pro-chars-v1';            // 캐릭터 그림: 실제로 본 것만 저장, 버전이 올라가도 유지
const CHAR_FILES = new Set(["coat-1.7db63125.webp", "coat-1.eye.973043c0.webp", "coat-1.smile.48cad9d5.webp", "coat-10.aa43f860.webp", "coat-10.eye.ef3c9fbe.webp", "coat-10.smile.a0a4d54f.webp", "coat-11.c7ec6d50.webp", "coat-11.eye.6f0eebeb.webp", "coat-11.smile.d95224b3.webp", "coat-12.0a26f6e5.webp", "coat-12.eye.8c61bf4b.webp", "coat-12.smile.d9959059.webp", "coat-13.8d4b9582.webp", "coat-13.eye.145d5799.webp", "coat-13.smile.8153a894.webp", "coat-2.e0954b48.webp", "coat-2.eye.4024f918.webp", "coat-2.smile.bd6ae587.webp", "coat-3.caa7de7c.webp", "coat-3.eye.5b071549.webp", "coat-3.smile.ce095a40.webp", "coat-4.712c41be.webp", "coat-4.eye.4ffdda06.webp", "coat-4.smile.40e92237.webp", "coat-5.cb0ee761.webp", "coat-5.eye.244a1fbc.webp", "coat-5.smile.7fb7cfe7.webp", "coat-6.5a6cd4b5.webp", "coat-6.eye.bb27fe44.webp", "coat-6.smile.77e98f88.webp", "coat-7.41f4c460.webp", "coat-7.eye.bb74156c.webp", "coat-7.smile.d44753e6.webp", "coat-8.b8920f27.webp", "coat-8.eye.e135eacc.webp", "coat-8.smile.45f54b0b.webp", "coat-9.4d51d945.webp", "coat-9.eye.d0c369fe.webp", "coat-9.smile.399d6ab0.webp", "jacket-1.e4be40a9.webp", "jacket-1.eye.a84a1a43.webp", "jacket-1.smile.a52f9aa2.webp", "jacket-2.a4e37ee6.webp", "jacket-2.eye.a735d8dc.webp", "jacket-2.smile.a939195b.webp", "jacket-3.6c31efa1.webp", "jacket-3.eye.ee3116de.webp", "jacket-3.smile.6a98f0d2.webp", "jacket-4.817b2b16.webp", "jacket-4.eye.91649e91.webp", "jacket-4.smile.cfc4ad15.webp", "jacket-5.32b66a2a.webp", "jacket-5.eye.511af812.webp", "jacket-5.smile.e9c12ffd.webp", "jacket-6.b8d6c0de.webp", "jacket-6.eye.fc225707.webp", "jacket-6.smile.d2bb3fbd.webp", "jacket-7.b86545aa.webp", "jacket-7.eye.4f25438e.webp", "jacket-7.smile.37f274a3.webp", "jacket-8.3b0a623a.webp", "jacket-8.eye.b127994d.webp", "jacket-8.smile.616cf06c.webp", "long-1.8d9c72e9.webp", "long-1.eye.8e4ced5d.webp", "long-1.smile.4c6ddf82.webp", "long-2.0afdeba6.webp", "long-2.eye.c6a4aabd.webp", "long-2.smile.d50d48a5.webp", "long-3.c022f476.webp", "long-3.eye.9e7af5d8.webp", "long-3.smile.a1c08ada.webp", "long-4.b5ac75ff.webp", "long-4.eye.fd182a0c.webp", "long-4.smile.95b1d575.webp", "long-5.eye.f94ef0cf.webp", "long-5.fcb093e1.webp", "long-5.smile.f17d5081.webp", "long-6.ee9b95d6.webp", "long-6.eye.f7bc2c15.webp", "long-6.smile.074a62ff.webp", "long-7.54d7edc5.webp", "long-7.eye.48be1225.webp", "long-7.smile.850c62d1.webp", "long-8.20925392.webp", "long-8.eye.6eb029fb.webp", "long-8.smile.ca9e0404.webp", "puffer-1.23f7c689.webp", "puffer-1.eye.bea156ec.webp", "puffer-1.smile.b246e083.webp", "puffer-10.068cc0b5.webp", "puffer-10.eye.c550ef6d.webp", "puffer-10.smile.f999bfdd.webp", "puffer-11.22aaa9aa.webp", "puffer-11.eye.8b0390c1.webp", "puffer-11.smile.317d55d2.webp", "puffer-2.d0b31a09.webp", "puffer-2.eye.ccd207a1.webp", "puffer-2.smile.63df6c58.webp", "puffer-3.940a409c.webp", "puffer-3.eye.85cfafd2.webp", "puffer-3.smile.d1811587.webp", "puffer-4.b59e865c.webp", "puffer-4.eye.1e614d97.webp", "puffer-4.smile.72e7cec2.webp", "puffer-5.dc8617db.webp", "puffer-5.eye.bfff319f.webp", "puffer-5.smile.ad448bff.webp", "puffer-6.523e6c36.webp", "puffer-6.eye.a75393cb.webp", "puffer-6.smile.83f9a1e2.webp", "puffer-7.eye.a4a7a17d.webp", "puffer-7.fabb9308.webp", "puffer-7.smile.fa36eadd.webp", "puffer-8.beb6885f.webp", "puffer-8.eye.83c076f8.webp", "puffer-8.smile.41d443b9.webp", "puffer-9.ee898f7a.webp", "puffer-9.eye.704f2c36.webp", "puffer-9.smile.ad99c8cf.webp", "sleeve-1.85911b87.webp", "sleeve-1.eye.f604079b.webp", "sleeve-1.smile.7f8c27ac.webp", "sleeve-2.87931526.webp", "sleeve-2.eye.964e1efd.webp", "sleeve-2.smile.e7d2d88a.webp", "sleeve-3.36317738.webp", "sleeve-3.eye.9bc9cb90.webp", "sleeve-3.smile.eba9ecfa.webp", "sleeve-4.ef7348ab.webp", "sleeve-4.eye.06666736.webp", "sleeve-4.smile.e2a16592.webp", "sleeve-5.ce4e7ed9.webp", "sleeve-5.eye.57e818b8.webp", "sleeve-5.smile.52944e44.webp", "tee-1.c8dfdedf.webp", "tee-1.eye.1754643f.webp", "tee-1.smile.ffe7b5c4.webp", "tee-2.eye.6d4fcc04.webp", "tee-2.f693a34c.webp", "tee-2.smile.579bea3b.webp", "tee-3.1c1a2aa9.webp", "tee-3.eye.660c9872.webp", "tee-3.smile.d8f93254.webp", "tee-4.cf24e377.webp", "tee-4.eye.52a5231d.webp", "tee-4.smile.68ec2c2f.webp"]);      // 이번 판에서 쓰는 그림
const FONT_URL = './fonts/pretendard-subset.04321e28.woff2';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png'];
self.addEventListener('install', (e) => {
  e.waitUntil(Promise.all([
    caches.open(CACHE).then((c) => c.addAll(SHELL.map((u) => new Request(u, { cache: 'reload' })))),      // 브라우저에 남은 옛 파일 말고 새로 받아서
    caches.open(FONT_CACHE).then((c) => c.match(FONT_URL).then((r) => r || c.add(FONT_URL))).catch(() => {})
  ]).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  const fontName = FONT_URL.split('/').pop();
  e.waitUntil(Promise.all([
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE && k !== FONT_CACHE && k !== CHAR_CACHE).map((k) => caches.delete(k)))),
    // 글자 구성이 바뀌어 글꼴 파일 이름이 달라졌으면 예전 글꼴만 지움
    caches.open(FONT_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !r.url.endsWith(fontName)).map((r) => c.delete(r))))),
    // 캐릭터 그림: 이번 판에서 안 쓰는 것만 지움 (그대로인 그림은 다시 받지 않음)
    caches.open(CHAR_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !CHAR_FILES.has(new URL(r.url).pathname.split('/chars/')[1])).map((r) => c.delete(r)))))
  ]).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.endsWith('/version.json')) return;        // 새 버전 확인: 항상 네트워크, 캐시에 쌓지 않음
  if (url.pathname.includes('/fonts/') || url.pathname.includes('/chars/')) {   // 글꼴·캐릭터 그림: 본 것만, 캐시 먼저
    const cname = url.pathname.includes('/chars/') ? CHAR_CACHE : FONT_CACHE;
    e.respondWith(caches.open(cname).then((c) => c.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      if (res.ok) c.put(e.request, res.clone());
      return res;
    }))));
    return;
  }
  let saved;
  const net = fetch(e.request).then((res) => {
    if (res.ok) { const copy = res.clone(); saved = caches.open(CACHE).then((c) => c.put(e.request, copy)); }
    return res;
  });
  e.waitUntil(net.then(() => saved).catch(() => {}));      // 저장된 화면을 먼저 보여 줬어도 새 파일은 끝까지 받아 다음에 씀
  const cached = () => caches.match(e.request, { ignoreSearch: true });
  if (e.request.mode !== 'navigate') {
    e.respondWith(net.catch(() => cached().then((r) => r || Response.error())));
    return;
  }
  // 화면 열기: 네트워크 먼저, 3초 안에 답이 없으면(지하철 등) 저장된 화면
  const shell = () => cached().then((r) => r || caches.match('./index.html'));
  e.respondWith(new Promise((resolve) => {
    const t = setTimeout(() => shell().then((r) => { if (r) resolve(r); }), 3000);
    net.then((res) => { clearTimeout(t); resolve(res); }, () => { clearTimeout(t); shell().then((r) => resolve(r || Response.error())); });
  }));
});
