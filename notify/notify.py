"""날씨 추이 Pro - 날씨 알림 (GitHub Actions 에서 실행, ntfy 로 푸시)

GitHub 예약 실행은 몇 분~몇 시간씩 늦게 돌므로, 워크플로는 15분마다 돌고 보낼지는 이 스크립트가 한국 시각의 '창'으로 정함.
23:00~06:15 의 예약 실행은 예보도 받지 않고 바로 끝남(조용한 시간).

알림 종류 (이름은 NOTIFY_OFF·수동 실행 KIND 에 씀)
| 이름      | 언제                          | 무엇                                                                      |
|-----------|-------------------------------|---------------------------------------------------------------------------|
| morning   | 06:15~09:00 창에서 한 번, 늘  | 오늘: 남은 비·눈(천둥번개), 출근길 안개·빙판·추위, 한파, 폭염·열대야, 강풍, 먼지, 자외선, 일교차, 기압 |
| evening   | 20:45~23:00 창에서 한 번, 늘  | 내일: 위와 같은 항목                                                      |
| commute   | 퇴근 75분 전~퇴근 시각, 늘    | 퇴근 시각 기온·체감, 퇴근 앞뒤(1시간 전~2시간 뒤) 비·눈·강풍·먼지, 밤사이 비·눈 |
| weekend   | 금요일 저녁 요약에 붙음       | 토·일 한 줄씩: 최저/최고, 비·눈 오는 때                                  |
| weekly    | 일요일 저녁 요약에 붙음       | 다음 7일: 가장 추운 아침, 비·눈 오는 날                                   |
| thunder   | 06:30~22:30, 3시간 안 시작    | 천둥번개(날씨 코드 95·96·99)                                              |
| rain      | 〃                            | 비·눈 시작(지금은 안 옴, 기준은 wet_ranges 와 같음 = 앱의 우산 기준)       |
| wind      | 〃                            | 풍속 9m/s 이상 시작(14m/s 이상은 '매우 강한 바람')                         |
| dust      | 〃                            | 미세먼지 나쁨(PM2.5 36↑·PM10 81↑) 시작, 매우나쁨(76↑·151↑)은 한 번 더      |
| drop      | 〃                            | 3시간 안에 6° 이상 내림 + 어제 그 시각보다도 4° 이상 낮음                  |
| freeze    | 〃 (12시 이후)                | 오늘 처음 영하로 내려감(어제 그 시각은 영상)                               |
| clear     | 〃                            | 내리던 비·눈이 그치고 그 뒤 3시간 넘게 안 옴                               |
| dustclear | 〃                            | 나쁨이던 먼지가 보통 이하로 내려가 3시간 넘게 유지                          |
- 요약(morning·evening·commute)은 특이사항이 없어도 보냄: 없으면 우선순위 3, 있으면 4
- 그때그때 알림(thunder~dustclear)은 종류마다 6시간에 한 번. 1시간 안에 나간 요약이 같은 일을 이미 말했으면 건너뜀.
  한 실행에서 여럿이면 알림 하나로 묶음(제목은 위 표의 순서로 가장 급한 것). clear·dustclear 만이면 우선순위 3, 그 밖은 4
- 모든 수치 기준은 아래 '기준값' 묶음에 있음

같은 알림을 두 번 보내지 않기: 상태를 저장하지 않고, 보내기 전에 ntfy 의 보관 메시지(약 12시간)를 읽어 봄.
요약은 제목(' 오늘 날씨'·' 내일 날씨'·' 퇴근길')으로, 그때그때 알림은 종류마다 다른 이모지 태그로 가름.
세 번 다 못 읽으면 이번 실행은 아무것도 보내지 않음(15분 뒤 다음 실행이 다시 봄).
수동 실행(workflow_dispatch)은 창·중복과 무관하게 바로 보내고 태그 '수동'을 붙임 → 예약 실행의 '이미 보냄' 판정에서 빠짐.

환경 변수: NTFY_TOPIC(필수, 저장소 Secret), LAT, LON, PLACE, DRY_RUN,
           COMMUTE_AM(출근 시각, 기본 8), COMMUTE_PM(퇴근 시각, 기본 18), NOTIFY_OFF(끌 종류, 쉼표로),
           AM_WINDOW(기본 06:15-09:00), PM_WINDOW(기본 20:45-23:00), COMMUTE_WINDOW(기본 퇴근 75분 전~퇴근),
           SOON_WINDOW(기본 06:30-22:30), SOON_AHEAD(몇 시간 앞까지, 기본 3), SOON_GAP(같은 종류 사이, 기본 6시간)
           GITHUB_EVENT_NAME(Actions 가 넣음. schedule 일 때만 창·중복 판정, 그 밖은 수동으로 봄)
수동 실행: MODE(morning|evening|commute|events|auto), KIND(종류 하나: 요약은 실제 예보로, 그때그때 알림은 보기 글로), ALWAYS
시험용: NOW(한국 시각 'YYYY-MM-DDTHH:MM'), FORECAST_JSON·AIR_JSON(저장된 응답 파일),
        NTFY_HISTORY(보관 메시지 파일: JSON 목록 또는 한 줄에 하나. 'fail' 이면 읽기 실패로 봄)
"""
import json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
APP_URL = "https://dz005-h2o2.github.io/weather/"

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

