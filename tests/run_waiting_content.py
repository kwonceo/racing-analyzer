# -*- coding: utf-8 -*-
"""방송 대기 칸 읽을거리(tools/youtube/waiting_content.py) — 실제 함수를 호출해 본다(원칙 12).
값이 없으면 그 줄이 빠지는지 · 추천/축이 새지 않는지 · 금칙어가 없는지 · 어제 출전표를 쓰지 않는지.
사용: python tests/run_waiting_content.py"""
import copy
import json
import os
import re
import sys
import tempfile
import time

os.environ["LIVE_BOARD_BASE"] = tempfile.mkdtemp(prefix="wait_")      # 실데이터를 건드리지 않는다
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "youtube"))
import live_board as LB  # noqa: E402
import waiting_content as WC  # noqa: E402

BAD = []


def ok(name, cond):
    print(("✅ " if cond else "🔴 ") + name)
    if not cond:
        BAD.append(name)


def names(page):
    return [r[0] for r in page["rows"]] if page else []


ST = ["선행형", "추격형", "선행형", "추격형", "평지형"]
HORSE = {"source": "keiba_nar", "distance": 1600, "keyHorses": [5], "horses": [
    {"no": i + 1, "styleType": ST[i], "pastPlacings": p, "last3fList": [38.0 + i, 38.2 + i, 38.4 + i],
     "pastDistances": [1400, 1600, 1400] if i else [850, 1000, 1000]}
    for i, p in enumerate([[2, 1, 3, 3, 5], [7, 4, 8, 6, 9], [1, 5, 4, 6, 4], [9, 9, 9, 9, 9], [5, 6, 4, 8, 7]])]}
CYCLE = {"source": "keirin", "lineGroups": [[1, 5], [3, 2], [4]], "horses": [
    {"no": i + 1, "declaredStyle": s, "competScore": 90.0 + i, "rentai": 20 + i, "classGrade": "A1"} for i, s in enumerate("逃追捲両追")]}
RES = [{"venue": "미즈사와", "no": 2, "order": [2, 4, 5], "resPay": 17.4, "hit": False, "hasPicks": True, "src": "member"},
       {"venue": "미즈사와", "no": 1, "order": [5, 2, 9], "resPay": None, "hit": True, "hasPicks": True, "src": "judge"}]

W, W5 = {"1": 2.0, "2": 9.0, "3": 3.0}, {"1": 2.0, "2": 14.0, "3": 3.0}
h = WC.comment("미즈사와 5R", HORSE, {"1+3": 3.4, "2+4": 80.0, "4+5": 90.0})
R = {r["no"]: r for r in h["rows"]}
ok("경마 예상평 — 전개는 앞자리 번호를 그대로", "1·3번" in h["lead"] and h["sub"] == "미즈사와 5R · 1600m")
ok("배당 줄은 가장 낮은 복승", "1-3번" in h["lines"][0][1] and "3.4배" in h["lines"][0][1])
ok("단승이 크게 내린 말을 적는다", "2번 단승 14.0 → 9.0배" in WC._odds_line({"1+3": 3.4}, W, W5) and "단승" not in WC._odds_line({"1+3": 3.4}, W, W))
ok("강점·조심할 점은 그 말의 기록에서", "막판 스피드 1위" in R[1]["good"] and R[4]["good"].startswith("최근 9-9-9") and "직전 7착" not in R[2]["bad"])
D = copy.deepcopy(HORSE)
D["trackCond"] = "不良"
D["horses"][0].update(debaPastPlacings=[2, 1, 3], debaPastDistances=[1600, 1600, 1400], debaPastTrackConds=["重", "良", "不良"], debaPastPops=[5, 4, 6],
                      debaPastDates=["26.09.01"], jockeyDistRate=43.3)
