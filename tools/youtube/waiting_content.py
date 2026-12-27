# -*- coding: utf-8 -*-
"""방송 대기 칸 읽을거리 (2026-12-26 대표 「30분이나 남았는데 옆칸을 다 채워서 안 좋다 · 예상문이나 다른 콘텐츠를」)

live_board.py 가 발주 10분 넘게 남은 칸에 돌려 보여 줄 쪽(page)을 만든다. 파일을 읽지 않는 순수 함수만 둔다.

  yp     예상평            전개 한 줄 + 말마다 강점·조심할 점 + 배당·경기장 (지방경마 · 2026-12-27 대표 「부연 설명을 줄이고 예상평이나 경기에 도움 되는 것으로」)
  text   이름표 + 문장      경륜 예상평
  table  표                출전표 한눈에 · 경기장 비교
  res    두 줄 묶음          오늘 결과(조합 결과 + 추천한 말의 착순)

🔴 저장된 값에서만 쓴다. 값이 없으면 그 줄을 뺀다(preview7 과 같은 규칙).
🔴 축·추천 조합은 쓰지 않는다 — 회원 카톡(발주 5분 전)이 먼저다. 여기 문장은 출전표 사실과 공식 배당뿐이다.
   단, 배당표가 켜진 뒤(발주 10분 전~)에는 화면에 이미 나오는 유력·복병 번호를 받아 그 말부터 적는다(facts 인자).
"""
import datetime

NAME = {"c": "경륜", "h": "지방경마"}


def _ints(xs):
    out = []
    for x in xs if isinstance(xs, (list, tuple)) else []:
        try:
            v = int(x)
        except (TypeError, ValueError):
            continue
        if v > 0:
            out.append(v)
    return out


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _nos(ns):
    return "·".join(str(n) for n in ns) + "번"


def _placings(h):
    for k in ("pastPlacings", "recentPlacings", "keirinPlacings", "debaPastPlacings", "recent"):
        v = _ints(h.get(k))[:5]
        if v:
            return v
    return []


def _l3(h):
    """마지막 600m 최근 3번 평균(초). 2번 미만이거나 말이 안 되는 값이면 None."""
    for k in ("last3fList", "debaPastLast3f"):
        v = [_num(x) for x in (h.get(k) or [])[:3]] if isinstance(h.get(k), (list, tuple)) else []
        v = [x for x in v if x and 30 <= x <= 60]
        if len(v) >= 2:
            return sum(v) / len(v)
    return None


def _style(h, kind):
    if kind == "c":
        return {"逃": "선행", "捲": "젖히기", "追": "추입", "差": "추입", "両": "자재", "自": "자재"}.get(h.get("declaredStyle"), "")
    s = str(h.get("styleType") or "").replace("형", "")
    return {"자유": "", "None": "", "평지": "중간"}.get(s, s)      # 평지형 = 앞도 뒤도 아닌 말


def _runners(rec):
    out = {}
    for h in (rec or {}).get("horses") or []:
        n = _ints([h.get("no")])
        if n and n[0] <= 18:
            out[n[0]] = h
    return dict(sorted(out.items()))


def _front_line(H, kind):
    """각질이 7할 넘게 채워졌을 때만 전개를 말한다(원칙 30 — 결손이 「느린 판」으로 보인다)."""
    st = {n: _style(h, kind) for n, h in H.items()}
    if sum(1 for s in st.values() if s) < 0.7 * len(H):
        return None
    fr = [n for n, s in st.items() if s == "선행"]
    who = "선수" if kind == "c" else "말"
    if len(fr) >= (3 if kind == "c" else 4):
        return "앞에 서려는 %s %d%s(%s) — 초반이 빨라 뒤에서 오는 쪽이 유리" % (who, len(fr), "명" if kind == "c" else "두", _nos(fr))
    if len(fr) == 1:
        return "앞에 설 %s은 %s뿐 — 편하게 끌면 끝까지 버티기 쉬움" % (who, _nos(fr))
    if fr:
        return "%s의 앞자리 싸움 — 먼저 자리를 잡는 쪽이 유리" % _nos(fr)
    return "앞에 서려는 %s이 없어 초반이 느림 — 앞쪽 자리가 유리" % who


