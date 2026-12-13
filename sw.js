// 날씨 추이 Pro - 앱 화면(HTML·아이콘)과 글꼴만 캐시. 날씨 데이터는 앱이 localStorage 로 관리.
const CACHE = 'wx-pro-shell-v3.78';
const FONT_CACHE = 'wx-pro-fonts-v1';            // 앱 버전이 올라가도 지우지 않음
const CHAR_CACHE = 'wx-pro-chars-v1';            // 캐릭터 그림: 실제로 본 것만 저장, 버전이 올라가도 유지
const CHAR_FILES = new Set(["coat-1.7db63125.webp", "coat-1.eye.973043c0.webp", "coat-1.mask.e5b9d99a.webp", "coat-1.smile.48cad9d5.webp", "coat-10.aa43f860.webp", "coat-10.eye.ef3c9fbe.webp", "coat-10.mask.5db40a54.webp", "coat-10.smile.a0a4d54f.webp", "coat-11.c7ec6d50.webp", "coat-11.eye.6f0eebeb.webp", "coat-11.mask.078e9e93.webp", "coat-11.smile.d95224b3.webp", "coat-12.0a26f6e5.webp", "coat-12.eye.8c61bf4b.webp", "coat-12.mask.7b24989d.webp", "coat-12.smile.d9959059.webp", "coat-13.8d4b9582.webp", "coat-13.eye.145d5799.webp", "coat-13.mask.ae92a823.webp", "coat-13.smile.8153a894.webp", "coat-14.2c875cbe.webp", "coat-14.eye.99c55c79.webp", "coat-14.mask.bb1b978f.webp", "coat-14.smile.cdcfdc7c.webp", "coat-15.4a3ef923.webp", "coat-15.eye.a22c196c.webp", "coat-15.mask.03aae6b4.webp", "coat-15.smile.63ac9f7f.webp", "coat-16.b3d069f2.webp", "coat-16.eye.550860b9.webp", "coat-16.mask.d6984373.webp", "coat-16.smile.18d5612a.webp", "coat-17.8ae1d2c6.webp", "coat-17.eye.9de218ac.webp", "coat-17.mask.765d07a2.webp", "coat-17.smile.0a09707e.webp", "coat-18.361ec0a0.webp", "coat-18.eye.168ae171.webp", "coat-18.mask.8abd5749.webp", "coat-18.smile.eed30d86.webp", "coat-19.e18a5500.webp", "coat-19.eye.b00cfdd6.webp", "coat-19.mask.502c836f.webp", "coat-19.smile.c2785878.webp", "coat-2.e0954b48.webp", "coat-2.eye.4024f918.webp", "coat-2.mask.1db2ce99.webp", "coat-2.smile.bd6ae587.webp", "coat-20.9f6926f6.webp", "coat-20.eye.89b0e5b6.webp", "coat-20.mask.e5e0698e.webp", "coat-20.smile.5ad50751.webp", "coat-3.caa7de7c.webp", "coat-3.eye.5b071549.webp", "coat-3.mask.b13b83b3.webp", "coat-3.smile.ce095a40.webp", "coat-4.712c41be.webp", "coat-4.eye.4ffdda06.webp", "coat-4.mask.abc8b249.webp", "coat-4.smile.40e92237.webp", "coat-5.cb0ee761.webp", "coat-5.eye.244a1fbc.webp", "coat-5.mask.7837e3fb.webp", "coat-5.smile.7fb7cfe7.webp", "coat-6.5a6cd4b5.webp", "coat-6.eye.bb27fe44.webp", "coat-6.mask.28613a6e.webp", "coat-6.smile.77e98f88.webp", "coat-7.41f4c460.webp", "coat-7.eye.bb74156c.webp", "coat-7.mask.0e7a52e8.webp", "coat-7.smile.d44753e6.webp", "coat-8.b8920f27.webp", "coat-8.eye.e135eacc.webp", "coat-8.mask.edc3cc2b.webp", "coat-8.smile.45f54b0b.webp", "coat-9.4d51d945.webp", "coat-9.eye.d0c369fe.webp", "coat-9.mask.20e5b9a5.webp", "coat-9.smile.399d6ab0.webp", "jacket-1.e4be40a9.webp", "jacket-1.eye.a84a1a43.webp", "jacket-1.mask.e24e43e3.webp", "jacket-1.smile.a52f9aa2.webp", "jacket-10.a1b77815.webp", "jacket-10.eye.2c7a6de8.webp", "jacket-10.mask.4dd5c97a.webp", "jacket-10.smile.b2af2604.webp", "jacket-11.0aa654cb.webp", "jacket-11.eye.2c67308f.webp", "jacket-11.mask.da4738c5.webp", "jacket-11.smile.fc06494f.webp", "jacket-12.9b8ce23f.webp", "jacket-12.eye.95261655.webp", "jacket-12.mask.078e432c.webp", "jacket-12.smile.5fb0ad20.webp", "jacket-13.1e623e5f.webp", "jacket-13.eye.63898b67.webp", "jacket-13.mask.2aa00f28.webp", "jacket-13.smile.39e9a8d0.webp", "jacket-2.a4e37ee6.webp", "jacket-2.eye.a735d8dc.webp", "jacket-2.mask.42a4df2c.webp", "jacket-2.smile.a939195b.webp", "jacket-3.6c31efa1.webp", "jacket-3.eye.ee3116de.webp", "jacket-3.mask.964c30dd.webp", "jacket-3.smile.6a98f0d2.webp", "jacket-4.817b2b16.webp", "jacket-4.eye.91649e91.webp", "jacket-4.mask.bb8122f4.webp", "jacket-4.smile.cfc4ad15.webp", "jacket-5.32b66a2a.webp", "jacket-5.eye.511af812.webp", "jacket-5.mask.c6a69d9b.webp", "jacket-5.smile.e9c12ffd.webp", "jacket-6.b8d6c0de.webp", "jacket-6.eye.fc225707.webp", "jacket-6.mask.3cc55264.webp", "jacket-6.smile.d2bb3fbd.webp", "jacket-7.b86545aa.webp", "jacket-7.eye.4f25438e.webp", "jacket-7.mask.72d95c01.webp", "jacket-7.smile.37f274a3.webp", "jacket-8.3b0a623a.webp", "jacket-8.eye.b127994d.webp", "jacket-8.mask.986d4bbe.webp", "jacket-8.smile.616cf06c.webp", "jacket-9.70f0dfca.webp", "jacket-9.eye.e848a24e.webp", "jacket-9.mask.ef3ee9ba.webp", "jacket-9.smile.321d6511.webp", "long-1.8d9c72e9.webp", "long-1.eye.8e4ced5d.webp", "long-1.mask.7681a4a6.webp", "long-1.smile.4c6ddf82.webp", "long-10.d8644fc6.webp", "long-10.eye.90caa316.webp", "long-10.mask.f39c4bd0.webp", "long-10.smile.b7b7df5d.webp", "long-11.82b66e79.webp", "long-11.eye.7944d318.webp", "long-11.mask.38b6a66d.webp", "long-11.smile.3705dd03.webp", "long-12.dbb2f833.webp", "long-12.eye.3d5a194b.webp", "long-12.mask.9a0946fd.webp", "long-12.smile.e3f20a0f.webp", "long-2.0afdeba6.webp", "long-2.eye.c6a4aabd.webp", "long-2.mask.15cb842a.webp", "long-2.smile.d50d48a5.webp", "long-3.c022f476.webp", "long-3.eye.9e7af5d8.webp", "long-3.mask.96e602bb.webp", "long-3.smile.a1c08ada.webp", "long-4.b5ac75ff.webp", "long-4.eye.fd182a0c.webp", "long-4.mask.c69dcfa5.webp", "long-4.smile.95b1d575.webp", "long-5.eye.f94ef0cf.webp", "long-5.fcb093e1.webp", "long-5.mask.446d183f.webp", "long-5.smile.f17d5081.webp", "long-6.ee9b95d6.webp", "long-6.eye.f7bc2c15.webp", "long-6.mask.1692edbe.webp", "long-6.smile.074a62ff.webp", "long-7.54d7edc5.webp", "long-7.eye.48be1225.webp", "long-7.mask.6464f446.webp", "long-7.smile.850c62d1.webp", "long-8.20925392.webp", "long-8.eye.6eb029fb.webp", "long-8.mask.0f916b47.webp", "long-8.smile.ca9e0404.webp", "long-9.e9e61a2e.webp", "long-9.eye.ea6acbd6.webp", "long-9.mask.8b8c817a.webp", "long-9.smile.d119a28d.webp", "puffer-1.23f7c689.webp", "puffer-1.eye.bea156ec.webp", "puffer-1.mask.9e9e57c4.webp", "puffer-1.smile.b246e083.webp", "puffer-10.068cc0b5.webp", "puffer-10.eye.c550ef6d.webp", "puffer-10.mask.3fa630f9.webp", "puffer-10.smile.f999bfdd.webp", "puffer-11.22aaa9aa.webp", "puffer-11.eye.8b0390c1.webp", "puffer-11.mask.c35aa828.webp", "puffer-11.smile.317d55d2.webp", "puffer-12.c49b6b45.webp", "puffer-12.eye.4a33a887.webp", "puffer-12.mask.ec068370.webp", "puffer-12.smile.fd891886.webp", "puffer-13.8dea5302.webp", "puffer-13.eye.750d394c.webp", "puffer-13.mask.8796e359.webp", "puffer-13.smile.5e8975c8.webp", "puffer-14.067273cc.webp", "puffer-14.eye.98e531f2.webp", "puffer-14.mask.e3b001f6.webp", "puffer-14.smile.d0440e96.webp", "puffer-15.cd56fbf5.webp", "puffer-15.eye.573f021b.webp", "puffer-15.mask.90e44c8f.webp", "puffer-15.smile.863c7cdf.webp", "puffer-2.d0b31a09.webp", "puffer-2.eye.ccd207a1.webp", "puffer-2.mask.69a96cc9.webp", "puffer-2.smile.63df6c58.webp", "puffer-3.940a409c.webp", "puffer-3.eye.85cfafd2.webp", "puffer-3.mask.0aaed203.webp", "puffer-3.smile.d1811587.webp", "puffer-4.b59e865c.webp", "puffer-4.eye.1e614d97.webp", "puffer-4.mask.67004b8b.webp", "puffer-4.smile.72e7cec2.webp", "puffer-5.dc8617db.webp", "puffer-5.eye.bfff319f.webp", "puffer-5.mask.ba70b0f2.webp", "puffer-5.smile.ad448bff.webp", "puffer-6.523e6c36.webp", "puffer-6.eye.a75393cb.webp", "puffer-6.mask.be35f709.webp", "puffer-6.smile.83f9a1e2.webp", "puffer-7.eye.a4a7a17d.webp", "puffer-7.fabb9308.webp", "puffer-7.mask.722bd961.webp", "puffer-7.smile.fa36eadd.webp", "puffer-8.beb6885f.webp", "puffer-8.eye.83c076f8.webp", "puffer-8.mask.d2d9af96.webp", "puffer-8.smile.41d443b9.webp", "puffer-9.ee898f7a.webp", "puffer-9.eye.704f2c36.webp", "puffer-9.mask.15632924.webp", "puffer-9.smile.ad99c8cf.webp", "sleeve-1.85911b87.webp", "sleeve-1.eye.f604079b.webp", "sleeve-1.mask.b46fd61a.webp", "sleeve-1.smile.7f8c27ac.webp", "sleeve-10.91cb87d5.webp", "sleeve-10.eye.0eb42cef.webp", "sleeve-10.mask.15127802.webp", "sleeve-10.smile.cdc26af0.webp", "sleeve-11.5704f3eb.webp", "sleeve-11.eye.7f2f8456.webp", "sleeve-11.mask.7b74a5f2.webp", "sleeve-11.smile.76a2fddb.webp", "sleeve-12.ba430dc8.webp", "sleeve-12.eye.52ffd0d2.webp", "sleeve-12.mask.c96634a9.webp", "sleeve-12.smile.29532217.webp", "sleeve-13.7d40d4d9.webp", "sleeve-13.eye.8335b497.webp", "sleeve-13.smile.0acdc67b.webp", "sleeve-14.5605a2d6.webp", "sleeve-14.eye.6cda6d63.webp", "sleeve-14.mask.ae5996ef.webp", "sleeve-14.smile.2f44440a.webp", "sleeve-2.87931526.webp", "sleeve-2.eye.964e1efd.webp", "sleeve-2.mask.2c0fd620.webp", "sleeve-2.smile.e7d2d88a.webp", "sleeve-3.36317738.webp", "sleeve-3.eye.9bc9cb90.webp", "sleeve-3.smile.eba9ecfa.webp", "sleeve-4.ef7348ab.webp", "sleeve-4.eye.06666736.webp", "sleeve-4.mask.6248e7f5.webp", "sleeve-4.smile.e2a16592.webp", "sleeve-5.ce4e7ed9.webp", "sleeve-5.eye.57e818b8.webp", "sleeve-5.mask.eb90a5da.webp", "sleeve-5.smile.52944e44.webp", "sleeve-6.8d3eb90b.webp", "sleeve-6.eye.5b4bd7e7.webp", "sleeve-6.mask.5e5f8245.webp", "sleeve-6.smile.fe68126f.webp", "sleeve-7.b2b8bf91.webp", "sleeve-7.eye.b8b2d098.webp", "sleeve-7.mask.0cce1068.webp", "sleeve-7.smile.e37e193d.webp", "sleeve-8.6b7b957e.webp", "sleeve-8.eye.db0a667b.webp", "sleeve-8.mask.334e52f0.webp", "sleeve-8.smile.cfff8d59.webp", "sleeve-9.9c8876d1.webp", "sleeve-9.eye.634fc0bd.webp", "sleeve-9.mask.0d7f0c7a.webp", "sleeve-9.smile.6b249098.webp", "tee-1.c8dfdedf.webp", "tee-1.eye.1754643f.webp", "tee-1.mask.3caa91d5.webp", "tee-1.smile.ffe7b5c4.webp", "tee-10.c057db0d.webp", "tee-10.eye.d44cf72d.webp", "tee-10.mask.aef4d127.webp", "tee-10.smile.b4e14e59.webp", "tee-11.ba6531dd.webp", "tee-11.eye.8ea2c592.webp", "tee-11.mask.1a8349eb.webp", "tee-11.smile.45d49cc9.webp", "tee-12.4474f982.webp", "tee-12.eye.4fb0899d.webp", "tee-12.mask.ddd2e45a.webp", "tee-12.smile.707acd6f.webp", "tee-13.7b2d4a13.webp", "tee-13.eye.19f5556e.webp", "tee-13.mask.ad19ef5c.webp", "tee-13.smile.47f4d08f.webp", "tee-2.eye.6d4fcc04.webp", "tee-2.f693a34c.webp", "tee-2.mask.c6ed36c5.webp", "tee-2.smile.579bea3b.webp", "tee-3.1c1a2aa9.webp", "tee-3.eye.660c9872.webp", "tee-3.mask.6a1097e2.webp", "tee-3.smile.d8f93254.webp", "tee-4.cf24e377.webp", "tee-4.eye.52a5231d.webp", "tee-4.mask.3dab19d6.webp", "tee-4.smile.68ec2c2f.webp", "tee-5.46bc49ca.webp", "tee-5.eye.248836a9.webp", "tee-5.mask.69bf7f7b.webp", "tee-5.smile.2fc0a4fc.webp", "tee-6.731ab212.webp", "tee-6.eye.22721b4a.webp", "tee-6.mask.452ed34f.webp", "tee-6.smile.5de7dc6d.webp", "tee-7.b6e88b06.webp", "tee-7.eye.d9899fd6.webp", "tee-7.mask.92ebe8f2.webp", "tee-7.smile.e2ac0cec.webp", "tee-8.24d5892c.webp", "tee-8.eye.72732c18.webp", "tee-8.mask.ed4610f4.webp", "tee-8.smile.b663ff36.webp", "tee-9.b9ad1bc3.webp", "tee-9.eye.b2c9418b.webp", "tee-9.mask.85f93449.webp", "tee-9.smile.07f1f16a.webp"]);      // 이번 판에서 쓰는 그림
const FONT_URL = './fonts/pretendard-subset.a439a003.woff2';
const ML_CACHE = 'wx-pro-maplibre-v1';           // 지도 라이브러리: 일기도를 처음 열 때 받아 두고 다음부터는 저장본. 설치할 때 미리 받지 않음
const ML_FILES = new Set(["maplibre-gl.5.24.1.a9c9e2aa.js", "maplibre-gl.5.24.1.ab1e70d5.css"]);      // 이번 판에서 쓰는 파일만
const PREFIX = 'wx-pro-';                        // 이 앱의 저장고 이름 앞머리. 같은 주소(github.io)를 쓰는 다른 앱 저장고는 건드리지 않음
const PAGE = new URL('./index.html', self.location).href;
const SHELL = [PAGE, './manifest.webmanifest', './icon-192.png', './icon-512.png'];
/** 저장 이름: 뒤에 붙은 ?buddy=…·?v=… 는 떼고, 앱 첫 화면은 './' 로 열든 index.html 로 열든 한 장만 → 저장할 때와 찾을 때가 늘 같음 */
const isPage = (url) => url.href.split(/[?#]/)[0] === PAGE || url.href.split(/[?#]/)[0] === new URL('./', PAGE).href;
const keyOf = (url) => isPage(url) ? PAGE : url.origin + url.pathname;
/** 저장고가 꽉 찼거나 막혀 있어도 화면은 떠야 하므로 실패는 삼킴 */
const find = (cname, key) => caches.open(cname).then((c) => c.match(key)).catch(() => undefined);
const keep = (cname, key, res) => caches.open(cname).then((c) => c.put(key, res)).catch(() => {});
/** 쓸 수 없는 답(4xx·5xx). 주소 넘김(redirect)은 브라우저가 따라가도록 그대로 건넴 */
const broken = (res) => !res.ok && res.type !== 'opaqueredirect';
self.addEventListener('install', (e) => {
  e.waitUntil(Promise.all([
    caches.open(CACHE).then((c) => c.addAll(SHELL.map((u) => new Request(u, { cache: 'reload' })))),      // 브라우저에 남은 옛 파일 말고 새로 받아서
    caches.open(FONT_CACHE).then((c) => c.match(FONT_URL).then((r) => r || c.add(FONT_URL))).catch(() => {})
  ]).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  const fontName = FONT_URL.split('/').pop(), mine = [CACHE, FONT_CACHE, CHAR_CACHE, ML_CACHE];
  e.waitUntil(Promise.all([
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith(PREFIX) && !mine.includes(k)).map((k) => caches.delete(k)))),
    // 글자 구성이 바뀌어 글꼴 파일 이름이 달라졌으면 예전 글꼴만 지움
    caches.open(FONT_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !r.url.endsWith(fontName)).map((r) => c.delete(r))))),
    // 캐릭터 그림: 이번 판에서 안 쓰는 것만 지움 (그대로인 그림은 다시 받지 않음)
    caches.open(CHAR_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !CHAR_FILES.has(new URL(r.url).pathname.split('/chars/')[1])).map((r) => c.delete(r))))),
    // 지도 라이브러리: 판이 올라가면 예전 파일만 지움
    caches.open(ML_CACHE).then((c) => c.keys().then((reqs) => Promise.all(reqs.filter((r) => !ML_FILES.has(new URL(r.url).pathname.split('/vendor/')[1])).map((r) => c.delete(r)))))
  ]).catch(() => {}).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.endsWith('/version.json')) return;        // 새 버전 확인: 항상 네트워크, 캐시에 쌓지 않음
  const key = keyOf(url), nav = e.request.mode === 'navigate';
  if (url.pathname.includes('/fonts/') || url.pathname.includes('/chars/')) {   // 글꼴·캐릭터 그림: 본 것만, 캐시 먼저
    const cname = url.pathname.includes('/chars/') ? CHAR_CACHE : FONT_CACHE;
    e.respondWith(find(cname, key).then((hit) => hit || fetch(e.request).then((res) => {
      if (res.ok) e.waitUntil(keep(cname, key, res.clone()));
      return res;
    })));
    return;
  }
  if (url.pathname.includes('/vendor/')) {      // 지도 라이브러리: 이번 판 파일만 캐시 먼저, 제대로 받은 것(200)만 저장. 라이선스 글 등은 브라우저에 맡김
    if (!ML_FILES.has(url.pathname.split('/vendor/')[1])) return;
    e.respondWith(find(ML_CACHE, key).then((hit) => hit || fetch(e.request).then((res) => {
      if (res.status === 200) e.waitUntil(keep(ML_CACHE, key, res.clone()));
      return res;
    })));
    return;
  }
  let saved;
  const net = fetch(e.request).then((res) => {
    if (res.ok && (!nav || isPage(url))) saved = keep(CACHE, key, res.clone());      // 앱 화면이 아닌 문서를 앱 화면 자리에 저장하지 않음
    return res;
  });
  e.waitUntil(net.then(() => saved).catch(() => {}));      // 저장된 화면을 먼저 보여 줬어도 새 파일은 끝까지 받아 다음에 씀
  if (!nav) {      // 네트워크 먼저. 끊겼거나 서버가 고장이면 저장본, 저장본도 없으면 받은 답 그대로
    e.respondWith(net.then((res) => broken(res) ? find(CACHE, key).then((r) => r || res) : res, () => find(CACHE, key).then((r) => r || Response.error())));
    return;
  }
  // 화면 열기: 네트워크 먼저, 3초 안에 답이 없거나(지하철 등) 서버가 고장이면(5xx) 저장된 앱 화면. 앱이 아닌 주소의 404 는 그대로 보여 줌
  const shell = () => find(CACHE, PAGE);
  e.respondWith(new Promise((resolve) => {
    const t = setTimeout(() => shell().then((r) => { if (r) resolve(r); }), 3000);
    net.then((res) => {
      clearTimeout(t);
      if (broken(res) && (isPage(url) || res.status >= 500)) shell().then((r) => resolve(r || res)); else resolve(res);
    }, () => { clearTimeout(t); shell().then((r) => resolve(r || Response.error())); });
  }));
});
