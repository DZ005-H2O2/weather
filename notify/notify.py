"""날씨 추이 Pro - 아침/저녁 날씨 알림 (GitHub Actions 에서 실행, ntfy 로 푸시)

- 저녁(21시): 내일 비·눈 시간대, 한파, 출근길 기온 급변, 강풍, 미세먼지 나쁨, 큰 일교차, 기압 급하강이 있으면 알림
- 아침(06:30): 오늘 남은 시간 비·눈, 출근길 추위가 있으면 알림
- 특이사항이 없으면 보내지 않음 (ALWAYS=1 이면 요약을 항상 보냄)
- 일요일 저녁에는 다음 한 주 요약(가장 추운 아침 · 비·눈 오는 날과 때)을 항상 보냄

환경 변수: NTFY_TOPIC(필수, 저장소 Secret), LAT, LON, PLACE, MODE(morning|evening|auto), ALWAYS, DRY_RUN,
           COMMUTE_AM(출근 시각, 기본 8), COMMUTE_PM(퇴근 시각, 기본 18)
"""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
APP_URL = "https://dz005-h2o2.github.io/weather/"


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
    return fetch_json("https://api.open-meteo.com/v1/forecast"
                      f"?latitude={lat}&longitude={lon}"
                      "&hourly=temperature_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,wind_speed_10m,pressure_msl"
                      "&daily=temperature_2m_max,temperature_2m_min,apparent_temperature_min,precipitation_sum,precipitation_probability_max"
                      "&wind_speed_unit=ms&timezone=Asia%2FSeoul&past_days=1&forecast_days=8", "예보")


def fetch_air(lat, lon):
    """미세먼지 예보. 실패해도 날씨 알림은 그대로 보내야 하므로 None 을 돌려줌"""
    try:
        return fetch_json("https://air-quality-api.open-meteo.com/v1/air-quality"
                          f"?latitude={lat}&longitude={lon}&hourly=pm10,pm2_5&timezone=Asia%2FSeoul&past_days=1&forecast_days=3", "미세먼지 예보", tries=2)
    except Exception as e:                         # noqa: BLE001 - 어떤 이유든 미세먼지만 건너뜀
        print(f"미세먼지 예보 생략: {e}", file=sys.stderr)
        return None


def hours_of(data, date, air=None):
    H = data["hourly"]
    P = H.get("pressure_msl")
    aq = {}
    if air and air.get("hourly", {}).get("time"):
        A = air["hourly"]
        aq = {t: (A.get("pm2_5", [None] * len(A["time"]))[i], A.get("pm10", [None] * len(A["time"]))[i]) for i, t in enumerate(A["time"])}
    out = []
    for i, t in enumerate(H["time"]):
        if t.startswith(date) and H["temperature_2m"][i] is not None:
            out.append({
                "hour": int(t[11:13]),
                "temp": H["temperature_2m"][i],
                "app": H["apparent_temperature"][i],
                "pop": H["precipitation_probability"][i] or 0,
                "mm": H["precipitation"][i] or 0,
                "code": H["weather_code"][i] or 0,
                "wind": H["wind_speed_10m"][i] or 0,
                "pres": P[i] if P and i < len(P) else None,
                "pm25": aq.get(t, (None, None))[0],
                "pm10": aq.get(t, (None, None))[1],
            })
    return out


