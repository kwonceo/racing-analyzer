# -*- coding: utf-8 -*-
"""예상평 7줄 생성기 — 시안(회원 발송 무개입 · 읽기 전용).

대표 2026-12-07 「경쟁사는 예상평을 보여주는데 우리가 약한 게 그거다」 → 「7줄 생성기 만들어서 시안 뽑아봐」
조사(reports/회원 화면 적중 표기와 예상평 조사.md): 남들은 「구도 → 깎을 인기마 → 축 근거 → 상대 → 조합」.
근거는 착순보다 「착순에 가려진 내용」 · 경륜은 라인. 🟢 배당 흐름을 근거로 쓴 예상평은 한·일 어디에도 없다 = 우리 자리.

  [경기장 N경주 · 두수 · 거리]
  판 읽기   페이스(선행 수) 또는 경륜 라인 + 시장이 어디에 몰렸나
  축        근거 2~3조각 [출처]
  상대      말마다 근거 1조각 [출처]
  요주의마  추천 밖인데 돈이 움직였거나 전적표가 좋은 말 [배당 흐름]/[전적표]
  뺀 말     시장 인기 상위인데 추천에서 뺀 말 + 이유
  주의      「이렇게 되면」 조건 한 줄
  복승      회원이 받은 조합(T-5 카톡) · 장수

🔴 환각 금지(build_preview 제1 규칙 계승): 저장된 값에서만 쓴다. 값이 없으면 그 줄·조각을 뺀다.
🔴 원칙 27: 추천 조합은 **회원이 받은 T-5 카톡**을 쓴다. 배당 흐름은 발주 전 틱만.
⚠ 축·상대·뺀 말은 corePicks.summaryBox(📌 결론 상자)를 따른다 — 마감 직전 최종값이라 T-5 와 조금 다를 수 있다(시안 한계).
사용: python tools/preview7.py 2026_12_07_사가_10경주 [더 ...]   ·  패턴: python tools/preview7.py "2026_12_07_*" --n 5
"""
import os, io, re, sys, json, glob, time

