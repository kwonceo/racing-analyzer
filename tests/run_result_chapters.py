# -*- coding: utf-8 -*-
"""방송 「결과」 제목·시간표가 화면에 나온 경주와 공식 결과대로 나오는가 — 실제 main() 을 부른다(원칙 12). 인터넷에는 묻지 않는다."""
import io
import json
import os
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
os.environ["LIVE_BOARD_BASE"] = TMP
os.environ["OBS_LOG_DIR"] = os.path.join(TMP, "obs")
for d in ("data/analysis_log", "data/race_results", "data/kakao_sent", "youtube_out", "obs"):
    os.makedirs(os.path.join(TMP, d))
sys.path.insert(0, os.path.join(ROOT, "tools", "youtube"))
import result_chapters as RC  # noqa: E402

DAY = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
YMD = DAY.replace("-", "_")
T = lambda hm: time.mktime(time.strptime(DAY + " " + hm, "%Y-%m-%d %H:%M:%S"))
bad = []


def ck(name, ok):
    print(("  ok  " if ok else "  실패 ") + name)
    if not ok:
        bad.append(name)


def put(p, d):
    json.dump(d, io.open(os.path.join(TMP, p), "w", encoding="utf-8"), ensure_ascii=False)


def table(rank, horse, rows):
    return "<table><tr><th>%s</th><th>枠番</th><th>%s</th><th>x</th></tr>%s</table>" % (
        rank, horse, "".join("<tr><td>%s</td><td>1</td><td> %s </td><td>n</td></tr>" % r for r in rows))


# 결과표 · 공지 읽기
ck("착순표(전각 숫자 · 실격 줄 섞임)", RC.parse_order(table("着順", "馬番", [("１", "１０"), ("2", "11"), ("中止", "3"), ("3", "8"), ("4", "9")]), "着順", "馬番") == [10, 11, 8])
ck("2착까지만 나온 표는 확정으로 안 본다", RC.parse_order(table("순위", "마번", [("1", "6"), ("2", "9")]), "순위", "마번") is None)
ck("2착 동착이면 확정으로 안 본다", RC.parse_order(table("순위", "마번", [("1", "6"), ("2", "9"), ("2", "4")]), "순위", "마번") is None)
NOTICE = "<p>12/27（日）の金沢競馬第1競走～第3競走は、降雪による馬場整備のため、第5競走は、雪のため取り止めとなりました。</p><p>第9競走は発走時刻変更</p>"
ck("취소 공지(12/27 카나자와 실물)", RC.parse_cancel(NOTICE, 10) == {1, 2, 3, 5})
ck("취소 공지(이후 전부)", RC.parse_cancel("第4競走以降は取り止め", 6) == {4, 5, 6})

# 하루 방송
race = lambda no, hm: {"raceNo": no, "postEpoch": T(hm)}
put("youtube_out/x.json", {})
os.makedirs(RC.OUT_DIR)
put("youtube_out/results/%s_schedule.json" % YMD, {"ymd": YMD.replace("_", ""), "tracks": [
    {"venue": "서울", "category": "korea", "sport": "horse", "races": [race(1, "10:35:00"), race(2, "11:00:00"), race(3, "12:05:00")]},
    {"venue": "카나자와", "category": "japan_local", "sport": "horse", "narBaba": "22", "races": [race(1, "11:35:00"), race(2, "12:06:00")]},
    {"venue": "나라", "category": "japan_local", "sport": "cycle", "races": [race(1, "11:00:00")]}]})
put("youtube_out/korea_picks_%s.json" % YMD, {"서울 2경주": {"q": [[6, 10], [5, 6]], "at": "10:59:00"}, "서울 3경주": {"q": [[1, 2]], "at": "12:06:30"}})
put("data/analysis_log/%s_서울_1경주.json" % YMD, {"recommendation_history": [
    {"time": "10:32:00", "quinellas": [{"combo": [8, 9]}]}, {"time": "10:38:00", "closed": True, "quinellas": [{"combo": [4, 8]}]}]})
put("data/race_results/%s_서울_2경주.json" % YMD, {"result": {"1st": 10, "2nd": 6, "3rd": 4}})
put("data/kakao_sent/%s.json" % YMD.replace("_", ""), [
    {"raceKey": "카나자와 2경주", "phase": "T-5", "sentEpoch": T("12:01:00"), "sentQuinellas": [{"combo": [1, 2]}], "text": ""},
    {"raceKey": "카나자와 2경주", "phase": "즉시변경", "sentEpoch": T("12:07:00"), "text": "복승 추가: 7+8 4.9배"}])
log = """09:00:00.000: Switched to scene '1 시작대기'
10:18:12.000: ==== Streaming Start ====
10:21:25.000: User switched to scene '3 한국경마'
11:20:00.000: User switched to scene '2 본방송'
%s"""
LOG = os.path.join(TMP, "obs", DAY + " 09-00-00.txt")
io.open(LOG, "w", encoding="utf-8").write(log % "")

PAGES = {("서울", 1): [8, 4, 10], ("서울", 2): [10, 6, 5], ("서울", 3): [1, 2, 3], ("카나자와", 2): [7, 8, 1]}
asked = []