SUMMARIES = ("morning", "evening", "commute")
EVENTS = ("thunder", "rain", "wind", "dust", "drop", "freeze", "clear", "dustclear")   # 급한 차례
EXTRAS = ("weekend", "weekly")
URGENT = {"thunder", "rain", "wind", "dust", "drop", "freeze"}
EVENT_TAG = {"thunder": "zap", "rain": "umbrella", "wind": "dash", "dust": "mask",
             "drop": "chart_with_downwards_trend", "freeze": "thermometer", "clear": "rainbow", "dustclear": "sparkles"}
TAG_EVENT = {**{v: k for k, v in EVENT_TAG.items()}, "snowflake": "rain"}
VERY_TAG = "warning"           # 먼지 매우나쁨 알림에 더 붙임
MANUAL_TAG = "수동"            # 수동 실행으로 보낸 알림. 예약 실행의 '이미 보냄' 판정에서 빠짐
NAMES = {"morning": "아침 요약", "evening": "저녁 요약", "commute": "퇴근 전 요약", "thunder": "천둥번개",
         "rain": "비·눈 시작", "wind": "강풍", "dust": "미세먼지", "drop": "기온 뚝", "freeze": "영하 진입",
         "clear": "비·눈 그침", "dustclear": "먼지 걷힘"}
RAIN_LINE = re.compile(r"^([비눈]) (종일|(\d+)시|(\d+)~(\d+)시)( 외)?")      # 요약의 비·눈 줄
DUST_LINE = re.compile(r"^(초)?미세먼지 (매우나쁨|나쁨)")                    # 요약의 먼지 줄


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
    very = (pm25 is not None and pm25 >= PM25_VERY) or (pm10 is not None and pm10 >= PM10_VERY)
    by25 = pm25 is not None and pm25 >= PM25_BAD
    return (f"{'초미세먼지' if by25 else '미세먼지'} {'매우나쁨' if very else '나쁨'} "
            f"({'PM2.5 ' + str(r0(pm25)) if by25 else 'PM10 ' + str(r0(pm10))}) · 마스크 챙기세요"), 2 if very else 1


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
    """아침(오늘)·저녁(내일) 요약: (제목, 항목들, 한 줄 요약, 태그)"""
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
    """요약 알림. 보낼 것이 없으면 (None, 한 줄 요약)"""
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