COND = {"良": "양호", "稍重": "조금 젖음", "重": "젖음", "不良": "많이 젖음"}


def split_rows(rows):
    """왼쪽 큰 예상평 — (자세히 적는 말, 한 줄로 적는 말). 출전한 말은 빠짐없이 한 화면에 나온다.
    2026-12-27 대표 「6 9번 들어왔는데 9번에 대한 설명이 빠졌다」(미즈사와 5R 9-6-8)."""
    n = len(rows) if len(rows) <= 6 else (5 if len(rows) <= 11 else 4)
    return rows[:n], rows[n:]


def cond(rec):
    """경주 조건 한 줄 — 「1400m · 더트 · 주로 젖음」. 모르는 값은 뺀다."""
    d = _ints([(rec or {}).get("distance")])
    out = ["%dm" % d[0]] if d else []
    if (rec or {}).get("surface"):
        out.append(str(rec["surface"]))
    c = COND.get((rec or {}).get("trackCond"))
    if c:
        out.append("주로 " + c)
    return " · ".join(out)


def _arr(h, key):
    v = h.get(key)
    return list(v) if isinstance(v, (list, tuple)) else []


def _days_off(h, today):
    """직전 출전 뒤 며칠 — 날짜(「26.12.13」)를 못 읽으면 None."""
    try:
        y, m, d = [int(x) for x in str(_arr(h, "debaPastDates")[0]).split(".")]
        n = (today - datetime.date(2000 + y, m, d)).days
        return n if n >= 0 else None
    except (IndexError, ValueError):
        return None


def _notes(n, h, rec, l3, crowded, today):
    """말 한 마리 → (강점 [(무게, 문구)], 조심할 점 [문구]). 저장된 값이 없으면 그 조각을 만들지 않는다."""
    good, bad = [], []
    p = _placings(h)
    top3 = sum(1 for x in p if x <= 3)
    if len(p) >= 3 and top3 == len(p):
        good.append((5, "최근 %d번 모두 3착 안" % len(p)))
    elif len(p) >= 4 and top3 >= 2:
        good.append((top3, "최근 %d번 중 %d번 3착 안" % (len(p), top3)))
    if len(p) >= 4 and p[0] <= 3 and p[0] < min(p[1:]):
        good.append((3, "직전 %d착(최근 최고)" % p[0]))
    if n in l3 and l3[n] <= 3:
        good.append((5 - l3[n], "막판 스피드 %d위" % l3[n]))
    # 과거 5전 상세는 자리가 맞는 배열끼리만 견준다(착순·거리·주로·인기)
    P, D = _arr(h, "debaPastPlacings"), _arr(h, "debaPastDistances")
    d = _ints([rec.get("distance")])
    if d and len(_ints(D)) >= 3 and len(P) == len(D):
        same = [x for x, y in zip(P, D) if y == d[0]]
        ok = sum(1 for x in same if _ints([x]) and x <= 2)
        if not same:
            bad.append("최근 %dm 경험 없음" % d[0])
        elif ok:
            good.append((2 + min(ok, 2), "이 거리 %d번 중 %d번 2착 안" % (len(same), ok)))
    C = _arr(h, "debaPastTrackConds")
    if rec.get("trackCond") in ("重", "不良") and len(P) == len(C):
        wet = [x for x, y in zip(P, C) if y in ("重", "不良") and _ints([x])]
        ok = sum(1 for x in wet if x <= 3)
        if ok:
            good.append((2 + min(ok, 2) * 0.5, "젖은 주로 %s 3착 안" % ("%d번 모두" % ok if ok == len(wet) > 1 else "%d번 중 %d번" % (len(wet), ok))))
        elif len(wet) >= 2:
            bad.append("젖은 주로 %d번 모두 3착 밖" % len(wet))
    O = _arr(h, "debaPastPops")
    if len(P) == len(O):
        up = sum(1 for x, y in zip(P, O) if _ints([x]) and _ints([y]) and x < y)
        if up >= 3:
            good.append((2, "인기보다 잘 뛴 경주 %d번" % up))
    j = _num(h.get("jockeyDistRate")) or _num(h.get("jockeyRate"))
    if j and j >= 40:                        # app.py _place_rate_of = 최근 30경주(이 거리대) 1~3착 비율
        good.append((2.2, "기수 3착 안 %.0f%%" % j))
    s = _style(h, "h")
    if s == "선행" and crowded:
        bad.append("앞자리 경쟁이 심함")
    off = _days_off(h, today)
    if off is not None and off >= 60:
        bad.append("%d일 만의 출전" % off)
    if p and p[0] >= 8:
        bad.append("직전 %d착" % p[0])
    good.sort(key=lambda x: -x[0])
    return good, bad


