"""notify.py 시험 (네트워크 없이: 손으로 만든 예보·먼지 파일 + 못 박은 시각 NOW + 보관 메시지 NTFY_HISTORY + DRY_RUN)

python notify/test_notify.py            → 경우마다 기대·실제를 표로, 끝에 'N/N 통과'
python notify/test_notify.py --day      → 예약 실행이 도는 모양별로 이틀을 흉내 내어 실제로 폰에 도착하는 알림을 적음
Actions 에서는 돌리지 않음. 실제 Open-Meteo·ntfy 를 부르지 않음(FORECAST_JSON 이 있으면 대기질도 안 받음).
흉내 낸 ntfy(Store): 바로 보낸 것은 그 시각에, 예약은 도착 시각에 나감. 같은 sequence_id 로 다시 올리면 안 나간 앞의 예약을 바꾸고,
[지움] 은 안 나간 예약을 지움. 보관은 12시간(docs.ntfy.sh 기본값).
"""
import json, math, os, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "notify.py")
TMP = tempfile.mkdtemp(prefix="notify_test_")
WED, THU, FRI, SAT, SUN = "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20"   # 수·목·금·토·일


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


def air(day0, fn=None, days=4):
    """먼지: 기본 PM2.5 15 · PM10 30. fn(t) → (pm25, pm10)"""
    start = datetime.fromisoformat(day0) - timedelta(days=1)
    A = {"time": [], "pm2_5": [], "pm10": []}
    for k in range(24 * days):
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


def kst(when):
    return datetime.fromisoformat(when).replace(tzinfo=KST)


def msg(when, title, body="", tags=None, sid=None):
    """보관 메시지 한 건 (ntfy 응답 형식: id·time(유닉스 초, 예약이면 도착 시각)·event·title·message·tags·sequence_id)"""
    t = kst(when)
    m = {"id": "t" + str(int(t.timestamp())), "time": int(t.timestamp()), "event": "message", "topic": "x",
         "title": title, "message": body, "tags": tags or []}
    if sid:
        m["sequence_id"] = sid
    return m


# ---------- 돌리기 ----------
def run(now, fc, aq=None, hist=None, env=None, event="schedule", sched=0):
    """sched = SCHED_AHEAD (요약을 몇 시간 앞까지 걸지). 예전 경우들은 0(창 안에서만 보냄)으로 그 기능만 봄"""
    n = len(os.listdir(TMP))
    e = {k: v for k, v in os.environ.items() if k not in ("NTFY_TOPIC", "NOTIFY_OFF", "MODE", "KIND", "ALWAYS", "AT")}
    e.update({"PYTHONUTF8": "1", "DRY_RUN": "1", "NOW": now, "GITHUB_EVENT_NAME": event, "SCHED_AHEAD": str(sched)})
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
    sent, dels, dec = [], [], json.JSONDecoder()
    lines = out.splitlines(keepends=True)
    pos = 0
    for ln in lines:
        if ln.startswith("[보냄]") or ln.startswith("[예약 "):
            j = pos + len(ln)
            m, _ = dec.raw_decode(out[j:])
            m["_now"] = now
            m["_at"] = kst(now) if ln.startswith("[보냄]") else datetime.fromtimestamp(int(m["delay"]), KST)
            m["_sched"] = not ln.startswith("[보냄]")
            sent.append(m)
        elif ln.startswith("[지움] "):
            dels.append(ln.split()[1])
        pos += len(ln)
    counts = out[out.rfind("요청 수:"):].strip() if "요청 수:" in out else ""
    return {"rc": p.returncode, "out": out, "err": p.stderr, "sent": sent, "dels": dels, "counts": counts,
            "judge": [x for x in out.splitlines() if x.startswith("[판정]")]}


def as_hist(res):
    """한 실행에서 보낸 것 → 다음 실행의 보관 메시지 (예약은 도착 시각으로)"""
    return [msg(m["_at"].strftime("%Y-%m-%dT%H:%M"), m["title"], m["message"], m["tags"], m.get("sequence_id")) for m in res["sent"]]


def titles(res):
    return [m["title"] for m in res["sent"]]


def now_titles(res):
    return [m["title"] for m in res["sent"] if not m["_sched"]]


def sched_of(res, title):
    return [m for m in res["sent"] if m["_sched"] and m["title"] == title]


def first(res, title):
    return next((m for m in res["sent"] if m["title"] == title), None)


def show(res):
    if res["rc"] != 0:
        return f"종료 코드 {res['rc']}: {res['err'].strip().splitlines()[-1] if res['err'].strip() else ''}"
    parts = [f"[지움] {d}" for d in res["dels"]]
    parts += [(f"@{m['_at']:%H:%M} " if m["_sched"] else "") + f"{m['title']} (p{m['priority']}): "
              + m["message"].replace("\n", " ⏎ ")[:110] for m in res["sent"]]
    if not parts:
        last = res["judge"][-1] if res["judge"] else "판정 줄 없음"
        return "안 보냄 · " + last.split("] ", 1)[-1][:90]
    return " / ".join(parts)


CASES = []


def case(name, expect):
    def deco(fn):
        CASES.append((name, expect, fn))
        return fn
    return deco


calm = forecast(THU)

# ----- SPEC.md (창 안에서 바로 보내기: 예약 없이 SCHED_AHEAD=0 으로) -----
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


@case("4 목 02:41 (예약 끔)", "아무것도 안 함, 예보·ntfy 요청 0")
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


@case("7 목 23:10 (예약 끔)", "안 보냄 (조용한 시간)")
def _():
    r = run(f"{THU}T23:10", calm)
    return r, not r["sent"] and "조용한 시간" in r["out"] and "예보 0" in r["counts"]


rain16 = forecast(THU, wet(THU, [16, 17, 18], mm=1.0))


@case("8 목 14:00, 16시부터 비", "곧 비 15:00 도착 예약")
def _():
    r = run(f"{THU}T14:00", rain16)
    m = first(r, "동탄 곧 비")
    return r, m and m["_sched"] and m["_at"] == kst(f"{THU}T15:00") \
        and m["message"].startswith("16시쯤부터 비 · 19시까지 (3mm) · 퇴근길 우산") and m["message"].endswith("(14:00 예보 기준)")


@case("9 목 14:15 (14:00 에 곧 비 보냄)", "곧 비 안 보냄")
def _():
    r = run(f"{THU}T14:15", rain16, hist=[msg(f"{THU}T14:00", "동탄 곧 비", "16시쯤부터 비", ["umbrella"])])
    return r, "동탄 곧 비" not in titles(r) and any("이미 보냄" in j for j in r["judge"])


