"""하늘옷장 - 날씨 알림 (GitHub Actions 에서 실행, ntfy 로 푸시)

GitHub 예약 실행은 몇 시간씩 늦거나 아예 빠짐(2026-12-19 아침 창 06:07~09:07 에 0번).
그래서 언제 돌든 돈 김에 '다음 알림'을 ntfy 예약 발송(delay)으로 걸어 둠 → GitHub 가 그 시각에 안 돌아도 ntfy 가 제시간에 보냄.
워크플로는 하루 종일 15분마다 돌고(실제로는 들쭉날쭉), 무엇을 언제 보낼지는 이 스크립트가 한국 시각으로 정함.

요약 (늘 보냄: 특이사항이 없으면 우선순위 3, 있으면 4)
| 이름     | 창(이 안에 돌면 바로 보냄) | 예약 시각 | 무엇                                                                 |
|----------|---------------------------|-----------|----------------------------------------------------------------------|
| morning  | 06:15~09:00               | 06:30     | 오늘: 남은 비·눈(천둥번개), 출근길 안개·빙판·추위, 한파, 폭염·열대야, 강풍, 먼지, 자외선, 일교차, 기압 |
| commute  | 퇴근 75분 전~퇴근 시각    | 창 시작   | 퇴근 시각 기온·체감, 퇴근 앞뒤(1시간 전~2시간 뒤) 비·눈·강풍·먼지, 밤사이 비·눈 |
| evening  | 20:45~23:00               | 21:00     | 내일: 아침 요약과 같은 항목 (금요일엔 토·일 줄 weekend, 일요일엔 다음 7일 weekly) |
- 창 안에 돌았고 그 창의 요약이 아직 없으면 바로 보냄. 창 밖이면 앞으로 SCHED_AHEAD(24)시간 안의 창 가운데
  아직 보내지도 걸지도 않은 것을 예약 시각에 걸어 둠. 예약으로 가는 요약은 끝줄에 '(03:30 예보 기준)'
- 걸어 둔 요약은 나중 실행이 새 예보로 바꿔 끼움(같은 sequence_id 로 다시 올리면 ntfy 가 앞의 예약을 지우고 바꿈):
  예보가 3시간(도착까지 남은 시간의 1/3 이 더 길면 그만큼) 넘게 묵었거나, 도착 1시간 안인데 30분 넘게 묵었을 때.
  도착 10분 안이면 안 건드림
- 예보를 받는 것은 할 일이 있을 때만: 06:30~22:30 밖에 돈 실행은 요약이 다 걸려 있고 덜 묵었으면 예보를 안 받고 끝

그때그때 알림 (06:30~22:30 에 도착하는 것만, 종류마다 6시간에 한 번)
| 이름      | 무엇                                                                         |
|-----------|------------------------------------------------------------------------------|
| thunder   | 천둥번개(날씨 코드 95·96·99) 시작                                            |
| rain      | 비·눈 시작(기준은 wet_ranges 와 같음 = 앱의 우산 기준)                         |
| wind      | 풍속 9m/s 이상 시작(14m/s 이상은 '매우 강한 바람')                             |
| dust      | 미세먼지 나쁨(PM2.5 36↑·PM10 81↑) 시작, 매우나쁨(76↑·151↑)은 한 번 더         |
| drop      | 3시간 안에 6° 이상 내림 + 어제 그 시각보다도 4° 이상 낮음                      |
| freeze    | 13시 이후 그날 처음 영하로 내려감(어제 그 시각은 영상)                         |
| clear     | 내리던 비·눈이 그치고 그 뒤 3시간 넘게 안 옴                                  |
| dustclear | 나쁨이던 먼지가 보통 이하로 내려가 3시간 넘게 유지                             |
- 앞으로 SOON_AHEAD(12)시간 안에 시작하는 것을 찾아, 시작 SOON_LEAD(60)분 전에 도착하게 예약(이미 지났으면 바로).
  06:30 전이면 06:30 으로 당겨 늦추되(그때 이미 시작했으면 안 보냄), 22:30 이후면 안 보냄
- 30분 안에 도착할 것들은 알림 하나로 묶음(제목은 위 표의 순서로 가장 급한 것). clear·dustclear 만이면 우선순위 3, 그 밖은 4
- 도착 1시간 전 안에 나간(또는 걸린) 요약이 같은 일을 이미 말했으면 건너뜀(비·눈·천둥번개·강풍·먼지)
- 걸어 둔 그때그때 알림은 다음 실행이 다시 맞춰 봄: 새 예보에도 같은 종류가 30분 안 차이로 있으면 둠, 없으면 지움(DELETE)
- 모든 수치 기준은 아래 '기준값' 묶음에 있음

같은 알림을 두 번 보내지 않기: 상태를 저장하지 않고, 보내기 전에 ntfy 의 보관 메시지를 예약된 것까지(sched=1) 읽어 봄.
요약은 제목(' 오늘 날씨'·' 내일 날씨'·' 퇴근길')으로, 그때그때 알림은 종류마다 다른 이모지 태그로 가름.
세 번 다 못 읽으면 이번 실행은 아무것도 보내지도 걸지도 않음(다음 실행이 다시 봄, '::warning::'). 401·403 같은 4xx(429 빼고)는 다시 안 읽고
'::error::' + exit 1(채널 이름·권한은 사람이 고칠 것).
걸어 둔 그때그때 알림은 새 예보로 판정할 수 없으면(대기질 못 받음 → 먼지·먼지 걷힘, 그 근처 예보 칸이 빔 → 모두) 지우지 않고 그대로 둠.
보내는 순간마다 지금 시각을 다시 봄: 바로 나갈 것이 창 끝을 넘었으면 안 보내고, 재시도로 예약 시각이 지났으면 같은 sequence_id 로 바로.
한 건이 실패해도 나머지는 계속 보냄.
수동 실행(workflow_dispatch)은 창·중복과 무관하게 바로(또는 AT 분 뒤에) 보내고 태그 '수동'을 붙임 → 예약 실행의 판정에서 빠짐.

ntfy (docs.ntfy.sh, 2026-12-19 확인): 예약은 JSON 의 delay(유닉스 초), 10초~3일. 예약된 메시지는 poll 에 sched=1 을 붙여야 보이고
time 이 도착 시각. 같은 sequence_id 로 다시 올리면 앞의 예약이 지워지고 바뀜, DELETE /<채널>/<sequence_id> 는 예약을 지움(v2.16.0~).

환경 변수: NTFY_TOPIC(필수, 저장소 Secret), LAT, LON, PLACE, DRY_RUN,
           COMMUTE_AM(출근 시각, 기본 8), COMMUTE_PM(퇴근 시각, 기본 18), NOTIFY_OFF(끌 종류, 쉼표로),
           AM_WINDOW(기본 06:15-09:00), PM_WINDOW(기본 20:45-23:00), COMMUTE_WINDOW(기본 퇴근 75분 전~퇴근),
           SOON_WINDOW(기본 06:30-22:30), SOON_AHEAD(몇 시간 앞까지, 기본 12), SOON_LEAD(시작 몇 분 전, 기본 60),
           SOON_GAP(같은 종류 사이, 기본 6시간), SCHED_AHEAD(요약을 몇 시간 앞까지 걸지, 기본 24)
           GITHUB_EVENT_NAME(Actions 가 넣음. schedule 일 때만 판정, 그 밖은 수동으로 봄)
수동 실행: MODE(morning|evening|commute|events|auto), KIND(종류 하나: 요약은 실제 예보로, 그때그때 알림은 보기 글로), ALWAYS,
           AT(몇 분 뒤 도착하게 예약, 1~180. 비우면 바로)
시험용: NOW(한국 시각 'YYYY-MM-DDTHH:MM'), FORECAST_JSON·AIR_JSON(저장된 응답 파일),
        NTFY_HISTORY(보관 메시지 파일: JSON 목록 또는 한 줄에 하나, 예약된 것은 time 이 앞날. 'fail' 이면 읽기 실패로 봄)
"""
import json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
APP_URL = "https://dz005-h2o2.github.io/weather/"
NTFY = "https://ntfy.sh/"
# ntfy 쓰기(보내기·예약·지우기)가 429·5xx·끊김이면 Retry-After(없으면 10→30→60초)를 따라 세 번 더. ntfy.sh 의 한도는 보내는 IP 마다라
# (docs.ntfy.sh/publish '#limitations': 요청 60개 + 5초에 하나, 하루 250통) GitHub 러너처럼 IP 를 남과 같이 쓰면 남의 몫으로도 걸림.
# Retry-After 가 60초를 넘거나(하루 한도 등) 이번 실행의 기다림 합이 RETRY_BUDGET 을 넘으면 기다리지 않고 그만.
# 끝내 429·5xx·끊김이면 '::warning::' + exit 0(GitHub 실패 메일이 안 가게, 다음 실행이 다시 걺). 채널이 틀렸거나 그 밖의 4xx 처럼 사람이 고칠 것만 exit 1
RETRY_WAITS = (10, 30, 60)
RETRY_BUDGET = 150                     # 초. 작업 제한 5분(notify.yml timeout-minutes) 안에 끝나게

# ---------- 기준값 (실제로 써 보고 고칠 것) ----------
WET_POP, WET_MM = 50, 0.2              # 젖은 시각: 강수확률 50%↑ 또는 0.2mm↑ (앱의 우산 기준)
WIND_MS, WIND_STRONG = 9, 14           # 강풍, 매우 강한 바람 (m/s)
PM25_BAD, PM10_BAD = 36, 81            # 나쁨
PM25_VERY, PM10_VERY = 76, 151         # 매우나쁨
THUNDER, FOG = (95, 96, 99), (45, 48)  # 날씨 코드
DROP_DEG, DROP_YDAY = 6, 4             # 기온 뚝: 3시간 안 내림, 어제 그 시각보다 낮은 양
HEAT_APP, TROPICAL_MIN = 33, 25        # 폭염(체감 최고), 열대야(18시~다음 날 9시 최저)
UV_HIGH, UV_VERY = 6, 8                # 자외선 높음, 매우 높음
CLEAR_HOURS = 3                        # 그친 뒤·걷힌 뒤 '넘게' 유지할 시간
FREEZE_FROM = 13                       # 영하 진입 알림은 이 시 이후에 시작하는 것만(아침 영하는 아침 요약이 말함)

