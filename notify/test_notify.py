"""notify.py 시험 (네트워크 없이: 손으로 만든 예보·먼지 파일 + 못 박은 시각 NOW + 보관 메시지 NTFY_HISTORY + DRY_RUN)

python notify/test_notify.py            → 경우마다 기대·실제를 표로, 끝에 'N/N 통과'
python notify/test_notify.py --day      → 하루 15분 예약을 흉내 내어 알림 수 어림(맑은 날·궂은 날)
Actions 에서는 돌리지 않음. 실제 Open-Meteo·ntfy 를 부르지 않음(FORECAST_JSON 이 있으면 대기질도 안 받음).
"""
import json, math, os, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "notify.py")
TMP = tempfile.mkdtemp(prefix="notify_test_")
THU, FRI, SAT, SUN = "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20"   # 목·금·토·일


# ---------- 손으로 만든 예보 ----------
def forecast(day0, rows=None, base=6.0, amp=4.0, uv_peak=2.0):
    """day0 전날 0시 ~ day0+8일 23시. 기본: 맑음, 2~10°, 바람 3m/s, 강수확률 10%.
    rows(t, r): 시각 t(datetime)의 줄 r(dict)을 고쳐 씀"""
    start = datetime.fromisoformat(day0) - timedelta(days=1)
    H = {k: [] for k in ("time", "temperature_2m", "apparent_temperature", "precipitation_probability", "precipitation",
                         "weather_code", "wind_speed_10m", "pressure_msl", "uv_index")}
    for k in range(24 * 9):
        t = start + timedelta(hours=k)
        temp = base + amp * math.cos(2 * math.pi * (t.hour - 15) / 24)
        r = {"temp": round(temp, 1), "app": round(temp - 2, 1), "pop": 10, "mm": 0.0, "code": 1, "wind": 3.0, "pres": 1020.0,
             "uv": round(max(0.0, uv_peak * math.sin(math.pi * (t.hour - 7) / 10)) if 7 <= t.hour <= 17 else 0.0, 1)}
        if rows:
            rows(t, r)
        H["time"].append(t.strftime("%Y-%m-%dT%H:00"))
        for key, col in (("temp", "temperature_2m"), ("app", "apparent_temperature"), ("pop", "precipitation_probability"),
                         ("mm", "precipitation"), ("code", "weather_code"), ("wind", "wind_speed_10m"), ("pres", "pressure_msl"),
                         ("uv", "uv_index")):
            H[col].append(r[key])
    D = {k: [] for k in ("time", "temperature_2m_max", "temperature_2m_min", "apparent_temperature_max", "apparent_temperature_min",
                         "precipitation_sum", "precipitation_probability_max")}
    for d in range(9):
        sl = slice(d * 24, d * 24 + 24)
        D["time"].append(H["time"][d * 24][:10])
        D["temperature_2m_max"].append(max(H["temperature_2m"][sl]))
        D["temperature_2m_min"].append(min(H["temperature_2m"][sl]))
        D["apparent_temperature_max"].append(max(H["apparent_temperature"][sl]))
        D["apparent_temperature_min"].append(min(H["apparent_temperature"][sl]))
        D["precipitation_sum"].append(round(sum(H["precipitation"][sl]), 1))
        D["precipitation_probability_max"].append(max(H["precipitation_probability"][sl]))
    return {"hourly": H, "daily": D}


def air(day0, fn=None):
    """먼지: 기본 PM2.5 15 · PM10 30. fn(t) → (pm25, pm10)"""
    start = datetime.fromisoformat(day0) - timedelta(days=1)
    A = {"time": [], "pm2_5": [], "pm10": []}
    for k in range(24 * 4):
        t = start + timedelta(hours=k)
        p25, p10 = fn(t) if fn else (15, 30)
        A["time"].append(t.strftime("%Y-%m-%dT%H:00"))
        A["pm2_5"].append(p25)
        A["pm10"].append(p10)
    return {"hourly": A}


