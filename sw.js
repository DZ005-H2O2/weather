// 날씨 추이 Pro - 앱 화면(HTML·아이콘)과 글꼴만 캐시. 날씨 데이터는 앱이 localStorage 로 관리.
const CACHE = 'wx-pro-shell-v3.53';
const FONT_CACHE = 'wx-pro-fonts-v1';            // 앱 버전이 올라가도 지우지 않음
const FONT_URL = './fonts/pretendard-subset.36e57492.woff2';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png'];
self.addEventListener('install', (e) => {
  e.waitUntil(Promise.all([
    caches.open(CACHE).then((c) => c.addAll(SHELL)),
    caches.open(FONT_CACHE).then((c) => c.match(FONT_URL).then((r) => r || c.add(FONT_URL))).catch(() => {})
  ]).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  const fontName = FONT_URL.split('/').pop();
  e.waitUntil(Promise.all([
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE && k !== FONT_CACHE).map((k) => caches.delete(k)))),
    // 글자 구성이 바뀌어 글꼴 파일 이름이 달라졌으면 예전 글꼴만 지움
    caches.open(FONT_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !r.url.endsWith(fontName)).map((r) => c.delete(r)))))
  ]).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.endsWith('/version.json')) return;        // 새 버전 확인: 항상 네트워크, 캐시에 쌓지 않음
  if (url.pathname.includes('/fonts/')) {                     // 글꼴: 캐시 먼저
    e.respondWith(caches.open(FONT_CACHE).then((c) => c.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      if (res.ok) c.put(e.request, res.clone());
      return res;
    }))));
    return;
  }
  e.respondWith(
    fetch(e.request).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
      return res;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then((r) => r || caches.match('./index.html')))
  );
});
