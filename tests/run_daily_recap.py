# -*- coding: utf-8 -*-
"""매일 복기 자료(tools/youtube/daily_recap.py) — 가짜 하루를 파일로 만들어 실제 함수를 끝까지 돌린다(원칙 12).
발주 뒤에 바뀐 명단을 맞은 것으로 세지 않는지 · 빗나간 경주가 빠지지 않는지 · 비공식 배당을 싣지 않는지 · 금칙어를 막는지 · 끝나기 전에 만들지 않는지.
사용: python tests/run_daily_recap.py"""
import json
import os
import sys
import tempfile
import time

T = os.environ["LIVE_BOARD_BASE"] = tempfile.mkdtemp(prefix="recap_")      # 실데이터를 건드리지 않는다
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "youtube"))
import daily_recap as DR  # noqa: E402

BAD = []
Y = "2026_12_31"
P0 = time.mktime((2026, 12, 31, 14, 0, 0, 0, 0, -1))


def ok(name, cond):
    print(("✅ " if cond else "🔴 ") + name)
    if not cond:
        BAD.append(name)


def put(path, o):
    p = os.path.join(T, *path.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False)


KAKAO, SAID = [], {}


def race(no, order, pay, sent, official=True, sport="horse", category="japan_local", venue="소노다", src="oddspark"):
    """sent = [(발주 몇 초 전, 단계, [조합], 글)]"""
    rk, post = "%s %d경주" % (venue, no), P0 + no * 1800
    f = "%s_%s_%d경주.json" % (Y, venue, no)
    put("data/race_results/" + f, {"result": dict(zip(("1st", "2nd", "3rd"), order)), "payouts": {"quinella": pay}, "payout_source": "official" if official else "market_est"})
    put("data/analysis_log/" + f, {"sport": sport, "category": category, "horses": [{"no": n, "name": "キタサンブラック"} for n in range(1, 9)]})
    q = {"%d+%d" % (a, b): 5.0 * a * b for a in range(1, 9) for b in range(a + 1, 9)}
    snaps = [{"t": post - s, "src": src, "quinella": q, "win": {str(n): 2.2 * n for n in range(1, 9)}} for s in range(900, 0, -60)]
    snaps.append(dict(snaps[-1], t=post + 10, win={str(n): 50.0 - n for n in range(1, 9)}))      # 단승 자리에 다른 숫자가 들어온 마지막 기록
    put("data/odds_history/" + f, {"deadline_epoch": post, "snapshots": snaps})
    for sec, ph, combos, text in sent:
        KAKAO.append({"raceKey": rk, "sentEpoch": post - sec, "phase": ph, "kakaoOk": True, "sentQuinellas": [{"combo": c} for c in combos], "text": text})
    SAID[rk] = {"at": post - 300, "rows": {str(n): "막판 스피드 1위 · 최근 1400m 경험 없음" for n in range(1, 9)}}


race(1, [3, 1, 6], 12.5, [(290, "T-5", [[1, 3], [2, 4]], "")])                                       # 맞음
race(2, [7, 5, 2], 40.0, [(290, "T-5", [[5, 1], [7, 2]], "")])                                       # 둘 다 적고 짝을 못 맞춤
race(3, [8, 6, 1], 99.0, [(290, "T-5", [[1, 2]], ""), (-30, "변경", [], "복승 추가: 6+8")])             # 발주 뒤에 추가된 조합
race(4, [2, 4, 1], 700.0, [(290, "T-5", [[2, 4]], "")], official=False, category="korea")      # 맞았지만 공식 배당 없음 · 종목이 「한국」으로 잘못 저장된 일본 경주(1/1 카와사키 5경주)도 센다
race(5, [1, 2, 3], 3.0, [])                                                                          # 기록 없음
race(1, [1, 2, 3], 3.0, [(290, "T-5", [[1, 2]], "")], category="korea", venue="서울")                  # 공식 확인 도구 없이는 싣지 않는다
put("data/kakao_sent/20261231.json", KAKAO)
put("youtube_out/comments/%s.json" % Y, SAID)