def at_(day, hh):
    return lambda t: t.strftime("%Y-%m-%d") == day and t.hour in (hh if isinstance(hh, (list, range, tuple, set)) else [hh])


def wet(day, hours, mm=1.0, code=61):
    def f(t, r):
        if at_(day, hours)(t):
            r.update(pop=80, mm=mm, code=code)
    return f


def combine(*fs):
    def f(t, r):
        for g in fs:
            g(t, r)
    return f


def msg(when, title, body="", tags=None):
    """보관 메시지 한 건 (ntfy 응답 형식: id·time(유닉스 초)·event·title·message·tags)"""
    t = datetime.fromisoformat(when).replace(tzinfo=KST)
    return {"id": "t" + str(int(t.timestamp())), "time": int(t.timestamp()), "event": "message", "topic": "x",
            "title": title, "message": body, "tags": tags or []}


# ---------- 돌리기 ----------
def run(now, fc, aq=None, hist=None, env=None, event="schedule"):
    n = len(os.listdir(TMP))
    e = {k: v for k, v in os.environ.items() if k not in ("NTFY_TOPIC", "NOTIFY_OFF", "MODE", "KIND", "ALWAYS")}
    e.update({"PYTHONUTF8": "1", "DRY_RUN": "1", "NOW": now, "GITHUB_EVENT_NAME": event})
    fpath = os.path.join(TMP, f"f{n}.json")
    json.dump(fc, open(fpath, "w", encoding="utf-8"))
    e["FORECAST_JSON"] = fpath
    if aq is not None:
        apath = os.path.join(TMP, f"a{n}.json")
        json.dump(aq, open(apath, "w", encoding="utf-8"))
        e["AIR_JSON"] = apath
    if hist == "fail":
        e["NTFY_HISTORY"] = "fail"
    elif hist is not None or event == "schedule":
        hpath = os.path.join(TMP, f"h{n}.json")
        json.dump(hist or [], open(hpath, "w", encoding="utf-8"))
        e["NTFY_HISTORY"] = hpath
    e.update(env or {})
    p = subprocess.run([sys.executable, SCRIPT], env=e, capture_output=True, text=True, encoding="utf-8")
    out = p.stdout
    sent, dec, i = [], json.JSONDecoder(), 0
    while True:
        i = out.find("[보냄]", i)
        if i < 0:
            break
        j = out.find("\n", i) + 1
        m, end = dec.raw_decode(out[j:])
        m["_now"] = now
        sent.append(m)
        i = j + end
    counts = out[out.rfind("요청 수:"):].strip() if "요청 수:" in out else ""
    return {"rc": p.returncode, "out": out, "err": p.stderr, "sent": sent, "counts": counts,
            "judge": [x for x in out.splitlines() if x.startswith("[판정]")]}


def as_hist(res):
    """한 실행에서 보낸 것 → 다음 실행의 보관 메시지"""
    return [msg(m["_now"], m["title"], m["message"], m["tags"]) for m in res["sent"]]


def titles(res):
    return [m["title"] for m in res["sent"]]


def show(res):
    if res["rc"] != 0:
        return f"종료 코드 {res['rc']}: {res['err'].strip().splitlines()[-1] if res['err'].strip() else ''}"
    if not res["sent"]:
        last = res["judge"][-1] if res["judge"] else "판정 줄 없음"
        return "안 보냄 · " + last.split("] ", 1)[-1][:70]
    return " / ".join(f"{m['title']} (p{m['priority']}): " + m["message"].replace("\n", " ⏎ ")[:110] for m in res["sent"])


CASES = []


def case(name, expect):
    def deco(fn):
        CASES.append((name, expect, fn))
        return fn
    return deco


calm = forecast(THU)

# ----- SPEC.md -----
@case("1 목 06:20 첫 실행", "아침 요약 보냄")
def _():
    r = run(f"{THU}T06:20", calm)
    return r, titles(r) == ["동탄 오늘 날씨"]