g, b = WC._notes(1, D["horses"][0], D, {}, True, WC.datetime.date(2026, 12, 27))
g = [t for _w, t in g]
ok("거리·젖은 주로·기수·인기 문구", {"이 거리 2번 중 2번 2착 안", "젖은 주로 2번 모두 3착 안", "기수 3착 안 43%", "인기보다 잘 뛴 경주 3번"} <= set(g))
ok("앞자리 경쟁·오랜만의 출전", b == ["앞자리 경쟁이 심함", "117일 만의 출전"])
D["horses"][0]["debaPastTrackConds"] = ["重"]
ok("길이가 다른 기록끼리는 견주지 않는다", not any("젖은" in t for _w, t in WC._notes(1, D["horses"][0], D, {}, False, WC.datetime.date(2026, 12, 27))[0]))
f = WC.comment("a", HORSE, facts={"key": [4], "dark": [{"h": 2}]})
ok("배당표가 켜진 뒤에는 유력 → 복병 순", [(r["no"], r["tag"]) for r in f["rows"][:2]] == [(4, "유력"), (2, "복병")])
ok("배당에서 빠진 말(취소)은 뺀다", 5 not in [r["no"] for r in WC.comment("a", HORSE, {"1+2": 3.0, "3+4": 9.0})["rows"]])
c = WC.preview("오가키 1R", CYCLE)
ok("경륜 예상문", names(c) == ["전개", "라인", "득점", "연대율"] and "1-5 / 3-2" in c["rows"][1][1])

# 출전한 말은 빠짐없이(2026-12-27 대표 「9번에 대한 설명이 빠졌다」)
for size in (5, 6, 7, 10, 12, 16):
    big = {"distance": 1600, "horses": [dict(HORSE["horses"][i % 5], no=i + 1) if i < 5 else {"no": i + 1, "recentPlacings": [4, 5]} for i in range(size)]}
    a, b = WC.split_rows(WC.comment("a", big)["rows"])
    ok("%d두 — 모든 말에 한 줄 이상" % size, sorted(r["no"] for r in a + b) == list(range(1, size + 1)) and all(r["good"] for r in a + b))
big["horses"][15] = {"no": 16}
ok("기록이 없는 말은 없다고 적는다", {r["no"]: r["good"] for r in WC.comment("a", big)["rows"]}[16] == "지난 성적 자료 없음")
ok("주목 조합에 든 말도 앞에 적는다", [(r["no"], r["tag"]) for r in WC.comment("a", HORSE, facts={"key": [4], "rec": [4, 5], "dark": []})["rows"][:2]] == [(4, "유력"), (5, "주목")])

# 복기 — 추천에 없던 말·설명에서 빠진 말을 그대로 적는다
v = WC.recap("미즈사와 5R", [9, 6, 8], {6: "가", 8: "나"}, {2, 4, 6, 8}, {"9": 9.5}, {"9": 15.3}, {9: 4})
ok("복기 — 추천에 없던 말·빠진 설명", v["lead"] == "9번은 주목하지 않은 말" and [r["in"] for r in v["rows"]] == [False, True, True]
   and v["rows"][0]["miss"] and v["rows"][0]["said"] == "발주 전 설명에서 빠졌습니다" and v["rows"][0]["odds"] == "단승 5분 전 15.3배 → 마감 9.5배 · 인기 4위")
v = WC.recap("a", [9, 6, 8], None, None)
ok("복기 — 기록이 없으면 없다고", v["lead"] is None and v["rows"][0]["in"] is None and "기록이 없습니다" in v["rows"][0]["said"])
ok("복기 — 3착까지 없으면 만들지 않는다", WC.recap("a", [9, 6, None], {}, set()) is None)

x = copy.deepcopy(HORSE)
for y in x["horses"]:
    y.pop("styleType"), y.pop("last3fList")
z = WC.comment("a", x)
ok("값이 없으면 그 조각이 빠진다", z["lead"] is None and z["lines"] == [] and "막판" not in json.dumps(z, ensure_ascii=False))
ok("빈 출전표·두 마리는 None", WC.comment("a", None) is None and WC.field_table("h", "a", {"horses": HORSE["horses"][:2]}) is None)
ok("성적이 하나도 없으면 출전표도 뺀다", WC.field_table("h", "a", {"horses": [{"no": i} for i in range(1, 6)]}) is None)

r = WC.results("h", RES)
ok("빗나감도 표시 · 배당 전이면 집계 중", r["rows"][0]["v"] == "조합 빗나감" and r["rows"][1]["pay"] == "배당 집계 중")
ok("회원에게 안 보낸 경주는 적중으로 적지 않는다", r["rows"][1]["hit"] is None and r["rows"][1]["v"] == "" and "적중 0" in r["sub"])