D = DR.collect(Y, P0 + 86400)
S = {r["rk"]: r for r in D["races"]}
ok("맞음·빗나감·기록 없음", [S["소노다 %d경주" % i]["state"] for i in range(1, 6)] == ["hit", "miss", "miss", "hit", "none"])
ok("발주 뒤에 추가된 조합은 맞은 것이 아니다", S["소노다 3경주"]["q"] == [[1, 2]])
ok("기록 없는 경주는 세지 않고 적어 둔다", DR.count(D) == (2, 4) and any("소노다 5경주" in n for n in D["note"]))
ok("비공식 배당은 싣지 않는다", S["소노다 4경주"]["pay"] is None and "700.0" not in DR.text(D, DR.pick(D)))
ok("사진 출처 말고 다른 주소는 막는다", not DR.check("\n".join(DR.credit(["pack.jpg"]))) and bool(DR.check("https://x.com")))
ok("한국 경주는 공식 확인 없이 싣지 않는다", "서울 1경주" not in S)
ok("첫 기록 시각", S["소노다 1경주"]["first"] == 290)
ok("발주 뒤 배당은 선에 넣지 않는다", S["소노다 1경주"]["line"] and max(t for t, _ in S["소노다 1경주"]["line"]) <= 30)
ok("단승이 아닌 숫자로 인기 순위를 매기지 않는다", S["소노다 1경주"]["pop"]["1"] == 1)
P = DR.pick(D)
ok("오늘의 한 경주 · 놓친 경주", (P["hit"]["rk"], P["miss"]["rk"]) == ("소노다 1경주", "소노다 2경주"))
ok("놓친 이유는 기록으로만", DR.miss_story(P["miss"])[1] == "7번은 2번과, 5번은 1번과 묶어 두었습니다. 정작 5-7 조합은 기록에 없었습니다.")
ok("다시 볼 말은 인기 낮은 말 · 나쁜 메모는 뺀다", P["again"] and all(a["pop"] >= DR.UNDERDOG and a["why"] == ["막판 스피드 1위"] for a in P["again"]))
ok("말 이름", DR.kana("キタサンブラック") == "키타산부랏쿠")
ok("조사", (DR.jo("3번", "은/는"), DR.jo("3-8", "이/가"), DR.jo("4-5", "이/가")) == ("3번은", "3-8이", "4-5가"))
cards, text = DR.build(D)
ok("그림 다섯 장과 글", [n for n, _ in cards] == ["1_결과", "2_오늘의경주", "3_놓친경주", "4_배당", "5_다시볼말"] and "4경주 중 2경주를 맞히고 2경주는 빗나갔습니다" in text)
ok("금칙어 없음", not DR.check(text) and not any(DR.check(h) for _, h in cards))
S["소노다 1경주"]["said"]["3"] = "확실한 말"
bad, _ = DR.build(D)
ok("금칙어가 든 장은 만들지 않고 적어 둔다", "2_오늘의경주" not in [n for n, _ in bad] and any("확실" in n for n in D["note"]))
last = P0 + 5 * 1800
ok("끝나기 전·직후에는 만들지 않는다", not DR.ready(Y, last - 60) and not DR.ready(Y, last + 600))
ok("결과가 다 오면 30분 뒤", DR.ready(Y, last + DR.READY + 1))
os.remove(os.path.join(T, "data", "race_results", "%s_소노다_5경주.json" % Y))
with open(os.path.join(T, "data", "kakao_sent", "20261231.json"), "w", encoding="utf-8") as f:
    json.dump(KAKAO + [{"raceKey": "소노다 5경주", "sentEpoch": last - 290, "phase": "T-5", "kakaoOk": True, "sentQuinellas": [{"combo": [1, 2]}], "text": ""}], f)
DR.LB._KAKAO_CACHE.clear()
D2 = DR.collect(Y, last + 86400)
ok("결과를 못 받은 경주를 글에 밝힌다", D2["wait"] == ["소노다 5경주"] and "확인되지 않은 1경주" in DR.text(D2, DR.pick(D2)))
ok("결과가 빠지면 2시간까지 기다린다", not DR.ready(Y, last + DR.READY + 1) and DR.ready(Y, last + DR.GIVE_UP + 1))
import gzip  # noqa: E402
g = os.path.join(T, "data", "odds_history", "%s_소노다_1경주.json" % Y)
with open(g, "rb") as f, gzip.open(g + ".gz", "wb") as z:
    z.write(f.read())
os.remove(g)
ok("줄여 둔 지난 배당 기록도 읽는다", DR.collect(Y, last + 86400)["races"][0]["state"] == "hit")
os.remove(g + ".gz")
ok("발주 시각을 모르면 세지 않는다", next(r for r in DR.collect(Y, last + 86400)["races"] if r["rk"] == "소노다 1경주")["state"] == "none")
made = []
DR.make = lambda d: made.append(d["ymd"])
DR.auto(last + 86400)
ok("자정을 넘겨도 어제 것을 만든다", made == [Y])
print("실패 %d" % len(BAD))
sys.exit(1 if BAD else 0)
