# -*- coding: utf-8 -*-
"""[취소 의심 경주 카톡 보류 · 방송 표시] 회귀 테스트 (2026-12-27)

실사고: 카나자와 1~3경주가 눈으로 취소됐는데 배당판의 멈춘 숫자로 만든 추천이 회원 카톡으로 세 번 나갔고,
  2경주는 7/22 「사세보 2경주」 결과(4-2-5)가 붙어 「복승 적중」으로 채점됐다. app.py·live_board.py 의 실제 함수를 부른다.

사용: python tests/run_cancel_hold.py   (실패 시 rc=1)
"""
import importlib.util
import json
import os
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="cancel_")
os.environ["LIVE_BOARD_BASE"] = TMP
os.chdir(BASE)
sys.path[:0] = [BASE, os.path.join(BASE, "tools", "youtube")]
spec = importlib.util.spec_from_file_location("app_cancel_test", os.path.join(BASE, "app.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
import live_board as LB  # noqa: E402

HITS, FAILS, DOC = [], [], {}
m._gate_hit = lambda name, rk=None, reason=None, reach_only=False, once_key=None: HITS.append((name, reach_only))
m.KAKAO_QUEUE_FILE = os.path.join(TMP, "queue.jsonl")
m._hist_read_any = lambda p: DOC
NOW, DAY, RK = time.time(), time.strftime("%Y-%m-%d"), "카나자와 2경주"
Q = {"1+2": 3.1, "1+3": 8.4, "2+3": 12.0}


def check(name, cond, got=""):
    print("%s %s %s" % ("✅" if cond else "🔴", name, "" if cond else got))
    if not cond:
        FAILS.append(name)


def ticks(src="private", n=20, step=20, move=False, end=10):
    return [{"t": NOW - end - i * step, "src": src, "quinella": dict(Q, **({"1+2": 3.1 + i * 0.1} if move else {}))}
            for i in range(n)][::-1]


def hold(snaps, rk=RK, phase="T-5"):
    DOC.clear()
    DOC["snapshots"] = snaps
    m._CANCEL_HOLD.clear()
    return m._cancel_hold(rk, phase)


# ① 카톡 보류
check("취소된 경주(공식 0틱 · 배당판 멈춤)는 보류", hold(ticks()) and m._CANCEL_HOLD.get(RK) == DAY)
check("보류하면 계수기와 기록이 남는다", ("cancel_hold", False) in HITS and "취소 의심" in open(m.KAKAO_QUEUE_FILE, encoding="utf-8").read())
check("공식 배당이 한 번이라도 왔으면 보낸다", not hold(ticks() + ticks("oddspark", 1)))
check("공식이 없어도 배당판이 움직이면 보낸다", not hold(ticks(move=True)))
check("배당판이 끊긴 것만으로는 막지 않는다", not hold(ticks(end=400)))
check("멈춘 지 4분이 안 되면 막지 않는다", not hold(ticks(n=11)))
check("기록이 없으면 막지 않는다", not hold([]) and not hold(None))
# ①-2 한국 경주(2027-01-01 카톡 재개) — 배당이 없거나 멈추면 보류, 들어오면 그때 보낸다
KR = "서울 2경주"
check("한국: 배당이 정상이면 보낸다", not hold(ticks(move=True), rk=KR))
check("한국: 4~5분 안 변한 것은 보낸다(정상 경주 최장 285초)", not hold(ticks(n=15), rk=KR))
check("한국: 6분 넘게 그대로면 보류", hold(ticks(), rk=KR) and m._CANCEL_HOLD.get(KR) == DAY)
check("한국: 배당이 끊겼으면 보류", hold(ticks(move=True, end=400), rk=KR))
check("한국: 오늘 배당이 한 번도 없으면 보류(지난주 같은 이름 경주 배당 차단)", hold([], rk=KR))
check("한국: 그대로면 풀지 않고, 새 배당이 오면 푼다", not m._cancel_release(KR, 200)
      and (DOC.update(snapshots=ticks(move=True)) or m._cancel_release(KR, 200)))
m.KOREA_STALE_HOLD_ENABLED = False
check("한국: 스위치를 끄면 그대로 보낸다", not hold(ticks(), rk=KR))
m.KOREA_STALE_HOLD_ENABLED = True
# 실제 발송 틱 — 5분 전에 저장소에도 없던 경주가 3분 전에 들어오면 한 번만 나간다
SENT = []
_keep = (m._triple_analyze, m._analysis_log_save, m._timeline_snap_save, m._kakao_notify_race, m._late_drop_alert)
m._triple_analyze = lambda rk, d: {"corePicks": {}}
m._analysis_log_save = lambda *a, **k: None
m._timeline_snap_save = lambda *a: {"x": 1}
m._kakao_notify_race = lambda rk, phase, an, snap: SENT.append((rk, phase))
m._late_drop_alert = lambda *a: None
m._KAKAO_SENT.pop(KR, None)
m._timeline_saved.clear()
hold([], rk="대구 1경주")
R = lambda left: [(NOW + left, "서울", 2, KR)]
m._timeline_snap_tick(R(300), NOW, {})
check("한국: 5분 전 배당이 없으면 나가지 않는다", SENT == [] and m._CANCEL_HOLD.get(KR) == DAY)
DOC["snapshots"] = ticks(move=True)
for _left in (200, 170, 140):
    m._timeline_snap_tick(R(_left), NOW, {KR: {}})
check("한국: 늦게 배당이 들어오면 한 번만 나간다", SENT == [(KR, "T-5")] and m._t5_min(KR) == 3, SENT)
m._triple_analyze, m._analysis_log_save, m._timeline_snap_save, m._kakao_notify_race, m._late_drop_alert = _keep
# 마사회가 응답하지 않아도 오늘 받아 둔 계획은 지워지지 않는다(2027-01-02)
m.KRA_PLAN_FILE = os.path.join(TMP, "plan.json")
_ymd = time.strftime("%Y%m%d")
_api, _it = m._kra_api_get, lambda no: [{"rcDate": _ymd, "rcNo": no, "schStTime": 1035}]
m._KRA_PLAN_CACHE.clear()
m._kra_api_get = lambda path, q, num_rows=50: (_it(1) if q["meet"] == m.KRA_MEET_FOR_SCHED[0][0] else [], None)
_r1 = m._kra_race_plan(_ymd)
CALLS = []
m._kra_api_get = lambda path, q, num_rows=50: (CALLS.append(1) and None, "timed out")
check("한국: 계획표 받기가 실패해도 받아 둔 경주를 쓴다", len(_r1) == 1 and m._kra_race_plan(_ymd, force=True) == _r1
      and len(CALLS) == 1 and ("kra_race_plan_keep", False) in HITS, (_r1, CALLS))
check("한국: 실패 뒤에도 잠시 다시 묻지 않는다", m._kra_race_plan(_ymd) == _r1 and len(CALLS) == 1)
m._KRA_PLAN_CACHE.clear()
check("한국: 재시작해도 파일에서 오늘 계획을 읽는다", m._kra_race_plan(_ymd) == _r1 and len(CALLS) == 1)
m._KRA_PLAN_CACHE.clear()
check("한국: 다른 날짜 계획은 쓰지 않는다", m._kra_race_plan("20990101") == [])
m._kra_api_get = _api
# 경주계획표만 있어도 대상이 잡힌다
m._kra_race_plan = lambda ymd, force=False: [("서울", 2, "23:59", "1")]
check("한국: 아침 PDF 가 없어도 계획표로 대상이 잡힌다", KR in [t[3] for t in m._korea_kakao_targets(NOW)])
m.KRA_PLAN_KAKAO = False
check("한국: KRA_PLAN_KAKAO 를 끄면 대상이 없다", m._korea_kakao_targets(NOW) == [])
m.KRA_PLAN_KAKAO = True
m.CANCEL_HOLD_ENABLED = False
check("스위치를 끄면 종전대로 보낸다", not hold(ticks()))
m.CANCEL_HOLD_ENABLED = True
_s = m._CANCEL.suspect
m._CANCEL.suspect = lambda *a: 1 / 0
check("판정이 고장 나면 막지 않고 센다", not hold(ticks()) and ("cancel_hold_err", False) in HITS)
m._CANCEL.suspect = _s

# ② 보류 해제 — 공식 배당이 뒤늦게 오면 그때 보낸다
hold(ticks())
check("의심이 그대로면 풀지 않는다", not m._cancel_release(RK, 200))
DOC["snapshots"] = ticks() + ticks("oddspark", 1)
check("발주 90초 안이면 보내지 않는다", not m._cancel_release(RK, 60))
check("공식 배당이 오면 풀고 실제 남은 분으로 보낸다", m._cancel_release(RK, 200) and m._t5_min(RK) == 3 and m._t5_min("미즈사와 2경주") == 5)
check("한 번 풀면 두 번 보내지 않는다", not m._cancel_release(RK, 190))
m._CANCEL_LATE_MIN[RK] = ("2000-01-01", 3)
check("다음 날 같은 이름 경주 제목에 남지 않는다", m._t5_min(RK) == 5)

# ③ 급락 알림 · 실제 틱에서 발송이 막히는지
sent = []
m._late_drop_ctx = lambda rk: sent.append(rk)
m.LATE_DROP_ALERT_ENABLED = True
hold(ticks())
m._late_drop_alert(RK, None, {})
check("보류한 경주는 급락 알림도 안 나간다", sent == [])
SRC = open(os.path.join(BASE, "app.py"), encoding="utf-8").read()
check("발송 직전에 보류 판정을 거친다", "elif not _cancel_hold(rk, phase):\n                            _kakao_notify_race(rk, phase, an, snap)" in SRC.replace("\r\n", "\n"))

# ④ 결과 채점 — 다른 경기장·지난 결과를 붙이지 않는다
OLD = {"t": NOW - 150 * 86400, "top3": [4, 2, 5]}
STORE = {"사세보 2경주": OLD}
m._results_load = lambda: STORE
check("번호만 같은 다른 경기장 결과를 안 쓴다", m._snapshot_result_for(RK, today_only=True) is None)
check("(대조) 종전 매칭은 그 결과를 가져왔다", (m._snapshot_result_for(RK) or {}).get("top3") == [4, 2, 5])
STORE["사세보 2경주"] = dict(OLD, t=NOW)
check("오늘 것이라도 다른 경기장이면 안 쓴다", m._snapshot_result_for(RK, today_only=True) is None)
STORE[RK] = OLD
check("같은 경기장이라도 지난 결과는 안 쓴다", m._snapshot_result_for(RK, today_only=True) is None and ("result_store_old", False) in HITS)
STORE[DAY + " " + RK] = {"t": NOW, "top3": [7, 1, 3]}
check("오늘 같은 경기장 결과는 쓴다", (m._snapshot_result_for(RK, today_only=True) or {}).get("top3") == [7, 1, 3])

# ⑤ 방송 화면
YMD = time.strftime("%Y_%m_%d")
os.makedirs(LB.ODDS_DIR, exist_ok=True)
LB._alog_picks = lambda rk, ymd: {"rec": [[1, 2]], "key": [1]}


def view(snaps, left=240, result=None):
    f = os.path.join(LB.ODDS_DIR, "%s_%s.json" % (YMD, RK.replace(" ", "_")))
    json.dump({"snapshots": snaps, "deadline_epoch": NOW + left, "result": result}, open(f, "w", encoding="utf-8"))
    card = {"kind": "h", "raceKey": RK, "venue": "카나자와", "no": 2, "raceNo": 2, "postEpoch": NOW + left, "postTime": "13:14"}
    return LB._race_view(card, YMD), card


v, card = view(ticks())
check("취소 의심이면 추천을 내린다", v["cancel"] and v["picks"] is None and RK not in LB._PICK_LAST)
check("화면 문구", '"취소 여부 확인 중":"공식 배당 수집 대기"' in LB.PAGE if hasattr(LB, "PAGE") else "취소 여부 확인 중" in open(LB.__file__, encoding="utf-8").read())
check("발주 7분보다 전에는 표시하지 않는다", not view(ticks(), left=900)[0]["cancel"])
check("공식 배당이 있으면 종전 화면", not view(ticks() + ticks("oddspark", 2))[0]["cancel"])
saved = []
LB._said_save = lambda *a: saved.append(a)
v, card = view(ticks())
LB._side({"c": None, "h": v, "cW": [], "hW": []}, "h", [card], YMD, NOW)
check("예상평을 띄우지도 기록하지도 않는다", saved == [])
v, card = view(ticks(n=60), left=-300)
check("발주 뒤에도 취소 의심 표시", v["cancel"])
check("결과가 없으니 적중 집계·복기에 안 들어간다", LB._member_eval(RK, YMD, "h") is None and LB._recap([card], "h", YMD, NOW) is None)

# ⑥ 자기검증 — 규칙을 일부러 망가뜨리면 위 검사가 잡는가(원칙 17)
_o = m._CANCEL.is_official
m._CANCEL.is_official = lambda s: False
check("공식 판별을 망가뜨리면 정상 경주가 막힌다(검사가 살아 있다)", hold(ticks() + ticks("oddspark", 1, end=5)))
m._CANCEL.is_official = _o

print("\n%s 실패 %d" % ("🔴" if FAILS else "✅", len(FAILS)))
sys.exit(1 if FAILS else 0)