@case("9b 목 14:15 (15:00 곧 비가 걸려 있음)", "다시 안 걺, 지우지도 않음")
def _():
    r = run(f"{THU}T14:15", rain16, hist=[msg(f"{THU}T15:00", "동탄 곧 비", "16시쯤부터 비\n(14:00 예보 기준)", ["umbrella"], "wx-ev-x-rain")])
    return r, "동탄 곧 비" not in titles(r) and not r["dels"] and any("그대로" in j for j in r["judge"])


@case("9c 목 14:45 (15:00 곧 비, 14:00 예보)", "같은 sequence_id 로 새 예보로 바꿔 끼움, 지움 없음")
def _():
    r = run(f"{THU}T14:45", rain16, hist=[msg(f"{THU}T15:00", "동탄 곧 비", "16시쯤부터 비\n(14:00 예보 기준)", ["umbrella"], "wx-ev-x-rain")])
    m = first(r, "동탄 곧 비")
    return r, not r["dels"] and m and m["sequence_id"] == "wx-ev-x-rain" and m["_at"] == kst(f"{THU}T15:00") \
        and m["message"].endswith("(14:45 예보 기준)")


@case("10 목 14:00 이미 내리는 중(13~18시)", "곧 비 안 보냄 (그침 알림만 예약)")
def _():
    r = run(f"{THU}T14:00", forecast(THU, wet(THU, range(13, 19))))
    return r, "동탄 곧 비" not in titles(r) and any("이미 비·눈" in j for j in r["judge"]) \
        and [m["_at"] for m in sched_of(r, "동탄 곧 비 그침")] == [kst(f"{THU}T18:00")]


@case("11 목 14:00, 19시부터 비(5시간 뒤)", "곧 비 18:00 도착 예약")
def _():
    r = run(f"{THU}T14:00", forecast(THU, wet(THU, [19, 20])))
    return r, [m["_at"] for m in sched_of(r, "동탄 곧 비")] == [kst(f"{THU}T18:00")]


@case("12 목 14:00, 16시부터 눈", "곧 눈")
def _():
    r = run(f"{THU}T14:00", forecast(THU, wet(THU, [16, 17], code=73)))
    m = first(r, "동탄 곧 눈")
    return r, m and "snowflake" in m["tags"]


@case("13 목 06:40 요약이 8시 비를 말한 뒤 06:55", "06:40 요약만, 06:55 곧 비 안 보냄")
def _():
    fc = forecast(THU, wet(THU, [8, 9]))
    a = run(f"{THU}T06:40", fc)
    b = run(f"{THU}T06:55", fc, hist=as_hist(a))
    ok = now_titles(a) == ["동탄 오늘 날씨"] and a["sent"][0]["message"].startswith("비 8~10시") \
        and "동탄 곧 비" not in titles(a) + titles(b) and any("요약이 이미 말함" in j for j in b["judge"])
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
    return r, now_titles(r) == ["동탄 퇴근길"] and r["sent"][0]["message"].startswith("비 18~20시 (2mm) · 퇴근길 우산")


@case("19 목 17:05 (16:50 에 퇴근 전 보냄)", "퇴근 전 안 보냄")
def _():
    r = run(f"{THU}T17:05", fc_commute, hist=[msg(f"{THU}T16:50", "동탄 퇴근길", "비 18~20시 · 퇴근길 우산\n퇴근 18시 4°")])
    return r, "동탄 퇴근길" not in titles(r) and any("퇴근 전 요약(12-17) 이미 보냄" in j for j in r["judge"])


@case("20 목 18:10", "퇴근 전 건너뜀")
def _():
    r = run(f"{THU}T18:10", calm)
    return r, not r["sent"]


@case("21 목 17:05 퇴근 전 보낸 뒤 18시 비", "곧 비 안 보냄 (요약이 말함)")
def _():
    r = run(f"{THU}T17:05", fc_commute, hist=[msg(f"{THU}T16:50", "동탄 퇴근길", "비 18~20시 · 퇴근길 우산\n퇴근 18시 4°", ["umbrella"])])
    return r, "동탄 곧 비" not in titles(r) and any("요약이 이미 말함" in j for j in r["judge"])


summer = forecast("2027-07-15", base=29, amp=4, uv_peak=9.4,
                  rows=lambda t, r: r.update(app=round(r["temp"] + 3, 1)))


@case("22 여름 목 06:20", "폭염·열대야·자외선 줄")
def _():
    r = run("2027-07-15T06:20", summer)
    b = r["sent"][0]["message"] if r["sent"] else ""
    return r, "폭염 · 체감 최고 36°" in b and "열대야 · 밤 최저 25°" in b and "자외선 매우 높음 (UV 9, 12시쯤)" in b


winter = forecast(THU, combine(lambda t, r: r.update(temp=round(r["temp"] - 6, 1), app=round(r["temp"] - 9, 1)),
                               wet(WED, [22, 23], code=73),
                               lambda t, r: r.update(code=45) if at_(THU, [7, 8])(t) else None))


@case("23 겨울 목 06:20 (밤사이 눈, 아침 영하, 안개)", "빙판·안개 줄")
def _():
    r = run(f"{THU}T06:20", winter)
    b = r["sent"][0]["message"] if r["sent"] else ""
    return r, "길 미끄러움 주의 · 밤사이 눈, 아침 8시 -1°" in b and "출근길 안개 · 운전 주의" in b and r["sent"][0]["priority"] == 4


@case("24 목 06:20, 8~9시 천둥번개 비", "아침 요약 비 줄에 천둥번개, 곧 천둥번개는 따로 안 보냄")
def _():
    r = run(f"{THU}T06:20", forecast(THU, lambda t, r: r.update(code=95, pop=80, mm=2.0) if at_(THU, [8, 9])(t) else None))
    return r, now_titles(r) == ["동탄 오늘 날씨"] and r["sent"][0]["message"].startswith("비 8~10시 (4mm, 천둥번개) · 출근길 우산") \
        and "동탄 곧 천둥번개" not in titles(r)