def fake(url, data=None, enc="utf-8"):
    asked.append(url)
    if "RaceList" in url:
        return "<p>第1競走は、雪のため取り止めとなりました。</p>"
    q = (data or b"").decode() or url
    no = int(re.search(r"(?:realRcNo|k_raceNo)=(\d+)", q)[1])
    o = PAGES.get(("서울" if data else "카나자와", no))
    rk, hs = ("순위", "마번") if data else ("着順", "馬番")
    return table(rk, hs, list(zip("123", o))) if o else "<html></html>"


RC._get = fake
FILE = os.path.join(RC.OUT_DIR, YMD + "_제목과_시간표.txt")
DONE = os.path.join(RC.OUT_DIR, YMD + "_완성.txt")
ck("방송 중에는 자동으로 안 만든다", RC.main(["--auto"]) == 0 and not os.path.exists(FILE))
io.open(LOG, "w", encoding="utf-8").write(log % "12:30:00.000: ==== Streaming Stop ====\n")
now = T("12:40:00")
RC.time = type("X", (), dict({k: staticmethod(getattr(time, k)) for k in ("localtime", "strftime", "strptime", "mktime")},
                             time=staticmethod(lambda: now), sleep=staticmethod(lambda s: None)))
RC.main(["--auto"])
txt = io.open(FILE, encoding="utf-8").read()
print(txt)
body, note = txt.split("[확인할 것")
tt, rest = body.split("화면에 없던 경주")
ch = re.findall(r"^(\d+):(\d\d):(\d\d) (.+)$", tt, re.M)
sec = [int(a) * 3600 + int(b) * 60 + int(c) for a, b, c, _ in ch]
ck("시간표는 0:00:00 부터 · 3칸 이상 · 10초 이상 간격", sec[0] == 0 and len(sec) >= 3 and all(b - a >= 10 for a, b in zip(sec, sec[1:])))
ck("서울 1 은 발주 5분 전 = 0:11:40", ch[1][:3] == ("0", "11", "40") and "서울 1경주" in ch[1][3])
ck("화면이 저장 못 한 서울 1 도 발주 전 조합으로 빗나감", "서울 1경주 결과 8-4-10 · 빗나감" in tt)
ck("서울 2 맞음", "서울 2경주 결과 10-6-5 · 맞음(6-10)" in tt)
ck("취소는 취소로 · 세지 않는다", "카나자와 1경주 취소" in tt and "취소: 카나자와 1경주" in tt)
ck("발주 뒤 추가한 조합은 안 센다", "카나자와 2경주 결과 7-8-1 · 빗나감" in tt)
ck("다른 화면이 나가던 서울 3 은 아래로 · 발주 뒤 명단은 기록 없음", "서울 3경주 결과 1-2-3 · 발주 전 기록 없음" in rest)
ck("분모는 3경주 중 1경주", "기록한 3경주 가운데" in tt and "있던 경주는 1경주, 빗나간 경주는 2경주" in tt)
ck("저장값과 공식이 다르면 알린다", "서울 2경주: 우리 저장값 10-6-4 ↔ 공식 10-6-5" in note)
ck("경륜은 넣지 않는다", "나라" not in txt)
ck("금지한 말이 없다", not [w for w in ("회수율", "추천", "보장", "오늘의 픽", "원)") if w in body] and body.count("수익") == body.count("수익을 약속하지 않습니다"))
ck("다 확인되면 완성 표시", os.path.exists(DONE))
n = len(asked)
RC.main([YMD])
ck("한 번 확인한 경주는 다시 묻지 않는다", len(asked) == n)
os.remove(DONE)
del PAGES[("서울", 2)]
json.dump({}, io.open(os.path.join(RC.OUT_DIR, YMD + "_official.json"), "w"))
RC.main(["--auto"])
t2 = io.open(FILE, encoding="utf-8").read()
ck("공식 결과가 없으면 저장값으로 세지 않고 완성도 아니다", "서울 2경주 공식 결과 확인 중" in t2 and "기록한 2경주" in t2 and not os.path.exists(DONE))

# 실제 마사회 성적표 머리(12/27 서울 4 — 예정 13:10, 출발 13:13)
HEAD = "<p>통합 2026년 12월 27일 (일) 제4경주 서울 제 101일 맑음 다습 10%% %s 국5등급 1400M</p>"
ck("실제 출발 시각을 읽는다", RC.parse_start(HEAD % "13:13") == "13:13" and RC.parse_start("<p>메뉴</p>") is None)
rs = [{"venue": "서울", "no": k, "post": T("13:10:00")} for k in (4, 5, 6)]
RC.delay(rs, {"@서울 4": "13:13", "@서울 5": "12:50", "@서울 6": "18:00"}, YMD)
ck("늦어진 경주만 옮긴다", {r["no"]: r["post"] for r in rs} == {4: T("13:13:00"), 5: T("13:10:00"), 6: T("13:10:00")})

print("\n실패 %d" % len(bad))
sys.exit(1 if bad else 0)