# 추천한 말의 착순 — 실제 파일(카톡·배당 틱)을 만들어 live_board 함수로 읽는다
Y, POST = "2026_12_26", 1798250000.0
for q in (LB.KAKAO_DIR, LB.ODDS_DIR):
    os.makedirs(q)
KK = lambda rk, dt, cs: {"raceKey": rk, "phase": "T-5", "sentEpoch": POST + dt, "kakaoOk": True, "sentQuinellas": cs}
json.dump([KK("미즈사와 2경주", -300, [[4, 8], [1, 4]]), KK("미즈사와 3경주", 60, [[2, 4]])], open(os.path.join(LB.KAKAO_DIR, "20261226.json"), "w"))
json.dump({"deadline_epoch": POST, "snapshots": [
    {"src": "oddspark", "t": POST - 60, "quinella": {"1+2": 3.0, "1+4": 9.0, "2+4": 20.0}, "win": {"4": 23.4, "2": 1.8}},
    {"src": "private", "t": POST - 5, "quinella": {"1+4": 2.0}, "win": {"4": 99.9}},
    {"src": "oddspark", "t": POST + 90, "quinella": {"1+4": 2.0}, "win": {"4": 15.0}}]}, open(os.path.join(LB.ODDS_DIR, Y + "_미즈사와_2경주.json"), "w"))
E = {"rk": "미즈사와 2경주", "order": [4, 2, 5], "src": "member"}
pk = LB._pick_horses(E, POST, Y)
ok("추천한 말만 · 착순 · 발주 전 공식 단승(사설·발주 뒤 값 제외)", pk == {"n": 3, "in": [{"no": 4, "pos": 1, "win": 23.4, "pop": 3}]})
ok("발주 뒤에 나간 추천은 세지 않는다", LB._pick_horses({"rk": "미즈사와 3경주", "order": [2, 4, 1]}, POST, Y) is None)
r = WC.results("h", [dict(RES[0], pk=pk), dict(RES[0], pk={"n": 4, "in": []})])
ok("조합이 빗나가도 추천한 말의 착순을 적고 빗나감은 그대로", r["rows"][0]["hit"] is False and r["rows"][0]["v"] == "조합 빗나감"
   and r["rows"][0]["in"] == [{"t": "4번 1착", "first": True, "high": True, "o": "단승 23.4배"}])
ok("말 성과는 적중 수에 섞지 않는다", r["sub"].endswith("조합 적중 0 · 주목한 말이 1착 1"))
ok("모두 밖이면 밖이라고 적는다", r["rows"][1]["line"] == "주목 4두 모두 3착 밖")
rc = WC.results("c", [dict(RES[0], pk={"n": 3, "in": [{"no": 2, "pos": 1, "win": None, "pop": 5}]})])
ok("경륜은 단승이 없어 인기 순위로", rc["rows"][0]["in"][0]["o"] == "인기 5위" and "단승" not in rc["foot"])

P = [p for k, rec in (("h", HORSE), ("c", CYCLE)) for p in WC.pages(k, "미즈사와 5R", rec, {"1+3": 3.4}, RES, hl=True)] + WC.pages("c")
txt = json.dumps(P, ensure_ascii=False)
ok("방송 금칙어 없음", LB._scrub(copy.deepcopy(P)) == P)
ok("축·추천 조합이 새지 않는다", not re.search(r"축|유력|keyHorses", txt))
ok("보는 법 설명은 없앴다", WC.pages("c") == [] and "보세요" not in txt)

now = time.time()
json.dump({"미즈사와 5경주": dict(HORSE, t=now), "미즈사와 6경주": dict(HORSE, t=now - 86400 * 1.01), "오가키 1경주": dict(CYCLE, t=now)},
          open(LB.STARTERS_FILE, "w", encoding="utf-8"), ensure_ascii=False)
ok("오늘 출전표만 쓴다", bool(LB._starters("미즈사와 5경주", "h")) and LB._starters("미즈사와 6경주", "h") is None)
ok("종목이 다른 출전표는 버린다", LB._starters("오가키 1경주", "h") is None and bool(LB._starters("오가키 1경주", "c")))
ok("경마가 경륜 칸을 쓰지 않는다(기본값)", LB.SOLO_H is False)
os.makedirs(os.path.dirname(LB.SCHED_FILE), exist_ok=True)