# ----- SPEC_more.md: 그때그때 알림 (종류마다 보냄·6시간·경계) -----
def ev_case(n, kind, title, fc, aq=None, now=f"{THU}T14:00", hist_tags=None, extra_check=None, at=None):
    @case(f"{n}a {kind} 보냄", f"{title}" + (f" {at} 도착" if at else " 바로"))
    def _a():
        r = run(now, fc, aq)
        m = r["sent"][0] if r["sent"] else None
        want = kst(f"{now[:10]}T{at}") if at else kst(now)
        ok = m and m["title"] == f"동탄 {title}" and m["_at"] == want and (extra_check is None or extra_check(m))
        return r, ok

    @case(f"{n}b {kind} 4시간 전 이미 보냄", f"{kind} 안 보냄")
    def _b():
        t = (kst(now) - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        r = run(now, fc, aq, hist=[msg(t, f"동탄 {title}", "…", hist_tags)])
        return r, f"동탄 {title}" not in titles(r) and all(f"{kind}" not in m["title"] for m in r["sent"]) \
            and any("이미 보냄" in j for j in r["judge"])


def ev_edge(n, kind, desc, fc, aq=None, now=f"{THU}T14:00", title=None, word=""):
    @case(f"{n}c {kind} 경계: {desc}", "안 보냄" + (f" ('{word}' 든 것)" if word else ""))
    def _c():
        r = run(now, fc, aq)
        return r, all(m["title"] != f"동탄 {title}" or word not in m["message"] for m in r["sent"])


def thunder_at(day, hours):
    return lambda t, r: r.update(code=95, pop=80, mm=2.0) if at_(day, hours)(t) else None


ev_case(30, "thunder", "곧 천둥번개", forecast(THU, thunder_at(THU, [16])), hist_tags=["zap"], at="15:00",
        extra_check=lambda m: m["message"].splitlines()[0].startswith("16시쯤부터 천둥번개"))
ev_edge(30, "thunder", "자정 시작(도착 23시 = 알림 시간 밖)", forecast(THU, thunder_at(FRI, [0])), title="곧 천둥번개")

ev_case(31, "rain", "곧 비", rain16, hist_tags=["umbrella"], at="15:00")
ev_edge(31, "rain", "16시 0.19mm·확률 49%", forecast(THU, lambda t, r: r.update(pop=49, mm=0.19) if at_(THU, 16)(t) else None),
        title="곧 비")


def windy(day, hours, ms):
    return lambda t, r: r.update(wind=ms) if at_(day, hours)(t) else None


ev_case(32, "wind", "곧 강풍", forecast(THU, windy(THU, [16, 17], 9.0)), hist_tags=["dash"], at="15:00",
        extra_check=lambda m: m["message"].startswith("16시쯤부터 강풍 최대 9m/s · 18시까지\n"))
ev_edge(32, "wind", "8.9m/s", forecast(THU, windy(THU, [16, 17], 8.9)), title="곧 강풍")


@case("32d wind 14.2m/s", "매우 강한 바람")
def _():
    r = run(f"{THU}T14:00", forecast(THU, windy(THU, [16], 14.2)))
    return r, r["sent"] and "매우 강한 바람 최대 14m/s" in r["sent"][0]["message"]


def dusty(day, hours, p25):
    return lambda t: (p25, 30) if at_(day, hours)(t) else (15, 30)


ev_case(33, "dust", "초미세먼지 나쁨", calm, air(THU, dusty(THU, range(16, 22), 36)), hist_tags=["mask"], at="15:00",
        extra_check=lambda m: m["message"].startswith("16시쯤부터 초미세먼지 나쁨 (PM2.5 36) · 마스크 챙기세요\n"))
ev_edge(33, "dust", "PM2.5 35", calm, air(THU, dusty(THU, range(16, 22), 35)), title="초미세먼지 나쁨")


@case("33d dust 나쁨 보낸 뒤 매우나쁨", "한 번 더 (매우나쁨)")
def _():
    aq = air(THU, lambda t: (50, 30) if at_(THU, range(12, 16))(t) else (80, 30) if at_(THU, range(16, 22))(t) else (15, 30))
    r = run(f"{THU}T14:00", calm, aq, hist=[msg(f"{THU}T11:00", "동탄 초미세먼지 나쁨", "…", ["mask"])])
    return r, titles(r)[:1] == ["동탄 초미세먼지 매우나쁨"] and "warning" in r["sent"][0]["tags"] \
        and "동탄 초미세먼지 나쁨" not in titles(r)


ev_case(34, "dustclear", "먼지 걷힘", calm, air(THU, lambda t: (20, 30) if t >= datetime(2026, 12, 17, 16) else (50, 30)),
        hist_tags=["sparkles"], at="15:00", extra_check=lambda m: m["priority"] == 3)
ev_edge(34, "dustclear", "깨끗함이 3시간만(16~18시)", calm,
        air(THU, lambda t: (20, 30) if at_(THU, [16, 17, 18])(t) else (50, 30)), title="먼지 걷힘")

drop_fc = forecast(THU, lambda t, r: r.update(temp=4.0) if at_(THU, [17])(t) else
                   r.update(temp=8.0) if at_(WED, 17)(t) else r.update(temp=10.0) if at_(THU, 14)(t) else None)
ev_case(35, "drop", "기온 뚝", drop_fc, hist_tags=["chart_with_downwards_trend"],
        extra_check=lambda m: m["message"].startswith("17시까지 6° 떨어져 4° · 어제 이맘때보다 4° 낮음"))
ev_edge(35, "drop", "어제보다 3.9° 낮음", forecast(THU, lambda t, r: r.update(temp=4.0) if at_(THU, [17])(t) else
                                                 r.update(temp=7.9) if at_(WED, 17)(t) else r.update(temp=10.0) if at_(THU, 14)(t) else None),
        title="기온 뚝")


def freeze_fc(val):
    return forecast(THU, lambda t, r: r.update(temp=val) if at_(THU, [17, 18])(t) else
                    r.update(temp=1.0) if at_(WED, [17, 18])(t) else None, base=5, amp=4)


ev_case(36, "freeze", "곧 영하", freeze_fc(-1.0), now=f"{THU}T15:00", hist_tags=["thermometer"], at="16:00",
        extra_check=lambda m: m["message"].startswith("17시쯤 영하로"))
ev_edge(36, "freeze", "-0.4°(보이는 숫자 0°)", freeze_fc(-0.4), now=f"{THU}T15:00", title="곧 영하")


@case("36d freeze 오전부터 영하(10~13시)", "곧 영하 안 보냄 (13시 이후 시작만)")
def _():
    fc = forecast(THU, lambda t, r: r.update(temp=-1.0) if at_(THU, range(10, 14))(t) else None, base=5, amp=4)
    r = run(f"{THU}T08:00", fc)
    return r, "동탄 곧 영하" not in titles(r)


clear_fc = forecast(THU, wet(THU, range(10, 15)))
ev_case(37, "clear", "곧 비 그침", clear_fc, hist_tags=["rainbow"],
        extra_check=lambda m: m["message"] == "15시쯤 비 그침 · 그 뒤 한동안 안 옴" and m["priority"] == 3)
ev_edge(37, "clear", "그친 뒤 3시간만(15~17시)", forecast(THU, combine(wet(THU, range(10, 15)), wet(THU, [18, 19]))),
        title="곧 비 그침", word="15시쯤")


@case("40 묶음: 16시 비 시작 + 강풍", "알림 하나(15:00), 제목 '곧 비'")
def _():
    r = run(f"{THU}T14:00", forecast(THU, combine(wet(THU, [16, 17, 18]), windy(THU, [16, 17], 10.0))))
    m = r["sent"][0] if r["sent"] else {}
    return r, m.get("title") == "동탄 곧 비" and len(m["message"].splitlines()) == 3 and m["tags"] == ["umbrella", "dash"] \
        and m["sequence_id"] == "wx-ev-202612171500-rain-wind"


@case("41 NOTIFY_OFF=rain,commute, 16:50 (18시 비·17시 강풍)", "강풍만 바로 보냄")
def _():
    fc = forecast(THU, combine(wet(THU, [18, 19]), windy(THU, [17, 18], 10.0)))
    r = run(f"{THU}T16:50", fc, env={"NOTIFY_OFF": "rain,commute"})
    return r, now_titles(r) == ["동탄 곧 강풍"] and "동탄 곧 비" not in titles(r)


@case("42 수동 kind=rain", "보기 글 '곧 비' + 수동 태그")
def _():
    r = run(f"{THU}T02:00", calm, event="workflow_dispatch", env={"KIND": "rain"})
    return r, titles(r) == ["동탄 곧 비"] and "수동" in r["sent"][0]["tags"] and "보기 글" in r["sent"][0]["message"]


@case("43 수동 곧 비 뒤 14:15 예약", "곧 비 예약 (수동은 안 셈)")
def _():
    r = run(f"{THU}T14:15", rain16, hist=[msg(f"{THU}T14:00", "동탄 곧 비", "…", ["umbrella", "수동"])])
    return r, titles(r)[:1] == ["동탄 곧 비"]


@case("44 로그에 채널 이름 없음", "NTFY_TOPIC 값이 출력에 없음")
def _():
    r = run(f"{THU}T06:20", calm, env={"NTFY_TOPIC": "secret-topic-for-test"}, sched=24)
    return r, "secret-topic-for-test" not in r["out"] + r["err"] and r["sent"]


# ----- 지시서 3: 예약 발송 -----
@case("50 목 03:28 아무것도 안 걸림", "아침 06:30·퇴근 전 16:45·저녁 21:00 예약, 끝줄 '(03:28 예보 기준)'")
def _():
    r = run(f"{THU}T03:28", calm, sched=24)
    got = [(m["title"], m["_at"], m["sequence_id"]) for m in r["sent"]]
    want = [("동탄 오늘 날씨", kst(f"{THU}T06:30"), "wx-morning-20261217"), ("동탄 퇴근길", kst(f"{THU}T16:45"), "wx-commute-20261217"),
            ("동탄 내일 날씨", kst(f"{THU}T21:00"), "wx-evening-20261217")]
    return r, sorted(got, key=lambda x: x[1]) == want and all(m["message"].endswith("\n(03:28 예보 기준)") for m in r["sent"]) \
        and all(m["_sched"] for m in r["sent"])


def pending(when, kind, basis, day=THU):
    title = {"morning": "동탄 오늘 날씨", "evening": "동탄 내일 날씨", "commute": "동탄 퇴근길"}[kind]
    return msg(when, title, f"오늘 2° / 10°\n({basis} 예보 기준)", ["partly_sunny"], f"wx-{kind}-{day.replace('-', '')}")


three = lambda basis: [pending(f"{THU}T06:30", "morning", basis), pending(f"{THU}T16:45", "commute", basis),   # noqa: E731
                       pending(f"{THU}T21:00", "evening", basis)]


@case("51 목 03:43 (03:28 에 셋 다 걸어 둠)", "다시 안 걺, 예보 요청 0")
def _():
    r = run(f"{THU}T03:43", calm, hist=three("03:28"), sched=24)
    return r, not r["sent"] and "예보 0" in r["counts"] and "ntfy 읽기 1" in r["counts"] and \
        sum("이미 예약" in j for j in r["judge"]) == 3


@case("52 목 03:43 예약 읽기 실패", "안 보냄·안 걺, 예보 요청 0")
def _():
    r = run(f"{THU}T03:43", calm, hist="fail", sched=24)
    return r, not r["sent"] and r["rc"] == 0 and "예보 0" in r["counts"] and "ntfy 읽기 3" in r["counts"]


@case("53 목 06:07 (아침 예약이 전날 21:10 예보)", "아침만 같은 sequence_id 로 바꿔 끼움(06:30), 나머지 그대로")
def _():
    h = [pending(f"{THU}T06:30", "morning", "전날 21:10"), pending(f"{THU}T16:45", "commute", "05:10"),
         pending(f"{THU}T21:00", "evening", "05:10")]
    r = run(f"{THU}T06:07", calm, hist=h, sched=24)
    return r, [(m["title"], m["_at"], m.get("sequence_id")) for m in r["sent"]] == \
        [("동탄 오늘 날씨", kst(f"{THU}T06:30"), "wx-morning-20261217")] and r["sent"][0]["message"].endswith("(06:07 예보 기준)")


@case("54 목 06:22 창 안, 06:30 아침 예약 있음", "바로 보내지 않음(도착 10분 안이라 바꾸지도 않음)")
def _():
    r = run(f"{THU}T06:22", calm, hist=three("03:28"), sched=24)
    return r, "동탄 오늘 날씨" not in titles(r) and any("아침 요약(12-17) 이미 예약" in j for j in r["judge"])


@case("55 목 03:28, 7시 비 시작", "곧 비는 06:30 으로 당겨지나 06:30 아침 요약이 말해 안 보냄")
def _():
    r = run(f"{THU}T03:28", forecast(THU, wet(THU, [7, 8])), sched=24)
    m = first(r, "동탄 오늘 날씨")
    return r, m and m["message"].startswith("비 7~9시") and "동탄 곧 비" not in titles(r) \
        and any("요약이 이미 말함" in j for j in r["judge"])


@case("56 목 03:28, 11시 비 시작", "곧 비 10:00 도착 예약")
def _():
    r = run(f"{THU}T03:28", forecast(THU, wet(THU, [11, 12])), sched=24)
    return r, [m["_at"] for m in sched_of(r, "동탄 곧 비")] == [kst(f"{THU}T10:00")]


@case("57 목 09:10, 걸어 둔 10:00 곧 비 · 새 예보엔 비 없음", "그 예약을 지움")
def _():
    h = [msg(f"{THU}T10:00", "동탄 곧 비", "11시쯤부터 비\n(03:28 예보 기준)", ["umbrella"], "wx-ev-202612171000-rain")]
    r = run(f"{THU}T09:10", calm, hist=h, sched=24)
    return r, r["dels"] == ["wx-ev-202612171000-rain"] and "동탄 곧 비" not in titles(r)


@case("58 목 09:10, 걸어 둔 10:00 곧 비 · 새 예보엔 13시 비", "지우고 12:00 으로 다시 걺")
def _():
    h = [msg(f"{THU}T10:00", "동탄 곧 비", "11시쯤부터 비\n(03:28 예보 기준)", ["umbrella"], "wx-ev-202612171000-rain")]
    r = run(f"{THU}T09:10", forecast(THU, wet(THU, [13, 14])), hist=h, sched=24)
    return r, r["dels"] == ["wx-ev-202612171000-rain"] and [m["_at"] for m in sched_of(r, "동탄 곧 비")] == [kst(f"{THU}T12:00")]


@case("59 목 22:00, 0시 비 시작", "곧 비 안 보냄 (도착 23시 = 22:30 넘음)")
def _():
    r = run(f"{THU}T22:00", forecast(THU, wet(FRI, [0, 1])), sched=24)
    return r, "동탄 곧 비" not in titles(r)


@case("60 수동 AT=3", "3분 뒤 도착 예약 한 건, 수동 태그")
def _():
    r = run(f"{THU}T21:30", calm, event="workflow_dispatch", env={"MODE": "evening", "ALWAYS": "1", "AT": "3"})
    m = r["sent"][0] if r["sent"] else {}
    return r, len(r["sent"]) == 1 and m["_at"] == kst(f"{THU}T21:33") and "수동" in m["tags"] \
        and m["sequence_id"] == "wx-manual-20261217213000" and m["message"].endswith("(21:30 예약 · 수동)")


@case("61 목 03:28 예약 끔(NOTIFY_OFF=morning,commute,evening)", "예보·ntfy 요청 0")
def _():
    r = run(f"{THU}T03:28", calm, env={"NOTIFY_OFF": "morning,commute,evening"}, sched=24)
    return r, not r["sent"] and "예보 0" in r["counts"] and "ntfy 읽기 0" in r["counts"]


# ---------- 여러 실행 흉내 (ntfy 를 흉내 낸 Store) ----------
class Store:
    """ntfy 흉내: 보관 12시간, 예약은 도착 시각에 나감, 같은 sequence_id 로 다시 올리면 안 나간 예약을 바꿈, 지우기"""
    def __init__(self):
        self.msgs = []          # {time, title, message, tags, sid, posted}

    def view(self, now):
        keep = [m for m in self.msgs if m["time"] > now - timedelta(hours=12)]
        return [msg(m["time"].strftime("%Y-%m-%dT%H:%M"), m["title"], m["message"], m["tags"], m["sid"]) for m in keep]

    def apply(self, res, now):
        for sid in res["dels"]:
            self.msgs = [m for m in self.msgs if not (m["sid"] == sid and m["time"] > now)]
        for s in res["sent"]:
            sid = s.get("sequence_id")
            if sid:
                self.msgs = [m for m in self.msgs if not (m["sid"] == sid and m["time"] > now)]
            self.msgs.append({"time": s["_at"], "title": s["title"], "message": s["message"], "tags": s["tags"], "sid": sid,
                              "posted": now})

    def arrived(self, until):
        return sorted((m for m in self.msgs if m["time"] <= until), key=lambda m: m["time"])


def simulate(times, fc, aq=None, env=None):
    import re
    st = Store()
    st.stats = {"예보": 0, "조용한 시간 예보": 0, "보내기": 0, "예약": 0, "지우기": 0}
    for t in times:
        r = run(t.strftime("%Y-%m-%dT%H:%M"), fc, aq, hist=st.view(t), env=env, sched=24)
        if r["rc"] != 0:
            raise RuntimeError(r["err"])
        st.apply(r, t)
        c = {k: int(v) for k, v in re.findall(r"(예보|보내기|예약|지우기) (\d+)", r["counts"])}
        for k in ("예보", "보내기", "예약", "지우기"):
            st.stats[k] += c.get(k, 0)
        if not (6 * 60 + 30 <= t.hour * 60 + t.minute < 22 * 60 + 30):
            st.stats["조용한 시간 예보"] += c.get("예보", 0)
    return st


def quiet(t):
    m = t.hour * 60 + t.minute
    return m >= 23 * 60 or m < 6 * 60 + 15


def slot_of(m):
    return {"동탄 오늘 날씨": "morning", "동탄 내일 날씨": "evening", "동탄 퇴근길": "commute"}.get(m["title"])


def check_days(st, days, until):
    """요약은 날마다 아침·퇴근 전·저녁 한 번씩 제시간에, 조용한 시간 도착 0, 그때그때 알림은 종류마다 6시간에 한 번"""
    arr = st.arrived(until)
    probs = []
    for d in days:
        for k, hhmm in (("morning", "06:30"), ("commute", "16:45"), ("evening", "21:00")):
            got = [m["time"] for m in arr if slot_of(m) == k and m["time"].date() == kst(d + "T00:00").date()]
            if len(got) != 1:
                probs.append(f"{d} {k} {len(got)}번")
            elif got[0] > kst(f"{d}T{hhmm}") + timedelta(minutes=30):
                probs.append(f"{d} {k} 늦음 {got[0]:%H:%M}")
    probs += [f"조용한 시간 도착 {m['time']:%m-%d %H:%M} {m['title']}" for m in arr if quiet(m["time"])]
    from collections import defaultdict
    last = defaultdict(list)
    for m in arr:
        if slot_of(m):
            continue
        for tg in m["tags"]:
            last[tg].append(m["time"])
    for tg, ts in last.items():
        for a, b in zip(ts, ts[1:]):
            if b - a < timedelta(hours=6) and tg not in ("warning",):
                probs.append(f"{tg} 6시간 안 두 번 ({a:%H:%M}, {b:%H:%M})")
    return arr, probs


def every15(day0, days):
    t = kst(f"{day0}T00:07")
    out = []
    while t < kst(f"{day0}T00:00") + timedelta(days=days):
        out.append(t)
        t += timedelta(minutes=15)
    return out


stormy = forecast(THU, combine(wet(THU, [7, 8, 9]), wet(THU, range(15, 21)), thunder_at(THU, [16]),
                               windy(THU, range(16, 20), 11.0), wet(FRI, [11, 12])))
stormy_air = air(THU, lambda t: (45, 60) if at_(THU, range(10, 14))(t) else (15, 30))
TWO = [kst(f"{d}T{hm}") for d in (THU, FRI) for hm in ("03:28", "18:00")]


@case("70 흉내①: 하루 03:28·18:00 두 번만 도는 이틀(궂은 날)", "아침·퇴근 전·저녁 요약이 날마다 한 번씩 제시간에, 조용한 시간 도착 0")
def _():
    st = simulate(TWO, stormy, stormy_air)
    arr, probs = check_days(st, [THU, FRI], kst(f"{FRI}T23:59"))
    r = {"rc": 0, "err": "", "dels": [], "judge": [], "sent": [], "out": ""}
    r["sent"] = [{"title": m["title"], "message": m["message"], "priority": 0, "_sched": True, "_at": m["time"]} for m in arr]
    return r, not probs if not probs else (print(probs, file=sys.stderr) or False)


@case("71 흉내②: 15분마다 잘 도는 이틀(궂은 날)", "요약 중복 0, 같은 종류 6시간 안 두 번 0, 조용한 시간 도착 0")
def _():
    st = simulate(every15(THU, 2), stormy, stormy_air)
    arr, probs = check_days(st, [THU, FRI], kst(f"{FRI}T23:59"))
    r = {"rc": 0, "err": "", "dels": [], "judge": [], "out": "",
         "sent": [{"title": m["title"], "message": m["message"], "priority": 0, "_sched": True, "_at": m["time"]} for m in arr]}
    return r, not probs if not probs else (print(probs, file=sys.stderr) or False)


# ---------- ntfy 쓰기 실패: 재시도·종료 코드 (notify.py 를 불러 와 urlopen·sleep 만 바꿔 끼움, 네트워크 없음) ----------
import contextlib, importlib.util, io, urllib.error
sys.dont_write_bytecode = True                       # notify/__pycache__ 를 안 남김
_spec = importlib.util.spec_from_file_location("notify_mod", SCRIPT)
N = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(N)
FAKE_TOPIC = "fake-topic-zq81"


class _Resp:
    status = 200
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def _err(code, ntfy_code=None, text="", after=None):
    import email.message
    h = email.message.Message()
    if after is not None:
        h["Retry-After"] = str(after)
    body = json.dumps({"code": ntfy_code, "http": code, "error": text, "link": "https://ntfy.sh/docs/publish/#limitations"}) if ntfy_code else ""
    return urllib.error.HTTPError(N.NTFY + FAKE_TOPIC, code, "x", h, io.BytesIO(body.encode()))


def wrun(script, env=None, call=None, mono=None):
    """script = urlopen 이 차례로 낼 것(None = 200, 예외 = 그 예외). call 이 없으면 수동 KIND=rain(보기 글, 예보 안 받음)으로 main()
    mono(기다린 초 합) = 실행이 시작된 뒤 흐른 초(time.monotonic 을 바꿔 끼움). 없으면 진짜 시계"""
    seq, slept, calls, bodies = list(script), [], [], []
    def fake_urlopen(req, timeout=None):
        calls.append(getattr(req, "get_method", lambda: "GET")())
        data = getattr(req, "data", None)
        bodies.append(json.loads(data) if data else None)
        x = seq.pop(0) if seq else None
        if isinstance(x, BaseException):
            raise x
        return _Resp()
    old = (N.urllib.request.urlopen, N.time.sleep, dict(os.environ), N.time.monotonic)
    N.urllib.request.urlopen, N.time.sleep = fake_urlopen, slept.append
    if mono:
        N.time.monotonic = lambda: 1000.0 + mono(sum(slept))
    N.WARN.clear()
    for name in ("ERRS",):                           # 고친 뒤에만 있는 목록
        getattr(N, name, []).clear()
    N._WAITED[0] = 0
    os.environ.update({"NTFY_TOPIC": FAKE_TOPIC, "MODE": "auto", "KIND": "rain", "AT": "", "DRY_RUN": "", "NOW": f"{THU}T12:12",
                       "GITHUB_EVENT_NAME": "workflow_dispatch", **(env or {})})
    out, err, rc = io.StringIO(), io.StringIO(), 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                (call or N.main)()
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
                if isinstance(e.code, str):
                    print(e.code, file=sys.stderr)
    finally:
        N.urllib.request.urlopen, N.time.sleep, N.time.monotonic = old[0], old[1], old[3]
        os.environ.clear()
        os.environ.update(old[2])
    o, e_ = out.getvalue(), err.getvalue()
    r = {"rc": rc, "out": o, "err": e_, "dels": [], "judge": [], "sent": [], "slept": slept, "calls": calls, "bodies": bodies}
    r["show"] = (f"종료 {rc} · 시도 {len(calls)}번 · 기다림 {slept} · " +
                 " / ".join(x for x in (o + e_).splitlines() if "실패" in x or x.startswith("::warning::") or x.startswith("sent:"))[:300])
    r["clean"] = FAKE_TOPIC not in o + e_
    return r


def _w(r):
    """표에는 재시도 줄을 보이게"""
    r2 = dict(r)
    r2["rc"], r2["err"] = 0, ""
    r2["judge"] = ["[판정] " + r["show"]]
    return r2


@case("80 보내기 429 두 번 뒤 성공", "10·30초 기다려 세 번째에 보냄, exit 0, 경고 없음, 로그에 채널 이름 없음")
def _():
    r = wrun([_err(429, 42901, "limit reached: too many requests"), _err(429, 42901, "limit reached: too many requests"), None])
    return _w(r), (r["rc"] == 0 and r["slept"] == [10, 30] and len(r["calls"]) == 3 and "sent: 200" in r["out"]
                   and "::warning::" not in r["out"] and "42901 limit reached: too many requests" in r["err"] and r["clean"])


@case("81 예약 429 네 번(Retry-After 5)", "Retry-After 대로 5초씩 세 번 더, 끝내 안 되면 '::warning::' + exit 0(실패 메일 안 감)")
def _():
    r = wrun([_err(429, 42901, "limit reached: too many requests", after=5) for _ in range(4)], {"AT": "2"})
    return _w(r), (r["rc"] == 0 and r["slept"] == [5, 5, 5] and len(r["calls"]) == 4
                   and "::warning::예약 실패: HTTP 429 · 42901" in r["out"] and r["clean"])


@case("82 하루 한도 429(Retry-After 3600)", "기다리지 않고 바로 '::warning::' + exit 0 (다음 실행·다른 러너가 다시)")
def _():
    r = wrun([_err(429, 42908, "limit reached: daily message quota reached", after=3600)])
    return _w(r), (r["rc"] == 0 and r["slept"] == [] and len(r["calls"]) == 1 and "::warning::" in r["out"]
                   and "42908" in r["out"] and r["clean"])


@case("83 보내기 503 네 번", "10→30→60초 세 번 더, 끝내 '::warning::' + exit 0")
def _():
    r = wrun([_err(503) for _ in range(4)])
    return _w(r), r["rc"] == 0 and r["slept"] == [10, 30, 60] and len(r["calls"]) == 4 and "::warning::보내기 실패: HTTP 503" in r["out"]


@case("84 채널이 틀림(403 · 40301)", "다시 안 함, exit 1 (사람이 고칠 것 → 실패 메일)")
def _():
    r = wrun([_err(403, 40301, "forbidden")])
    return _w(r), r["rc"] == 1 and r["slept"] == [] and len(r["calls"]) == 1 and "::warning::" not in r["out"] and r["clean"]


@case("85 NTFY_TOPIC 비어 있음", "보내지 않고 exit 1")
def _():
    r = wrun([], {"NTFY_TOPIC": ""})
    return _w(r), r["rc"] == 1 and r["calls"] == []


@case("86 연결 실패 두 번 뒤 성공 / 예약 지우기 503 네 번", "연결 실패는 다시 해서 보냄 · 못 지운 예약은 그대로 두고 '::warning::' + exit 0")
def _():
    a = wrun([urllib.error.URLError(OSError("Network is unreachable")), urllib.error.URLError(OSError("x")), None])
    def dele():
        N.unschedule("wx-ev-202612171500-rain", "동탄 곧 비", kst(f"{THU}T15:00"), FAKE_TOPIC, False,
                     {"지우기": 0})
        for w in N.WARN:
            print(f"::warning::{w}")
    b = wrun([_err(503) for _ in range(4)], call=dele)
    r = _w(a)
    r["judge"] = ["[판정] " + a["show"] + " // " + b["show"]]
    return r, (a["rc"] == 0 and a["slept"] == [10, 30] and "sent: 200" in a["out"]
               and b["rc"] == 0 and b["slept"] == [10, 30, 60] and b["calls"] == ["DELETE"] * 4
               and "::warning::예약 지우기 실패: HTTP 503" in b["out"] and b["clean"])


@case("87 재시도 기다림 합 한도", "한 실행의 기다림이 RETRY_BUDGET(150초)를 넘을 재시도는 안 함 → 작업 제한 5분 안")
def _():
    r = wrun([_err(503) for _ in range(4)], call=lambda: (N._WAITED.__setitem__(0, 100), N.main()))
    return _w(r), r["rc"] == 0 and r["slept"] == [10, 30] and len(r["calls"]) == 3 and "기다리지 않고 그만" in r["out"]


# ---------- 검수(2026-12-19 Astra) 결함 N1~N6 ----------
def srun(now, fc, script, aq=None, hist=None, env=None, mono=None):
    """예약 실행(schedule)을 불러 와 돌림. ntfy 쓰기·읽기는 script 대로(wrun). hist='net' 이면 보관 메시지도 urlopen 으로 읽음"""
    n = len(os.listdir(TMP))
    fpath = os.path.join(TMP, f"sf{n}.json")
    json.dump(fc, open(fpath, "w", encoding="utf-8"))
    e = {"GITHUB_EVENT_NAME": "schedule", "NOW": now, "FORECAST_JSON": fpath, "AIR_JSON": "", "SCHED_AHEAD": "0", "NOTIFY_OFF": ""}
    if aq is not None:
        e["AIR_JSON"] = os.path.join(TMP, f"sa{n}.json")
        json.dump(aq, open(e["AIR_JSON"], "w", encoding="utf-8"))
    if hist == "net":
        e["NTFY_HISTORY"] = ""
    else:
        e["NTFY_HISTORY"] = os.path.join(TMP, f"sh{n}.json")
        json.dump(hist or [], open(e["NTFY_HISTORY"], "w", encoding="utf-8"))
    r = wrun(script, {**e, **(env or {})}, mono=mono)
    r["posts"] = [b for m, b in zip(r["calls"], r["bodies"]) if m == "POST"]
    return r


def _ws(*rs):
    r = _w(rs[0])
    r["judge"] = ["[판정] " + " // ".join(x["show"] for x in rs)]
    return r


def slow(then=6.0):
    """처음 시계를 볼 때(판정 시각) 0초, 그 뒤로는 then 초 + 기다린 초가 흐른 셈"""
    seen = []
    def f(waited):
        seen.append(1)
        return 0.0 if len(seen) == 1 else then + waited
    return f


DUST_PEND = msg(f"{THU}T15:00", "동탄 초미세먼지 나쁨", "16시쯤부터 초미세먼지 나쁨 (PM2.5 40) · 마스크 챙기세요\n(14:00 예보 기준)",
                ["mask"], "wx-ev-202612171500-dust")


@case("90 N1 대기질 못 받음 · 걸어 둔 15:00 먼지", "먼지를 몰라 그 예약을 그대로 둠 / 대기질이 오고 먼지가 없으면 지움")
def _():
    r = run(f"{THU}T14:10", calm, hist=[DUST_PEND])
    r2 = run(f"{THU}T14:10", calm, air(THU), hist=[DUST_PEND])
    return r, r["dels"] == [] and not r["sent"] and r2["dels"] == ["wx-ev-202612171500-dust"]


@case("91 N1 지금 시각(14시) 예보 칸이 비었음 · 걸어 둔 15:00 곧 비", "판정할 수 없어 그 예약을 그대로 둠")
def _():
    fc = forecast(THU, wet(THU, [16, 17]))
    fc["hourly"]["temperature_2m"][24 + 14] = None
    h = [msg(f"{THU}T15:00", "동탄 곧 비", "16시쯤부터 비 · 18시까지 (2mm) · 우산 챙기세요\n(14:00 예보 기준)", ["umbrella"],
             "wx-ev-202612171500-rain")]
    r = run(f"{THU}T14:10", fc, hist=h)
    return r, r["dels"] == [] and not r["sent"] and r["rc"] == 0


@case("92 N2 보관 메시지 읽기 403 / 503 세 번", "403: 다시 안 하고 '::error::' + exit 1, 채널 이름 없음 · 503: 세 번 읽고 '::warning::' + exit 0")
def _():
    a = srun(f"{THU}T06:20", calm, [_err(403, 40301, "forbidden")], hist="net")
    b = srun(f"{THU}T06:20", calm, [_err(503) for _ in range(3)], hist="net")
    return _ws(a, b), (a["rc"] == 1 and a["calls"] == ["GET"] and "::error::" in a["out"] and a["clean"]
                       and b["rc"] == 0 and b["calls"] == ["GET"] * 3 and "::warning::보관 메시지 읽기 실패" in b["out"] and b["clean"])


@case("93 N3 목 16:44:20 퇴근 전 바로 보냄 → 16:52", "16:52 에 목요일 퇴근 전 요약을 또 보내지 않음(금요일 것만 예약)")
def _():
    r1 = run(f"{THU}T16:44:20", calm, sched=24)
    r2 = run(f"{THU}T16:52", calm, hist=as_hist(r1), sched=24)
    r = dict(r2)
    r["sent"] = r1["sent"] + r2["sent"]
    return r, now_titles(r1) == ["동탄 퇴근길"] and not [m for m in r2["sent"] if m["title"] == "동탄 퇴근길"
                                                       and m["_at"].date() == kst(f"{THU}T00:00").date()]


@case("94 N4 저녁 창 끝(23:00) 경계", "22:59:55 판정 뒤 6초 걸려 23:00 넘음 → 안 보냄 · 22:59:30 503 두 번(40초 기다림) → 세 번째는 안 함")
def _():
    a = srun(f"{THU}T22:59:55", calm, [None], mono=slow(6))
    b = srun(f"{THU}T22:59:30", calm, [_err(503), _err(503), None], mono=lambda w: w)
    return _ws(a, b), a["rc"] == 0 and a["posts"] == [] and b["rc"] == 0 and len(b["posts"]) == 2


RAIN16 = forecast(THU, wet(THU, [16, 17]))      # 곧 비 15:00 도착 + 곧 비 그침 17:00 도착


@case("95 N5 14:58:50 에 15:00 예약 · 503 세 번(100초)", "네 번째는 지난 예약 시각 대신 바로 보냄(같은 sequence_id)")
def _():
    r = srun(f"{THU}T14:58:50", RAIN16, [_err(503) for _ in range(3)], mono=lambda w: w)
    p = r["posts"]
    return _w(r), (r["rc"] == 0 and len(p) == 5 and p[0].get("delay") == str(int(kst(f"{THU}T15:00").timestamp()))
                   and "delay" not in p[3] and p[3].get("sequence_id") == p[0].get("sequence_id"))


@case("95b N5 한 건이 실패해도 다음 건", "15:00 곧 비 503 네 번 → '::warning::' 뒤 17:00 그침도 걺 · 400 이면 다음 건까지 하고 exit 1")
def _():
    a = srun(f"{THU}T14:50", RAIN16, [_err(503) for _ in range(4)])
    b = srun(f"{THU}T14:50", RAIN16, [_err(400, 40001, "invalid request")])
    return _ws(a, b), (a["rc"] == 0 and len(a["posts"]) == 5 and a["posts"][4]["title"] == "동탄 곧 비 그침" and "::warning::" in a["out"]
                       and b["rc"] == 1 and len(b["posts"]) == 2 and b["posts"][1]["title"] == "동탄 곧 비 그침" and "::error::" in b["out"])


@case("96 N6 PM2.5 40(나쁨) · PM10 160(매우나쁨)", "등급을 매긴 PM10 의 이름·값: '미세먼지 매우나쁨 (PM10 160)'")
def _():
    r = run(f"{THU}T14:00", calm, air(THU, lambda t: (40, 160) if at_(THU, range(16, 22))(t) else (15, 30)))
    m = first(r, "동탄 미세먼지 매우나쁨")
    return r, (N.dust_line([{"pm25": 40, "pm10": 160}])[0] == "미세먼지 매우나쁨 (PM10 160) · 마스크 챙기세요"
               and N.dust_line([{"pm25": 80, "pm10": 160}])[0] == "초미세먼지 매우나쁨 (PM2.5 80) · 마스크 챙기세요"
               and N.dust_line([{"pm25": 40, "pm10": 90}])[0] == "초미세먼지 나쁨 (PM2.5 40) · 마스크 챙기세요"
               and m is not None and m["message"].startswith("16시쯤부터 미세먼지 매우나쁨 (PM10 160)"))


# ---------- 하루 흉내 보고 ----------
def day_report():
    plans = (("15분마다 잘 도는 날", every15(THU, 2)),
             ("03:28·18:00 두 번만 도는 날", TWO),
             ("3~9시간씩 늦는 날(전날 22:50 · 07:40·13:10·22:50 · 04:30·15:20)",
              [kst(f"{WED}T22:50"), kst(f"{THU}T07:40"), kst(f"{THU}T13:10"), kst(f"{THU}T22:50"), kst(f"{FRI}T04:30"),
               kst(f"{FRI}T15:20")]))
    for fname, fc, aq in (("맑고 평범한 날", calm, air(THU)), ("궂은 날(목: 아침 비, 10~13시 먼지, 오후 비·천둥·강풍 / 금: 11~12시 비)", stormy, stormy_air)):
        for pname, times in plans:
            st = simulate(times, fc, aq)
            arr, probs = check_days(st, [THU, FRI], kst(f"{FRI}T23:59"))
            print(f"\n### {fname} · {pname}: 실행 {len(times)}번 → 도착 {len(arr)}건 (목 {sum(m['time'].date().day == 17 for m in arr)} · "
                  f"금 {sum(m['time'].date().day == 18 for m in arr)})" + (f" · 문제: {', '.join(probs)}" if probs else " · 문제 없음"))
            print("이틀 요청 수: " + " · ".join(f"{k} {v}" for k, v in st.stats.items()) + " (조용한 시간 = 06:30~22:30 밖에 돈 실행)")
            for m in arr:
                note = "" if m["posted"] == m["time"] else f" ← {m['posted']:%m-%d %H:%M} 실행이 예약"
                print(f"- {m['time']:%m-%d %H:%M} {m['title']}: " + m["message"].replace("\n", " ⏎ ") + note)


def main():
    if "--day" in sys.argv:
        day_report()
        return
    print("| 경우 | 기대 | 실제 | 결과 |\n|---|---|---|---|")
    ok_n = 0
    for name, expect, fn in CASES:
        res, ok = fn()
        ok_n += bool(ok)
        print(f"| {name} | {expect} | {show(res).replace('|', '/')[:400]} | {'통과' if ok else '**실패**'} |")
        if not ok and "-v" in sys.argv:
            print(res["out"], res["err"], file=sys.stderr)
    print(f"\n{ok_n}/{len(CASES)} 통과")
    sys.exit(0 if ok_n == len(CASES) else 1)


if __name__ == "__main__":
    main()
