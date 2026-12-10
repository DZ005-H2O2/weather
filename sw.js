// 날씨 추이 Pro - 앱 화면(HTML·아이콘)과 글꼴만 캐시. 날씨 데이터는 앱이 localStorage 로 관리.
const CACHE = 'wx-pro-shell-v3.58';
const FONT_CACHE = 'wx-pro-fonts-v1';            // 앱 버전이 올라가도 지우지 않음
const CHAR_CACHE = 'wx-pro-chars-v1';            // 캐릭터 그림: 실제로 본 것만 저장, 버전이 올라가도 유지
const CHAR_SET = '/chars/c1/';
const FONT_URL = './fonts/pretendard-subset.18d320d4.woff2';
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
    // 캐릭터 그림 묶음이 바뀌었으면 예전 묶음만 지움
    caches.open(CHAR_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !r.url.includes(CHAR_SET)).map((r) => c.delete(r)))))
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