@case("2 목 06:35 (06:20 에 보냄)", "안 보냄")
def _():
    r = run(f"{THU}T06:35", calm, hist=[msg(f"{THU}T06:20", "동탄 오늘 날씨", "오늘 2° / 10°")])
    return r, not r["sent"] and any("이미 보냄" in j for j in r["judge"])


@case("3 목 09:10", "아침 요약 건너뜀")
def _():
    r = run(f"{THU}T09:10", calm)
    return r, not r["sent"] and r["rc"] == 0


@case("4 목 02:41", "아무것도 안 함, 예보 요청 0")
def _():
    r = run(f"{THU}T02:41", calm)
    return r, not r["sent"] and "조용한 시간" in r["out"] and "예보 0" in r["counts"] and "ntfy 읽기 0" in r["counts"]


@case("5 목 20:50", "저녁 요약(내일 기준)")
def _():
    r = run(f"{THU}T20:50", calm)
    return r, titles(r) == ["동탄 내일 날씨"] and r["sent"][0]["message"].startswith("내일") and "토요일" not in r["sent"][0]["message"]


@case("6 일 20:50", "저녁 요약 + 주간 요약 줄")
def _():
    r = run(f"{SUN}T20:50", forecast(SUN))
    return r, titles(r) == ["동탄 내일 날씨"] and "이번 주:" in r["sent"][0]["message"]


@case("7 목 23:10", "안 보냄 (조용한 시간)")
def _():
    r = run(f"{THU}T23:10", calm)
    return r, not r["sent"] and "조용한 시간" in r["out"] and "예보 0" in r["counts"]


rain16 = forecast(THU, wet(THU, [16, 17, 18], mm=1.0))


@case("8 목 14:00, 16시부터 비", "곧 비")
def _():
    r = run(f"{THU}T14:00", rain16)
    return r, titles(r) == ["동탄 곧 비"] and r["sent"][0]["message"].startswith("16시쯤부터 비 · 19시까지 (3mm) · 퇴근길 우산")


@case("9 목 14:15 (14:00 에 곧 비 보냄)", "안 보냄")
def _():
    r = run(f"{THU}T14:15", rain16, hist=[msg(f"{THU}T14:00", "동탄 곧 비", "16시쯤부터 비", ["umbrella"])])
    return r, not r["sent"] and any("이미 보냄" in j for j in r["judge"])


@case("10 목 14:00 이미 내리는 중", "안 보냄")
def _():
    r = run(f"{THU}T14:00", forecast(THU, wet(THU, range(13, 19))))
    return r, not r["sent"] and any("이미 비·눈" in j for j in r["judge"])


@case("11 목 14:00, 19시부터 비(3시간 밖)", "안 보냄")
def _():
    r = run(f"{THU}T14:00", forecast(THU, wet(THU, [19, 20])))
    return r, not r["sent"]


@case("12 목 14:00, 16시부터 눈", "곧 눈")
def _():
    r = run(f"{THU}T14:00", forecast(THU, wet(THU, [16, 17], code=73)))
    return r, titles(r) == ["동탄 곧 눈"] and "snowflake" in r["sent"][0]["tags"]


@case("13 목 06:40 요약이 8시 비를 말한 뒤 06:55", "06:40 요약만, 06:55 곧 비 안 보냄")
def _():
    fc = forecast(THU, wet(THU, [8, 9]))
    a = run(f"{THU}T06:40", fc)
    b = run(f"{THU}T06:55", fc, hist=as_hist(a))
    ok = titles(a) == ["동탄 오늘 날씨"] and a["sent"][0]["message"].startswith("비 8~10시") and not b["sent"] \
        and any("요약이 이미 말함" in j for j in b["judge"])
    return {**b, "sent": a["sent"] + b["sent"], "judge": a["judge"] + b["judge"]}, ok


