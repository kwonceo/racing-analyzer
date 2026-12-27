# -*- coding: utf-8 -*-
"""방송 화면의 오버레이 분석 요약(tools/youtube/overlay_facts.py · korea_board._live_facts) — 실제 함수를 호출한다(원칙 12).
한국에 멈춘 쌍승 역배열이 새지 않는지 · 전 말에 붙은 신호를 복병으로 내지 않는지 · 금칙어가 없는지.
사용: python tests/run_overlay_facts.py"""
import json
import os
import sys
import tempfile

os.environ["LIVE_BOARD_BASE"] = tempfile.mkdtemp(prefix="facts_")      # 실데이터를 건드리지 않는다
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "youtube"))
import korea_board as KB  # noqa: E402
import live_board as LB  # noqa: E402
import overlay_facts as OF  # noqa: E402

BAD = []


def ok(name, cond):
    print(("✅ " if cond else "🔴 ") + name)
    if not cond:
        BAD.append(name)


def dk(no, a=0, s=False, f=False):
    return {"no": no, "anomCount": a, "smartMoney": s, "forced": f}


REV = {"time": "10:21:12", "type": "쌍승역전공식", "detail": "🔄 역전감지: 복승인기 9번 유력이나 쌍승 10→9(38.3)가 9→10(44.2)보다 쌈 → 실질 1착: 10번 가능성 (약한 역배열 0.867)"}
SUB = {"detail": "↳ 9번 2착형: 5→9(41.6)가 9→5(84.9)보다 쌈 — 5번 1착 근거로 쓰지 않음 (압도적 역배열 0.49)"}
AN = {"corePicks": {"keyHorses": [9, 8, 11, 1], "rosterNos": list(range(1, 12)), "formMissing": True,
                    "raceGrade": {"signalCount": 1, "confidence": 24.5, "label": "🎯 추천 필수"},
                    "darkHorsePicks": [dk(3), dk(11, 12, True), dk(4, 2), dk(7, 11, True)],
                    "summaryBox": {"axis": 9, "trios": [{"combo": [8, 9, 11]}, {"combo": [1, 8, 9], "ins": True}],
                                   "excluded": [{"no": 6, "why": "무조건 제거"}, {"no": 8}]},
                    "displayedCombos": {"quinellas": [[8, 9]], "at": "10:21:12"}},
      "signals_detected": [REV, SUB]}

j, k = OF.facts(AN), OF.facts(AN, korea=True)
ok("유력마 3두", j["key"] == [9, 8, 11])
ok("신호 없는 복병(3번)·유력마(11번)는 복병에서 빠진다", [d["h"] for d in j["dark"]] == [7, 4, 10])
ok("2착형 줄(5번)은 역배열로 읽지 않는다", 5 not in [d["h"] for d in j["dark"]])
ok("일본은 신호 수·확신도를 낸다", j["sig"] == 1 and j["conf"] == 24)
ok("한국은 역배열·신호 수·확신도·급락 복병을 내지 않는다", k["dark"] == [] and k["sig"] is None and k["conf"] is None)
ok("삼복승 보험 표시 · 뺀 말에서 유력마 제외", k["trio"][1]["ins"] and k["out"] == [6])
ok("저장된 문구를 옮기지 않는다", not any(w in json.dumps([j, k], ensure_ascii=False) for w in KB.BANNED + LB.BANNED + ["필수"]))
ALL = json.loads(json.dumps(AN)); ALL["corePicks"]["darkHorsePicks"] = [dk(i, 20, False, True) for i in range(1, 12)]; ALL["signals_detected"] = []
ok("절반 넘는 말에 신호가 붙으면 복병 없음", OF.facts(ALL)["dark"] == [])
ok("유력마가 없으면 None", OF.facts({"corePicks": {}}) is None and OF.facts(None) is None)

row = lambda c, o, ch: {"c": c, "o": o, "ch": ch, "dr": ch <= -10}
OD = {"mine": [row([8, 9], 12.1, -12.3)], "top": [row([8, 9], 12.1, -12.3), row([5, 8], 20.1, -29.5), row([9, 11], 16.0, 31.1)],
      "move": {"h": 5, "n": 5, "of": 7}, "refMin": 6, "stale": False}
f = KB._live_facts(k, OD)
ok("많이 내린 조합 순 · 중복 없음", [d["c"] for d in f["drops"]] == [[5, 8], [8, 9]])
ok("유력마 밖에서 돈이 들어온 말 = 복병", f["dark"] == [{"h": 5, "why": "배당 하락"}] and k["dark"] == [])
ok("유력마에 들어온 돈은 복병이 아니다", KB._live_facts(k, dict(OD, move={"h": 8, "n": 5, "of": 7}))["dark"] == [])
ok("배당이 멈췄거나 전환 중이면 움직임을 내지 않는다", KB._live_facts(k, dict(OD, stale=True))["drops"] == [] == KB._live_facts(k, {"wait": True})["drops"])
ok("명단이 없으면 분석 칸도 없다", KB._picks({"corePicks": dict(AN["corePicks"], displayedCombos={})})["facts"] is None and KB._picks(AN)["facts"])

print("\n%s" % ("🔴 실패 %d" % len(BAD) if BAD else "✅ 모두 통과"))
sys.exit(1 if BAD else 0)