# 화면 하나 = 종목 하나(2026-12-27 대표) — 실제 state() 로 본다
json.dump({"ymd": time.strftime("%Y%m%d"), "tracks": [
    {"venue": "미즈사와", "sport": "horse", "category": "japan_local", "races": [{"raceNo": 5, "postTime": "", "postEpoch": now + 1500}]},
    {"venue": "오가키", "sport": "cycle", "races": [{"raceNo": 1, "postTime": "", "postEpoch": now + 1500}]}]}, open(LB.SCHED_FILE, "w", encoding="utf-8"))
sh, sc, sb = LB.state({"kind": ["h"]}), LB.state({"kind": ["c"]}), LB.state({})
ok("지방경마 화면에는 경륜이 없다", sh["c"] is None and sh["h"]["rk"].startswith("미즈사와") and "오가키" not in json.dumps(sh, ensure_ascii=False) and all(v["kind"] == "h" for v in sh["venues"]))
ok("경륜 화면에는 지방경마가 없다", sc["h"] is None and sc["c"]["rk"].startswith("오가키") and "미즈사와" not in json.dumps(sc, ensure_ascii=False))
V = {"rk": "미즈사와 5경주", "venue": "미즈사와", "no": 5, "post": now + 1500, "picks": {"facts": {"key": [4, 2], "dark": []}}}
tags = lambda v: [r["no"] for r in LB._comment(v, now)["rows"] if r["tag"]]
ok("추천이 이미 있어도 10분 전까지는 숨긴다", tags(V) == [] and tags(dict(V, post=now + 500)) == [4, 2])
ok("종목을 안 정하면 둘 다(캡처·감시용)", bool(sb["c"] and sb["h"]))
ok("옆 칸은 그 경주의 예상평", sh["side"]["no"] == 5 and sh["cW"][0]["type"] == "yp" and sc["side"]["no"] == 1 and sc["hW"][0]["title"] == "예상평")
ok("발주 10분 전까지는 유력·복병 표시를 넣지 않는다", not any(r["tag"] for p in sh["cW"] for r in p["rows"]))

# 발주 전에 띄운 글만 남긴다 · 발주 뒤 고쳐 쓰기 금지 · 실제 _recap 으로 본다
TD, RK = LB._today(), "미즈사와 5경주"
row = lambda n, g, b="": {"no": n, "good": g, "bad": b}
ok("옆 칸에 띄운 글을 파일로 남긴다", RK in json.load(open(os.path.join(LB.SAID_DIR, TD + ".json"), encoding="utf-8")))
LB._said_save({"rk": RK, "post": now + 60}, [row(6, "가", "다")], [row(8, "나 · 라")], TD, now)
LB._said_save({"rk": RK, "post": now + 60}, [row(9, "결과를 보고 쓴 글")], [], TD, now + 61)
LB._SAID["day"] = None                                    # 다시 켠 것처럼 파일에서 읽는다
ok("발주 뒤에는 고치지 않는다 · 짧은 줄은 나온 만큼만", LB._said(TD)[RK]["rows"] == {"6": "가 · 다", "8": "나"})
os.makedirs(LB.RES_DIR, exist_ok=True)
json.dump({"result": {"1st": 9, "2nd": 6, "3rd": 8}, "payouts": {}}, open(os.path.join(LB.RES_DIR, "%s_%s.json" % (TD, RK.replace(" ", "_"))), "w"))
K5 = lambda dt, cs: {"raceKey": RK, "phase": "T-5", "sentEpoch": now - 600 + dt, "kakaoOk": True, "sentQuinellas": cs}
json.dump([K5(-300, [[6, 8]]), K5(60, [[6, 9]])], open(os.path.join(LB.KAKAO_DIR, TD.replace("_", "") + ".json"), "w"))
C = [{"kind": "h", "raceKey": RK, "postEpoch": now - 600}]
rv = LB._recap(C, "h", TD, time.time())
ok("복기 — 발주 뒤 추천은 추천으로 치지 않는다", [r["in"] for r in rv["rows"]] == [False, True, True] and rv["rows"][0]["miss"] and rv["rows"][2]["said"] == "나")
ok("복기는 30분 뒤 사라진다", LB._recap(C, "h", TD, time.time() + LB.RECAP_SEC + 5) is None)


