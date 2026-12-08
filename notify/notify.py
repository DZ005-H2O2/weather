"""날씨 추이 Pro - 아침/저녁 날씨 알림 (GitHub Actions 에서 실행, ntfy 로 푸시)

- 저녁(21시): 내일 비·눈 시간대, 한파, 출근길 기온 급변, 강풍이 있으면 알림
- 아침(06:30): 오늘 남은 시간 비·눈, 출근길 추위가 있으면 알림
- 특이사항이 없으면 보내지 않음 (ALWAYS=1 이면 요약을 항상 보냄)
- 일요일 저녁에는 다음 한 주 요약(가장 추운 아침 · 비·눈 오는 날과 때)을 항상 보냄

환경 변수: NTFY_TOPIC(필수, 저장소 Secret), LAT, LON, PLACE, MODE(morning|evening|auto), ALWAYS, DRY_RUN
"""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
APP_URL = "https://dz005-h2o2.github.io/weather/"


def fetch_forecast(lat, lon):
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={lat}&longitude={lon}"
           "&hourly=temperature_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min,apparent_temperature_min,precipitation_sum,precipitation_probability_max"
           "&wind_speed_unit=ms&timezone=Asia%2FSeoul&past_days=1&forecast_days=8")
    last = None
    for attempt in range(3):                       # 일시적 네트워크 오류·타임아웃: 2번까지 다시 시도
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            last = e
            if isinstance(e, urllib.error.HTTPError) and 400 <= e.code < 500 and e.code != 429:
                break                              # 요청 자체가 잘못된 경우는 다시 해도 같음
            if attempt < 2:
                print(f"예보 요청 실패({e}) - {3 * (attempt + 1)}초 뒤 다시 시도", file=sys.stderr)
                time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"예보를 받지 못했습니다: {last}")


def hours_of(data, date):
    H = data["hourly"]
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


def week_summary(data, now):
    """내일부터 7일: 가장 추운 아침 8시 + 비·눈 오는 날과 때"""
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
        am = at(hrs, 8)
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


def build(data, mode, place, now):
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    target = tomorrow if mode == "evening" else today
    prev = today if mode == "evening" else (now - timedelta(days=1)).strftime("%Y-%m-%d")
    hrs, prev_hrs = hours_of(data, target), hours_of(data, prev)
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
        commute = "출근길" if any(r[0] <= 9 and r[1] >= 7 for r in ranges) else "퇴근길" if any(r[0] <= 19 and r[1] >= 17 for r in ranges) else ""
        items.append(f"{kind} {when}" + (f" ({mm:.0f}mm)" if mm >= 1 else "") + (f" · {commute} 우산" if commute else " · 우산 챙기세요"))
        tags.append("snowflake" if snow else "umbrella")

    am, pam = at(hrs, 8), at(prev_hrs, 8)
    if am and pam and am["temp"] - pam["temp"] <= -4:
        items.append(f"출근길 8시 {am['temp']:.0f}° · {'오늘' if mode == 'evening' else '어제'}보다 {abs(am['temp'] - pam['temp']):.0f}° 추움")
        tags.append("cold_face")
    if amin is not None and amin <= -10:
        items.append(f"체감 최저 {amin:.0f}° 한파 · 방한 단단히")
        if "cold_face" not in tags:
            tags.append("cold_face")
    max_wind = max((h["wind"] for h in hrs if h["hour"] >= from_h), default=0)
    if max_wind >= 9:
        items.append(f"강풍 최대 {max_wind:.0f}m/s")
        tags.append("dash")

    day_word = "내일" if mode == "evening" else "오늘"
    summary = f"{day_word} {tmin:.0f}° / {tmax:.0f}°" + (f" · 아침 8시 {am['temp']:.0f}°" if am else "")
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
    title, items, summary, tags = build(data, mode, place, now)

    weekly = mode == "evening" and now.weekday() == 6        # 일요일 저녁: 주간 요약 추가
    if weekly:
        items.append("이번 주: " + week_summary(data, now))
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
