# 날씨 추이 Pro

어제 + 앞으로 7일 기온·강수·바람 추이를 한 화면에 보는 개인용 모바일 웹앱.

- 데이터: [Open-Meteo](https://open-meteo.com/) (예보 · 대기질 · 지명 검색)
- 열기: https://dz005-h2o2.github.io/weather/
- 홈 화면에 추가하면 앱처럼 실행됩니다.

## 날씨 알림 (ntfy)

`.github/workflows/notify.yml` 이 매일 06:30·21:00(한국 시간)에 `notify/notify.py` 를 실행해
비·눈 시간대, 한파, 출근길 기온 급변, 강풍이 있을 때만 [ntfy](https://ntfy.sh) 로 푸시합니다.

- 저장소 Settings › Secrets and variables › Actions 에 `NTFY_TOPIC` (구독할 채널 이름) 등록
- 폰의 ntfy 앱에서 같은 채널 이름을 구독
- 위치는 workflow 파일의 `LAT` / `LON` / `PLACE` 로 바꿀 수 있음