def _pop_rank(win, sup):
    """인기 순위 {번호: 순위} — 공식 단승이 있으면 단승, 없으면 복승 지지율."""
    w = {int(k): v for k, v in (win or {}).items() if _num(v)}
    if len(w) >= 3:
        return {n: i + 1 for i, n in enumerate(sorted(w, key=lambda n: w[n]))}
    z = {int(k): v for k, v in (sup or {}).items() if _num(v)}
    return {n: i + 1 for i, n in enumerate(sorted(z, key=lambda n: -z[n]))}


def _odds_line(q, win=None, win5=None):
    """배당 한 줄 — 어디에 몰렸나 + 5분 사이 가장 많이 내린 말."""
    if not q:
        return None
    k, v = min(q.items(), key=lambda kv: kv[1])
    k = str(k).replace("+", "-")
    t = "%s번에 몰림(복승 %.1f배)" % (k, v) if v < 5 else ("뚜렷한 인기 없음 — 가장 낮은 복승이 %s번 %.1f배" % (k, v) if v >= 10 else "가장 낮은 복승은 %s번 %.1f배" % (k, v))
    mv = []
    for n, x in (win or {}).items():
        x, o = _num(x), _num((win5 or {}).get(n))
        if x and o and x <= 50 and (o - x) / o >= 0.15:
            mv.append(((o - x) / o, "%s번 단승 %.1f → %.1f배" % (n, o, x)))
    return t + (" · " + max(mv)[1] if mv else "")


def _venue_line(kind, tr, canon):
    r = next((x for x in _venues(tr, kind) if x["venue"] == canon), None)
    a = ((tr or {}).get("all") or {}).get(kind) or {}
    if not r or r.get("pay10") is None or a.get("pay10") is None:
        return None
    x, y = 100 * r["pay10"], 100 * a["pay10"]
    how = "이변이 잦은 곳" if x - y >= 5 else ("인기대로 가는 편" if y - x >= 5 else "평균과 비슷")
    return "%s — 복승 10배 이상 %.0f%% (전체 %.0f%%, 최근 %d경주)" % (how, x, y, r["n"])