# ---------- 예약 ----------
TARGET = {"morning": "06:30", "evening": "21:00"}   # 요약 예약 시각(창 밖이면 창 시작). 퇴근 전은 창 시작
REFRESH = timedelta(hours=3)           # 걸어 둔 요약의 예보가 이만큼(도착까지 남은 시간의 1/3 이 더 길면 그만큼) 묵으면 바꿔 끼움
REFRESH_NEAR = (timedelta(hours=1), timedelta(minutes=30))   # 도착 1시간 안이면 30분만 묵어도
GUARD = timedelta(minutes=10)          # 도착 10분 안의 예약은 안 건드림(바꾸는 사이 나가 버리면 '고친 알림'이 한 번 더 옴)
GROUP = timedelta(minutes=30)          # 이만큼 안에 도착할 그때그때 알림은 하나로 묶음, 다시 맞춰 볼 때도 이만큼 차이까지 같은 것으로 봄
NOW_SLACK = timedelta(minutes=1)       # 도착이 이만큼 안이면 예약 없이 바로

SUMMARIES = ("morning", "evening", "commute")
EVENTS = ("thunder", "rain", "wind", "dust", "drop", "freeze", "clear", "dustclear")   # 급한 차례
EXTRAS = ("weekend", "weekly")
URGENT = {"thunder", "rain", "wind", "dust", "drop", "freeze"}
EVENT_TAG = {"thunder": "zap", "rain": "umbrella", "wind": "dash", "dust": "mask",
             "drop": "chart_with_downwards_trend", "freeze": "thermometer", "clear": "rainbow", "dustclear": "sparkles"}
TAG_EVENT = {**{v: k for k, v in EVENT_TAG.items()}, "snowflake": "rain"}
VERY_TAG = "warning"           # 먼지 매우나쁨 알림에 더 붙임
MANUAL_TAG = "수동"            # 수동 실행으로 보낸 알림. 예약 실행의 판정에서 빠짐
NAMES = {"morning": "아침 요약", "evening": "저녁 요약", "commute": "퇴근 전 요약", "thunder": "천둥번개",
         "rain": "비·눈 시작", "wind": "강풍", "dust": "미세먼지", "drop": "기온 뚝", "freeze": "영하 진입",
         "clear": "비·눈 그침", "dustclear": "먼지 걷힘"}
RAIN_LINE = re.compile(r"^([비눈]) (종일|(\d+)시|(\d+)~(\d+)시)( 외)?")      # 요약의 비·눈 줄
DUST_LINE = re.compile(r"^(초)?미세먼지 (매우나쁨|나쁨)")                    # 요약의 먼지 줄
BASIS_LINE = re.compile(r"\((?:(전날) |(\d{1,2})/(\d{1,2}) )?(\d{2}):(\d{2}) 예보 기준\)\s*$")   # 예약 글 끝줄


def r0(x):
    """앱(Math.round)과 같은 반올림: .5 는 위로"""
    return int(math.floor(x + 0.5))


def fetch_json(url, what, tries=3):
    last = None
    for attempt in range(tries):                   # 일시적 네트워크 오류·타임아웃: 다시 시도
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            last = e
            if isinstance(e, urllib.error.HTTPError) and 400 <= e.code < 500 and e.code != 429:
                break                              # 요청 자체가 잘못된 경우는 다시 해도 같음
            if attempt < tries - 1:
                print(f"{what} 요청 실패({e}) - {3 * (attempt + 1)}초 뒤 다시 시도", file=sys.stderr)
                time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{what}를 받지 못했습니다: {last}")


def fetch_forecast(lat, lon):
    # 변수 이름은 앱(src/data.js)이 실제로 쓰는 것과 같음: hourly uv_index, daily apparent_temperature_max
    return fetch_json("https://api.open-meteo.com/v1/forecast"
                      f"?latitude={lat}&longitude={lon}"
                      "&hourly=temperature_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,wind_speed_10m,pressure_msl,uv_index"
                      "&daily=temperature_2m_max,temperature_2m_min,apparent_temperature_max,apparent_temperature_min,precipitation_sum,precipitation_probability_max"
                      "&wind_speed_unit=ms&timezone=Asia%2FSeoul&past_days=1&forecast_days=8", "예보")


def fetch_air(lat, lon):
    """미세먼지 예보. 실패해도 날씨 알림은 그대로 보내야 하므로 None 을 돌려줌"""
    try:
        return fetch_json("https://air-quality-api.open-meteo.com/v1/air-quality"
                          f"?latitude={lat}&longitude={lon}&hourly=pm10,pm2_5&timezone=Asia%2FSeoul&past_days=1&forecast_days=3", "미세먼지 예보", tries=2)
    except Exception as e:                         # noqa: BLE001 - 어떤 이유든 미세먼지만 건너뜀
        print(f"미세먼지 예보 생략: {e}", file=sys.stderr)
        return None


def series(data, air=None):
    """시각마다 한 줄: [(한국 시각, {hour, temp, app, pop, mm, code, wind, pres, uv, pm25, pm10})]"""
    H = data["hourly"]
    n = len(H["time"])

    def col(k):
        return H.get(k) or [None] * n
    aq = {}
    if air and air.get("hourly", {}).get("time"):
        A = air["hourly"]
        m = len(A["time"])
        p25, p10 = A.get("pm2_5") or [None] * m, A.get("pm10") or [None] * m
        aq = {t: (p25[i], p10[i]) for i, t in enumerate(A["time"])}
    app, pres, uv = col("apparent_temperature"), col("pressure_msl"), col("uv_index")
    out = []
    for i, t in enumerate(H["time"]):
        if H["temperature_2m"][i] is None:
            continue
        dt = datetime.fromisoformat(t).replace(tzinfo=KST)
        out.append((dt, {
            "hour": dt.hour,
            "temp": H["temperature_2m"][i],
            "app": app[i],
            "pop": H["precipitation_probability"][i] or 0,
            "mm": H["precipitation"][i] or 0,
            "code": H["weather_code"][i] or 0,
            "wind": H["wind_speed_10m"][i] or 0,
            "pres": pres[i],
            "uv": uv[i],
            "pm25": aq.get(t, (None, None))[0],
            "pm10": aq.get(t, (None, None))[1],
        }))
    return out


def hours_of(data, date, air=None):
    return [h for dt, h in series(data, air) if dt.strftime("%Y-%m-%d") == date]


def is_wet(h):
    return h["pop"] >= WET_POP or h["mm"] >= WET_MM


def wet_ranges(hours, from_hour=0):
    out, cur = [], None
    for h in hours:
        if h["hour"] < from_hour:
            continue
        if is_wet(h):
            if cur and h["hour"] == cur[1] + 1:
                cur[1] = h["hour"]
            else:
                cur = [h["hour"], h["hour"]]
                out.append(cur)
        else:
            cur = None
    return out


def fmt_range(r):
    if r[0] == 0 and r[1] >= 23:
        return "종일"
    return f"{r[0]}시" if r[0] == r[1] else f"{r[0]}~{r[1] + 1}시"


def is_snow(code):
    return 71 <= code <= 77 or code in (85, 86)


def at(hours, hh):
    return next((h for h in hours if h["hour"] == hh), None)


def dust_level(h):
    """0 보통 이하 · 1 나쁨 · 2 매우나쁨 · None 자료 없음"""
    p25, p10 = h.get("pm25"), h.get("pm10")
    if p25 is None and p10 is None:
        return None
    if (p25 or 0) >= PM25_VERY or (p10 or 0) >= PM10_VERY:
        return 2
    return 1 if (p25 or 0) >= PM25_BAD or (p10 or 0) >= PM10_BAD else 0


def dust_line(hours):
    """그 시각들에 나쁨 이상이면 ('초미세먼지 나쁨 (PM2.5 40) · 마스크 챙기세요', 등급), 아니면 None"""
    pm25 = max((h["pm25"] for h in hours if h.get("pm25") is not None), default=None)
    pm10 = max((h["pm10"] for h in hours if h.get("pm10") is not None), default=None)
    if not ((pm25 is not None and pm25 >= PM25_BAD) or (pm10 is not None and pm10 >= PM10_BAD)):
        return None
    g25 = 0 if pm25 is None else 2 if pm25 >= PM25_VERY else 1 if pm25 >= PM25_BAD else 0
    g10 = 0 if pm10 is None else 2 if pm10 >= PM10_VERY else 1 if pm10 >= PM10_BAD else 0
    by25 = g25 >= g10                              # 더 나쁜 쪽의 이름·값(같으면 초미세먼지). 등급과 숫자가 늘 같은 물질
    level = max(g25, g10)
    return (f"{'초미세먼지' if by25 else '미세먼지'} {'매우나쁨' if level == 2 else '나쁨'} "
            f"({'PM2.5 ' + str(r0(pm25)) if by25 else 'PM10 ' + str(r0(pm10))}) · 마스크 챙기세요"), level


def rain_line(hrs, ranges, mm, suffix):
    """요약의 비·눈 줄: '비 15~18시 외 (3mm, 천둥번개) · 우산 챙기세요' (앞부분은 RAIN_LINE 이 읽음)"""
    wet_hours = [h for h in hrs if any(r[0] <= h["hour"] <= r[1] for r in ranges)]
    snow = any(is_snow(h["code"]) for h in wet_hours)
    thunder = any(h["code"] in THUNDER for h in wet_hours)
    when = fmt_range(ranges[0]) + (" 외" if len(ranges) > 1 else "")
    extra = ([f"{r0(mm)}mm"] if mm >= 1 else []) + (["천둥번개"] if thunder else [])
    line = f"{'눈' if snow else '비'} {when}" + (f" ({', '.join(extra)})" if extra else "") + suffix
    return line, snow, thunder


