# -*- coding: utf-8 -*-
"""한국 방송 화면(8016)의 마사회 복승 배당 — 실제 함수(_kra_quinella·_kra_fetch·_kra_load)를 호출해 본다(원칙 12).
2026-12-26: 「복승」 포함 검색에 삼복승식이 걸려 17경주 중 13경주의 복승 배당이 삼복승 값으로 덮어써졌다.
사용: python tests/run_korea_quinella.py"""
import io
import itertools
import json
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="kq_")
os.environ["LIVE_BOARD_BASE"] = TMP            # 실데이터를 건드리지 않는다
os.environ["KRA_API_KEY"] = "test"
os.makedirs(os.path.join(TMP, "youtube_out"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "youtube"))
import korea_board as K  # noqa: E402

BAD = []


def ok(name, cond):
    print(("✅ " if cond else "🔴 ") + name)
    if not cond:
        BAD.append(name)


N = range(1, 11)
W = {n: 1.0 / n for n in N}
PAIRS = list(itertools.combinations(N, 2))
TOT = sum(W[a] * W[b] for a, b in PAIRS)
Q = {(a, b): round(TOT / (W[a] * W[b]) * 0.73, 1) for a, b in PAIRS}      # 공제율 27%
row = lambda pool, c, o: dict({"pool": pool, "odds": str(o)}, **{k: str(v) for k, v in zip(("chulNo", "chulNo2", "chulNo3"), c)})
quin = [row("복승식", c, o) for c, o in Q.items()]
other = ([row("쌍승식", c, 77.7) for c in itertools.permutations(N, 2)] + [row("복연승식", c, 1.1) for c in PAIRS]
         + [row("삼복승식", c, 555.5) for c in itertools.combinations(N, 3)] + [row("삼쌍승식", c, 999.9) for c in itertools.permutations(N, 3)])

ok("복승 뒤에 삼복승이 와도 복승 값 그대로", K._kra_quinella(quin + other) == Q)
ok("삼복승이 먼저 와도 같다", K._kra_quinella(other + quin) == Q)
ok("복승식이 없으면 값 없음", K._kra_quinella(other) is None)
n0 = K.STAT.get("kra_bad", 0)
ok("삼복승 배당이 복승 이름으로 와도 합으로 걸러낸다", K._kra_quinella([row("복승식", c, 555.5) for c in PAIRS]) is None)
ok("거른 횟수를 센다(kra_bad)", K.STAT.get("kra_bad", 0) == n0 + 1)

body = json.dumps({"response": {"body": {"items": {"item": quin + other}}}}).encode("utf-8")
K.urllib.request.urlopen = lambda *a, **k: io.BytesIO(body)
ok("받아오기 전체 경로에서도 복승 값", K._kra_fetch("2026_12_26", "서울", 8) == Q)
K._kra_save()
K._KRA.clear()
with io.open(os.path.join(TMP, "youtube_out", "kra_cache.json"), "w", encoding="utf-8") as f:
    f.write('{"2026_12_26|서울|11": {"4+8": 2756.3}}')
K._kra_load()
ok("새 저장 파일은 다시 읽고 틀린 옛 파일은 읽지 않는다", list(K._KRA) == [("2026_12_26", "서울", 8)] and K._KRA[("2026_12_26", "서울", 8)]["q"] == Q)

print("\n%s" % ("실패 %d: %s" % (len(BAD), BAD) if BAD else "전부 통과"))
sys.exit(1 if BAD else 0)