# ---------- 그때그때 알림 ----------
def detect_events(S, now, place, am_h, pm_h, ahead, kinds):
    """앞으로 ahead 시간 안에 시작하는 일들: ([{kind, level, title, line, tags, hours}], {종류: 안 걸린 까닭})"""
    pos = {dt: i for i, (dt, _) in enumerate(S)}
    hour0 = now.replace(minute=0, second=0, microsecond=0)
    if hour0 not in pos:
        return [], {k: f"{now:%H}시 예보 없음" for k in kinds}
    cur = S[pos[hour0]][1]
    fut = [i for i, (dt, _) in enumerate(S) if now < dt <= now + timedelta(hours=ahead)]
    events, why = [], {}

    def run_from(i, pred, limit=24):
        out = [i]
        while out[-1] + 1 < len(S) and len(out) < limit and S[out[-1] + 1][0] - S[out[-1]][0] == timedelta(hours=1) \
                and pred(S[out[-1] + 1][1]):
            out.append(out[-1] + 1)
        return out

    def holds(i, pred, n):
        """i 부터 n 시각이 이어서 pred 인가"""
        return pred(S[i][1]) and len(run_from(i, pred, n)) >= n

    def first(pred):
        return next((i for i in fut if pred(S[i][1])), None)

    def hh(i):
        dt = S[i][0]
        return ("내일 " if dt.date() != now.date() else "") + f"{dt.hour}시"

    def until(i_last):
        e = S[i_last][0] + timedelta(hours=1)
        if e.hour == 0:
            return "자정"
        return ("내일 " if e.date() != now.date() else "") + f"{e.hour}시"

    def add(kind, title, line, tags, idx, level=1):
        events.append({"kind": kind, "level": level, "title": f"{place} {title}", "line": line, "tags": tags,
                       "hours": [(S[i][0].date(), S[i][0].hour) for i in idx]})

    thunder = lambda h: h["code"] in THUNDER   # noqa: E731
    windy = lambda h: h["wind"] >= WIND_MS     # noqa: E731

    if "thunder" in kinds:
        i = first(thunder)
        if thunder(cur):
            why["thunder"] = "이미 천둥번개"
        elif i is None:
            why["thunder"] = "없음"
        else:
            run = run_from(i, thunder)
            add("thunder", "곧 천둥번개", f"{hh(i)}쯤부터 천둥번개 · {until(run[-1])}까지 · 실내로 피하세요", ["zap"], run)

    if "rain" in kinds:
        i = first(is_wet)
        if is_wet(cur):
            why["rain"] = "이미 비·눈"
        elif i is None:
            why["rain"] = "없음"
        else:
            run = run_from(i, is_wet)
            snow = any(is_snow(S[j][1]["code"]) for j in run)
            kind = "눈" if snow else "비"
            mm = sum(S[j][1]["mm"] for j in run)
            hs = [S[j][0].hour for j in run if S[j][0].date() == S[i][0].date()]
            commute = ("출근길" if min(hs) <= am_h + 1 and max(hs) >= am_h - 1      # build() 와 같은 기준
                       else "퇴근길" if min(hs) <= pm_h + 2 and max(hs) >= pm_h - 1 else "")
            add("rain", f"곧 {kind}", f"{hh(i)}쯤부터 {kind} · {until(run[-1])}까지" + (f" ({r0(mm)}mm)" if mm >= 1 else "")
                + (f" · {commute} 우산" if commute else " · 우산 챙기세요"), ["snowflake" if snow else "umbrella"], run)

    if "wind" in kinds:
        i = first(windy)
        if windy(cur):
            why["wind"] = "이미 강풍"
        elif i is None:
            why["wind"] = f"없음 (최대 {max((S[j][1]['wind'] for j in fut), default=0):.1f}m/s)"
        else:
            run = run_from(i, windy)
            top = max(S[j][1]["wind"] for j in run)
            add("wind", "곧 강풍", f"{hh(i)}쯤부터 {'매우 강한 바람' if top >= WIND_STRONG else '강풍'} 최대 {r0(top)}m/s"
                f" · {until(run[-1])}까지", ["dash"], run)

    cl = dust_level(cur)
    if "dust" in kinds:
        lv = [dust_level(S[j][1]) for j in fut]
        top = max((x for x in lv if x is not None), default=None)
        if cl is None:
            why["dust"] = "먼지 자료 없음"
        elif top is None or top < 1 or top <= cl:
            why["dust"] = "이미 나쁨" if cl >= 1 else "없음"
        else:
            i = next(j for j, x in zip(fut, lv) if x is not None and x >= max(cl + 1, 1))
            idx = [j for j in fut if j >= i and (dust_level(S[j][1]) or 0) >= 1]
            text, level = dust_line([S[j][1] for j in idx])
            add("dust", text.split(" (")[0], f"{hh(i)}쯤부터 {text}", ["mask"] + ([VERY_TAG] if level == 2 else []), idx, level)

    if "dustclear" in kinds:
        clean = lambda h: dust_level(h) == 0   # noqa: E731
        i = next((j for j in fut if holds(j, clean, CLEAR_HOURS + 1)), None)
        if cl is None or cl < 1:
            why["dustclear"] = "지금 나쁨 아님"
        elif i is None:
            why["dustclear"] = "걷히지 않음"
        else:
            add("dustclear", "먼지 걷힘", f"{hh(i)}쯤부터 먼지 보통 이하 · 환기하기 좋아요", ["sparkles"], [i])

    if "drop" in kinds:
        found = None
        for j in fut:
            t, y = S[j][1]["temp"], pos.get(S[j][0] - timedelta(days=1))
            if cur["temp"] - t >= DROP_DEG and y is not None and S[y][1]["temp"] - t >= DROP_YDAY:
                found = (j, t, S[y][1]["temp"])
                break
        if not found:
            why["drop"] = "없음"
        else:
            j, t, ty = found
            add("drop", "기온 뚝", f"{hh(j)}까지 {r0(cur['temp'] - t)}° 떨어져 {r0(t)}° · 어제 이맘때보다 {r0(ty - t)}° 낮음"
                " · 겉옷 챙기세요", ["chart_with_downwards_trend"], [j])

    if "freeze" in kinds:
        below = lambda h: r0(h["temp"]) < 0    # noqa: E731  화면에 보이는 숫자로
        i = first(below)
        if now.hour < 12:
            why["freeze"] = "오전"
        elif any(below(h) for dt, h in S if dt.date() == now.date() and dt <= hour0):
            why["freeze"] = "오늘 이미 영하"
        elif i is None:
            why["freeze"] = "없음"
        else:
            y = pos.get(S[i][0] - timedelta(days=1))
            if y is None or below(S[y][1]):
                why["freeze"] = "어제 그 시각도 영하"
            else:
                end = datetime.combine(S[i][0].date() + timedelta(days=1 if S[i][0].hour >= 9 else 0),
                                       datetime.min.time(), KST) + timedelta(hours=9)
                low = min(h["temp"] for dt, h in S if S[i][0] <= dt <= end)
                add("freeze", "곧 영하", f"{hh(i)}쯤 영하로 · 밤사이 {r0(low)}°까지 · 따뜻하게 입으세요", ["thermometer"], [i])

    if "clear" in kinds:
        dry = lambda h: not is_wet(h)          # noqa: E731
        i = next((j for j in fut if holds(j, dry, CLEAR_HOURS + 1)), None)
        if not is_wet(cur):
            why["clear"] = "지금 안 옴"
        elif i is None:
            why["clear"] = "안 그침"
        else:
            run = run_from(i, dry, 12)
            kind = "눈" if is_snow(cur["code"]) else "비"
            nxt = run[-1] + 1
            tail = ("그 뒤 한동안 안 옴" if len(run) >= 12 or nxt >= len(S) or not is_wet(S[nxt][1])
                    else f"{hh(nxt)}쯤 다시 올 수 있음")
            add("clear", f"곧 {kind} 그침", f"{hh(i)}쯤 {kind} 그침 · {tail}", ["rainbow"], [i])
    return events, why