WEEKDAYS = "월화수목금토일"


def week_summary(data, now, am_h=8):
    """내일부터 7일: 가장 추운 아침(출근 시각) + 비·눈 오는 날과 때"""
    def part(h):
        return "새벽" if h < 6 else "출근길" if h <= 9 else "오전" if h < 12 else "오후" if h < 17 else "퇴근길" if h <= 19 else "밤"
    cold, wets = None, []
    for k in range(1, 8):
        day = now + timedelta(days=k)
        date = day.strftime("%Y-%m-%d")
        hrs = hours_of(data, date)
        if not hrs:
            continue
        name = "내일" if k == 1 else WEEKDAYS[day.weekday()]
        am = at(hrs, am_h)
        if am and (cold is None or am["temp"] < cold[1]):
            cold = (name, am["temp"])
        rs = wet_ranges(hrs)
        if rs:
            snow = any(is_snow(h["code"]) for h in hrs if rs[0][0] <= h["hour"] <= rs[0][1])
            wets.append((name, part(rs[0][0]), snow))
    out = []
    if cold:
        out.append(f"가장 추운 아침 {cold[0]} {r0(cold[1])}°")
    if wets:
        kind = "눈" if all(w[2] for w in wets) else "비"
        out.append(f"{kind} " + ", ".join(f"{w[0]} {w[1]}" for w in wets[:4]) + (" 외" if len(wets) > 4 else ""))
    else:
        out.append("한 주 비 소식 없음")
    return " · ".join(out)


def weekend_lines(data, now):
    """금요일 저녁: 토·일 한 줄씩 '토요일 -3° / 5° · 비 14~18시'"""
    D = data["daily"]
    out = []
    for k in (1, 2):
        day = now + timedelta(days=k)
        date = day.strftime("%Y-%m-%d")
        if date not in D["time"]:
            continue
        di = D["time"].index(date)
        lo, hi = D["temperature_2m_min"][di], D["temperature_2m_max"][di]
        hrs = hours_of(data, date)
        rs = wet_ranges(hrs)
        if rs:
            snow = any(is_snow(h["code"]) for h in hrs if any(r[0] <= h["hour"] <= r[1] for r in rs))
            wet = f"{'눈' if snow else '비'} {fmt_range(rs[0])}" + (" 외" if len(rs) > 1 else "")
        else:
            wet = "비·눈 없음"
        temps = f"{r0(lo)}° / {r0(hi)}°" if lo is not None and hi is not None else "기온 자료 없음"
        out.append(f"{WEEKDAYS[day.weekday()]}요일 {temps} · {wet}")
    return out


def pressure_drop(hrs, from_h=0, span=6):
    """span 시간 안에 가장 크게 떨어진 기압: (떨어진 양 hPa, 시작 시, 끝 시) 또는 None"""
    ps = [(h["hour"], h["pres"]) for h in hrs if h["hour"] >= from_h and h.get("pres") is not None]
    best = None
    for i, (h0, p0) in enumerate(ps):
        for h1, p1 in ps[i + 1:]:
            if h1 - h0 > span:
                break
            d = p0 - p1
            if best is None or d > best[0] + 0.05 or (abs(d - best[0]) <= 0.05 and h1 - h0 < best[2] - best[1]):
                best = (d, h0, h1)                 # 같은 낙폭이면 더 짧은 구간
    return best


def build(data, mode, place, now, air=None, am_h=8, pm_h=18):
    """아침(오늘)·저녁(내일) 요약: (제목, 항목들, 한 줄 요약, 태그). now = 도착 시각(예약이면 앞날)"""
    S = series(data, air)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    target = tomorrow if mode == "evening" else today
    prev = today if mode == "evening" else (now - timedelta(days=1)).strftime("%Y-%m-%d")
    hrs = [h for dt, h in S if dt.strftime("%Y-%m-%d") == target]
    prev_hrs = [h for dt, h in S if dt.strftime("%Y-%m-%d") == prev]
    D = data["daily"]
    if target not in D["time"] or not hrs:
        # 예보 범위에 그 날이 없으면 틀린 알림을 보내느니 실패로 끝냄 (Actions 가 실패 메일을 보냄)
        sys.exit(f"예보에 {target} 자료가 없습니다 (받은 날짜: {D['time'][0]}~{D['time'][-1]})")
    di = D["time"].index(target)
    tmax, tmin, amin = D["temperature_2m_max"][di], D["temperature_2m_min"][di], D["apparent_temperature_min"][di]
    amax = (D.get("apparent_temperature_max") or [None] * len(D["time"]))[di]
    mm = D["precipitation_sum"][di] or 0

    items, tags = [], []
    from_h = now.hour if mode == "morning" else 0
    ranges = wet_ranges(hrs, from_h)
    if ranges:
        # 출근: 출근 시각 앞뒤 1시간 · 퇴근: 1시간 전 ~ 2시간 뒤 (앱과 같은 기준)
        commute = ("출근길" if any(r[0] <= am_h + 1 and r[1] >= am_h - 1 for r in ranges)
                   else "퇴근길" if any(r[0] <= pm_h + 2 and r[1] >= pm_h - 1 for r in ranges) else "")
        line, snow, thunder = rain_line(hrs, ranges, mm, f" · {commute} 우산" if commute else " · 우산 챙기세요")
        items.append(line)
        tags.append("snowflake" if snow else "umbrella")
        if thunder:
            tags.append("zap")

    if any(h["code"] in FOG for h in hrs if am_h - 1 <= h["hour"] <= am_h + 1 and h["hour"] >= from_h):
        items.append("출근길 안개 · 운전 주의")
        tags.append("fog")
    am, pam = at(hrs, am_h), at(prev_hrs, am_h)
    # 빙판: 밤사이(전날 18시~출근 시각) 비·눈이 있었거나 내리는 중이고 출근 시각 기온 0° 이하
    night_wet = [h for h in prev_hrs if h["hour"] >= 18 and is_wet(h)] + [h for h in hrs if h["hour"] <= am_h and is_wet(h)]
    if am and night_wet and r0(am["temp"]) <= 0:
        kind = "눈" if any(is_snow(h["code"]) for h in night_wet) else "비"
        items.append(f"길 미끄러움 주의 · 밤사이 {kind}, 아침 {am_h}시 {r0(am['temp'])}°")
        tags.append("warning")
    if am and pam and am["temp"] - pam["temp"] <= -4:
        items.append(f"출근길 {am_h}시 {r0(am['temp'])}° · {'오늘' if mode == 'evening' else '어제'}보다 {r0(abs(am['temp'] - pam['temp']))}° 추움")
        tags.append("cold_face")
    if amin is not None and amin <= -10:
        items.append(f"체감 최저 {r0(amin)}° 한파 · 방한 단단히")
        if "cold_face" not in tags:
            tags.append("cold_face")
    if amax is not None and amax >= HEAT_APP:
        items.append(f"폭염 · 체감 최고 {r0(amax)}° · 물 자주 마시세요")
        tags.append("hot_face")
    t18 = datetime.fromisoformat(target).replace(tzinfo=KST) + timedelta(hours=18)
    night = [h["temp"] for dt, h in S if t18 <= dt <= t18 + timedelta(hours=15)]
    if len(night) >= 12 and min(night) >= TROPICAL_MIN:
        items.append(f"열대야 · 밤 최저 {r0(min(night))}°")
        if "hot_face" not in tags:
            tags.append("hot_face")
    max_wind = max((h["wind"] for h in hrs if h["hour"] >= from_h), default=0)
    if max_wind >= WIND_MS:
        items.append(f"강풍 최대 {r0(max_wind)}m/s")
        tags.append("dash")

    # 미세먼지: 활동 시간(7~21시)에 '나쁨' 이상
    d = dust_line([h for h in hrs if max(7, from_h) <= h["hour"] <= 21])
    if d:
        items.append(d[0])
        tags.append("mask")
    uvs = [h for h in hrs if h.get("uv") is not None and h["hour"] >= from_h]
    if uvs:
        top = max(uvs, key=lambda h: h["uv"])
        u = r0(top["uv"])
        if u >= UV_HIGH:
            items.append(f"자외선 {'매우 높음' if u >= UV_VERY else '높음'} (UV {u}, {top['hour']}시쯤) · 선크림 챙기세요")
            tags.append("sunny")
    # 큰 일교차
    if tmax is not None and tmin is not None and tmax - tmin >= 12:
        items.append(f"일교차 {r0(tmax - tmin)}° · 겉옷 챙기세요")
    # 기압 급하강: 6시간 안에 5hPa 이상
    drop = pressure_drop(hrs, from_h)
    if drop and drop[0] >= 5:
        items.append(f"기압 급하강 (-{r0(drop[0])}hPa, {drop[1]}~{drop[2]}시) · 컨디션 주의")

    day_word = "내일" if mode == "evening" else "오늘"
    summary = f"{day_word} {r0(tmin)}° / {r0(tmax)}°" + (f" · 아침 {am_h}시 {r0(am['temp'])}°" if am else "")
    title = f"{place} {day_word} 날씨"
    return title, items, summary, tags


