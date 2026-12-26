# -*- coding: utf-8 -*-
"""[이른 잠금 · 잠긴 명단의 배당] 회귀 테스트 (2026-12-26)

실사고: 서울 1경주 발주 5분 46초 전 — T-2 잠금이 이미 걸려 있어 명단이 옛 조합으로 묶였고,
  결론 상자 배당(5+6 5.8)이 배당판(66.7)과 달랐다. app.py 의 **실제 함수**를 불러 그 상황을 재현한다.

사용: python tests/run_premature_lock.py   (실패 시 rc=1)
"""
import copy
import importlib.util
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(BASE)
sys.path.insert(0, BASE)
spec = importlib.util.spec_from_file_location("app_lock_test", os.path.join(BASE, "app.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

HITS, FAILS = [], []
m._gate_hit = lambda name, rk=None, reason=None, reach_only=False, once_key=None: HITS.append((name, reach_only))
m._t5_log = lambda *a, **k: None                 # 실데이터 로그에 쓰지 않는다
RK, DAY = "서울 1경주", time.strftime("%Y-%m-%d")

# 캡처(2026-12-26 10:29)의 배당판 값 ↔ 잠길 때 들어 있던 값
BOARD = {(2, 5): 3.7, (2, 9): 7.2, (2, 4): 8.7, (5, 6): 66.7, (5, 9): 31.2, (5, 8): 100.0, (4, 5): 38.0}
OLD = [((5, 6), 5.8), ((5, 9), 7.8), ((5, 8), 10.5), ((4, 5), 14.0)]
NOW = [((2, 5), 3.7), ((2, 9), 7.2), ((2, 4), 8.7)]


def check(name, ok, got=""):
    print("%s %s %s" % ("✅" if ok else "🔴", name, "" if ok else got))
    if not ok:
        FAILS.append(name)


def analysis(pairs, mb):
    an = {"minutesBefore": mb, "sport": "horse", "category": "korea",
          "corePicks": {"finalQuinellas": [{"combo": list(c), "odds": o} for c, o in pairs], "finalTrifectas": []}}
    an["corePicks"]["summaryBox"] = m._summary_box(RK, an)
    return an


def tick(pairs, mb, curQ):
    """_triple_analyze 끝부분과 같은 순서."""
    an = analysis(pairs, mb)
    m._release_premature_locks(RK, an, mb, False)
    m._apply_rec_hysteresis(RK, an, curQ)
    m._apply_t5_freeze(RK, an)
    an["corePicks"]["summaryBox"] = m._summary_box(RK, an)
    m._apply_t2_display_lock(RK, an, mb, False, curQ)
    return an["corePicks"]


def reset():
    for d in (m._T2_LOCK, m._T5_FROZEN, m._REC_HYST, m._KAKAO_SENT):
        d.clear()
    del HITS[:]


def odds(items):
    return {tuple(q["combo"]): q["odds"] for q in items}


old_board = {c: o for c, o in OLD}

# ① 정상 T-2 잠금: 명단은 그대로, 두 상자의 배당은 모두 지금 배당판
reset()
tick(OLD, 2, old_board)
cp = tick(NOW, 1, BOARD)
want = {c: BOARD[c] for c, _ in OLD}
check("① 잠긴 명단·순서 유지", [tuple(q["combo"]) for q in cp["finalQuinellas"]] == [c for c, _ in OLD])
check("① 추천 상자 배당 = 배당판(100배 포함)", odds(cp["finalQuinellas"]) == want, odds(cp["finalQuinellas"]))
check("① 결론 상자 배당 = 배당판", odds(cp["summaryBox"]["pairs"]) == want, odds(cp["summaryBox"]["pairs"]))

# ② 실사고: 틀린 시각(2분 전)에 잠긴 뒤 실제로는 5분 전 → 풀리고 지금 명단으로
reset()
tick(OLD, 2, old_board)
cp = tick(NOW, 5, BOARD)
check("② 틀린 잠금이 풀리고 지금 명단", odds(cp["finalQuinellas"]) == dict(NOW), odds(cp["finalQuinellas"]))
check("② 결론 상자도 지금 명단", odds(cp["summaryBox"]["pairs"]) == dict(NOW), odds(cp["summaryBox"]["pairs"]))
check("② 계수기", ("premature_lock_release", False) in HITS)

# ③ 진짜 마감 직전에는 풀지 않는다(1~3분 · 마감 뒤)
for mb, closed in ((3, False), (1, False), (0, False), (9, True), (None, False)):
    reset()
    tick(OLD, 2, old_board)
    check("③ mb=%s 마감=%s 잠금 유지" % (mb, closed), not m._release_premature_locks(RK, {}, mb, closed) and RK in m._T2_LOCK)

# ④ 카톡이 나간 경주(발주 지연)는 보낸 조합이 사라지지 않는다
reset()
tick(OLD, 2, old_board)
m._KAKAO_SENT[RK] = {"day": DAY}
cp = tick(NOW, 5, BOARD)
check("④ 카톡 발송분 유지 + 지금 조합 추가", {c for c, _ in OLD} | {c for c, _ in NOW} <= set(odds(cp["finalQuinellas"])),
      odds(cp["finalQuinellas"]))

# ⑤ 한국 발주시각 대조 — 계획보다 이른 것만 고친다
plan = time.time() + 600
m._schedule_load = lambda: {"tracks": [{"venue": "서울", "sport": "korea", "races": [{"raceNo": 1, "planEpoch": plan}]}]}
same_day = time.strftime("%Y%m%d", time.localtime(plan)) == time.strftime("%Y%m%d")
if same_day:
    f = lambda dl, rk=RK: m._korea_deadline_plan_fix(rk, dl)
    check("⑤ 8분 이른 시각 → 계획", f((plan - 480) * 1000) == plan * 1000)
    check("⑤ 두 시간 이른 시각 → 계획", f((plan - 7200) * 1000) == plan * 1000)
    check("⑤ 시각 없음 → 계획", f(None) == plan * 1000)
    check("⑤ 1분 차이는 그대로", f((plan - 60) * 1000) == (plan - 60) * 1000)
    check("⑤ 발주 지연은 그대로", f((plan + 600) * 1000) == (plan + 600) * 1000)
    check("⑤ 일본 경주는 무관", f(None, "오비히로 1경주") is None)
    check("⑤ 계획표에 없는 경주는 그대로", f(123456.0, "서울 9경주") == 123456.0)

print("실패 %d" % len(FAILS))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