def told_by(kind_s, at_, body, ev):
    """요약(kind_s, 보낸 때, 본문)이 그 일(ev)을 이미 말했는가. 비·눈·천둥번개·강풍·먼지만 봄"""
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


def window_start(now, w):
    return now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=w[0])


def fmt_window(w):
    return f"{w[0] // 60:02d}:{w[0] % 60:02d}~{w[1] // 60:02d}:{w[1] % 60:02d}"


def now_kst():
    raw = os.environ.get("NOW", "").strip()          # 시험용: 한국 시각 'YYYY-MM-DDTHH:MM'
    if not raw:
        return datetime.now(KST)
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
    """ntfy 응답(한 줄에 JSON 하나) 또는 시험용 JSON 목록 → event 가 message 인 것만"""
    text = text.strip()
    if not text:
        return []
    rows = json.loads(text) if text.startswith("[") else [json.loads(x) for x in text.splitlines() if x.strip()]
    return [m for m in rows if m.get("event", "message") == "message"]


def read_history(topic, now, hours, counts, dry):
    """ntfy 보관 메시지 중 최근 hours 시간 것. 세 번 다 못 읽으면 None"""
    src = os.environ.get("NTFY_HISTORY", "").strip()
    if src == "fail":                                   # 시험용: 읽기 실패
        for attempt in range(3):
            counts["ntfy 읽기"] += 1
            print(f"보관 메시지 읽기 실패 {attempt + 1}/3 (시험)", file=sys.stderr)
        return None
    if src:
        counts["ntfy 읽기"] += 1
        return parse_history(open(src, encoding="utf-8").read())
    if not topic:
        if dry:
            print("DRY_RUN: 채널이 없어 보관 메시지를 없는 것으로 봄")
            return []
        sys.exit("NTFY_TOPIC 이 설정되지 않았습니다 (저장소 Settings > Secrets and variables > Actions)")
    since = int(now.timestamp()) - hours * 3600
    # 응답 형식(docs.ntfy.sh/subscribe/api): poll=1 이면 보관된 것을 한 줄에 JSON 하나로 주고 끝남.
    # 줄마다 id·time(유닉스 초)·event(message 만 씀)·title·message·tags …
    url = f"https://ntfy.sh/{urllib.parse.quote(topic, safe='')}/json?poll=1&since={since}"
    for attempt in range(3):
        counts["ntfy 읽기"] += 1
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return parse_history(r.read().decode("utf-8"))
        except Exception as e:                       # noqa: BLE001 - 어떤 이유든 다시 시도, 끝내 못 읽으면 안 보냄
            print(f"보관 메시지 읽기 실패 {attempt + 1}/3: {type(e).__name__} {hide(e, topic)}", file=sys.stderr)
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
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