def build_commute(data, place, now, air=None, am_h=8, pm_h=18):
    """퇴근 전 요약: (제목, 항목들, 한 줄 요약, 태그)"""
    S = series(data, air)
    today = now.date()
    hrs = [h for dt, h in S if dt.date() == today]
    if not hrs:
        sys.exit(f"예보에 {today} 자료가 없습니다")
    win = [h for h in hrs if pm_h - 1 <= h["hour"] <= pm_h + 2]      # 퇴근 1시간 전 ~ 2시간 뒤
    items, tags = [], []
    ranges = [r for r in wet_ranges(hrs, now.hour) if r[0] <= pm_h + 2 and r[1] >= pm_h - 1]
    if ranges:
        mm = sum(h["mm"] for h in hrs if any(r[0] <= h["hour"] <= r[1] for r in ranges))
        line, snow, thunder = rain_line(hrs, ranges, mm, " · 퇴근길 우산")
        items.append(line)
        tags.append("snowflake" if snow else "umbrella")
        if thunder:
            tags.append("zap")
    w = max((h["wind"] for h in win), default=0)
    if w >= WIND_MS:
        items.append(f"강풍 최대 {r0(w)}m/s")
        tags.append("dash")
    d = dust_line(win)
    if d:
        items.append(d[0])
        tags.append("mask")
    # 밤사이: 퇴근 2시간 뒤 다음 시각 ~ 다음 날 6시
    t0 = datetime.combine(today, datetime.min.time(), KST)
    night = [(dt, h) for dt, h in S if t0 + timedelta(hours=pm_h + 3) <= dt <= t0 + timedelta(hours=30) and is_wet(h)]
    if night:
        snow = any(is_snow(h["code"]) for _, h in night)
        first = night[0][0]
        items.append(f"밤사이 {'눈' if snow else '비'} ({'내일 ' if first.date() != today else ''}{first.hour}시쯤부터)"
                     + (" · 내일 아침 길 미끄러움 주의" if snow else ""))
        tag = "snowflake" if snow else "umbrella"
        if tag not in tags:
            tags.append(tag)
    p = at(hrs, pm_h)
    summary = (f"퇴근 {pm_h}시 {r0(p['temp'])}°" + (f" (체감 {r0(p['app'])}°)" if p.get("app") is not None else "")
               if p else f"퇴근 {pm_h}시 예보 없음")
    return f"{place} 퇴근길", items, summary, tags


def summary_message(data, mode, place, now, air, am_h, pm_h, always, off=(), force=()):
    """요약 알림. now = 도착 시각. 보낼 것이 없으면 (None, 한 줄 요약)"""
    if mode == "commute":
        title, items, summary, tags = build_commute(data, place, now, air, am_h, pm_h)
    else:
        title, items, summary, tags = build(data, mode, place, now, air, am_h, pm_h)
    if mode == "evening" and ("weekend" in force or (now.weekday() == 4 and "weekend" not in off)):   # 금요일 저녁
        items += weekend_lines(data, now)
        tags.append("calendar")
    if mode == "evening" and ("weekly" in force or (now.weekday() == 6 and "weekly" not in off)):     # 일요일 저녁
        items.append("이번 주: " + week_summary(data, now, am_h))
        if "calendar" not in tags:
            tags.append("calendar")
    if not items and not always:
        return None, summary
    body = "\n".join(items + [summary]) if items else summary
    return {"title": title, "message": body, "tags": tags or ["partly_sunny"],
            "click": APP_URL, "priority": 4 if items else 3}, summary


def basis_note(at_, basis):
    """예약 글 끝줄: '(03:30 예보 기준)' · 도착 전날이면 '(전날 18:00 예보 기준)'"""
    days = (at_.date() - basis.date()).days
    day = "" if days == 0 else "전날 " if days == 1 else f"{basis.month}/{basis.day} "
    return f"({day}{basis:%H:%M} 예보 기준)"


def parse_basis(body, at_):
    """예약 글 끝줄에서 예보를 받은 시각. 끝줄이 없으면 None"""
    g = BASIS_LINE.search(body or "")
    if not g:
        return None
    if g.group(1):
        d = at_.date() - timedelta(days=1)
    elif g.group(2):
        d = at_.date().replace(month=int(g.group(2)), day=int(g.group(3)))
        if d > at_.date():
            d = d.replace(year=d.year - 1)
    else:
        d = at_.date()
    return datetime(d.year, d.month, d.day, int(g.group(4)), int(g.group(5)), tzinfo=KST)


# ---------- 그때그때 알림 ----------
def detect_events(S, now, place, am_h, pm_h, ahead, kinds, when):
    """앞으로 ahead 시간 안에 시작하는 일들: ([{kind, level, title, line, tags, hours, start, at}], {종류: 안 걸린 까닭})
    when(시작 시각) → (도착 시각, '') 또는 (None, 안 보내는 까닭). 글의 '내일'은 도착한 날 기준"""
    pos = {dt: i for i, (dt, _) in enumerate(S)}
    hour0 = now.replace(minute=0, second=0, microsecond=0)
    if hour0 not in pos:
        return [], {k: f"{now:%H}시 예보 없음" for k in kinds}
    cur = S[pos[hour0]][1]
    fut = [i for i, (dt, _) in enumerate(S) if now < dt <= now + timedelta(hours=ahead)]
    events, why, late = [], {}, {}

    def prev_of(i):
        return i - 1 if i > 0 and S[i][0] - S[i - 1][0] == timedelta(hours=1) else None

    def run_from(i, pred, limit=24):
        out = [i]
        while out[-1] + 1 < len(S) and len(out) < limit and S[out[-1] + 1][0] - S[out[-1]][0] == timedelta(hours=1) \
                and pred(S[out[-1] + 1][1]):
            out.append(out[-1] + 1)
        return out

    def holds(i, pred, n):
        """i 부터 n 시각이 이어서 pred 인가"""
        return pred(S[i][1]) and len(run_from(i, pred, n)) >= n

    def starts(pred):
        """앞으로 시작하는 때: pred 이고 바로 앞 시각은 pred 가 아님"""
        return [i for i in fut if pred(S[i][1]) and (prev_of(i) is None or not pred(S[prev_of(i)][1]))]

    def hh(i, ref):
        dt = S[i][0]
        return ("내일 " if dt.date() != ref else "") + f"{dt.hour}시"

    def until(i_last, ref):
        e = S[i_last][0] + timedelta(hours=1)
        if e.hour == 0 and e.date() == ref + timedelta(days=1):
            return "자정"
        return ("내일 " if e.date() != ref else "") + f"{e.hour}시"

    def add(kind, i_start, make, idx, level=1):
        """make(ref 날짜) → (제목, 글, 태그)"""
        at_, reason = when(S[i_start][0])
        if at_ is None:
            late.setdefault(kind, reason)
            return
        title, line, tags = make(at_.date())
        events.append({"kind": kind, "level": level, "title": f"{place} {title}", "line": line, "tags": tags,
                       "hours": [(S[i][0].date(), S[i][0].hour) for i in idx], "start": S[i_start][0], "at": at_})

    def none_why(kind, already, text="없음"):
        if not any(e["kind"] == kind for e in events):
            why[kind] = late.get(kind) or (already if already else text)

    thunder = lambda h: h["code"] in THUNDER   # noqa: E731
    windy = lambda h: h["wind"] >= WIND_MS     # noqa: E731

    if "thunder" in kinds:
        for i in starts(thunder):
            run = run_from(i, thunder)
            add("thunder", i, lambda ref, i=i, run=run: (
                "곧 천둥번개", f"{hh(i, ref)}쯤부터 천둥번개 · {until(run[-1], ref)}까지 · 실내로 피하세요", ["zap"]), run)
        none_why("thunder", "이미 천둥번개" if thunder(cur) else "")

    if "rain" in kinds:
        for i in starts(is_wet):
            run = run_from(i, is_wet)
            snow = any(is_snow(S[j][1]["code"]) for j in run)
            kind = "눈" if snow else "비"
            mm = sum(S[j][1]["mm"] for j in run)
            hs = [S[j][0].hour for j in run if S[j][0].date() == S[i][0].date()]
            commute = ("출근길" if min(hs) <= am_h + 1 and max(hs) >= am_h - 1      # build() 와 같은 기준
                       else "퇴근길" if min(hs) <= pm_h + 2 and max(hs) >= pm_h - 1 else "")
            add("rain", i, lambda ref, i=i, run=run, kind=kind, mm=mm, commute=commute, snow=snow: (
                f"곧 {kind}", f"{hh(i, ref)}쯤부터 {kind} · {until(run[-1], ref)}까지" + (f" ({r0(mm)}mm)" if mm >= 1 else "")
                + (f" · {commute} 우산" if commute else " · 우산 챙기세요"), ["snowflake" if snow else "umbrella"]), run)
        none_why("rain", "이미 비·눈" if is_wet(cur) else "")

    if "wind" in kinds:
        for i in starts(windy):
            run = run_from(i, windy)
            top = max(S[j][1]["wind"] for j in run)
            add("wind", i, lambda ref, i=i, run=run, top=top: (
                "곧 강풍", f"{hh(i, ref)}쯤부터 {'매우 강한 바람' if top >= WIND_STRONG else '강풍'} 최대 {r0(top)}m/s"
                f" · {until(run[-1], ref)}까지", ["dash"]), run)
        none_why("wind", "이미 강풍" if windy(cur) else "",
                 f"없음 (최대 {max((S[j][1]['wind'] for j in fut), default=0):.1f}m/s)")

    cl = dust_level(cur)
    lv = lambda i: dust_level(S[i][1])         # noqa: E731
    if "dust" in kinds:
        if cl is None:
            why["dust"] = "먼지 자료 없음"
        else:
            for i in fut:
                p = prev_of(i)
                if lv(i) is not None and lv(i) >= 1 and lv(i) > ((lv(p) or 0) if p is not None else 0):
                    run = run_from(i, lambda h: (dust_level(h) or 0) >= 1)
                    text, level = dust_line([S[j][1] for j in run])
                    add("dust", i, lambda ref, i=i, text=text, level=level: (
                        text.split(" (")[0], f"{hh(i, ref)}쯤부터 {text}", ["mask"] + ([VERY_TAG] if level == 2 else [])),
                        run, level)
            none_why("dust", "이미 나쁨" if cl >= 1 else "")

    if "dustclear" in kinds:
        clean = lambda h: dust_level(h) == 0   # noqa: E731
        for i in fut:
            p = prev_of(i)
            if p is not None and (lv(p) or 0) >= 1 and holds(i, clean, CLEAR_HOURS + 1):
                add("dustclear", i, lambda ref, i=i: (
                    "먼지 걷힘", f"{hh(i, ref)}쯤부터 먼지 보통 이하 · 환기하기 좋아요", ["sparkles"]), [i])
        none_why("dustclear", "", "걷히는 때 없음")

    if "drop" in kinds:
        i0 = pos[hour0]

        def drop_at(j):
            """j 시각이 그 앞 3시간 안(지금부터)의 가장 높은 기온보다 DROP_DEG 이상 낮고, 어제 그 시각보다 DROP_YDAY 이상 낮으면 (기준 시각, 낙폭)"""
            refs = [k for k in range(max(i0, j - 3), j) if S[j][0] - S[k][0] <= timedelta(hours=3)]
            y = pos.get(S[j][0] - timedelta(days=1))
            if not refs or y is None:
                return None
            k = max(refs, key=lambda k: S[k][1]["temp"])
            t = S[j][1]["temp"]
            if S[k][1]["temp"] - t >= DROP_DEG and S[y][1]["temp"] - t >= DROP_YDAY:
                return k, y
            return None
        was = False
        for j in fut:
            hit = drop_at(j)
            if hit and not was:
                k, y = hit
                t, ty, top = S[j][1]["temp"], S[y][1]["temp"], S[k][1]["temp"]
                add("drop", k, lambda ref, j=j, t=t, ty=ty, top=top: (
                    "기온 뚝", f"{hh(j, ref)}까지 {r0(top - t)}° 떨어져 {r0(t)}° · 어제 이맘때보다 {r0(ty - t)}° 낮음"
                    " · 겉옷 챙기세요", ["chart_with_downwards_trend"]), [j])
            was = bool(hit)
        none_why("drop", "")

    if "freeze" in kinds:
        below = lambda h: r0(h["temp"]) < 0    # noqa: E731  화면에 보이는 숫자로
        for i in fut:
            dt = S[i][0]
            if not below(S[i][1]) or dt.hour < FREEZE_FROM:
                continue
            if any(below(h) for d2, h in S if d2.date() == dt.date() and d2 < dt):
                continue                       # 그날 이미 영하였음
            y = pos.get(dt - timedelta(days=1))
            if y is None or below(S[y][1]):
                continue                       # 어제 그 시각도 영하
            end = datetime.combine(dt.date() + timedelta(days=1), datetime.min.time(), KST) + timedelta(hours=9)
            low = min(h["temp"] for d2, h in S if dt <= d2 <= end)
            add("freeze", i, lambda ref, i=i, low=low: (
                "곧 영하", f"{hh(i, ref)}쯤 영하로 · 밤사이 {r0(low)}°까지 · 따뜻하게 입으세요", ["thermometer"]), [i])
            break                              # 하루 한 번
        none_why("freeze", "", f"없음 ({FREEZE_FROM}시 이후 그날 처음 영하인 때)")

    if "clear" in kinds:
        dry = lambda h: not is_wet(h)          # noqa: E731
        for i in fut:
            p = prev_of(i)
            if p is not None and is_wet(S[p][1]) and holds(i, dry, CLEAR_HOURS + 1):
                run = run_from(i, dry, 12)
                kind = "눈" if is_snow(S[p][1]["code"]) else "비"
                nxt = run[-1] + 1
                add("clear", i, lambda ref, i=i, run=run, kind=kind, nxt=nxt: (
                    f"곧 {kind} 그침", f"{hh(i, ref)}쯤 {kind} 그침 · " + (
                        "그 뒤 한동안 안 옴" if len(run) >= 12 or nxt >= len(S) or not is_wet(S[nxt][1])
                        else f"{hh(nxt, ref)}쯤 다시 올 수 있음"), ["rainbow"]), [i])
        none_why("clear", "", "그치는 때 없음" if is_wet(cur) else "지금 안 옴")
    return events, why


