// 날씨 추이 Pro - 앱 화면(HTML·아이콘)과 글꼴만 캐시. 날씨 데이터는 앱이 localStorage 로 관리.
const CACHE = 'wx-pro-shell-v3.69';
const FONT_CACHE = 'wx-pro-fonts-v1';            // 앱 버전이 올라가도 지우지 않음
const CHAR_CACHE = 'wx-pro-chars-v1';            // 캐릭터 그림: 실제로 본 것만 저장, 버전이 올라가도 유지
const CHAR_FILES = new Set(["coat-1.c8eb8ac8.webp", "coat-1.eye.dee95a18.webp", "coat-1.smile.a4ae7f1a.webp", "coat-10.4bdb6865.webp", "coat-10.eye.b8fc47df.webp", "coat-10.smile.dff885c3.webp", "coat-11.eb2a24df.webp", "coat-11.eye.042860a0.webp", "coat-11.smile.b6a78c80.webp", "coat-12.2f47e35f.webp", "coat-12.eye.d1226a66.webp", "coat-12.smile.f2b6af07.webp", "coat-13.6376f12c.webp", "coat-13.eye.227099c7.webp", "coat-13.smile.f7f16ef5.webp", "coat-2.cc3ea90e.webp", "coat-2.eye.8f6cd2b1.webp", "coat-2.smile.a42510d8.webp", "coat-3.0d68069f.webp", "coat-3.eye.d66ce9eb.webp", "coat-3.smile.2207b572.webp", "coat-4.eedf2328.webp", "coat-4.eye.89933f56.webp", "coat-4.smile.abc81b25.webp", "coat-5.caa93037.webp", "coat-5.eye.0fc2c51a.webp", "coat-5.smile.a508f66a.webp", "coat-6.eye.e534160b.webp", "coat-6.fccbb5e9.webp", "coat-6.smile.dd59c0c0.webp", "coat-7.63af36ea.webp", "coat-7.eye.603b6ba9.webp", "coat-7.smile.08054f12.webp", "coat-8.be356a42.webp", "coat-8.eye.6ebcb533.webp", "coat-8.smile.b8e236b3.webp", "coat-9.3a43a7a0.webp", "coat-9.eye.5abc5ea4.webp", "coat-9.smile.6a080415.webp", "jacket-1.63f0dc20.webp", "jacket-1.eye.ce2dba85.webp", "jacket-1.smile.853c2a62.webp", "jacket-2.3107b57f.webp", "jacket-2.eye.3a4a7019.webp", "jacket-2.smile.eddcb134.webp", "jacket-3.ad7a02b8.webp", "jacket-3.eye.635ca9fd.webp", "jacket-3.smile.9378801b.webp", "jacket-4.a132cfa0.webp", "jacket-4.eye.41e48240.webp", "jacket-4.smile.72a027e9.webp", "jacket-5.06b06881.webp", "jacket-5.eye.0b8ec03f.webp", "jacket-5.smile.46577122.webp", "jacket-6.9b6151ef.webp", "jacket-6.eye.134ffeae.webp", "jacket-6.smile.f750bb7c.webp", "jacket-7.6a2cd932.webp", "jacket-7.eye.7ae229c4.webp", "jacket-7.smile.86ab4729.webp", "jacket-8.5ec993df.webp", "jacket-8.eye.8e1a0018.webp", "jacket-8.smile.8f6c770e.webp", "long-1.410ac6e7.webp", "long-1.eye.b42f286e.webp", "long-1.smile.9589dd81.webp", "long-2.07deb379.webp", "long-2.eye.7c20a6fc.webp", "long-2.smile.f8e7328c.webp", "long-3.7ec675e3.webp", "long-3.eye.0d6bb20c.webp", "long-3.smile.14f5c6dc.webp", "long-4.3978a1c9.webp", "long-4.eye.dae764cc.webp", "long-4.smile.b4b34ad7.webp", "long-5.3d600437.webp", "long-5.eye.24b961dc.webp", "long-5.smile.0b3b319a.webp", "long-6.c08944b0.webp", "long-6.eye.747355c4.webp", "long-6.smile.423da7db.webp", "long-7.22e5645c.webp", "long-7.eye.938bfa1a.webp", "long-7.smile.ebec3672.webp", "long-8.ef2f8f33.webp", "long-8.eye.71194416.webp", "long-8.smile.46589b96.webp", "puffer-1.6c61dddb.webp", "puffer-1.eye.ba398dd2.webp", "puffer-1.smile.4cd551db.webp", "puffer-10.7dead3ac.webp", "puffer-10.eye.e511f2d2.webp", "puffer-10.smile.70959304.webp", "puffer-11.b1c1f4c9.webp", "puffer-11.eye.7858e1a6.webp", "puffer-11.smile.04be47d8.webp", "puffer-2.298b7aaf.webp", "puffer-2.eye.82d0738c.webp", "puffer-2.smile.a90fb25b.webp", "puffer-3.997fb4d6.webp", "puffer-3.eye.65d57529.webp", "puffer-3.smile.3d665071.webp", "puffer-4.23803396.webp", "puffer-4.eye.2fdc386c.webp", "puffer-4.smile.53b499c9.webp", "puffer-5.7d88f964.webp", "puffer-5.eye.8f22b41c.webp", "puffer-5.smile.14033fe5.webp", "puffer-6.eye.8d690c16.webp", "puffer-6.fa014c46.webp", "puffer-6.smile.fdd8092b.webp", "puffer-7.c0d0e5a4.webp", "puffer-7.eye.f0c0e342.webp", "puffer-7.smile.5f1bc213.webp", "puffer-8.100d04cd.webp", "puffer-8.eye.a6942b10.webp", "puffer-8.smile.4e832fe2.webp", "puffer-9.78b37642.webp", "puffer-9.eye.20f4bef3.webp", "puffer-9.smile.c3eed863.webp", "sleeve-1.ba57b85f.webp", "sleeve-1.eye.7ae33b41.webp", "sleeve-1.smile.eb767f11.webp", "sleeve-2.a5851902.webp", "sleeve-2.eye.23751288.webp", "sleeve-2.smile.e037d544.webp", "sleeve-3.eye.cfa7cfd1.webp", "sleeve-3.f1b7f18e.webp", "sleeve-3.smile.bdf62d48.webp", "sleeve-4.ed627132.webp", "sleeve-4.eye.d13bc2ac.webp", "sleeve-4.smile.d1d14aee.webp", "sleeve-5.087c361e.webp", "sleeve-5.eye.c306cec1.webp", "sleeve-5.smile.b58d5f21.webp", "tee-1.e55f6c54.webp", "tee-1.eye.ac4a461f.webp", "tee-1.smile.be942213.webp", "tee-2.ce77edb1.webp", "tee-2.eye.701aa5bf.webp", "tee-2.smile.e75c1f3b.webp", "tee-3.0a5fb840.webp", "tee-3.eye.431b1dad.webp", "tee-3.smile.75eb7370.webp", "tee-4.de961f96.webp", "tee-4.eye.56c4b75a.webp", "tee-4.smile.64a5c5db.webp"]);      // 이번 판에서 쓰는 그림
const FONT_URL = './fonts/pretendard-subset.d8209325.woff2';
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