def comment(name, rec, q=None, win=None, win5=None, sup=None, facts=None, tr=None, canon=None, today=None):
    """지방경마 예상평 한 쪽 — 출전한 말 전부. 적을 기록이 있는 말이 3두가 안 되면 None."""
    H = _runners(rec)
    live = {int(x) for k in (q or {}) for x in str(k).split("+")}
    if len(live) >= 3:
        H = {n: h for n, h in H.items() if n in live}          # 취소된 말은 뺀다(배당이 없다)
    if len(H) < 3:
        return None
    today = today or datetime.date.today()
    v = sorted((x, n) for x, n in ((_l3(h), n) for n, h in H.items()) if x)
    l3 = {n: i + 1 for i, (_x, n) in enumerate(v)} if len(v) >= max(4, 0.6 * len(H)) else {}
    lead = _front_line(H, "h")
    front = [n for n, h in H.items() if _style(h, "h") == "선행"]
    N = {n: _notes(n, h, rec, l3, bool(lead) and len(front) >= 4, today) for n, h in H.items()}
    pop = _pop_rank(win, sup)
    key = [n for n in (facts or {}).get("key") or [] if n in H]
    dark = [e["h"] for e in (facts or {}).get("dark") or [] if e.get("h") in H]
    buy = [n for n in (facts or {}).get("rec") or [] if n in H]
    # 배당표가 켜진 뒤 = 화면의 유력 → 추천 조합에 든 말 → 복병 → 인기 순 · 그 전 = 출전표 근거가 많은 순(추천과 무관)
    if key:
        order = key + buy + dark + sorted((n for n in H if n not in key + buy + dark), key=lambda n: pop.get(n, 99))
    else:
        order = sorted(H, key=lambda n: (-sum(w for w, _t in N[n][0]), n))
    if sum(1 for g, b in N.values() if g or b) < 3:
        return None
    rows = []
    for n in dict.fromkeys(order):
        g, b = N[n]
        more = ""
        if not g:                                  # 내세울 기록이 없으면 최근 착순을 그대로 적는다
            p = _placings(H[n])
            g = [(0, "최근 %s착" % "-".join(str(x) for x in p) if p else "지난 성적 자료 없음")]
            b = [t for t in b if not t.startswith("직전")]
        elif not b and len(" · ".join(t for _w, t in g[:2])) <= 26:
            more = " · ".join(t for _w, t in g[2:4])
        rows.append({"no": n, "tag": "유력" if n in key else ("추천" if n in buy else ("복병" if n in dark else "")), "style": _style(H[n], "h"),
                     "good": " · ".join(t for _w, t in g[:2]), "more": more,
                     "bad": " · ".join(b[:2]), "pop": pop.get(n), "win": _num((win or {}).get(str(n)))})
    L = [["배당", _odds_line(q, win, win5)], ["경기장", _venue_line("h", tr, canon)]]
    return {"type": "yp", "title": "예상평", "sub": " · ".join(x for x in (name, cond(rec)) if x), "lead": lead,
            "rows": rows, "lines": [x for x in L if x[1]]}


def recap(name, order, said, buy, win=None, win5=None, pop=None):
    """끝난 경주 복기 한 쪽 — 1~3착 말을 발주 전에 어떻게 적었나.
    said = 발주 전 화면에 실제로 띄운 글 {번호: 문장}(기록이 없으면 None) · buy = 발주 전에 보낸 추천에 든 말(없으면 None).
    🔴 결과를 보고 새로 쓴 설명은 넣지 않는다. 추천에 없던 말·설명에서 빠졌던 말은 그대로 적는다."""
    nos = _ints(order)[:3]
    if len(nos) < 3:
        return None
    rows = []
    for i, n in enumerate(nos):
        t = (said or {}).get(n)
        w, o = _num((win or {}).get(str(n))), _num((win5 or {}).get(str(n)))
        odds = ""
        if w:
            odds = "단승 5분 전 %.1f배 → 마감 %.1f배" % (o, w) if o and abs(o - w) / o >= 0.15 else "마감 단승 %.1f배" % w
        if (pop or {}).get(n):
            odds += (" · " if odds else "") + "인기 %d위" % pop[n]
        rows.append({"pos": i + 1, "no": n, "in": None if buy is None else n in buy, "odds": odds,
                     "miss": said is not None and not t,
                     "said": t or ("발주 전 설명에서 빠졌습니다" if said is not None else "발주 전 설명 기록이 없습니다")})
    lead = None
    if buy is not None:
        out = [n for n in nos if n not in buy]
        lead = "3착 안 세 마리 모두 추천에 넣었던 말" if not out else "%s은 추천에 없던 말" % _nos(out)
    return {"type": "rv", "title": "복기", "sub": "%s 결과 %s" % (name, " - ".join(str(n) for n in nos)), "lead": lead, "rows": rows}