@case("14 수동 20:00 보냄 → 20:50 예약", "저녁 요약 보냄")
def _():
    m = run(f"{THU}T20:00", calm, event="workflow_dispatch", env={"MODE": "evening", "ALWAYS": "1"})
    r = run(f"{THU}T20:50", calm, hist=as_hist(m))
    return {**r, "sent": m["sent"] + r["sent"]}, \
        "수동" in m["sent"][0]["tags"] and titles(r) == ["동탄 내일 날씨"]


@case("15 보관 메시지 읽기 실패", "안 보냄, 종료 코드 0, 예보 요청 0")
def _():
    r = run(f"{THU}T20:50", calm, hist="fail")
    return r, not r["sent"] and r["rc"] == 0 and "예보 0" in r["counts"] and "ntfy 읽기 3" in r["counts"]


# ----- SPEC_more.md: 요약 -----
@case("16 목 06:20 특이사항 없는 아침", "아침 요약 우선순위 3")
def _():
    r = run(f"{THU}T06:20", calm)
    return r, r["sent"] and r["sent"][0]["priority"] == 3 and "\n" not in r["sent"][0]["message"]


@case("17 금 20:50", "저녁 요약 + 토·일 줄")
def _():
    r = run(f"{FRI}T20:50", forecast(FRI, wet(SUN, [14, 15, 16])))
    b = r["sent"][0]["message"] if r["sent"] else ""
    return r, "토요일 2° / 10° · 비·눈 없음" in b and "일요일" in b and "비 14~17시" in b


fc_commute = forecast(THU, wet(THU, [18, 19]))


@case("18 목 16:50 퇴근 전 첫 실행", "퇴근 전 요약 보냄")
def _():
    r = run(f"{THU}T16:50", fc_commute)
    return r, titles(r) == ["동탄 퇴근길"] and r["sent"][0]["message"].startswith("비 18~20시 (2mm) · 퇴근길 우산")


@case("19 목 17:05 (16:50 에 퇴근 전 보냄)", "퇴근 전 안 보냄")
def _():
    r = run(f"{THU}T17:05", fc_commute, hist=[msg(f"{THU}T16:50", "동탄 퇴근길", "비 18~20시 · 퇴근길 우산\n퇴근 18시 4°")])
    return r, "동탄 퇴근길" not in titles(r) and any("퇴근 전 요약 이미 보냄" in j for j in r["judge"])


@case("20 목 18:10", "퇴근 전 건너뜀")
def _():
    r = run(f"{THU}T18:10", calm)
    return r, not r["sent"]


@case("21 목 17:05 퇴근 전 보낸 뒤 18시 비", "곧 비 안 보냄 (요약이 말함)")
def _():
    r = run(f"{THU}T17:05", fc_commute, hist=[msg(f"{THU}T16:50", "동탄 퇴근길", "비 18~20시 · 퇴근길 우산\n퇴근 18시 4°", ["umbrella"])])
    return r, not r["sent"] and any("요약이 이미 말함" in j for j in r["judge"])


summer = forecast("2027-07-15", base=29, amp=4, uv_peak=9.4,
                  rows=lambda t, r: r.update(app=round(r["temp"] + 3, 1)))


@case("22 여름 목 06:20", "폭염·열대야·자외선 줄")
def _():
    r = run("2027-07-15T06:20", summer)
    b = r["sent"][0]["message"] if r["sent"] else ""
    return r, "폭염 · 체감 최고 36°" in b and "열대야 · 밤 최저 25°" in b and "자외선 매우 높음 (UV 9, 12시쯤)" in b


winter = forecast(THU, combine(lambda t, r: r.update(temp=round(r["temp"] - 6, 1), app=round(r["temp"] - 9, 1)),
                               wet("2026-12-16", [22, 23], code=73),
                               lambda t, r: r.update(code=45) if at_(THU, [7, 8])(t) else None))


