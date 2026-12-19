# 날씨 추이 Pro

어제 + 앞으로 7일 기온·강수·바람 추이를 한 화면에 보는 개인용 모바일 웹앱.

- 데이터: [Open-Meteo](https://open-meteo.com/) (예보 · 대기질 · 지명 검색)
- 열기: https://dz005-h2o2.github.io/weather/
- 홈 화면에 추가하면 앱처럼 실행됩니다.

## 날씨 알림 (ntfy)

`.github/workflows/notify.yml` 이 15분마다 `notify/notify.py` 를 실행해 [ntfy](https://ntfy.sh) 로 푸시합니다.
GitHub 예약 실행은 몇 시간씩 늦을 수 있어, 돈 김에 다음 알림을 ntfy 의 예약 발송으로 걸어 둡니다.

- 요약(매일): 아침 06:30(오늘) · 퇴근 전 16:45 · 저녁 21:00(내일, 금요일엔 주말·일요일엔 한 주)
- 그때그때: 천둥번개·비/눈 시작·강풍·미세먼지·기온 급강하·영하·비 그침·먼지 걷힘 (시작 1시간 전, 06:30~22:30 에만)
- 23:00~06:15 에는 아무것도 오지 않음. 미리 걸어 둔 요약은 끝줄에 '(03:30 예보 기준)'처럼 예보 시각이 적힘

- 저장소 Settings › Secrets and variables › Actions 에 `NTFY_TOPIC` (구독할 채널 이름) 등록
- 폰의 ntfy 앱에서 같은 채널 이름을 구독
- 위치는 workflow 파일의 `LAT` / `LON` / `PLACE` 로 바꿀 수 있음