def preview(name, rec, q=None, tr=None, canon=None):
    """경륜 예상평 한 쪽. 쓸 문장이 2줄이 안 되면 None."""
    H = _runners(rec)
    if len(H) < 3:
        return None
    L = []
    f = _front_line(H, "c")
    if f:
        L.append(["전개", f])
    g = [x for x in (rec.get("lineGroups") or []) if _ints(x)]
    if len(g) >= 2:
        multi = ["-".join(str(n) for n in x) for x in g if len(x) >= 2]
        solo = [x[0] for x in g if len(x) == 1]
        if multi:
            L.append(["라인", "%s%s" % (" / ".join(multi), (" · 혼자 달림 %s" % _nos(solo)) if solo else "")])
    sc = sorted(((_num(h.get("competScore")), n) for n, h in H.items() if _num(h.get("competScore"))), reverse=True)
    if len(sc) >= 0.7 * len(H) and len(sc) >= 2:
        L.append(["득점", "%d번 %.1f점이 가장 높고 다음은 %d번 %.1f점" % (sc[0][1], sc[0][0], sc[1][1], sc[1][0])])
    rt = sorted(((_num(h.get("rentai")), n) for n, h in H.items() if _num(h.get("rentai"))), reverse=True)
    if len(rt) >= 0.7 * len(H):
        L.append(["연대율", "2착 안에 든 비율은 %d번이 %.0f%%로 최고" % (rt[0][1], rt[0][0])])
    if len(L) < 2:
        return None
    L += [x for x in (["배당", _odds_line(q)], ["경기장", _venue_line("c", tr, canon)]) if x[1]]
    return {"type": "text", "title": "예상평", "sub": name, "rows": L[:6], "foot": ""}


def field_table(kind, name, rec):
    """출전표 한눈에 — 번호별 최근 성적."""
    H = _runners(rec)
    if len(H) < 3:
        return None
    rows = []
    if kind == "c":
        cols = ["번호", "유형", "등급", "득점", "2착 안"]
        for n, h in H.items():
            s, r = _num(h.get("competScore")), _num(h.get("rentai"))
            rows.append([str(n), _style(h, kind) or "-", str(h.get("classGrade") or "-"), "%.1f" % s if s else "-", "%.0f%%" % r if r else "-"])
        best = {3: _best(H, lambda h: _num(h.get("competScore")), max), 4: _best(H, lambda h: _num(h.get("rentai")), max)}
    else:
        cols = ["번호", "유형", "최근 성적 (왼쪽이 직전)", "막판 600m"]
        for n, h in H.items():
            p, v = _placings(h), _l3(h)
            rows.append([str(n), _style(h, kind) or "-", "-".join(str(x) for x in p) or "-", "%.1f초" % v if v else "-"])
        best = {3: _best(H, _l3, min)}
    if sum(1 for r in rows if any(x != "-" for x in r[2:])) < 0.6 * len(rows):
        return None
    return {"type": "table", "title": "출전표 한눈에", "sub": name, "cols": cols, "rows": rows, "no": True,
            "mark": [[list(H).index(n), c] for c, n in best.items() if n],
            "foot": ""}


def _best(H, fn, pick):
    v = {n: fn(h) for n, h in H.items()}
    v = {n: x for n, x in v.items() if x}
    return pick(v, key=v.get) if len(v) >= 3 else None


RES_ROWS = 7


