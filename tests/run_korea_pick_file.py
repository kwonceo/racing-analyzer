# -*- coding: utf-8 -*-
"""한국 방송 화면(8016)이 다시 켜져도 발주 전 추천으로 채점하는가 — 실제 state() 를 부른다(원칙 12)."""
import glob
import importlib.util
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ["LIVE_BOARD_BASE"] = TMP
for d in ("data/analysis_log", "data/odds_history"):
    os.makedirs(os.path.join(TMP, d))
YMD = "2026_12_27"
POST = time.mktime(time.strptime(YMD + " 10:34:00", "%Y_%m_%d %H:%M:%S"))
QS = {"date": [YMD]}
bad = []


def boot():
    """새 프로세스처럼 모듈을 새로 읽는다. 마사회에는 묻지 않는다."""
    sp = importlib.util.spec_from_file_location("kb", os.path.join(ROOT, "tools", "youtube", "korea_board.py"))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    m._kra_q = lambda *a: None
    return m


def write(q, at, result=None):
    an = {"corePicks": {"displayedCombos": {"quinellas": q, "at": at}, "keyHorses": [], "summaryBox": {"axis": q[0][0], "partners": [q[0][1]]}}}
    if result:
        an["result"] = dict(zip(("1st", "2nd", "3rd"), result))
    json.dump(an, open(os.path.join(TMP, "data/analysis_log", YMD + "_서울_1경주.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"deadline_epoch": POST, "snapshots": []}, open(os.path.join(TMP, "data/odds_history", YMD + "_서울_1경주.json"), "w", encoding="utf-8"))


def at(m, t):
    m.time = type("T", (), {k: staticmethod(getattr(time, k)) for k in ("localtime", "strftime", "strptime", "mktime")})
    m.time.time = staticmethod(lambda: t)
    return m.state(QS)


def ck(name, ok):
    print(("  ok  " if ok else "  실패 ") + name)
    if not ok:
        bad.append(name)


write([[8, 9], [8, 11]], "10:30:00")
m = boot()
at(m, POST - 60)
F = m._pick_file(YMD)
ck("발주 전 명단이 파일에 저장된다", os.path.exists(F))
n = m.STAT.get("pick_saved")
at(m, POST - 55)
ck("같은 명단이면 다시 쓰지 않는다", m.STAT.get("pick_saved") == n)

# 발주 뒤 분석이 다른 명단으로 다시 저장되고 결과가 나온다
write([[1, 2]], "10:38:00", (9, 8, 1))
r = at(boot(), POST + 900)
ck("다시 켜도 발주 전 명단으로 채점(적중 1/1)", r["tally"] == {"hit": 1, "n": 1} and r["done"][0]["q"] == [[8, 9], [8, 11]])

os.rename(F, F + ".x")
r = at(boot(), POST + 900)
ck("파일이 없으면 종전대로 발주 뒤 명단은 세지 않는다", r["tally"]["n"] == 0 and r["noPick"] == 1)
ck("발주 뒤에 생긴 명단은 파일로 저장하지 않는다", not os.path.exists(F))

# [12/27 서울 2R] 저장된 축 3번이 보이는 3장 어디에도 없었다 — 축·상대는 보이는 명단에서 뽑는다
pk = m._picks({"corePicks": {"displayedCombos": {"quinellas": [[6, 10], [5, 6], [5, 10]]}, "summaryBox": {"axis": 3, "partners": [6, 10, 5]}}})
ck("축·상대가 화면에 보이는 추천 안의 말이다", pk["axis"] == 6 and pk["partners"] == [10, 5])

open(F, "w").write('{"서울 1')
m = boot()
r = at(m, POST + 900)
ck("깨진 파일이어도 화면은 나오고 사본이 남는다", r["tally"]["n"] == 0 and glob.glob(F + ".bad_*") and "pick_err" in m.STAT)

print("모두 통과" if not bad else "실패 %d건" % len(bad))
sys.exit(1 if bad else 0)