def cycle_none(**kw):
    json.dump(dict({"ymd": time.strftime("%Y%m%d"), "tracks": []}, **kw), open(LB.SCHED_FILE, "w", encoding="utf-8"))
    return LB.state({})["cycleNone"]


ok("서버가 확인한 날만 경륜 없음", cycle_none(cycleNone=True) is True)
ok("일정을 못 받은 날은 경륜 없음이 아니다", cycle_none(cycleNone=False) is False and cycle_none() is False)
ok("어제 일정 파일로는 경륜 없음을 말하지 않는다", cycle_none(cycleNone=True, ymd="20200101") is False)

# app.py 의 _keirinjp_schedule 원문을 그대로 꺼내 돌린다(app.py 전체를 불러오면 서버 작업이 함께 뜬다)
_src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py"), encoding="utf-8").read()
_fn = re.search(r"^def _keirinjp_schedule\(.*?(?=^\S)", _src, re.S | re.M).group(0)


def no_race(reply):
    def fake(_q):
        if isinstance(reply, Exception):
            raise reply
        return reply
    g = {"_keirinjp_json": fake, "_KEIRINJP_NO_RACE": {"20261226": True}, "_KEIRINJP_SCHED_CACHE": {}}
    exec(_fn, g)
    g["_keirinjp_schedule"]("20261226")
    return bool(g["_KEIRINJP_NO_RACE"].get("20261226"))


ok("정상 응답의 빈 목록 = 개최 없음", no_race({"RaceList": []}) is True)
ok("점검·차단·다른 날짜 목록 = 모름", not any(map(no_race, [ValueError("점검"), {}, None, {"RaceList": None}, {"RaceList": [{"kaisaiDate": "20261225"}]}])))

# 아침 선수집 — 어제 같은 이름 경주의 전적을 「이미 받음」으로 보지 않는다(app.py 원문을 그대로 돌린다)
_pre = re.search(r"^def _nar_preload_once\(.*?(?=^\S)", _src, re.S | re.M).group(0)
_day = re.search(r"^def _form_is_today\(.*?(?=^\S)", _src, re.S | re.M).group(0)


def preload(t, waits=("ok",)):
    import types
    got, w, db = [], list(waits), {"미즈사와 1경주": {"horses": [1], "t": t}}
    ng = types.ModuleType("nar_guard")
    ng.wait_allow = lambda *a, **k: (lambda x: (x == "ok", x))(w.pop(0) if len(w) > 1 else w[0])
    ng.record = lambda **k: None
    sys.modules["nar_guard"] = ng
    tm = types.SimpleNamespace(time=time.time, strftime=time.strftime, localtime=time.localtime, sleep=lambda n: None)
    g = {"time": tm, "print": lambda *a: None, "FORM_DAY_GUARD": True, "_nar_preload_venues": lambda: {"11": "미즈사와"},
         "_nar_race_list": lambda c, y: [{"raceNo": 1}], "_multi_key": lambda v, n: "%s %d경주" % (v, n), "_starters_load": lambda: db,
         "_nar_autocollect_form": lambda rk, c, y, n: (got.append(rk), db.update({rk: {"horses": [1], "t": time.time()}}))}
    exec(_day + _pre, g)
    try:
        st = g["_nar_preload_once"]("20261227")
    finally:
        sys.modules.pop("nar_guard")
    return got, st


ok("어제 전적이면 다시 받는다", preload(time.time() - 86400 * 1.01)[0] == ["미즈사와 1경주"])
ok("오늘 전적이면 다시 받지 않는다", preload(time.time())[0] == [])
ok("분당 상한이면 쉬었다 잇는다", preload(1.0, ("ok", "분당 상한 30 도달", "ok"))[0] == ["미즈사와 1경주"])
ok("일일 상한이면 멈춘다", preload(1.0, ("ok", "일일 상한 800 도달"))[1]["blocked"] == 1)

print("\n%s · 실패 %d" % ("통과" if not BAD else "🔴 실패", len(BAD)))
sys.exit(1 if BAD else 0)
