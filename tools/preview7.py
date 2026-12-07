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
import os, io, re, sys, json, glob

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
    p = os.path.join(ALOG, base + ".json")
    d = E._load(p)
    if not isinstance(d, dict):
        return None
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
    _od = E._load(os.path.join(ROOT, "data", "odds_history", base + ".json"))
    _tk = E._last_pre_close(_od) or {}
    mr = E._market_rank(E._qmap(_tk)) or {}          # ⚠ BP._mkt_rank 는 자기 폴더(ROOT)를 봐서 원본 폴더에선 빈 값이 된다
    l3 = _l3rank(hs)
    ymd8 = base[:10].replace("_", "")
    rk = " ".join(base[11:].split("_"))
    venue, rno = rk.split(" ")[0], re.sub(r"\D", "", rk.split(" ")[-1])
    axis = int(sb["axis"])
    partners = [int(x) for x in sb.get("partners") or []][:3]
    picked = {axis, *partners}
    F = {no: frags(H[no], ents.get(no), dist, l3, sport, mr) for no in H}
    L = []

    # 0 머리
    head = "%s %s경주 · %d두" % (venue, rno, len(hs))
    if dist and sport != "cycle":
        head += " · %sm" % dist
    L.append(("머리", "[" + head + "]"))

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
    qm = E._qmap(_tk)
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
    for pk in _late(ymd8, rk):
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
    cut = [n for n in inv[:3] if n not in picked and n != wno]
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
    elif [x for x in sb.get("excluded") or [] if x.get("no") != wno]:
        x = [x for x in sb["excluded"] if x.get("no") != wno][0]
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

    # 7 복승 — 회원이 받은 것
    k = _kakao_t5(ymd8, rk)
    qs = (k or {}).get("sentQuinellas") or [c.get("combo") for c in ((cp.get("displayedCombos") or {}).get("quinellas") or []) if isinstance(c, dict)] \
        or (cp.get("displayedCombos") or {}).get("quinellas") or []
    qs = [c.get("combo") if isinstance(c, dict) else c for c in qs]
    qs = ["+".join(map(str, c)) for c in qs if c]
    if qs:
        L.append(("복승", "%s (%d장)%s" % (" · ".join(qs), len(qs), "" if k else " · 판정 명단")))

    res = d.get("result") or {}
    return {"raceKey": rk, "sport": sport, "lines": L,
            "result": "-".join(str(res.get(x)) for x in ("1st", "2nd", "3rd") if res.get(x))}


def render(r):
    w = max(len(k) for k, _ in r["lines"][1:]) if len(r["lines"]) > 1 else 4
    out = [r["lines"][0][1]]
    for k, v in r["lines"][1:]:
        out.append("%s  %s" % (k.ljust(w + (w - len(k)) // 1 * 0), v))
    return "\n".join(out)


def main():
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