def results(kind, evs):
    """오늘 끝난 경주 — 맞은 것과 빗나간 것을 같이. evs = 최근 것이 앞.
    대표 2026-12-26 「3위 안에 들어간 말을 추천했다는 내용이라도」 → 경주마다 추천한 말이 몇 착이었는지 둘째 줄에 적는다.
    🔴 모든 경주에 같은 기준 · 조합이 빗나간 경주는 빗나감 그대로 · 말 성과는 적중 수에 섞지 않는다.
    e["pk"] = {"n": 추천한 말 수, "in": [{"no","pos","win","pop"}..]} (발주 전 회원 카톡에 든 말만 · live_board._pick_horses)"""
    if not evs:
        return None
    unit = "명" if kind == "c" else "두"
    rows = []
    for e in evs[:RES_ROWS]:
        r = {"race": "%s %sR" % (e["venue"], e["no"]), "order": " - ".join(str(x) for x in e["order"] if x),
             "pay": "복승 %.1f배" % e["resPay"] if _num(e.get("resPay")) else "배당 집계 중", "hit": None, "v": "", "line": "", "in": []}
        if e.get("hasPicks") and e.get("src") == "member":
            r["hit"] = bool(e.get("hit"))
            r["v"] = ("·".join(n for n, k in (("복승", "qHit"), ("삼복승", "tHit")) if e.get(k)) + " 적중").strip() if r["hit"] else "조합 빗나감"
            pk = e.get("pk") or {}
            if pk.get("n"):
                r["line"] = "추천 %d%s 중 %d%s 3착 안" % (pk["n"], unit, len(pk["in"]), unit) if pk["in"] else "추천 %d%s 모두 3착 밖" % (pk["n"], unit)
                for x in pk["in"]:
                    w, o = _num(x.get("win")), _ints([x.get("pop")])
                    r["in"].append({"t": "%d번 %d착" % (x["no"], x["pos"]), "first": x["pos"] == 1, "high": bool(w and w >= 10),
                                    "o": "단승 %.1f배" % w if w else ("인기 %d위" % o[0] if o else "")})
        else:
            r["line"] = "회원 추천을 보내지 않은 경주"
        rows.append(r)
    sent = [r for r in rows if r["hit"] is not None]
    sub = "최근 %d경주" % len(rows)
    if sent:
        sub += " · 조합 적중 %d · 추천한 %s 1착 %d" % (sum(1 for r in sent if r["hit"]), "선수가" if kind == "c" else "말이", sum(1 for r in sent if any(x["first"] for x in r["in"])))
    odds = [x["o"] for r in rows for x in r["in"]]
    foot = "공식 결과 · 발주 전 카톡으로 보낸 추천만"
    if any(o.startswith("단승") for o in odds):
        foot += " · 단승은 발주 직전 공식 배당"
    if any(o.startswith("인기") for o in odds):
        foot += " · 인기는 발주 직전 복승 배당 순"
    return {"type": "res", "title": "오늘 끝난 %s" % NAME[kind], "sub": sub, "rows": rows, "foot": foot}


def _venues(tr, kind):
    return [r for r in (tr or {}).get("venues") or [] if r.get("kind") == kind]


def _period(tr):
    f, t = str((tr or {}).get("from") or ""), str((tr or {}).get("to") or "")
    return "%s ~ %s" % (f[5:].replace("_", "/"), t[5:].replace("_", "/"))


def venue_table(kind, tr):
    """경기장 비교 — 오늘 그 종목 경주가 없을 때."""
    R = _venues(tr, kind)[:9]
    if len(R) < 3:
        return None
    rows = [[r["venue"], "%d" % r["n"], "%.0f%%" % (100 * r["fav"]["p"]) if r.get("fav") else "-",
             "%.1f배" % r["pay_med"] if r.get("pay_med") else "-", "%.0f%%" % (100 * r["pay10"]) if r.get("pay10") is not None else "-"] for r in R]
    return {"type": "table", "title": "%s 경기장 비교" % NAME[kind], "sub": _period(tr), "rows": rows, "mark": [],
            "cols": ["경기장", "경주", "인기 1위 적중", "복승 중간값", "10배 이상"], "foot": "공식 결과 기준"}


def pages(kind, name=None, rec=None, q=None, evs=None, tr=None, canon=None, hl=False, **odds):
    """한 칸이 돌려 보여 줄 쪽 목록 — 예상평·출전표·오늘 결과. 다음 경주가 없을 때만 「고배당 적중」·경기장 비교를 쓴다.
    2026-12-27 대표 「부연 설명이 너무 많다」 — 보는 법·경기장 성격 쪽은 없앴다(경기장은 예상평 안의 한 줄로)."""
    P = []
    if name:
        P += [preview(name, rec, q, tr, canon) if kind == "c" else comment(name, rec, q, tr=tr, canon=canon, **odds),
              field_table(kind, name, rec)]
    P.append(results(kind, evs))
    P = [p for p in P if p]
    if hl and (not name or not P):
        P.append({"type": "hl"})
    return P or [p for p in [venue_table(kind, tr)] if p]