def told_by(kind_s, at_, body, ev):
    """요약(kind_s, 도착 시각, 본문)이 그 일(ev)을 이미 말했는가. 비·눈·천둥번개·강풍·먼지만 봄"""
    day = at_.date() + timedelta(days=1 if kind_s == "evening" else 0)    # 저녁 요약은 내일 이야기
    hrs = [h for d, h in ev["hours"] if d == day]
    if not hrs:
        return False
    lines = body.splitlines()
    k = ev["kind"]
    if k in ("rain", "thunder"):
        for line in lines:
            g = RAIN_LINE.match(line)
            if not g:
                continue
            if k == "thunder" and "천둥번개" not in line:
                return False
            if g.group(2) == "종일" or g.group(6):          # 종일, 또는 '… 외' (다른 때도 온다고 말함)
                return True
            a = int(g.group(3) or g.group(4))
            b = int(g.group(5)) - 1 if g.group(5) else a
            return any(a <= h <= b for h in hrs)
        return False
    if k == "wind":
        return any(line.startswith("강풍") for line in lines)
    if k == "dust":
        return any((g := DUST_LINE.match(line)) and (2 if g.group(2) == "매우나쁨" else 1) >= ev["level"] for line in lines)
    return False


def bundle(events):
    evs = sorted(events, key=lambda e: EVENTS.index(e["kind"]))
    tags = []
    for e in evs:
        tags += [t for t in e["tags"] if t not in tags]
    return {"title": evs[0]["title"], "message": "\n".join(e["line"] for e in evs), "tags": tags,
            "click": APP_URL, "priority": 4 if any(e["kind"] in URGENT for e in evs) else 3}


SAMPLES = {   # 수동 실행 KIND=<종류> 의 보기 글 (예보와 무관)
    "thunder": ("곧 천둥번개", "15시쯤부터 천둥번개 · 17시까지 · 실내로 피하세요"),
    "rain": ("곧 비", "15시쯤부터 비 · 18시까지 (3mm) · 우산 챙기세요"),
    "wind": ("곧 강풍", "15시쯤부터 강풍 최대 11m/s · 19시까지"),
    "dust": ("초미세먼지 나쁨", "15시쯤부터 초미세먼지 나쁨 (PM2.5 42) · 마스크 챙기세요"),
    "drop": ("기온 뚝", "18시까지 7° 떨어져 2° · 어제 이맘때보다 5° 낮음 · 겉옷 챙기세요"),
    "freeze": ("곧 영하", "19시쯤 영하로 · 밤사이 -4°까지 · 따뜻하게 입으세요"),
    "clear": ("곧 비 그침", "16시쯤 비 그침 · 그 뒤 한동안 안 옴"),
    "dustclear": ("먼지 걷힘", "16시쯤부터 먼지 보통 이하 · 환기하기 좋아요"),
}


# ---------- 언제 무엇을 보낼지 (한국 시각 창, 중복 판정) ----------
def parse_window(raw):
    """'HH:MM-HH:MM' → (시작 분, 끝 분). 끝은 포함하지 않음. 자정을 넘는 창은 안 됨"""
    def mins(x):
        hh, mm = x.strip().split(":")
        return int(hh) * 60 + int(mm)
    a, b = raw.split("-")
    s, e = mins(a), mins(b)
    if not 0 <= s < e <= 24 * 60:
        raise ValueError(raw)
    return s, e


def window_env(name, default):
    raw = os.environ.get(name, "").strip() or default
    try:
        return parse_window(raw)
    except ValueError:
        print(f"{name}={raw!r} 를 읽지 못해 기본값 {default} 를 씀", file=sys.stderr)
        return parse_window(default)


def in_window(now, w):
    return w[0] <= now.hour * 60 + now.minute < w[1]


def day_at(day, minutes):
    """그날 0시 + minutes 분"""
    return day.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=minutes)


def fmt_window(w):
    return f"{w[0] // 60:02d}:{w[0] % 60:02d}~{w[1] // 60:02d}:{w[1] % 60:02d}"


def target_min(kind, w):
    """요약 예약 시각(그날 0시부터 분). 창 밖이면 창 시작"""
    raw = TARGET.get(kind)
    t = int(raw[:2]) * 60 + int(raw[3:]) if raw else w[0]
    return t if w[0] <= t < w[1] else w[0]


def now_kst():
    raw = os.environ.get("NOW", "").strip()          # 시험용: 한국 시각 'YYYY-MM-DDTHH:MM'
    if not raw:
        return datetime.now(KST).replace(microsecond=0)
    t = datetime.fromisoformat(raw)
    return t.replace(tzinfo=KST) if t.tzinfo is None else t.astimezone(KST)


def notify_off():
    off = {x.strip() for x in os.environ.get("NOTIFY_OFF", "").split(",") if x.strip()}
    unknown = off - set(SUMMARIES) - set(EVENTS) - set(EXTRAS)
    if unknown:
        print(f"NOTIFY_OFF 에 모르는 이름: {', '.join(sorted(unknown))}", file=sys.stderr)
    return off


def hide(e, topic):
    """예외 글에 채널 이름이 실려 나오지 않게"""
    text = str(e)
    for t in {topic, urllib.parse.quote(topic, safe="")}:
        if t:
            text = text.replace(t, "***")
    return text


def parse_history(text):
    """ntfy 응답(한 줄에 JSON 하나) 또는 시험용 JSON 목록 → event 가 message 인 것만(지움 표시 message_delete 등은 뺌)"""
    text = text.strip()
    if not text:
        return []
    rows = json.loads(text) if text.startswith("[") else [json.loads(x) for x in text.splitlines() if x.strip()]
    return [m for m in rows if m.get("event", "message") == "message"]


