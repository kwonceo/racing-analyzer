# -*- coding: utf-8 -*-
"""방송 대기 칸 읽을거리 (2026-12-26 대표 「30분이나 남았는데 옆칸을 다 채워서 안 좋다 · 예상문이나 다른 콘텐츠를」)

live_board.py 가 발주 10분 넘게 남은 칸에 돌려 보여 줄 쪽(page)을 만든다. 파일을 읽지 않는 순수 함수만 둔다.

  text   이름표 + 문장      예상문 · 보는 법
  table  표                출전표 한눈에 · 경기장 비교
  res    두 줄 묶음          오늘 결과(조합 결과 + 추천한 말의 착순)
  stats  큰 숫자 + 막대     경기장 성격

🔴 저장된 값에서만 쓴다. 값이 없으면 그 줄을 뺀다(preview7 과 같은 규칙).
🔴 축·추천 조합은 쓰지 않는다 — 회원 카톡(발주 5분 전)이 먼저다. 여기 문장은 출전표 사실과 공식 배당뿐이다.
"""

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
    for k in ("pastPlacings", "recentPlacings", "keirinPlacings", "debaPastPlacings"):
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
    who = "선수가" if kind == "c" else "말이"
    if len(fr) >= (3 if kind == "c" else 4):
        return "앞에서 끄는 %s %s으로 많습니다. 자리 다툼이 길어지면 뒤에서 오는 쪽에 기회가 생깁니다." % (who, _nos(fr))
    if len(fr) == 1:
        return "앞에서 끄는 %s %s뿐입니다. 편하게 앞자리를 잡으면 끝까지 버티기 쉬운 흐름입니다." % (who, _nos(fr))
    if fr:
        return "앞에서 끄는 %s %s입니다. 누가 먼저 앞자리를 잡는지가 볼거리입니다." % ("선수는" if kind == "c" else "말은", _nos(fr))
    return "앞에서 끄는 유형이 보이지 않습니다. 초반이 느리게 흐를 수 있습니다."


def preview(kind, name, rec, q=None):
    """출전표 → 예상문 한 쪽. 쓸 문장이 2줄이 안 되면 None."""
    H = _runners(rec)
    if len(H) < 3:
        return None
    L = []
    f = _front_line(H, kind)
    if f:
        L.append(["전개", f])
    if kind == "c":
        g = [x for x in (rec.get("lineGroups") or []) if _ints(x)]
        if len(g) >= 2:
            multi = ["-".join(str(n) for n in x) for x in g if len(x) >= 2]
            solo = [x[0] for x in g if len(x) == 1]
            if multi:
                L.append(["라인", "함께 달리는 줄은 %s%s." % (" / ".join(multi), ("이고, %s은 혼자 달립니다" % _nos(solo)) if solo else "입니다")])
        sc = sorted(((_num(h.get("competScore")), n) for n, h in H.items() if _num(h.get("competScore"))), reverse=True)
        if len(sc) >= 0.7 * len(H) and len(sc) >= 2:
            L.append(["득점", "경주 득점은 %d번이 %.1f점으로 가장 높고, %d번이 %.1f점으로 뒤를 잇습니다." % (sc[0][1], sc[0][0], sc[1][1], sc[1][0])])
        rt = sorted(((_num(h.get("rentai")), n) for n, h in H.items() if _num(h.get("rentai"))), reverse=True)
        if len(rt) >= 0.7 * len(H):
            L.append(["연대율", "2착 안에 든 비율은 %d번이 %.0f%%로 가장 높습니다." % (rt[0][1], rt[0][0])])
    else:
        P = {n: _placings(h) for n, h in H.items()}
        good = sorted(((sum(1 for x in p if x <= 3), -n) for n, p in P.items() if len(p) >= 4), reverse=True)
        if good and good[0][0] >= 3:
            top = sorted(-n for g_, n in good if g_ == good[0][0])[:3]
            if len(top) == 1:
                t = "%s은 최근 %d번 중 %d번을 3착 안으로 달렸습니다." % (_nos(top), len(P[top[0]]), good[0][0])
            else:
                t = "%s은 최근 5번 안에서 3착 안에 %d번씩 들었습니다." % (_nos(top), good[0][0])
            L.append(["요즘 성적", t])
        l3 = sorted((v, n) for v, n in ((_l3(h), n) for n, h in H.items()) if v)
        if len(l3) >= max(4, 0.6 * len(H)):
            L.append(["막판 힘", "마지막 600m는 %d번이 최근 평균 %.1f초로 가장 빠르고, 다음은 %d번 %.1f초입니다." % (l3[0][1], l3[0][0], l3[1][1], l3[1][0])])
        up = [n for n, p in P.items() if len(p) >= 4 and p[0] <= 3 and p[0] < min(p[1:])]
        if up:
            L.append(["오름세", "%s은 직전 경주가 최근 성적 중 가장 좋았습니다(%s)." % (
                _nos(up[:3]), " · ".join("%d번 %d착" % (n, P[n][0]) for n in up[:3]))])
        d = _ints([rec.get("distance")])
        if d:
            new = [n for n, h in H.items() if len(_ints(h.get("pastDistances"))) >= 3 and d[0] not in _ints(h.get("pastDistances"))]
            if new and len(new) <= len(H) / 2:
                L.append(["살필 점", "%s은 최근 경주에 %dm 기록이 없습니다. 거리가 맞는지 지켜볼 만합니다." % (_nos(new[:4]), d[0])])
    if q:
        k, v = min(q.items(), key=lambda kv: kv[1])
        L.append(["현재 배당", "지금 가장 낮은 복승은 %s번 %.1f배입니다. 발주가 가까워지면 달라질 수 있습니다." % (str(k).replace("+", "-"), v)])
    if len(L) < 2:
        return None
    return {"type": "text", "title": "미리 보는 예상문", "sub": name, "rows": L[:6],
            "foot": "출전표와 공식 배당으로 쓴 설명입니다 · 추천은 발주 5분 전에 나옵니다"}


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
            "foot": "노란 글자는 그 칸에서 가장 좋은 기록입니다" + ("" if kind == "c" else " · 막판 600m는 최근 3번 평균")}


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