ROOT = os.environ.get("PREVIEW_BASE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import build_preview as BP     # noqa: E402  (시장순위 · 코너 · 글자 처리 재사용)
E = BP.E

ALOG = os.path.join(ROOT, "data", "analysis_log")
KAKAO = os.path.join(ROOT, "data", "kakao_sent")
LATE = os.path.join(ROOT, "logs", "late_drop")


def _ints(xs):
    out = []
    for x in xs or []:
        try:
            v = int(str(x).strip())
        except (TypeError, ValueError):
            continue
        if v > 0:
            out.append(v)
    return out


def _placings(h):
    rp = h.get("recentPlacings")
    if not isinstance(rp, (list, tuple)):
        rp = h.get("pastPlacings")
    return _ints(rp if isinstance(rp, (list, tuple)) else [])


def _l3rank(hs):
    l3 = []
    for x in hs:
        v = [float(y) for y in (x.get("last3fList") or [])[:3] if isinstance(y, (int, float)) and y > 0]
        if v:
            l3.append((sum(v) / len(v), x.get("no")))
    if len(l3) < 4:
        return {}
    l3.sort()
    return {no: (i + 1, len(l3)) for i, (_, no) in enumerate(l3)}


def frags(h, ent, dist, l3, sport, mrank):
    """말 한 마리의 짧은 근거 조각들 [(문구, 출처, 무게)] — 무게 큰 것부터 쓴다."""
    out = []
    no = h.get("no")
    gait = (h.get("gait") or (ent or {}).get("declaredStyleLabel") or "").replace("형", "")
    rp = _placings(h)
    if sport == "cycle":
        kr = (ent or {}).get("kimariteRatio") or {}
        if kr:
            t = max(kr.items(), key=lambda kv: kv[1])
            if t[1] >= 50:
                out.append(("%s %s %.0f%%" % (gait or "", t[0], t[1]), "전적표", 3))
        rt = (ent or {}).get("rentai")
        if isinstance(rt, (int, float)) and rt >= 50:
            out.append(("연대율 %.0f%%" % rt, "전적표", 2))
        cg = (ent or {}).get("classGrade")
        if cg and str(cg).startswith("S"):
            out.append(("%s급" % cg, "전적표", 1))
    else:
        if gait:
            out.append((gait, "전적표", 1))
        if l3.get(no):
            r3, n3 = l3[no]
            if r3 == 1:
                out.append(("막판 3F 경주 1위", "전적표", 4))
            elif n3 >= 6 and r3 <= max(2, n3 // 3):
                out.append(("막판 3F 상위(%d/%d)" % (r3, n3), "전적표", 2))
        cm = BP._corner_move(h.get("corners"))
        if cm is not None and cm >= 0.20:
            out.append(("코너에서 순위를 끌어올림", "전적표", 3))
        pd = _ints(h.get("pastDistances"))
        if dist and pd and int(dist) not in pd:
            out.append(("%dm 첫 출전" % int(dist), "전적표", -1))   # 무게 음수 = 위험 조각(주의 줄로 보낸다)
    if len(rp) >= 3:
        good = sum(1 for x in rp[:5] if x <= 3)
        out.append(("최근 %s" % "-".join(str(x) for x in rp[:5]), "전적표", 3 if good >= 3 else (0.5 if good <= 1 else 1)))
    elif rp:
        out.append(("직전 %d착" % rp[0], "전적표", 1))
    r = mrank.get(no)
    if r:
        out.append(("시장 %d위" % r, "배당", 0))
    return out


def _best(fr, k=2, risk=False):
    xs = [f for f in fr if (f[2] < 0) == risk and f[2] != 0]
    xs.sort(key=lambda f: -f[2])
    return xs[:k]


def _tagged(fr):
    if not fr:
        return ""
    src = sorted({f[1] for f in fr})
    return " · ".join(f[0] for f in fr) + " [" + "·".join(src) + "]"


def _clean_exc(t):
    """결론 상자 제외 사유에서 내부 점수(-30 · → 관)를 걷어 낸다."""
    t = re.sub(r"\s*(/|→).*$", "", str(t or ""))
    t = re.sub(r"\s*=\s*\d+점", "", t)
    t = re.sub(r"\s+[-+]\d+(\.\d+)?(?=\s|$)", "", t)
    return t.strip(" ·")


def _kakao_t5(ymd8, rk):
    try:
        L = json.load(io.open(os.path.join(KAKAO, ymd8 + ".json"), encoding="utf-8"))
    except Exception:
        return None
    t5 = [e for e in L if e.get("raceKey") == rk and str(e.get("phase", "")).startswith("T-") and e.get("kakaoOk") is not False]
    return t5[0] if t5 else None


def _late(ymd8, rk):
    out = []
    try:
        for l in io.open(os.path.join(LATE, ymd8 + ".jsonl"), encoding="utf-8"):
            j = json.loads(l)
            if j.get("rk") == rk:
                out += j.get("picks") or []
    except Exception:
        pass
    return out


def build(base):
    """저장된 analysis_log 한 경주로 7줄을 만든다(시안·소급용)."""
    d = E._load(os.path.join(ALOG, base + ".json"))
    if not isinstance(d, dict):
        return None
    _od = E._load(os.path.join(ROOT, "data", "odds_history", base + ".json"))
    qm = E._qmap(E._last_pre_close(_od) or {})      # ⚠ BP._mkt_rank 는 자기 폴더(ROOT)를 봐서 원본 폴더에선 빈 값이 된다
    ymd8 = base[:10].replace("_", "")
    rk = " ".join(base[11:].split("_"))
    k = _kakao_t5(ymd8, rk)
    cp = d.get("corePicks") or {}
    qs = (k or {}).get("sentQuinellas") or [c.get("combo") for c in ((cp.get("displayedCombos") or {}).get("quinellas") or []) if isinstance(c, dict)]         or (cp.get("displayedCombos") or {}).get("quinellas") or []
    r = build_doc(d, rk, qm, late=_late(ymd8, rk), sent_qs=qs, sent_src="" if k else " · 판정 명단")
    if r:
        res = d.get("result") or {}
        r["result"] = "-".join(str(res.get(x)) for x in ("1st", "2nd", "3rd") if res.get(x))
    return r


def build_doc(d, rk, qm, late=None, sent_qs=None, sent_src="", head=True, extra=None, ref=None):
    """분석 문서 d(sport·corePicks·horses·raw_profile) + 현재 복승 배당 qm{(a,b):배당} → 7줄.
    🔴 서버 카톡(T-5)도 이 함수를 부른다 — 문장 규칙은 여기 한 곳에만 둔다."""
    sport = d.get("sport") or ""
    cp = d.get("corePicks") or {}
    sb = cp.get("summaryBox") or {}
    if not sb.get("axis"):
        return None
    hs = d.get("horses") or []
    H = {x.get("no"): x for x in hs}
    rp = d.get("raw_profile") or {}
    dist = rp.get("distance")
    ents = {}
    for e in rp.get("entries") or []:
        try:
            ents[int(e.get("no"))] = e
        except Exception:
            pass
    qm = qm or {}
    mr = E._market_rank(qm) or {}
    l3 = _l3rank(hs)
    venue, rno = rk.split(" ")[0], re.sub(r"\D", "", rk.split(" ")[-1])
    axis = int(sb["axis"])
    partners = [int(x) for x in sb.get("partners") or []][:3]
    picked = {axis, *partners}
    # 🔴 회원에게 나가는 조합(판정 명단 복승·삼복승)에 든 말도 「추천」이다 — 안 넣으면 복승③ 1+5 를 보내면서
    #   「뺀 말 1번」이라고 쓴다(2026-12-08 코쿠라경륜 5R 실물).
    _dc = cp.get("displayedCombos") or {}
    for c in list(_dc.get("quinellas") or []) + list(_dc.get("trifectas") or []) + list(sent_qs or []) + list(extra or []):
        for x in (c.get("combo") if isinstance(c, dict) else c) or []:
            try:
                picked.add(int(x))
            except (TypeError, ValueError):
                pass
    F = {no: frags(H[no], ents.get(no), dist, l3, sport, mr) for no in H}
    L = []

    # 0 머리
    hd = "%s %s경주 · %d두" % (venue, rno, len(hs))
    if dist and sport != "cycle":
        hd += " · %sm" % dist
    if head:
        L.append(("머리", "[" + hd + "]"))

    # 1 판 읽기
    pa = cp.get("paceAnalysis") or {}
    cnt = pa.get("counts") or {}
    fast = (cnt.get("선행", 0) >= 4) if sport != "cycle" else (pa.get("pace") == "빠른")   # 판 읽기 문장과 같은 기준
    parts = []
    if sport == "cycle":
        lp = cp.get("keirinLinePairs") or []
        if lp:
            lines = [ "-".join(str(x) for x in (q.get("combo") or [])) for q in lp]
            alone = sorted(n for n in H if not any(n in (q.get("combo") or []) for q in lp))
            parts.append("라인 %s%s" % (" · ".join(lines), (" · 단기 %s" % ",".join(map(str, alone))) if alone else ""))
        if cnt.get("선행") is not None:
            parts.append("선행형 %d명%s" % (cnt.get("선행", 0), " — 빠른 판" if fast else ""))
    elif BP._pace_usable(hs) and cnt:
        ld = cnt.get("선행", 0)
        if ld >= 4:
            parts.append("선행 %d두가 다투는 빠른 판 — 앞이 버티기 어렵다" % ld)
        elif ld <= 1:
            parts.append("선행 %d두뿐인 느린 판 — 앞에 선 말이 편하다" % ld)
        else:
            parts.append("선행 %d두 · 평범한 흐름" % ld)
    inv = [n for n, _ in sorted(mr.items(), key=lambda kv: kv[1])]
    if qm:
        (a, b), lo = min(qm.items(), key=lambda kv: kv[1])
        if lo < 5:
            parts.append("시장은 %d·%d번에 몰려 있다(복승 %.1f배)" % (a, b, lo))
        elif lo >= 10:
            parts.append("시장이 갈린 판(최저 복승 %.1f배)" % lo)
        else:
            parts.append("최저 복승 %d+%d %.1f배" % (a, b, lo))
    if parts:
        L.append(("판 읽기", " · ".join(parts)))

    # 2 축
    fa = _best(F.get(axis, []), 3)
    L.append(("축", "%d번  %s" % (axis, _tagged(fa) or "근거 자료 부족")))

    # 3 상대
    if partners:
        k2 = 2 if len(partners) <= 2 else 1
        L.append(("상대", "  /  ".join(("%d번 %s" % (n, _tagged(_best(F.get(n, []), k2)))).strip() for n in partners)))

    # 4 요주의마 — 추천 밖 · 배당 흐름(마감 급락 · 초반 급락) 또는 전적표 「꾸준함」+ 시장 4위↓
    watch = []
    for pk in (late or []):
        for n in pk.get("combo") or []:
            if n not in picked and n in H:
                watch.append((n, "마감 2분 전 %s 조합이 %.0f%% 내림(돈이 움직임)" % ("+".join(map(str, pk["combo"])), abs(pk.get("drop") or 0)), "배당 흐름"))
    ed = cp.get("earlyDropHorses") or []
    if 0 < len(ed) <= 2:                           # 여럿이 한꺼번이면 판 전체 움직임 — 특정 말 신호가 아니다
        for e in ed:
            n = e.get("no")
            if n not in picked and n in H:
                watch.append((n, "발주 %s분 전 %.0f%% 급락" % (e.get("firstMb"), abs(e.get("firstPct") or 0)), "배당 흐름"))
    if not watch:
        for n, h in H.items():
            if n in picked:
                continue
            rpn = _placings(h)[:4]
            if len(rpn) >= 4 and all(x <= 5 for x in rpn) and (mr.get(n) or 0) >= 4:
                watch.append((n, "최근 %s 꾸준함 · 시장 %d위" % ("-".join(map(str, rpn)), mr[n]), "전적표"))
    if watch:
        n, why, src = watch[0]
        L.append(("요주의마", "%d번  %s [%s]" % (n, why, src)))

    # 5 뺀 말 — 시장 1~3위인데 추천 밖
    wno = watch[0][0] if watch else None
    refd = set()                                   # 참고 줄(삼복승 참고 등)에 실린 말 — 「뺀 말」로만 쓰지 않는다
    for c in ref or []:
        for x in (c.get("combo") if isinstance(c, dict) else c) or []:
            try:
                refd.add(int(x))
            except (TypeError, ValueError):
                pass
    cut = [n for n in inv[:3] if n not in picked and n != wno and n not in refd]
    if cut:
        n = cut[0]
        neg = []
        rpn = _placings(H.get(n, {}))
        if rpn and rpn[0] >= 5:
            neg.append("직전 %d착" % rpn[0])
        if fast and "선행" in (H.get(n, {}).get("gait") or ""):
            neg.append("빠른 판의 선행")
        neg += [f[0] for f in _best(F.get(n, []), 1, risk=True)]
        exc = next((x.get("why") for x in sb.get("excluded") or [] if x.get("no") == n), None)
        why = " · ".join(neg) or (_clean_exc(exc) if exc else "추천 근거에서 밀림")
        L.append(("뺀 말", "%d번  시장 %d위지만 %s" % (n, mr.get(n) or 0, why)))
    elif [x for x in sb.get("excluded") or [] if x.get("no") not in picked | refd | {wno}]:
        x = [x for x in sb["excluded"] if x.get("no") not in picked | refd | {wno}][0]
        L.append(("뺀 말", "%s번  %s" % (x.get("no"), _clean_exc(x.get("why")))))

    # 6 주의
    risk = []
    for n in [axis] + partners:
        for f in _best(F.get(n, []), 1, risk=True):
            risk.append("%d번 %s" % (n, f[0]))
    if fast and "선행" in (H.get(axis, {}).get("gait") or ""):
        risk.append("축이 빠른 판의 선행 — 끝까지 버티는지가 관건")
    if sport == "cycle" and len(cp.get("keirinLinePairs") or []) >= 3:
        risk.append("라인 3개 — 선행 다툼이 길어지면 뒤 라인 차례")
    if risk:
        L.append(("주의", " · ".join(risk[:2])))

    # 7 복승 — 회원이 받은 것(카톡 본문에는 이미 복승 줄이 있어 sent_qs=None 으로 부른다)
    qs = [c.get("combo") if isinstance(c, dict) else c for c in (sent_qs or [])]
    qs = ["+".join(map(str, c)) for c in qs if c]
    if qs:
        L.append(("복승", "%s (%d장)%s" % (" · ".join(qs), len(qs), sent_src)))
    return {"raceKey": rk, "sport": sport, "lines": L, "result": ""}


def kakao_lines(d, rk, qm, sent=None, ref=None):
    """카톡 「━ 예상평」 블록 — 머리·복승 줄 없이 판 읽기~주의. 만들 게 없으면 [].
    sent = 그 카톡에 실린 조합들(복승·삼복승) — 그 말들은 「뺀 말」·「요주의마」로 쓰지 않는다."""
    r = build_doc(d, rk, qm, head=False, extra=sent, ref=ref)
    if not r or len(r["lines"]) < 3:
        return []
    return ["%s  %s" % (k, v) for k, v in r["lines"]]


# ── 실시간 기록(대표 2026-12-08 「시안 괜찮다 · 우선 시작하자 · 하면서 보완」) ──────────────
# 카톡이 나간 경주마다 **그 시각** 예상평을 남기고, 결과가 나오면 줄별로 채점한다(보완 근거).
#   logs/preview7/<YYYYMMDD>.jsonl   {t, rk, sentAt, sport, lines, grade?}
#   grade: 축 1·2착 · 축 3착내 · 상대 3착내 수 · 요주의마 3착내 · 뺀 말 3착내(빼서 틀림) · 복승 적중
LOG = os.path.join(ROOT, "logs", "preview7")


def _log_load(ymd8):
    out = []
    try:
        for l in io.open(os.path.join(LOG, ymd8 + ".jsonl"), encoding="utf-8"):
            out.append(json.loads(l))
    except FileNotFoundError:
        pass
    return out


def _log_save(ymd8, rows):
    os.makedirs(LOG, exist_ok=True)
    p = os.path.join(LOG, ymd8 + ".jsonl")
    tmp = "%s.%d.tmp" % (p, os.getpid())
    with io.open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def _no(v):
    m = re.match(r"\s*(\d+)번", v or "")
    return int(m.group(1)) if m else None


def grade(r, res):
    """줄 → 결과(1·2·3착) 채점. 없는 줄은 None."""
    top = [res.get(k) for k in ("1st", "2nd", "3rd")]
    top = [int(x) for x in top if str(x or "").isdigit()]
    if len(top) < 3:
        return None
    L = dict(r["lines"])
    g = {"order": top}
    ax = _no(L.get("축"))
    if ax:
        g["axisTop2"] = ax in top[:2]
        g["axisTop3"] = ax in top
    pts = [int(x) for x in re.findall(r"(?:^|/)\s*(\d+)번", L.get("상대") or "")]
    if pts:
        g["partnersTop3"] = sum(1 for n in pts if n in top)
    w = _no(L.get("요주의마"))
    if w:
        g["watchTop3"] = w in top
    c = _no(L.get("뺀 말"))
    if c:
        g["cutTop3"] = c in top          # True = 빼서 틀렸다
    qs = re.findall(r"(\d+)\+(\d+)", (L.get("복승") or "").split("(")[0])
    if qs:
        g["quinellaHit"] = any({int(a), int(b)} == set(top[:2]) for a, b in qs)
    return g


def live_once(ymd8):
    ymd_ = "%s_%s_%s" % (ymd8[:4], ymd8[4:6], ymd8[6:])
    rows = _log_load(ymd8)
    have = {r["rk"] for r in rows}
    changed = 0
    try:
        sends = json.load(io.open(os.path.join(KAKAO, ymd8 + ".json"), encoding="utf-8"))
    except Exception:
        sends = []
    for e in sends:
        rk = e.get("raceKey")
        if not rk or rk in have or not str(e.get("phase", "")).startswith("T-") or e.get("kakaoOk") is False:
            continue
        r = build("%s_%s" % (ymd_, rk.replace(" ", "_")))
        have.add(rk)
        if not r:
            continue
        rows.append({"t": time.strftime("%H:%M:%S"), "rk": rk, "sentAt": e.get("sentAt"),
                     "sport": r["sport"], "lines": r["lines"]})
        changed += 1
    for r in rows:
        if r.get("grade"):
            continue
        d = E._load(os.path.join(ALOG, "%s_%s.json" % (ymd_, r["rk"].replace(" ", "_")))) or {}
        g = grade(r, d.get("result") or {})
        if g:
            r["grade"] = g
            changed += 1
    if changed:
        _log_save(ymd8, rows)
    return changed, rows


def summary(rows):
    def rate(key):
        xs = [r["grade"][key] for r in rows if r.get("grade") and key in r["grade"]]
        return "%d/%d" % (sum(1 for x in xs if x), len(xs)) if xs else "-"
    gr = [r for r in rows if r.get("grade")]
    pt = [r["grade"]["partnersTop3"] for r in gr if "partnersTop3" in r["grade"]]
    return ("기록 %d · 채점 %d | 축 1·2착 %s · 축 3착내 %s · 상대 3착내 평균 %s · 요주의마 3착내 %s · 뺀 말 3착내(빼서 틀림) %s · 복승 적중 %s"
            % (len(rows), len(gr), rate("axisTop2"), rate("axisTop3"),
               ("%.2f" % (sum(pt) / len(pt))) if pt else "-", rate("watchTop3"), rate("cutTop3"), rate("quinellaHit")))


def render(r):
    w = max(len(k) for k, _ in r["lines"][1:]) if len(r["lines"]) > 1 else 4
    out = [r["lines"][0][1]]
    for k, v in r["lines"][1:]:
        out.append("%s  %s" % (k.ljust(w + (w - len(k)) // 1 * 0), v))
    return "\n".join(out)


def main():
    if "--live" in sys.argv or "--summary" in sys.argv:
        ymd8 = next((a for a in sys.argv[1:] if re.fullmatch(r"\d{8}", a)), time.strftime("%Y%m%d"))
        if "--summary" in sys.argv:
            print(summary(live_once(ymd8)[1]))
            return
        while True:
            try:
                ymd8 = time.strftime("%Y%m%d")
                c, rows = live_once(ymd8)
                if c:
                    print(time.strftime("%H:%M:%S"), summary(rows), flush=True)
            except Exception as ex:
                print("오류:", repr(ex)[:200], flush=True)
            time.sleep(20)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 99
    show_res = "--result" in sys.argv
    bases = []
    for a in args:
        if a.isdigit():
            continue
        if "*" in a:
            bases += sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(ALOG, a + ".json")))
        else:
            bases.append(a)
    done = 0
    for b in bases:
        r = build(b)
        if not r or len(r["lines"]) < 5:
            continue
        print(render(r))
        if show_res and r["result"]:
            print("  (결과 %s)" % r["result"])
        print()
        done += 1
        if done >= n:
            break


if __name__ == "__main__":
    main()