def read_history(topic, now, hours, counts, dry):
    """ntfy 보관 메시지 중 최근 hours 시간 것 + 아직 안 나간 예약 전부. 세 번 다 못 읽으면 None"""
    since = int(now.timestamp()) - hours * 3600
    src = os.environ.get("NTFY_HISTORY", "").strip()
    if src == "fail":                                   # 시험용: 읽기 실패
        for attempt in range(3):
            counts["ntfy 읽기"] += 1
            print(f"보관 메시지 읽기 실패 {attempt + 1}/3 (시험)", file=sys.stderr)
        WARN.append("보관 메시지 읽기 실패 (시험)")
        return None
    if src:
        counts["ntfy 읽기"] += 1
        return [m for m in parse_history(open(src, encoding="utf-8").read()) if m.get("time", 0) >= since]
    if not topic:
        if dry:
            print("DRY_RUN: 채널이 없어 보관 메시지를 없는 것으로 봄")
            return []
        sys.exit("NTFY_TOPIC 이 설정되지 않았습니다 (저장소 Settings > Secrets and variables > Actions)")
    # 응답 형식(docs.ntfy.sh/subscribe/api): poll=1 이면 보관된 것을 한 줄에 JSON 하나로 주고 끝남. sched=1 이면 아직 안 나간 예약도
    # (time = 도착 시각). 줄마다 id·time(유닉스 초)·event(message 만 씀)·title·message·tags·sequence_id …
    url = f"{NTFY}{urllib.parse.quote(topic, safe='')}/json?poll=1&sched=1&since={since}"
    detail = ""
    for attempt in range(3):
        counts["ntfy 읽기"] += 1
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return parse_history(r.read().decode("utf-8"))
        except Exception as e:                       # noqa: BLE001 - 어떤 이유든 다시 시도, 끝내 못 읽으면 안 보냄
            detail = ntfy_error(e, topic)
            print(f"보관 메시지 읽기 실패 {attempt + 1}/3: {detail}", file=sys.stderr)
            if isinstance(e, urllib.error.HTTPError) and 400 <= e.code < 500 and e.code != 429:
                # 401·403(채널 권한)·그 밖의 4xx 는 다시 해도 같음 → 실행을 실패로(실패 메일). 쓰기의 4xx 와 같은 갈래
                raise NtfyFailed(f"보관 메시지 읽기 실패: {detail}", False)
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
    WARN.append(f"보관 메시지 읽기 실패 세 번: {detail} → 이번엔 보내지도 걸지도 않음")
    return None


def classify(m):
    """보관 메시지 → (요약 종류 | 'event' | None, 그때그때 알림 종류들, 먼지 등급)"""
    tags = m.get("tags") or []
    if MANUAL_TAG in tags:
        return None, set(), 0
    title = m.get("title") or ""
    for suffix, kind in ((" 오늘 날씨", "morning"), (" 내일 날씨", "evening"), (" 퇴근길", "commute")):
        if title.endswith(suffix):
            return kind, set(), 0
    kinds = {TAG_EVENT[t] for t in tags if t in TAG_EVENT}
    if kinds:
        return "event", kinds, (2 if VERY_TAG in tags else 1) if "dust" in kinds else 0
    return None, set(), 0


def send(msg, topic, dry, counts, at_=None, sid=None, deadline=None):
    """보내기(at_ 이 있으면 그 시각에 도착하게 예약). 로그에는 채널 이름 없이 찍음. 보냈으면(DRY_RUN 포함) True, 창이 끝나 안 보냈으면 False.
    같은 sequence_id 로 다시 올리면 ntfy 가 아직 안 나간 앞의 예약을 지우고 이것으로 바꿈.
    deadline = 바로 나갈 때 넘으면 안 되는 시각(창 끝). 시도할 때마다 지금 시각(clock)으로 다시 봄:
    창이 끝났으면 안 보내고, 예약 시각이 지났거나 MIN_DELAY 안으로 다가왔으면 delay 를 빼고 바로(sequence_id 는 그대로라 두 번 안 옴)"""
    body = dict(msg)
    if at_ is not None:
        body["delay"] = str(int(at_.timestamp()))   # 유닉스 초 (docs.ntfy.sh/publish 'Scheduled delivery')
    if sid:
        body["sequence_id"] = sid
    what = "보내기" if at_ is None else "예약"

    def late():
        """지금 보내면 창 밖인가: 바로 나가는 것(또는 예약 시각이 다가와 바로 나갈 것)만 봄"""
        t = clock()
        return deadline is not None and (at_ is None or at_ - t < MIN_DELAY) and t >= deadline

    if late():
        print(f"[안 보냄] {msg['title']}: {deadline:%H:%M} 창이 끝남 (판정 뒤 시간이 흘러)")
        return False
    label = "[보냄]" if at_ is None else f"[예약 {at_:%m-%d %H:%M}]"
    print(f"{label} {msg['title']}" + (" (DRY_RUN: 실제로는 안 보냄)" if dry else ""))
    print(json.dumps(body, ensure_ascii=False, indent=1))
    counts[what] += 1
    if dry:
        return True
    if not topic:
        sys.exit("NTFY_TOPIC 이 설정되지 않았습니다 (저장소 Settings > Secrets and variables > Actions)")

    def req():
        """시도마다 새로: 창이 끝났으면 TooLate, 예약 시각이 지났거나 너무 가까우면 delay 를 빼고 바로"""
        if late():
            raise TooLate()
        b = dict(body)
        if at_ is not None and at_ - clock() < MIN_DELAY:
            b.pop("delay", None)
            print(f"{what}: {at_:%H:%M} 예약 시각이 지났거나 {MIN_DELAY.seconds}초 안이라 바로 보냄", file=sys.stderr)
        return urllib.request.Request(NTFY, data=json.dumps({"topic": topic, **b}).encode("utf-8"),
                                      headers={"Content-Type": "application/json"}, method="POST")
    # 응답이 늦어 끊긴 것(timeout)은 서버가 받았을 수도 있음 → sequence_id 가 있어 같은 것으로 바꿔 끼워지는 예약만 다시 보냄
    try:
        print("sent:", ntfy_write(req, topic, what, resend=bool(sid)))
    except TooLate:
        print(f"[안 보냄] {msg['title']}: 다시 하려니 {deadline:%H:%M} 창이 끝남", file=sys.stderr)
        WARN.append(f"{what} 그만: 재시도 사이 {deadline:%H:%M} 창이 끝남")
        return False
    return True


def unschedule(sid, title, at_, topic, dry, counts):
    """아직 안 나간 예약 지우기 (DELETE /<채널>/<sequence_id>). 되면 True"""
    print(f"[지움] {sid} ({at_:%m-%d %H:%M} {title})" + (" (DRY_RUN: 실제로는 안 지움)" if dry else ""))
    counts["지우기"] += 1
    if dry:
        return True
    req = urllib.request.Request(f"{NTFY}{urllib.parse.quote(topic, safe='')}/{urllib.parse.quote(sid, safe='')}", method="DELETE")
    try:
        print("deleted:", ntfy_write(req, topic, "예약 지우기", resend=True))
        return True
    except NtfyFailed as e:                          # 잠깐의 실패면 그대로 두고 그것을 이미 걸린 것으로 봄(다음 실행이 다시 맞춤)
        if not e.transient:
            raise
        WARN.append(str(e))
        return False


class NtfyFailed(Exception):
    """ntfy 쓰기·읽기 실패. transient = 429·5xx·끊김(다음 실행이 다시 하면 됨), 아니면 사람이 고칠 것(채널 이름·권한·그 밖의 4xx)"""
    def __init__(self, text, transient):
        super().__init__(text)
        self.transient = transient


WriteFailed = NtfyFailed                             # 예전 이름
WARN = []                                            # 잠깐의 실패로 못 한 것. 끝에 '::warning::' 으로(실패로 치지 않음)
ERRS = []                                            # 사람이 고칠 실패. 끝에 '::error::' + exit 1(실패 메일)
_WAITED = [0]                                        # 이번 실행에서 재시도로 기다린 초
_T0 = []                                             # (판정 시각 now, 그때의 time.monotonic())
MIN_DELAY = timedelta(seconds=15)                    # ntfy 예약은 10초 뒤부터. 보내는 순간 남은 시간이 이보다 짧으면 바로 보냄


def clock():
    """지금 한국 시각 = 판정 시각 + 실행이 흐른 시간(재시도 기다림·느린 응답 포함). NOW 로 못 박은 시험에서도 흐름"""
    if not _T0:
        return now_kst()
    return _T0[0] + timedelta(seconds=time.monotonic() - _T0[1])


class TooLate(Exception):
    """보내려는 순간 창(deadline)이 이미 끝났음 → 안 보냄"""


def ntfy_error(e, topic):
    """ntfy 오류 응답 → 'HTTP 429 · 42908 limit reached: … · Retry-After 3600' (본문은 {"code","http","error","link"}, 채널 이름은 가림)"""
    if not isinstance(e, urllib.error.HTTPError):
        return f"{type(e).__name__} {hide(e, topic)}"
    text = f"HTTP {e.code}"
    try:
        raw = e.read().decode("utf-8", "replace")
    except Exception:                                # noqa: BLE001
        raw = ""
    try:
        j = json.loads(raw)
        text += f" · {j.get('code', '-')} {j.get('error', '')}".rstrip()
    except ValueError:
        if raw.strip():
            text += " · " + raw.strip().replace("\n", " ")[:160]
    after = e.headers.get("Retry-After") if e.headers else None
    if after:
        text += f" · Retry-After {after}"
    return hide(text, topic)


