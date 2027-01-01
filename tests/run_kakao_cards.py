# -*- coding: utf-8 -*-
"""카톡 원문 카드 — 실제 함수를 불러 가짜 운영 폴더에서 확인한다."""
import json, os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = tempfile.mkdtemp()
os.environ["LIVE_BOARD_BASE"] = B
sys.path.insert(0, os.path.join(ROOT, "tools", "youtube"))
import kakao_cards as K

YMD, post = "2026_12_15", time.mktime((2026, 12, 15, 11, 5, 0, 0, 0, -1))


def put(p, d):
    p = os.path.join(B, "data", p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)


TXT = ("[적중왕] %s · 5분 전 추천\n\n✅ 복승 2장\n   2+3 2.8배  ·  12+6 9.9배\n💎 고배당 한 장 (소액)  2+6  47.9배\n· 삼복승 참고  2+3+7\n\n💰 1만원 나눠 사기 (복승 3장)\n   2+3 5,700원\n"
       "   맞으면 약 14,800원\n\n━ 왜 이렇게 골랐나\n📌 3번 중심\n\n※ 복승 = 두 마리\n📊 배당판 → https://example.test/?race=1")
msgs = []
for rk, order, pay, off in (("미즈사와 2경주", [2, 6, 8], 58.9, True), ("소노다 3경주", [2, 7, 1], 20.0, True), ("코치 4경주", [2, 6, 1], 30.0, False)):
    f = "%s_%s.json" % (YMD, rk.replace(" ", "_"))
    put("race_results/" + f, {"result": dict(zip(("1st", "2nd", "3rd"), map(str, order))), "payouts": {"quinella": pay}, "payout_source": "official" if off else "market_est"})
    put("analysis_log/" + f, {"sport": "horse", "category": "japan_local"})
    put("odds_history/" + f, {"deadline_epoch": post})
    Q = [{"combo": [2, 3]}, {"combo": [6, 12]}, {"combo": [2, 6]}]
    msgs += [{"raceKey": rk, "phase": "T-5", "kakaoOk": True, "sentEpoch": post - 306, "text": TXT % rk, "sentQuinellas": Q},
             {"raceKey": rk, "phase": "즉시변경", "kakaoOk": True, "sentEpoch": post + 20, "text": "복승 추가: 2+7"}]
put("kakao_sent/20261215.json", msgs)

bad = []


def ok(name, v):
    print(("  O " if v else "  X ") + name)
    if not v:
        bad.append(name)


c, m = K.collect(YMD, "미즈사와 2경주"), K.collect(YMD, "소노다 3경주")
ok("맞은 경주를 모은다", c and K.is_hit(c) and K.in_first(c) and c["sent"] == "10:59:54" and c["gap"] == 306)
ok("발주 뒤에 추가된 조합으로 맞았다고 하지 않는다", m and not K.is_hit(m) and not m["later"])
ok("공식 배당이 없으면 만들지 않는다", K.collect(YMD, "코치 4경주") is None)
h = K.card(c)
ok("링크와 금액은 빠지고 뺐다고 적는다", "http" not in h.split("</style>")[1] and "원 나눠" not in h and "5,700" not in h and "뺐습니다" in h and "왜 이렇게 골랐나" in h)
ok("맞은 조합만 칠한다(12+6·2+3+7 은 아님)", h.count("<mark>") == 1 and "<mark>2+6" in h)
ok("빗나간 카드에 도장과 놓친 조합", "빗나감" in K.card(m) and "2+7 (20.0배)" in K.card(m))
ok("하루치 고르기 = 맞은 것 하나 + 빗나간 것 하나", [x["rk"] for x in K.choose(YMD)] == ["미즈사와 2경주", "소노다 3경주"])
print("실패 %d" % len(bad))
sys.exit(1 if bad else 0)