@case("23 겨울 목 06:20 (밤사이 눈, 아침 영하, 안개)", "빙판·안개 줄")
def _():
    r = run(f"{THU}T06:20", winter)
    b = r["sent"][0]["message"] if r["sent"] else ""
    return r, "길 미끄러움 주의 · 밤사이 눈, 아침 8시 -1°" in b and "출근길 안개 · 운전 주의" in b and r["sent"][0]["priority"] == 4


@case("24 목 06:20, 8~9시 천둥번개 비", "아침 요약 비 줄에 천둥번개, 곧 천둥번개는 따로 안 보냄")
def _():
    r = run(f"{THU}T06:20", forecast(THU, lambda t, r: r.update(code=95, pop=80, mm=2.0) if at_(THU, [8, 9])(t) else None))
    return r, titles(r) == ["동탄 오늘 날씨"] and r["sent"][0]["message"].startswith("비 8~10시 (4mm, 천둥번개) · 출근길 우산")


# ----- SPEC_more.md: 그때그때 알림 (종류마다 보냄·6시간·경계) -----
def ev_case(n, kind, title, fc, aq=None, now=f"{THU}T14:00", hist_tags=None, extra_check=None):
    @case(f"{n}a {kind} 보냄", f"{title}")
    def _a():
        r = run(now, fc, aq)
        ok = titles(r) == [f"동탄 {title}"] and (extra_check is None or extra_check(r["sent"][0]))
        return r, ok

    @case(f"{n}b {kind} 6시간 안 이미 보냄", f"{kind} 안 보냄")
    def _b():
        t = (datetime.fromisoformat(now) - timedelta(hours=5, minutes=50)).strftime("%Y-%m-%dT%H:%M")
        r = run(now, fc, aq, hist=[msg(t, f"동탄 {title}", "…", hist_tags)])
        word = {"thunder": "천둥번개"}.get(kind)          # 천둥번개 컷은 비도 와서 '곧 비'는 따로 나감
        return r, (not r["sent"]) if not word else all(word not in m["message"] for m in r["sent"])


def ev_edge(n, kind, desc, fc, aq=None, now=f"{THU}T14:00"):
    @case(f"{n}c {kind} 경계: {desc}", "안 보냄")
    def _c():
        r = run(now, fc, aq)
        return r, not r["sent"]


def thunder_at(day, hours):
    return lambda t, r: r.update(code=95, pop=80, mm=2.0) if at_(day, hours)(t) else None


ev_case(30, "thunder", "곧 천둥번개", forecast(THU, thunder_at(THU, [16])), hist_tags=["zap"],
        extra_check=lambda m: m["message"].splitlines()[0].startswith("16시쯤부터 천둥번개"))
ev_edge(30, "thunder", "18시 시작(4시간 뒤)", forecast(THU, thunder_at(THU, [18])))

ev_case(31, "rain", "곧 비", rain16, hist_tags=["umbrella"])
ev_edge(31, "rain", "16시 0.19mm·확률 49%", forecast(THU, lambda t, r: r.update(pop=49, mm=0.19) if at_(THU, 16)(t) else None))


def windy(day, hours, ms):
    return lambda t, r: r.update(wind=ms) if at_(day, hours)(t) else None


ev_case(32, "wind", "곧 강풍", forecast(THU, windy(THU, [16, 17], 9.0)), hist_tags=["dash"],
        extra_check=lambda m: m["message"] == "16시쯤부터 강풍 최대 9m/s · 18시까지")
ev_edge(32, "wind", "8.9m/s", forecast(THU, windy(THU, [16, 17], 8.9)))


@case("32d wind 14.2m/s", "매우 강한 바람")
def _():
    r = run(f"{THU}T14:00", forecast(THU, windy(THU, [16], 14.2)))
    return r, r["sent"] and "매우 강한 바람 최대 14m/s" in r["sent"][0]["message"]


def dusty(day, hours, p25):
    return lambda t: (p25, 30) if at_(day, hours)(t) else (15, 30)