def ntfy_write(req, topic, what, resend):
    """ntfy 에 쓰기 한 번(+재시도 세 번) → 상태 코드. 끝내 안 되면 NtfyFailed. req 가 함수면 시도마다 불러 새 요청을 만듦.
    429·5xx·연결 실패는 다시, 응답 기다리다 끊긴 것(timeout)은 resend 일 때만(같은 sequence_id 로 바꿔 끼워지거나 지우기 → 두 번 와도 하나),
    그 밖의 4xx 는 바로 실패(사람이 고칠 것)"""
    for attempt in range(len(RETRY_WAITS) + 1):
        after = None
        try:
            with urllib.request.urlopen(req() if callable(req) else req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            transient = e.code == 429 or e.code >= 500
            retry = transient
            raw_after = (e.headers.get("Retry-After") or "").strip() if e.headers else ""
            after = int(raw_after) if raw_after.isdigit() else None
            detail = ntfy_error(e, topic)
        except (TimeoutError, OSError) as e:         # URLError 도 OSError. 읽다 끊긴 것은 socket.timeout(= TimeoutError)
            reason = getattr(e, "reason", e)
            timed_out = isinstance(e, TimeoutError) or isinstance(reason, TimeoutError)
            transient, retry = True, resend or not timed_out
            detail = ntfy_error(e, topic)
        print(f"{what} 실패 {attempt + 1}/{len(RETRY_WAITS) + 1}: {detail}", file=sys.stderr)
        if not retry or attempt == len(RETRY_WAITS):
            raise NtfyFailed(f"{what} 실패: {detail}", transient)
        wait = after if after is not None else RETRY_WAITS[attempt]
        if wait > max(RETRY_WAITS) or _WAITED[0] + wait > RETRY_BUDGET:
            raise NtfyFailed(f"{what} 실패: {detail} (기다리지 않고 그만: {wait}초 · 이번 실행에서 이미 {_WAITED[0]}초)", transient)
        time.sleep(wait)
        _WAITED[0] += wait


def main():
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    lat, lon = os.environ.get("LAT", "37.2007"), os.environ.get("LON", "127.0706")
    place = os.environ.get("PLACE", "동탄")
    now = now_kst()
    _T0[:] = [now, time.monotonic()]
    dry = os.environ.get("DRY_RUN", "") == "1"
    scheduled = os.environ.get("GITHUB_EVENT_NAME", "") == "schedule"
    counts = {"예보": 0, "대기질": 0, "ntfy 읽기": 0, "보내기": 0, "예약": 0, "지우기": 0}

    def num_env(name, default, lo, hi):
        try:
            return min(hi, max(lo, int(os.environ.get(name, "") or default)))
        except ValueError:
            return default
    cfg = {"am_h": num_env("COMMUTE_AM", 8, 5, 11), "pm_h": num_env("COMMUTE_PM", 18, 15, 22),
           "ahead": num_env("SOON_AHEAD", 12, 1, 24), "lead": num_env("SOON_LEAD", 60, 0, 180),
           "gap": num_env("SOON_GAP", 6, 1, 11), "sched": num_env("SCHED_AHEAD", 24, 0, 48)}

    def forecast():
        counts["예보"] += 1
        src = os.environ.get("FORECAST_JSON")       # 시험용: 저장된 응답 파일
        return json.load(open(src, encoding="utf-8")) if src else fetch_forecast(lat, lon)

    def air_quality():
        air_src = os.environ.get("AIR_JSON")        # 시험용: 저장된 미세먼지 응답 파일
        if air_src:
            counts["대기질"] += 1
            return json.load(open(air_src, encoding="utf-8"))
        if os.environ.get("FORECAST_JSON"):
            return None
        counts["대기질"] += 1
        return fetch_air(lat, lon)

    try:
        if scheduled:
            run_scheduled(topic, place, now, dry, counts, cfg, forecast, air_quality)
        else:
            run_manual(topic, place, now, dry, counts, cfg, forecast, air_quality)
    except NtfyFailed as e:
        (WARN if e.transient else ERRS).append(str(e))   # 여기서 멈춤. 못 보낸 것은 다음 실행이 다시 보냄(예약이면 다시 걺)
    finally:
        print("요청 수: " + " · ".join(f"{k} {v}" for k, v in counts.items()))
    for w in WARN:                                   # GitHub 주석(실행 화면에 노란 경고). 실패로 치지 않아 메일이 안 감
        print(f"::warning::{w} (다음 실행이 다시 함)")
    for e in ERRS:                                   # 사람이 고칠 것(채널 이름·권한·그 밖의 4xx): 빨간 주석 + 실패 메일
        print(f"::error::{e}")
    if ERRS:
        sys.exit(f"{ERRS[0]} → 저장소 secret NTFY_TOPIC·보내는 글을 확인할 것")


def run_manual(topic, place, now, dry, counts, cfg, forecast, air_quality):
    """수동 실행: 창·중복 판정 없이 바로(AT 분 뒤 예약도 됨). 태그 '수동' → 예약 실행의 판정에서 빠짐"""
    mode = os.environ.get("MODE", "auto").strip()
    kind = os.environ.get("KIND", "").strip()
    always = os.environ.get("ALWAYS", "") == "1"
    try:
        delay = int(os.environ.get("AT", "").strip() or 0)
    except ValueError:
        sys.exit(f"AT 는 분(1~180): {os.environ.get('AT')!r}")
    if not 0 <= delay <= 180:
        sys.exit(f"AT 는 분(1~180): {delay}")
    at_ = now + timedelta(minutes=delay) if delay else None
    sid = f"wx-manual-{now:%Y%m%d%H%M%S}" if at_ else None
    note = f"\n({now:%H:%M} 예약 · 수동)" if at_ else ""
    force = set()
    if kind in EVENTS:
        title, line = SAMPLES[kind]
        msg = {"title": f"{place} {title}", "message": line + "\n(보기 글 · 실제 예보 아님)" + note,
               "tags": [EVENT_TAG[kind], MANUAL_TAG], "click": APP_URL, "priority": 4 if kind in URGENT else 3}
        send(msg, topic, dry, counts, at_, sid)
        return
    if kind in SUMMARIES:
        mode = kind
    elif kind in EXTRAS:
        mode, force = "evening", {kind}
    elif kind:
        sys.exit(f"KIND 를 모름: {kind} (쓸 수 있는 것: {', '.join(SUMMARIES + EXTRAS + EVENTS)})")
    if mode not in SUMMARIES + ("events",):
        mode = "morning" if now.hour < 12 else "evening"
    data = forecast()
    if mode == "events":
        events, why = detect_events(series(data, air_quality()), now, place, cfg["am_h"], cfg["pm_h"], cfg["ahead"],
                                    EVENTS, lambda s: (now, ""))
        msg = bundle(events) if events else None
        summary = ", ".join(f"{k} {v}" for k, v in why.items())
    else:
        msg, summary = summary_message(data, mode, place, now, air_quality(), cfg["am_h"], cfg["pm_h"], always, (), force)
    if msg:
        msg["tags"] = msg["tags"] + [MANUAL_TAG]
        msg["message"] += note
        send(msg, topic, dry, counts, at_, sid)
    else:
        print(f"[판정] 수동 {mode}: 보낼 것 없음 ({summary})")


def is_stale(m, now):
    """걸어 둔 예약(m)을 새 예보로 바꿔 끼울 때인가: 예보가 3시간(도착까지 남은 시간의 1/3 이 더 길면 그만큼) 넘게 묵었거나,
    도착 1시간 안인데 30분 넘게 묵었을 때. 도착 10분 안이거나 sequence_id 가 없으면 안 건드림"""
    basis, lead = parse_basis(m["body"], m["t"]), m["t"] - now
    if not m["sid"] or lead < GUARD:
        return False
    if basis is None:
        return True
    age = now - basis
    return age >= max(REFRESH, lead / 3) or (lead <= REFRESH_NEAR[0] and age >= REFRESH_NEAR[1])


def run_scheduled(topic, place, now, dry, counts, cfg, forecast, air_quality):
    am_h, pm_h, gap = cfg["am_h"], cfg["pm_h"], timedelta(hours=cfg["gap"])
    off = notify_off()
    c0 = pm_h * 60 - 75
    wins = {"morning": window_env("AM_WINDOW", "06:15-09:00"),
            "evening": window_env("PM_WINDOW", "20:45-23:00"),
            "commute": window_env("COMMUTE_WINDOW", f"{c0 // 60:02d}:{c0 % 60:02d}-{pm_h:02d}:00")}
    soon_w = window_env("SOON_WINDOW", "06:30-22:30")
    stamp = now.strftime("%m-%d") + f"({WEEKDAYS[now.weekday()]}) " + now.strftime("%H:%M")
    ev_kinds = [k for k in EVENTS if k not in off]
    soon_now = in_window(now, soon_w) and bool(ev_kinds)

    def log(text):
        print(f"[판정] {stamp} {text}")

    def put(msg, at_=None, sid=None, deadline=None):
        """한 건 보내기·걸기 → 됐으면 True. 실패해도 다음 건은 계속(잠깐의 실패는 경고, 사람이 고칠 것은 끝에 실패로)"""
        try:
            return send(msg, topic, dry, counts, at_, sid, deadline)
        except NtfyFailed as e:
            (WARN if e.transient else ERRS).append(str(e))
            return False

    def drop(p):
        try:
            return unschedule(p["sid"], p["title"], p["t"], topic, dry, counts)
        except NtfyFailed as e:                      # 잠깐의 실패는 unschedule 이 경고로 돌림. 여기는 사람이 고칠 것
            ERRS.append(str(e))
            return False

    # 요약 자리: 지금 창 안(now) 이거나 앞으로 SCHED_AHEAD 시간 안에 예약 시각이 오는(ahead) 창
    slots = []
    for k in SUMMARIES:
        if k in off:
            continue
        w = wins[k]
        for dd in range(3):
            day = now + timedelta(days=dd)
            ws, we, T = day_at(day, w[0]), day_at(day, w[1]), day_at(day, target_min(k, w))
            if we <= now:
                continue
            if ws <= now:
                slots.append((k, ws, we, T, "now"))
            elif T - now <= timedelta(hours=cfg["sched"]):
                slots.append((k, ws, we, T, "ahead"))

    if not slots and not soon_now:
        log("조용한 시간, 걸 요약도 없음 → 안 봄 (예보·보관 메시지 안 받음)")
        return
    history = read_history(topic, now, cfg["gap"] + 1, counts, dry)
    if history is None:
        log("보관 메시지를 못 읽어 이번엔 보내지도 걸지도 않음 (다음 실행이 다시 봄)")
        return
    mine = []
    for m in history:
        k, kinds, lvl = classify(m)
        if k and "time" in m:
            t = datetime.fromtimestamp(m["time"], KST)
            mine.append({"k": k, "t": t, "body": m.get("message") or "", "title": m.get("title") or "", "kinds": kinds,
                         "lvl": lvl, "sid": m.get("sequence_id") or "", "pending": t > now})

    # ----- 요약: 바로 보냄 · 예약 · 바꿔 끼움 · 그대로 -----
    todo = []                       # (할 일, 종류, 도착 시각, sequence_id, 앞의 예약, 창 끝)
    for k, ws, we, T, mode in slots:
        name = f"{NAMES[k]}({ws:%m-%d})"
        cover = [m for m in mine if m["k"] == k and ws - NOW_SLACK <= m["t"] < we]   # 창 시작 1분 앞에 바로 보낸 것도(아래 NOW_SLACK)
        done = [m for m in cover if not m["pending"]]
        pend = sorted((m for m in cover if m["pending"]), key=lambda m: m["t"])
        if done:
            if mode == "now":
                log(f"{name} 이미 보냄({max(m['t'] for m in done):%H:%M}) → 안 보냄")
            continue
        if pend:
            p = pend[0]
            basis = parse_basis(p["body"], p["t"])
            if is_stale(p, now):
                todo.append(("refresh", k, p["t"], p["sid"], p, we))
            else:
                log(f"{name} 이미 예약({p['t']:%H:%M} 도착" + (f", {basis:%H:%M} 예보" if basis else "") + ") → 그대로")
            continue
        if mode == "now" or T - now <= NOW_SLACK:      # ntfy 예약은 10초 이상 뒤여야 함
            todo.append(("send", k, now, None, None, we))
        else:
            todo.append(("schedule", k, T, f"wx-{k}-{T:%Y%m%d}", None, we))

    if not todo and not soon_now:
        log("걸 것 없음, 예보 안 받음 (요약은 다 보냈거나 걸려 있음" + (
            f", 그때그때 알림 {fmt_window(soon_w)} 밖" if ev_kinds else "") + ")"
            + (f" · 꺼 둔 것 {','.join(sorted(off))}" if off else ""))
        return

    data = forecast()
    air = air_quality() if todo or "dust" in ev_kinds or "dustclear" in ev_kinds else None
    for act, k, at_, sid, old, we in todo:
        msg, _ = summary_message(data, k, place, at_, air, am_h, pm_h, True, off)
        if act == "send":
            log(f"{NAMES[k]} 창 안 첫 실행 → 보냄")
            if put(msg, deadline=we):
                mine.append({"k": k, "t": now, "body": msg["message"], "kinds": set(), "lvl": 0, "sid": "", "pending": False})
            continue
        msg["message"] += "\n" + basis_note(at_, now)
        if act == "refresh":
            ob = parse_basis(old["body"], old["t"])
            log(f"{NAMES[k]} {at_:%m-%d %H:%M} 예약을 새 예보로 바꿔 끼움 (앞의 것 {ob:%H:%M} 예보)" if ob else
                f"{NAMES[k]} {at_:%m-%d %H:%M} 예약을 새 예보로 바꿔 끼움")
        else:
            log(f"{NAMES[k]} {at_:%m-%d %H:%M} 도착으로 예약")
        if put(msg, at_, sid, deadline=we):          # 못 바꿔 끼웠으면 앞의 예약이 그대로 걸려 있음
            if old:
                mine.remove(old)
            mine.append({"k": k, "t": at_, "body": msg["message"], "kinds": set(), "lvl": 0, "sid": sid, "pending": True})

    if not ev_kinds:
        return

    # ----- 그때그때 알림: 찾기 → 걸어 둔 것과 맞춰 보기 → 6시간·요약 거르기 → 묶어서 보냄/예약 -----
    def when(start):
        """시작 시각 → 도착 시각: 시작 lead 분 전(지났으면 지금), 알림 시간 앞이면 그 시작으로, 뒤면 안 보냄"""
        at_ = max(now, start - timedelta(minutes=cfg["lead"]))
        s, e = day_at(at_, soon_w[0]), day_at(at_, soon_w[1])
        if at_ < s:
            if s >= start:
                return None, f"{start:%d일 %H}시 시작 · {fmt_window(soon_w)} 밖"
            at_ = s
        if at_ >= e:
            return None, f"{start:%d일 %H}시 시작 · {fmt_window(soon_w)} 밖"
        return at_, ""

    S = series(data, air)
    events, why = detect_events(S, now, place, am_h, pm_h, cfg["ahead"], ev_kinds, when)
    dust_at = {dt: dust_level(h) for dt, h in S}        # 예보에 있는 시각 → 먼지 등급(None = 먼지 자료 없음)
    hour0 = now.replace(minute=0, second=0, microsecond=0)

    def unknown(p):
        """걸어 둔 p 의 종류 가운데 새 예보로 판정할 수 없는 것. 지금 시각이나 p 근처(도착 ~ 시작 + 4시간) 예보 칸이 비었으면 모두,
        먼지 자료가 없으면(대기질을 못 받았거나 그 시각 값이 null) 먼지·먼지 걷힘. 모르는 것은 '이제 없음'이 아니므로 지우지 않음"""
        t = p["t"].replace(minute=0, second=0, microsecond=0)
        hrs = []
        while t <= p["t"] + timedelta(minutes=cfg["lead"], hours=CLEAR_HOURS + 1):
            hrs.append(t)
            t += timedelta(hours=1)
        if hour0 not in dust_at or any(h not in dust_at for h in hrs):
            return set(p["kinds"])
        if dust_at[hour0] is None or any(dust_at[h] is None for h in hrs):
            return p["kinds"] & {"dust", "dustclear"}
        return set()

    evm = [m for m in mine if m["k"] == "event"]
    fixed = [m for m in evm if not m["pending"] or m["t"] - now < GUARD or not m["sid"]]
    for p in sorted((m for m in evm if m not in fixed), key=lambda m: m["t"]):
        unk = unknown(p)
        if unk:                                     # 그대로 둠(바꿔 끼우면 모르는 종류가 빠지므로 그것도 안 함). 다음 실행이 다시 봄
            fixed.append(p)
            log(f"걸어 둔 {p['t']:%H:%M} '{p['title']}' {', '.join(NAMES[k] for k in EVENTS if k in unk)} 판정할 자료 없음 → 그대로")
            continue
        same = [e for e in events if e["kind"] in p["kinds"] and abs(e["at"] - p["t"]) <= GROUP
                and (e["kind"] != "dust" or e["level"] == p["lvl"])]
        if {e["kind"] for e in same} == p["kinds"]:
            events = [e for e in events if e not in same]
            fixed.append(p)
            if is_stale(p, now):
                same = sorted(same, key=lambda e: EVENTS.index(e["kind"]))
                same = [e for i, e in enumerate(same) if e["kind"] not in {x["kind"] for x in same[:i]}]
                msg = bundle(same)
                msg["message"] += "\n" + basis_note(p["t"], now)
                log(f"걸어 둔 {p['t']:%H:%M} '{p['title']}' 새 예보에도 있음 → 새 예보로 바꿔 끼움")
                put(msg, p["t"], p["sid"], deadline=day_at(p["t"], soon_w[1]))
            else:
                log(f"걸어 둔 {p['t']:%H:%M} '{p['title']}' 새 예보에도 있음 → 그대로")
        else:
            log(f"걸어 둔 {p['t']:%H:%M} '{p['title']}' 새 예보와 다름 → 지움")
            if drop(p):
                mine.remove(p)
            else:
                fixed.append(p)

    keep = []
    for ev in sorted(events, key=lambda e: (e["at"], EVENTS.index(e["kind"]))):
        nm = NAMES[ev["kind"]]
        prev = [(m["t"], m["lvl"]) for m in fixed if ev["kind"] in m["kinds"] and abs(m["t"] - ev["at"]) < gap] \
            + [(e["at"], e["level"]) for e in keep if e["kind"] == ev["kind"] and abs(e["at"] - ev["at"]) < gap]
        if ev["kind"] == "dust":
            prev = [x for x in prev if x[1] >= ev["level"]]      # 나쁨 뒤 매우나쁨은 한 번 더
        if prev:
            log(f"{nm} ({ev['start']:%H}시 시작) {cfg['gap']}시간 안에 이미 보냄·걸어 둠({min(prev)[0]:%H:%M}) → 안 보냄")
            continue
        told = [m["t"] for m in mine if m["k"] in SUMMARIES and timedelta(0) <= ev["at"] - m["t"] <= timedelta(hours=1)
                and told_by(m["k"], m["t"], m["body"], ev)]
        if told:
            log(f"{nm} ({ev['start']:%H}시 시작) → {max(told):%H:%M} 요약이 이미 말함, 안 보냄")
            continue
        keep.append(ev)
    if why:
        log("안 걸림: " + ", ".join(f"{NAMES[k]} {v}" for k, v in why.items()))
    groups = []
    for ev in keep:
        if groups and ev["at"] - groups[-1][0]["at"] <= GROUP:
            groups[-1].append(ev)
        else:
            groups.append([ev])
    for g in groups:
        at_ = g[0]["at"]
        msg = bundle(g)
        names = ", ".join(NAMES[e["kind"]] for e in g)
        end = day_at(at_, soon_w[1])                 # 그때그때 알림 시간 끝(22:30): 바로 나갈 때 이것을 넘으면 안 보냄
        if at_ - now <= NOW_SLACK:
            log(f"그때그때 알림 → 보냄: {names}")
            put(msg, deadline=end)
        else:
            log(f"그때그때 알림 → {at_:%m-%d %H:%M} 도착으로 예약: {names}")
            msg["message"] += "\n" + basis_note(at_, now)
            put(msg, at_, f"wx-ev-{at_:%Y%m%d%H%M}-" + "-".join(sorted(e["kind"] for e in g)), deadline=end)


if __name__ == "__main__":
    main()