def send(msg, topic, dry, counts):
    """보내기. 로그에는 채널 이름 없이 찍음"""
    print(f"[보냄] {msg['title']}" + (" (DRY_RUN: 실제로는 안 보냄)" if dry else ""))
    print(json.dumps(msg, ensure_ascii=False, indent=1))
    counts["보내기"] += 1
    if dry:
        return
    if not topic:
        sys.exit("NTFY_TOPIC 이 설정되지 않았습니다 (저장소 Settings > Secrets and variables > Actions)")
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps({"topic": topic, **msg}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            print("sent:", r.status)
    except Exception as e:                           # noqa: BLE001
        sys.exit(f"보내기 실패: {type(e).__name__} {hide(e, topic)}")


def main():
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    lat, lon = os.environ.get("LAT", "37.2007"), os.environ.get("LON", "127.0706")
    place = os.environ.get("PLACE", "동탄")
    now = now_kst()
    dry = os.environ.get("DRY_RUN", "") == "1"
    scheduled = os.environ.get("GITHUB_EVENT_NAME", "") == "schedule"
    counts = {"예보": 0, "대기질": 0, "ntfy 읽기": 0, "보내기": 0}

    def hour_env(name, default, lo, hi):
        try:
            return min(hi, max(lo, int(os.environ.get(name, "") or default)))
        except ValueError:
            return default
    cfg = {"am_h": hour_env("COMMUTE_AM", 8, 5, 11), "pm_h": hour_env("COMMUTE_PM", 18, 15, 22),
           "ahead": hour_env("SOON_AHEAD", 3, 1, 6), "gap": hour_env("SOON_GAP", 6, 1, 11)}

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
    finally:
        print("요청 수: " + " · ".join(f"{k} {v}" for k, v in counts.items()))


def run_manual(topic, place, now, dry, counts, cfg, forecast, air_quality):
    """수동 실행: 창·중복 판정 없이 바로. 태그 '수동' → 예약 실행의 '이미 보냄' 판정에서 빠짐"""
    mode = os.environ.get("MODE", "auto").strip()
    kind = os.environ.get("KIND", "").strip()
    always = os.environ.get("ALWAYS", "") == "1"
    force = set()
    if kind in EVENTS:
        title, line = SAMPLES[kind]
        msg = {"title": f"{place} {title}", "message": line + "\n(보기 글 · 실제 예보 아님)",
               "tags": [EVENT_TAG[kind], MANUAL_TAG], "click": APP_URL, "priority": 4 if kind in URGENT else 3}
        send(msg, topic, dry, counts)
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
        events, why = detect_events(series(data, air_quality()), now, place, cfg["am_h"], cfg["pm_h"], cfg["ahead"], EVENTS)
        msg = bundle(events) if events else None
        summary = ", ".join(f"{k} {v}" for k, v in why.items())
    else:
        msg, summary = summary_message(data, mode, place, now, air_quality(), cfg["am_h"], cfg["pm_h"], always, (), force)
    if msg:
        msg["tags"] = msg["tags"] + [MANUAL_TAG]
        send(msg, topic, dry, counts)
    else:
        print(f"[판정] 수동 {mode}: 보낼 것 없음 ({summary})")


def run_scheduled(topic, place, now, dry, counts, cfg, forecast, air_quality):
    am_h, pm_h, gap = cfg["am_h"], cfg["pm_h"], cfg["gap"]
    off = notify_off()
    c0 = pm_h * 60 - 75
    wins = {"morning": window_env("AM_WINDOW", "06:15-09:00"),
            "evening": window_env("PM_WINDOW", "20:45-23:00"),
            "commute": window_env("COMMUTE_WINDOW", f"{c0 // 60:02d}:{c0 % 60:02d}-{pm_h:02d}:00")}
    soon_w = window_env("SOON_WINDOW", "06:30-22:30")
    stamp = now.strftime("%m-%d") + f"({WEEKDAYS[now.weekday()]}) " + now.strftime("%H:%M")
    due = [k for k in SUMMARIES if k not in off and in_window(now, wins[k])]
    ev_kinds = [k for k in EVENTS if k not in off] if in_window(now, soon_w) else []
    if not due and not ev_kinds:
        print(f"[판정] {stamp} 조용한 시간, 안 보냄 (요약 창 {' · '.join(fmt_window(w) for w in wins.values())}, "
              f"그때그때 알림 {fmt_window(soon_w)} 밖, 예보 안 받음)" + (f" · 꺼 둔 것 {','.join(sorted(off))}" if off else ""))
        return

    history = read_history(topic, now, gap + 1, counts, dry)
    if history is None:
        print(f"[판정] {stamp} 보관 메시지를 못 읽어 이번엔 안 보냄 (15분 뒤 다음 실행이 다시 봄)")
        return
    mine = []                       # (요약 종류 | 'event', 보낸 때, 본문, 알림 종류들, 먼지 등급)
    for m in history:
        k, kinds, lvl = classify(m)
        if k and "time" in m and datetime.fromtimestamp(m["time"], KST) <= now:
            mine.append((k, datetime.fromtimestamp(m["time"], KST), m.get("message") or "", kinds, lvl))

    for k in list(due):
        prev = [t for kk, t, *_ in mine if kk == k and t >= window_start(now, wins[k])]
        if prev:
            print(f"[판정] {stamp} {NAMES[k]} 이미 보냄({max(prev):%H:%M}) → 안 보냄")
            due.remove(k)
    recent = [(t, kinds, lvl) for kk, t, _, kinds, lvl in mine if kk == "event" and now - t < timedelta(hours=gap)]
    dust_sent = max((lvl for _, kinds, lvl in recent if "dust" in kinds), default=0)
    for k in list(ev_kinds):
        prev = [t for t, kinds, _ in recent if k in kinds]
        if prev and (k != "dust" or dust_sent >= 2):
            print(f"[판정] {stamp} {NAMES[k]} {gap}시간 안에 이미 보냄({max(prev):%H:%M}) → 안 봄")
            ev_kinds.remove(k)
    if not due and not ev_kinds:
        return

    data = forecast()
    air = air_quality() if due or "dust" in ev_kinds or "dustclear" in ev_kinds else None
    for k in due:
        msg, _ = summary_message(data, k, place, now, air, am_h, pm_h, True, off)
        print(f"[판정] {stamp} {NAMES[k]} 창 안 첫 실행 → 보냄")
        send(msg, topic, dry, counts)
        mine.append((k, now, msg["message"], set(), 0))
    if not ev_kinds:
        return
    events, why = detect_events(series(data, air), now, place, am_h, pm_h, cfg["ahead"], ev_kinds)
    keep = []
    for ev in events:
        if ev["kind"] == "dust" and ev["level"] <= dust_sent:
            print(f"[판정] {stamp} 미세먼지 {'매우나쁨' if dust_sent == 2 else '나쁨'} {gap}시간 안에 이미 보냄 → 안 보냄")
            continue
        told = [t for kk, t, body, *_ in mine if kk in SUMMARIES and now - t <= timedelta(hours=1) and told_by(kk, t, body, ev)]
        if told:
            print(f"[판정] {stamp} {NAMES[ev['kind']]} → {max(told):%H:%M} 요약이 이미 말함, 안 보냄")
            continue
        keep.append(ev)
    if why:
        print(f"[판정] {stamp} 안 걸림: " + ", ".join(f"{NAMES[k]} {v}" for k, v in why.items()))
    if keep:
        print(f"[판정] {stamp} 그때그때 알림 → 보냄: " + ", ".join(NAMES[e["kind"]] for e in keep))
        send(bundle(keep), topic, dry, counts)


if __name__ == "__main__":
    main()
