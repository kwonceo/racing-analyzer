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

h = WC.preview("h", "미즈사와 5R", HORSE, {"1+3": 3.4, "2+4": 80.0})
ok("경마 예상문 여섯 줄", names(h) == ["전개", "요즘 성적", "막판 힘", "오름세", "살필 점", "현재 배당"])
ok("전개는 선행 번호를 그대로", "1·3번" in h["rows"][0][1])
ok("현재 배당은 가장 낮은 복승", "1-3번 3.4배" in h["rows"][-1][1])
c = WC.preview("c", "오가키 1R", CYCLE)
ok("경륜 예상문", names(c) == ["전개", "라인", "득점", "연대율"] and "1-5 / 3-2" in c["rows"][1][1])

x = copy.deepcopy(HORSE)
for y in x["horses"]:
    y.pop("styleType"), y.pop("last3fList")
ok("값이 없으면 그 줄이 빠진다", names(WC.preview("h", "a", x)) == ["요즘 성적", "오름세", "살필 점"])
ok("빈 출전표·두 마리는 None", WC.preview("h", "a", None) is None and WC.field_table("h", "a", {"horses": HORSE["horses"][:2]}) is None)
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
ok("말 성과는 적중 수에 섞지 않는다", r["sub"].endswith("조합 적중 0 · 추천한 말이 1착 1"))
ok("모두 밖이면 밖이라고 적는다", r["rows"][1]["line"] == "추천 4두 모두 3착 밖")
rc = WC.results("c", [dict(RES[0], pk={"n": 3, "in": [{"no": 2, "pos": 1, "win": None, "pop": 5}]})])
ok("경륜은 단승이 없어 인기 순위로", rc["rows"][0]["in"][0]["o"] == "인기 5위" and "단승" not in rc["foot"])

P = [p for k, rec in (("h", HORSE), ("c", CYCLE)) for p in WC.pages(k, "미즈사와 5R", rec, {"1+3": 3.4}, RES, hl=True)] + WC.pages("c")
txt = json.dumps(P, ensure_ascii=False)
ok("방송 금칙어 없음", LB._scrub(copy.deepcopy(P)) == P)
ok("축·추천 조합이 새지 않는다", not re.search(r"축|유력|keyHorses", txt))
ok("일정이 없어도 보는 법은 나온다", [p["title"] for p in WC.pages("c")] == ["경륜 이렇게 보세요"])

now = time.time()
json.dump({"미즈사와 5경주": dict(HORSE, t=now), "미즈사와 6경주": dict(HORSE, t=now - 86400 * 1.01), "오가키 1경주": dict(CYCLE, t=now)},
          open(LB.STARTERS_FILE, "w", encoding="utf-8"), ensure_ascii=False)
ok("오늘 출전표만 쓴다", bool(LB._starters("미즈사와 5경주", "h")) and LB._starters("미즈사와 6경주", "h") is None)
ok("종목이 다른 출전표는 버린다", LB._starters("오가키 1경주", "h") is None and bool(LB._starters("오가키 1경주", "c")))
ok("경마가 경륜 칸을 쓰지 않는다(기본값)", LB.SOLO_H is False)
os.makedirs(os.path.dirname(LB.SCHED_FILE), exist_ok=True)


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

print("\n%s · 실패 %d" % ("통과" if not BAD else "🔴 실패", len(BAD)))
sys.exit(1 if BAD else 0)