ev_case(33, "dust", "초미세먼지 나쁨", calm, air(THU, dusty(THU, range(16, 22), 36)), hist_tags=["mask"],
        extra_check=lambda m: m["message"] == "16시쯤부터 초미세먼지 나쁨 (PM2.5 36) · 마스크 챙기세요")
ev_edge(33, "dust", "PM2.5 35", calm, air(THU, dusty(THU, range(16, 22), 35)))


@case("33d dust 나쁨 보낸 뒤 매우나쁨", "한 번 더 (매우나쁨)")
def _():
    aq = air(THU, lambda t: (50, 30) if at_(THU, range(12, 16))(t) else (80, 30) if at_(THU, range(16, 22))(t) else (15, 30))
    r = run(f"{THU}T14:00", calm, aq, hist=[msg(f"{THU}T11:00", "동탄 초미세먼지 나쁨", "…", ["mask"])])
    return r, titles(r) == ["동탄 초미세먼지 매우나쁨"] and "warning" in r["sent"][0]["tags"]


ev_case(34, "dustclear", "먼지 걷힘", calm, air(THU, lambda t: (20, 30) if t >= datetime(2026, 12, 17, 16) else (50, 30)),
        hist_tags=["sparkles"], extra_check=lambda m: m["priority"] == 3)
ev_edge(34, "dustclear", "깨끗함이 3시간만(16~18시)", calm,
        air(THU, lambda t: (20, 30) if at_(THU, [16, 17, 18])(t) else (50, 30)))

drop_fc = forecast(THU, lambda t, r: r.update(temp=4.0) if at_(THU, [17])(t) else
                   r.update(temp=8.0) if at_("2026-12-16", 17)(t) else r.update(temp=10.0) if at_(THU, 14)(t) else None)
ev_case(35, "drop", "기온 뚝", drop_fc, hist_tags=["chart_with_downwards_trend"],
        extra_check=lambda m: m["message"].startswith("17시까지 6° 떨어져 4° · 어제 이맘때보다 4° 낮음"))
ev_edge(35, "drop", "어제보다 3.9° 낮음", forecast(THU, lambda t, r: r.update(temp=4.0) if at_(THU, [17])(t) else
                                                 r.update(temp=7.9) if at_("2026-12-16", 17)(t) else r.update(temp=10.0) if at_(THU, 14)(t) else None))


def freeze_fc(val):
    return forecast(THU, lambda t, r: r.update(temp=val) if at_(THU, [17, 18])(t) else
                    r.update(temp=1.0) if at_("2026-12-16", [17, 18])(t) else None, base=5, amp=4)


ev_case(36, "freeze", "곧 영하", freeze_fc(-1.0), now=f"{THU}T15:00", hist_tags=["thermometer"],
        extra_check=lambda m: m["message"].startswith("17시쯤 영하로"))
ev_edge(36, "freeze", "-0.4°(보이는 숫자 0°)", freeze_fc(-0.4), now=f"{THU}T15:00")


@case("36d freeze 오전 11시", "안 보냄 (오후·저녁만)")
def _():
    fc = forecast(THU, lambda t, r: r.update(temp=-1.0) if at_(THU, [13])(t) else None, base=5, amp=4)
    r = run(f"{THU}T11:00", fc)
    return r, "동탄 곧 영하" not in titles(r)            # (기온 뚝은 따로 걸릴 수 있음)


clear_fc = forecast(THU, wet(THU, range(10, 15)))
ev_case(37, "clear", "곧 비 그침", clear_fc, hist_tags=["rainbow"],
        extra_check=lambda m: m["message"] == "15시쯤 비 그침 · 그 뒤 한동안 안 옴" and m["priority"] == 3)
ev_edge(37, "clear", "그친 뒤 3시간만(15~17시)", forecast(THU, combine(wet(THU, range(10, 15)), wet(THU, [18, 19]))))