def wet_ranges(hours, from_hour=0):
    out, cur = [], None
    for h in hours:
        if h["hour"] < from_hour:
            continue
        if h["pop"] >= 50 or h["mm"] >= 0.2:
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
        out.append(f"가장 추운 아침 {cold[0]} {cold[1]:.0f}°")
    if wets:
        kind = "눈" if all(w[2] for w in wets) else "비"
        out.append(f"{kind} " + ", ".join(f"{w[0]} {w[1]}" for w in wets[:4]) + (" 외" if len(wets) > 4 else ""))
    else:
        out.append("한 주 비 소식 없음")
    return " · ".join(out)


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
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    target = tomorrow if mode == "evening" else today
    prev = today if mode == "evening" else (now - timedelta(days=1)).strftime("%Y-%m-%d")
    hrs, prev_hrs = hours_of(data, target, air), hours_of(data, prev)
    D = data["daily"]
    if target not in D["time"] or not hrs:
        # 예보 범위에 그 날이 없으면 틀린 알림을 보내느니 실패로 끝냄 (Actions 가 실패 메일을 보냄)
        sys.exit(f"예보에 {target} 자료가 없습니다 (받은 날짜: {D['time'][0]}~{D['time'][-1]})")
    di = D["time"].index(target)
    tmax, tmin, amin = D["temperature_2m_max"][di], D["temperature_2m_min"][di], D["apparent_temperature_min"][di]
    mm = D["precipitation_sum"][di] or 0

    items, tags = [], []
    from_h = now.hour if mode == "morning" else 0
    ranges = wet_ranges(hrs, from_h)
    if ranges:
        wet_hours = [h for h in hrs if any(r[0] <= h["hour"] <= r[1] for r in ranges)]
        snow = any(is_snow(h["code"]) for h in wet_hours)
        kind = "눈" if snow else "비"
        when = fmt_range(ranges[0]) + (" 외" if len(ranges) > 1 else "")
        # 출근: 출근 시각 앞뒤 1시간 · 퇴근: 1시간 전 ~ 2시간 뒤 (앱과 같은 기준)
        commute = ("출근길" if any(r[0] <= am_h + 1 and r[1] >= am_h - 1 for r in ranges)
                   else "퇴근길" if any(r[0] <= pm_h + 2 and r[1] >= pm_h - 1 for r in ranges) else "")
        items.append(f"{kind} {when}" + (f" ({mm:.0f}mm)" if mm >= 1 else "") + (f" · {commute} 우산" if commute else " · 우산 챙기세요"))
        tags.append("snowflake" if snow else "umbrella")

    am, pam = at(hrs, am_h), at(prev_hrs, am_h)
    if am and pam and am["temp"] - pam["temp"] <= -4:
        items.append(f"출근길 {am_h}시 {am['temp']:.0f}° · {'오늘' if mode == 'evening' else '어제'}보다 {abs(am['temp'] - pam['temp']):.0f}° 추움")
        tags.append("cold_face")
    if amin is not None and amin <= -10:
        items.append(f"체감 최저 {amin:.0f}° 한파 · 방한 단단히")
        if "cold_face" not in tags:
            tags.append("cold_face")
    max_wind = max((h["wind"] for h in hrs if h["hour"] >= from_h), default=0)
    if max_wind >= 9:
        items.append(f"강풍 최대 {max_wind:.0f}m/s")
        tags.append("dash")

    # 미세먼지: 활동 시간(7~21시)에 '나쁨' 이상 (PM2.5 36↑ 또는 PM10 81↑)
    act = [h for h in hrs if max(7, from_h) <= h["hour"] <= 21]
    pm25 = max((h["pm25"] for h in act if h.get("pm25") is not None), default=None)
    pm10 = max((h["pm10"] for h in act if h.get("pm10") is not None), default=None)
    if (pm25 is not None and pm25 >= 36) or (pm10 is not None and pm10 >= 81):
        very = (pm25 is not None and pm25 >= 76) or (pm10 is not None and pm10 >= 151)
        by25 = pm25 is not None and pm25 >= 36
        items.append(f"{'초미세먼지' if by25 else '미세먼지'} {'매우나쁨' if very else '나쁨'} "
                     f"({'PM2.5 ' + format(pm25, '.0f') if by25 else 'PM10 ' + format(pm10, '.0f')}) · 마스크 챙기세요")
        tags.append("mask")
    # 큰 일교차
    if tmax is not None and tmin is not None and tmax - tmin >= 12:
        items.append(f"일교차 {tmax - tmin:.0f}° · 겉옷 챙기세요")
    # 기압 급하강: 6시간 안에 5hPa 이상
    drop = pressure_drop(hrs, from_h)
    if drop and drop[0] >= 5:
        items.append(f"기압 급하강 (-{drop[0]:.0f}hPa, {drop[1]}~{drop[2]}시) · 컨디션 주의")

    day_word = "내일" if mode == "evening" else "오늘"
    summary = f"{day_word} {tmin:.0f}° / {tmax:.0f}°" + (f" · 아침 {am_h}시 {am['temp']:.0f}°" if am else "")
    title = f"{place} {day_word} 날씨"
    return title, items, summary, tags


def main():
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    lat, lon = os.environ.get("LAT", "37.2007"), os.environ.get("LON", "127.0706")
    place = os.environ.get("PLACE", "동탄")
    now = datetime.now(KST)
    mode = os.environ.get("MODE", "auto")
    if mode not in ("morning", "evening"):
        mode = "morning" if now.hour < 12 else "evening"
    always = os.environ.get("ALWAYS", "") == "1"
    dry = os.environ.get("DRY_RUN", "") == "1"

    src = os.environ.get("FORECAST_JSON")       # 테스트용: 저장된 응답 파일
    data = json.load(open(src, encoding="utf-8")) if src else fetch_forecast(lat, lon)
    air_src = os.environ.get("AIR_JSON")        # 테스트용: 저장된 미세먼지 응답 파일
    air = json.load(open(air_src, encoding="utf-8")) if air_src else (None if src else fetch_air(lat, lon))

    def hour_env(name, default, lo, hi):
        try:
            return min(hi, max(lo, int(os.environ.get(name, "") or default)))
        except ValueError:
            return default
    am_h, pm_h = hour_env("COMMUTE_AM", 8, 5, 11), hour_env("COMMUTE_PM", 18, 15, 22)
    title, items, summary, tags = build(data, mode, place, now, air, am_h, pm_h)

    weekly = mode == "evening" and now.weekday() == 6        # 일요일 저녁: 주간 요약 추가
    if weekly:
        items.append("이번 주: " + week_summary(data, now, am_h))
        tags.append("calendar")
    if not items and not always:
        print(f"[{mode}] 특이사항 없음 - 알림 생략 ({summary})")
        return
    body = "\n".join(items + [summary]) if items else summary
    msg = {"topic": topic, "title": title, "message": body, "tags": tags or ["partly_sunny"],
           "click": APP_URL, "priority": 4 if items else 2}
    print(json.dumps(msg, ensure_ascii=False, indent=1))
    if dry:
        return
    if not topic:
        sys.exit("NTFY_TOPIC 이 설정되지 않았습니다 (저장소 Settings > Secrets and variables > Actions)")
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(msg).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        print("sent:", r.status)


if __name__ == "__main__":
    main()