def venue_card(kind, tr, canon, label):
    """이 경기장의 성격 — 최근 60일 공식 결과. canon = 별칭을 합친 이름."""
    r = next((x for x in _venues(tr, kind) if x["venue"] == canon), None)
    if not r:
        return None
    a = ((tr or {}).get("all") or {}).get(kind) or {}
    S = []

    def add(k, v, base, unit, fmt, top):
        if v is None or base is None:
            return
        S.append({"k": k, "v": fmt % v + unit, "b": fmt % base + unit, "p": round(100 * min(1, v / top)), "bp": round(100 * min(1, base / top))})
    fav = r.get("fav") or {}
    add("인기 1위 복승이 맞은 비율", 100 * fav["p"] if fav.get("p") is not None else None, 100 * a["fav"] if a.get("fav") else None, "%", "%.0f", 60.0)
    add("1·2착 복승 배당 (중간값)", r.get("pay_med"), a.get("pay_med"), "배", "%.1f", 20.0)
    add("10배 이상 나온 비율", 100 * r["pay10"] if r.get("pay10") is not None else None, 100 * a["pay10"] if a.get("pay10") is not None else None, "%", "%.0f", 100.0)
    if kind == "c":
        for s, lab in (("도주", "앞에서 버텨 이긴 비율"), ("추입", "뒤에서 잡아 이긴 비율")):
            v, b = (r.get("kima") or {}).get(s), (a.get("kima") or {}).get(s)
            add(lab, 100 * v if v is not None else None, 100 * b if b is not None else None, "%", "%.0f", 80.0)
    if len(S) < 2:
        return None
    return {"type": "stats", "title": "%s 경기장은 이런 곳" % label, "sub": "%s · %d경주" % (_period(tr), r["n"]), "stats": S,
            "foot": "흰 선은 %s 전체 평균 · 지난 기록이며 앞으로의 결과를 뜻하지 않습니다" % NAME[kind]}


def venue_table(kind, tr):
    """경기장 비교 — 오늘 그 종목 경주가 없을 때."""
    R = _venues(tr, kind)[:9]
    if len(R) < 3:
        return None
    rows = [[r["venue"], "%d" % r["n"], "%.0f%%" % (100 * r["fav"]["p"]) if r.get("fav") else "-",
             "%.1f배" % r["pay_med"] if r.get("pay_med") else "-", "%.0f%%" % (100 * r["pay10"]) if r.get("pay10") is not None else "-"] for r in R]
    return {"type": "table", "title": "%s 경기장 비교" % NAME[kind], "sub": _period(tr), "rows": rows, "mark": [],
            "cols": ["경기장", "경주", "인기 1위 적중", "복승 중간값", "10배 이상"], "foot": "공식 결과 기준 · 지난 기록이며 앞으로의 결과를 뜻하지 않습니다"}


GUIDE = {
    "c": [["선행", "앞에서 줄을 끌며 끝까지 버티는 선수입니다."],
          ["젖히기", "뒤에 있다가 마지막 바퀴에서 한 번에 앞지르는 방법입니다."],
          ["추입", "앞 선수 바로 뒤에서 힘을 아끼다 결승선 앞에서 잡습니다."],
          ["라인", "같은 지역 선수끼리 줄을 지어 달립니다. 줄이 셋 이상이면 선행 다툼이 잦습니다."],
          ["복승", "1착과 2착 두 선수를 순서 없이 맞히는 방식입니다."]],
    "h": [["선행", "초반부터 앞자리에서 달리는 말입니다. 앞에 갈 말이 적을수록 편합니다."],
          ["추격", "뒤에서 힘을 아끼다 마지막 직선에서 올라오는 말입니다."],
          ["막판 600m", "결승선 앞 600m를 달린 시간입니다. 짧을수록 마지막 힘이 좋습니다."],
          ["배당", "낮을수록 많은 사람이 고른 조합입니다. 발주 직전 1~2분에 가장 많이 움직입니다."],
          ["복승", "1착과 2착 두 말을 순서 없이 맞히는 방식입니다."]],
}


def guide(kind):
    return {"type": "text", "title": "%s 이렇게 보세요" % NAME[kind], "sub": "처음 오신 분께", "rows": GUIDE[kind], "foot": "배당표는 발주 10분 전에 자동으로 켜집니다"}


def pages(kind, name=None, rec=None, q=None, evs=None, tr=None, canon=None, label=None, hl=False):
    """한 칸이 돌려 보여 줄 쪽 목록. hl=True 면 「고배당 적중」 쪽 자리를 넣는다(내용은 화면의 hlBoard)."""
    P = []
    if name:
        P += [preview(kind, name, rec, q), field_table(kind, name, rec), venue_card(kind, tr, canon, label)]
    else:
        P.append(venue_table(kind, tr))
    P.append(results(kind, evs))
    if hl:
        P.append({"type": "hl"})
    P.append(guide(kind))
    return [p for p in P if p]