@case("40 묶음: 16시 비 시작 + 강풍", "알림 하나, 제목 '곧 비'")
def _():
    r = run(f"{THU}T14:00", forecast(THU, combine(wet(THU, [16, 17, 18]), windy(THU, [16, 17], 10.0))))
    return r, titles(r) == ["동탄 곧 비"] and len(r["sent"][0]["message"].splitlines()) == 2 \
        and r["sent"][0]["tags"] == ["umbrella", "dash"]


@case("41 NOTIFY_OFF=rain,commute, 16:50 (18시 비·강풍)", "강풍만 보냄")
def _():
    fc = forecast(THU, combine(wet(THU, [18, 19]), windy(THU, [17, 18], 10.0)))
    r = run(f"{THU}T16:50", fc, env={"NOTIFY_OFF": "rain,commute"})
    return r, titles(r) == ["동탄 곧 강풍"]


@case("42 수동 kind=rain", "보기 글 '곧 비' + 수동 태그")
def _():
    r = run(f"{THU}T02:00", calm, event="workflow_dispatch", env={"KIND": "rain"})
    return r, titles(r) == ["동탄 곧 비"] and "수동" in r["sent"][0]["tags"] and "보기 글" in r["sent"][0]["message"]


@case("43 수동 곧 비 뒤 14:15 예약", "곧 비 보냄 (수동은 안 셈)")
def _():
    r = run(f"{THU}T14:15", rain16, hist=[msg(f"{THU}T14:00", "동탄 곧 비", "…", ["umbrella", "수동"])])
    return r, titles(r) == ["동탄 곧 비"]


@case("44 로그에 채널 이름 없음", "NTFY_TOPIC 값이 출력에 없음")
def _():
    r = run(f"{THU}T06:20", calm, env={"NTFY_TOPIC": "secret-topic-for-test"})
    return r, "secret-topic-for-test" not in r["out"] + r["err"] and r["sent"]


# ---------- 하루 흉내 ----------
def simulate(day, fc, aq=None, env=None):
    t = datetime.fromisoformat(day).replace(hour=6, minute=7)
    end = t.replace(hour=23, minute=52)
    hist, log = [], []
    while t <= end:
        r = run(t.strftime("%Y-%m-%dT%H:%M"), fc, aq, hist=list(hist), env=env)
        for m in r["sent"]:
            log.append(f"{t:%H:%M} {m['title']} (p{m['priority']}): " + m["message"].replace("\n", " ⏎ "))
        hist += as_hist(r)
        t += timedelta(minutes=15)
    return log


def day_report():
    stormy = forecast(THU, combine(wet(THU, [7, 8, 9]), wet(THU, range(15, 21)), thunder_at(THU, [16]),
                                   windy(THU, range(16, 20), 11.0)))
    stormy_air = air(THU, lambda t: (45, 60) if at_(THU, range(10, 14))(t) else (15, 30))
    for name, fc, aq in (("맑고 평범한 날(목)", calm, air(THU)), ("궂은 날(목: 아침 비, 10~13시 먼지, 오후 비·천둥·강풍)", stormy, stormy_air)):
        log = simulate(THU, fc, aq)
        print(f"\n### {name}: {len(log)}번")
        for x in log:
            print("- " + x)


def main():
    if "--day" in sys.argv:
        day_report()
        return
    print("| 경우 | 기대 | 실제 | 결과 |\n|---|---|---|---|")
    ok_n = 0
    for name, expect, fn in CASES:
        res, ok = fn()
        ok_n += bool(ok)
        print(f"| {name} | {expect} | {show(res).replace('|', '/')} | {'통과' if ok else '**실패**'} |")
        if not ok and "-v" in sys.argv:
            print(res["out"], res["err"], file=sys.stderr)
    print(f"\n{ok_n}/{len(CASES)} 통과")
    sys.exit(0 if ok_n == len(CASES) else 1)


if __name__ == "__main__":
    main()
