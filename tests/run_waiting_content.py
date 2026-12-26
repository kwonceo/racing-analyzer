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
ok("빗나감도 표시 · 배당 전이면 집계 중", r["rows"][0][3] == "빗나감" and r["rows"][1][2] == "집계 중")
ok("회원에게 안 보낸 경주는 적중으로 적지 않는다", r["rows"][1][3] == "-" and not r["mark"])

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
