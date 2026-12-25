# -*- coding: utf-8 -*-
"""카톡 추천 카드 v2 — 「추천 먼저 · 설명은 아래 · 처음 보는 사람도 아는 말」 (2026-12-08 대표 승인 「둘다 승인 진행해」)

순서
  ① 추천(사는 것)   🔒 굳은 경주 표시 · ✅ 복승 · 🎯 삼복승 · 💎 고배당 · 참고 한 줄(🎯 한방 / 🐎 복병 / 💥 고배당)
  ② ━ 왜 이렇게 골랐나   📌 한 줄 그림 · 🚴 팀(경륜) · ✅ 가장 믿는 · 🤝 같이 들어올 · 🐎 복병 · ❌ 뺀 인기 · ⚠ 조심
  ③ 💡 한 줄씩            3등 후보 · 뺀 짝(참고 · 굳은 경주 제외) · 이런 경주 성적  (2026-12-08 「신호 N개」 줄 삭제 · 문구 압축)

🔴 「사라」고 적는 조합(✅·🎯 정식·💎)은 app.py 가 넘겨준 **판정 명단과 같은 것**만 쓴다(받은 것 = 재는 것).
   🐎 복병 / 💥 고배당 / 🎯 한방 한 줄(ref)은 [2026-12-08 대표 「복병 고배당 참고도 넣어」] 사는 조합이다 —
   app.py 가 발송 기록(_KAKAO_SENT · kakao_sent sentRef)에 넣어 판정 명단에 편입한다. 「더 자세히」의 뺀 짝만 참고다.
🔴 환각 금지 — 저장된 값(전적표·라인·배당)에서만 쓴다. 값이 없으면 그 줄을 뺀다.
⚠ 배당은 그 순간 배당판(qm) 값을 먼저 쓴다(명단 항목에 남은 이월 배당은 낡을 수 있다 · 2026-09-05 히스테리시스 이월 배당 사례).
"""
import re

import bet_split as BS
import preview7 as P

# [2026-12-08 대표 「너무 길고 글자가 촘촘하다」] 문구를 짧게 · 칸을 띄운다(내용 기준은 그대로)
GAIT_H = {"선행": "앞에서 달림", "선입": "앞쪽에서 기회 봄", "추입": "뒤에서 추격", "자유": "자리 안 가림"}
GAIT_C = {"선행": "앞에서 끎", "추입": "뒤에서 추격", "자유": "자리 안 가림"}
KIM = {"도주": "앞에서 버텨 이김", "젖히기": "중간에 치고 나가 이김",
       "차입": "막판 추월로 이김", "마크": "앞 선수 뒤에 붙어 감"}
MAX_CHARS = 1800          # 카톡 상한 1,900자 — 넘으면 「더 자세히」부터 줄인다
LOCK_Q = 2.5              # 굳은 경주 표시 문턱(app.LOCKED_RACE_MAX_Q 와 같은 값)
# [2026-12-08 대표 「복병은 빼자 고배당만 넣어」] 🐎 복병 한 장·「왜」의 복병 줄을 끈다 — 30일 소급 회수 경륜 51.5 · 지방 57.8(고배당 69.2·83.1보다 낮다).
#   끄면 그 자리는 💥 고배당 한 장(시장 10배+ 중 가장 싼 참고 짝)이 맡는다. 🔧 되돌리기: SHOW_DARK = True
SHOW_DARK = False
# [2026-12-08 대표 「경륜은 빼고 지방경마만 넣어」] 💥 고배당 한 장은 일본 지방경마(category=japan_local)만 —
#   30일 소급 지방경마 907구좌 회수 89.7 · 3뺀 80.6 ↔ 경륜 1,236구좌 65.9 · 58.9. 중앙·한국은 잰 적이 없어 뺀다.
#   🔧 되돌리기: ALT_CATEGORIES = None (전 종목)
ALT_CATEGORIES = ("japan_local",)
# [2026-12-25 대표 승인 「네, 함께 진행」] 💰 1만원 나눠 사기 — 카드의 사는 복승(✅·💎·💥/🎯)에 1/배당 비례로 금액을 적는다.
#   명단·판정 무변경(조합을 빼거나 더하지 않는다) · 실제 카드 12/11~24 소급: 본전 이상 경주 지방 28.7→41.0% · 경륜 41.6→47.9%
#   (tools/measure_card_split.py). 배당이 하나라도 없거나 복승 1장이면 줄을 뺀다. 🔧 되돌리기: SPLIT_TOTAL = 0
SPLIT_TOTAL = 10000
SPLIT_HEAD = "💰 1만원 나눠 사기"


def _i(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _c(combo):
    try:
        return tuple(sorted(int(x) for x in (combo or [])))
    except (TypeError, ValueError):
        return ()


def _fmt_o(o):
    try:
        o = float(o)
    except (TypeError, ValueError):
        return None
    return ("%.1f" % o) if o > 0 else None


def market_rank(qm):
    w = {}
    for (a, b), o in (qm or {}).items():
        try:
            o = float(o)
        except (TypeError, ValueError):
            continue
        if o <= 0:
            continue
        w[a] = w.get(a, 0.0) + 1.0 / o
        w[b] = w.get(b, 0.0) + 1.0 / o
    if len(w) < 4:
        return {}
    return {no: i + 1 for i, (no, _) in enumerate(sorted(w.items(), key=lambda kv: -kv[1]))}


def easy_frag(t, sport):
    m = re.match(r"(선행|추입|자유|선입)?\s*(도주|젖히기|차입|마크) (\d+)%", t)
    if m:
        return "%s %s%%" % (KIM[m.group(2)], m.group(3))
    m = re.match(r"막판 3F 상위\((\d+)/(\d+)\)", t)
    if m:
        return "막판 속도 %s위(%s마리 중)" % (m.group(1), m.group(2))
    if t == "막판 3F 경주 1위":
        return "막판 속도 1위"
    if t == "코너에서 순위를 끌어올림":
        return "코너에서 치고 올라옴"
    m = re.match(r"연대율 (\d+)%", t)
    if m:
        return "2등 안 %s%%" % m.group(1)
    m = re.match(r"최근 ([\d-]+)", t)
    if m:
        return "최근 " + "·".join(m.group(1).split("-")[:4]) + "등"
    m = re.match(r"직전 (\d+)착", t)
    if m:
        return "지난번 %s등" % m.group(1)
    m = re.match(r"(\d+)m 첫 출전", t)
    if m:
        return "%sm 첫 출전" % m.group(1)
    m = re.match(r"(S\d|A\d|S|A)급", t)
    if m:
        return "%s급" % m.group(1)
    if t in ("선행", "추입", "선입", "자유"):
        return (GAIT_C if sport == "cycle" else GAIT_H).get(t)
    return None


def _why(no, F, sport, k=2):
    out = []
    for t, src, w in sorted(F.get(no, []), key=lambda x: -x[2]):
        if w < 1 or str(t).startswith("시장"):
            continue
        e = easy_frag(t, sport)
        if e and e not in out:
            out.append(e)
        if len(out) >= k:
            break
    return " · ".join(out)


def _team_note(no, lp):
    for q in lp or []:
        c = [_i(x) for x in ((q or {}).get("combo") or [])]
        c = [x for x in c if x is not None]
        if no in c and len(c) >= 2:
            i = c.index(no)
            if i == 0:
                return "같은 팀 %s번을 끌어줌" % "·".join(map(str, c[1:]))
            return "같은 팀 %d번 뒤에 붙음" % c[i - 1]
    return ""


def split_lines(pairs, head=None, note=True):
    """[((a,b), 배당)] → 카톡 줄 목록. 못 나누면 [] (복승 1장 · 배당 결측 · 꺼짐).
    🔴 줄 모양 「a+b N원」은 방송·장부 채점(live_board._split_amounts)이 그대로 읽는다 — 바꾸면 함께 바꾼다."""
    od = {}
    for c, o in pairs or []:
        try:
            od.setdefault(tuple(c), float(o))
        except (TypeError, ValueError):
            return []
    if not SPLIT_TOTAL or len(od) < 2:
        return []
    s = BS.split(od, SPLIT_TOTAL)
    if not s:
        return []
    it = ["%d+%d %s원" % (c[0], c[1], format(s["amt"][c], ",")) for c in od]
    k = 3 if len(it) <= 3 else 2
    out = [head or ("%s (복승 %d장)" % (SPLIT_HEAD, len(it)))]
    out += ["   " + "  ·  ".join(it[i:i + k]) for i in range(0, len(it), k)]
    if note:
        lo = min(s["back"].values()) // 100 * 100
        out.append(("   맞으면 약 %s원 (지금 배당 기준 · 마감 때 달라짐)" if s["cover"]
                    else "   ⚠ 본전 어려움 — 맞아도 약 %s원 (지금 배당 기준)") % format(lo, ","))
    return out


def build(ctx):
    """ctx → {"lines": [...], "dark": 말번호|None, "ref": {...}|None}. 만들 수 없으면 None(app 이 종전 본문으로 간다).

    ctx: title · sport · korea · cp · horses(list) · entries({no: entry}) · dist · qm({(a,b): 배당})
         picks_q([(combo tuple, odds)]) — 판정 명단(사는 복승) · trios([(combo tuple, odds)]) — 정식 삼복승
         trios_ref([(combo tuple, odds)]) — 참고 삼복승 · dia([(combo tuple, odds)]) — 💎(사는 고배당)
         hanbang([(combo tuple, odds)]|None) — 🎯 한방 승부(돈이 흩어진 지방경마) · sig(int) — 그 시점 강한 신호 수
    """
    sp = ctx.get("sport")
    cp = ctx.get("cp") or {}
    qm = ctx.get("qm") or {}
    hs = [h for h in (ctx.get("horses") or []) if isinstance(h, dict)]
    H = {}
    for h in hs:
        n = _i(h.get("no"))
        if n is not None:
            H[n] = h
    ents = ctx.get("entries") or {}
    dist = ctx.get("dist")
    picks = [(c, o) for c, o in (ctx.get("picks_q") or []) if len(c) == 2]
    trios = [(c, o) for c, o in (ctx.get("trios") or []) if len(c) == 3]
    if not picks and not trios:
        return None
    unit = "선수" if sp == "cycle" else "말"
    pair_word = "선수" if sp == "cycle" else "마리"
    mr = market_rank(qm)
    try:
        l3 = P._l3rank(hs)
    except Exception:
        l3 = {}
    F = {}
    for n, h in H.items():
        try:
            F[n] = P.frags(h, ents.get(n), dist, l3, sp, mr)
        except Exception:
            F[n] = []

    def odds_of(c, o=None):
        return _fmt_o(qm.get(c)) or _fmt_o(o)

    lp = cp.get("keirinLinePairs") or []
    # ── 축·상대: 결론 상자 → 없으면 명단에서 가장 많이 나온 말 ──
    sb = cp.get("summaryBox") or {}
    axis = _i(sb.get("axis"))
    partners = [x for x in (_i(v) for v in (sb.get("partners") or [])) if x is not None][:2]
    if axis is None:
        cnt = {}
        for c, _ in picks:
            for x in c:
                cnt[x] = cnt.get(x, 0) + 1
        if not cnt:
            return None
        axis = max(cnt, key=lambda x: (cnt[x], -(mr.get(x) or 99)))
        partners = [x for c, _ in picks for x in c if x != axis][:2]
    inl = {x for c, _ in picks for x in c} | {x for c, _ in trios for x in c} | {axis, *partners}
    for c, _ in (ctx.get("dia") or []):
        inl |= set(c)
    gait = lambda n: str((H.get(n) or {}).get("gait") or "").replace("형", "")

    lk = cp.get("lockedRace") if isinstance(cp.get("lockedRace"), dict) else None
    lo_pair, lo = None, None
    if qm:
        lo_pair, lo = min(qm.items(), key=lambda kv: kv[1])
    if lk and lk.get("fav"):
        lo_pair, lo = _c(lk["fav"]), (lk.get("lo") or lo)

    # ═══ ① 추천 ═══
    def _qline(cs):
        # 복승은 한 줄에 3개까지(폰에서 줄이 넘치지 않게)
        items = ["%d+%d %s배" % (c[0], c[1], odds_of(c, o) or "?") for c, o in cs]
        k = 3 if len(items) <= 3 else (len(items) + 1) // 2      # 4장 = 2+2 · 5장 = 3+2 · 6장 = 3+3
        return ["   " + "  ·  ".join(items[i:i + k]) for i in range(0, len(items), k)]

    rec = [ctx.get("title") or "[적중왕]", ""]
    locked_show = lo is not None and lo < LOCK_Q and lo_pair
    if locked_show:
        rec.append("🔒 굳은 경주 — %d·%d번에 돈이 몰렸습니다" % (lo_pair[0], lo_pair[1]))
        rec.append("")
    if lk and sp == "cycle" and len(picks) == 1:
        c, o = picks[0]
        rec.append("✅ 복승 1장  %d+%d  %s배  ← 금액은 여기에" % (c[0], c[1], odds_of(c, o) or "?"))
        if trios:
            rec.append("🎯 3등 노림 삼복승 %d장 (소액)" % len(trios))
            rec.append("   " + "  ·  ".join("+".join(map(str, t)) for t, _ in trios))
    else:
        if picks:
            rec.append("✅ 복승 %d장" % len(picks))
            rec += _qline(picks)
        for t, o in trios:
            _o = _fmt_o(o)
            rec.append("🎯 삼복승  %s%s" % ("+".join(map(str, t)), ("  %s배" % _o) if _o else ""))
    for c, o in (ctx.get("dia") or [])[:1]:
        rec.append("💎 고배당 한 장 (소액)  %d+%d  %s배" % (c[0], c[1], odds_of(c, o) or "?"))
    for t, o in (ctx.get("trios_ref") or [])[:1]:
        _o = _fmt_o(o)
        rec.append("· 삼복승 참고  %s%s" % ("+".join(map(str, t)), ("  %s배" % _o) if _o else ""))

    # 복병(설명은 ②에서) — 시장이 덜 사는데 근거가 있는 말
    dark, dwhy = None, None
    ct = None
    try:
        ct = cp.get("confTop1")
        ct = _i(ct.get("no") if isinstance(ct, dict) else ct)
        # 인기 3번째 안쪽 말은 「복병」이라 부르지 않는다(③ 뺀 인기 쪽에서 설명한다)
        if ct is not None and ct not in inl and ct in H and (mr.get(ct) or 99) >= 4:
            dark, dwhy = ct, "우리 점수 1위 · 인기 %s위" % mr.get(ct, "?")
    except Exception:
        pass
    if dark is None:
        for e in (cp.get("darkHorsePicks") or []):
            n = _i((e or {}).get("no"))
            if n is None or n in inl or (mr.get(n) or 99) < 4:
                continue
            if e.get("smartMoney"):
                dark, dwhy = n, "직전에 큰돈이 조용히 들어옴"
                break
            if (_i(e.get("anomCount")) or 0) >= 1:
                dark, dwhy = n, "배당이 이상하게 %d번 움직임" % _i(e.get("anomCount"))
                break
    if not SHOW_DARK:
        dark, dwhy = None, None
    ref = None
    hb = ctx.get("hanbang")
    if hb:
        rec.append("🎯 한방 승부 (소액)  " + "  ·  ".join(
            "%d+%d %s배" % (c[0], c[1], odds_of(c, o) or "?") for c, o in hb))
        rec.append("   돈이 흩어진 경주 · 맞히기 어렵고 배당 큼 · 시험 중")
        ref = {"kind": "hanbang", "combos": [list(c) for c, _ in hb], "odds": [_fmt_o(qm.get(c)) or _fmt_o(o) for c, o in hb]}
    elif not ctx.get("dia"):
        if dark is not None:
            pr = tuple(sorted((axis, dark)))
            o = odds_of(pr)
            if o:
                rec.append("🐎 복병 한 장 (소액)  %d+%d  %s배" % (pr[0], pr[1], o))
                ref = {"kind": "dark", "combos": [list(pr)], "odds": [o]}
        _alt_ok = (ALT_CATEGORIES is None
                   or (sp != "cycle" and not ctx.get("korea") and str(ctx.get("category") or "") in ALT_CATEGORIES))
        if ref is None and _alt_ok:
            have = {c for c, _ in picks}
            alt = []
            for k in ("dropKeyRef", "keyPairsRef", "quinellaRef"):
                for x in (cp.get(k) or []):
                    if isinstance(x, dict) and x.get("combo"):
                        c = _c(x["combo"])
                        o = qm.get(c)
                        if len(c) == 2 and o and o >= 10 and c not in have:
                            alt.append((o, c))
            if alt:
                o, c = min(alt)
                rec.append("💥 고배당 한 장 (소액)  %d+%d  %.1f배" % (c[0], c[1], o))
                ref = {"kind": "alt", "combos": [list(c)], "odds": ["%.1f" % o]}

    # 💰 금액 — 사는 복승 전부(삼복승은 배당이 비는 날이 많아 넣지 않는다)
    sl = split_lines([(c, odds_of(c, o)) for c, o in picks + list((ctx.get("dia") or [])[:1])]
                     + list(zip([tuple(c) for c in ((ref or {}).get("combos") or [])], (ref or {}).get("odds") or [])))
    if sl and ctx.get("split", True):
        rec += [""] + sl

    # ═══ ② 왜 이렇게 골랐나 ═══
    out = ["", "━ 왜 이렇게 골랐나"]
    try:
        front = [n for n in [axis] + partners if gait(n) == "선행"]
        back = [n for n in [axis] + partners if gait(n) in ("추입", "선입")]
        if front and back:
            pic = "%s번이 끌고 %s번이 따라붙는 그림" % ("·".join(map(str, front)), "·".join(map(str, back)))
        elif front:
            pic = "%s번이 앞에서 버티는 그림" % "·".join(map(str, front))
        elif back:
            pic = "앞이 무너지면 %s번이 치고 올라오는 그림" % "·".join(map(str, back))
        elif partners:
            pic = "%d번 중심 · 상대 %s번" % (axis, "·".join(map(str, partners)))
        else:
            pic = "%d번 중심" % axis
        pa = (cp.get("paceAnalysis") or {}).get("counts") or {}
        if sp != "cycle" and (_i(pa.get("선행")) or 0) >= 4:
            pic += " (앞에 서려는 말 %d마리 · 초반 빠름)" % _i(pa.get("선행"))
        out.append("📌 " + pic)
    except Exception:
        pass
    if sp == "cycle" and lp:
        teams = " / ".join("-".join(str(x) for x in ((q or {}).get("combo") or [])) for q in lp if (q or {}).get("combo"))
        if teams:
            out.append("🚴 팀  %s (팀끼리 붙어 달림)" % teams)
    _wa = _why(axis, F, sp)
    if sp == "cycle" and _team_note(axis, lp):
        _wa = " · ".join(x for x in (_team_note(axis, lp), _wa) if x)
    _pop = ("인기 %d위" % mr[axis]) if mr.get(axis) else ""
    out.append("✅ %d번  %s" % (axis, " · ".join(x for x in (_wa, _pop) if x) or "배당판에서 많이 삼"))
    for n in partners:
        w = " · ".join(x for x in ((_team_note(n, lp) if sp == "cycle" else ""), _why(n, F, sp, 1)) if x)
        out.append("🤝 %d번  %s" % (n, w or "같이 들어올 %s" % unit))
    if dark is not None:
        out.append("🐎 %d번  복병 · %s" % (dark, dwhy))
    inv = [n for n, _ in sorted(mr.items(), key=lambda kv: kv[1])]
    # 카드 위쪽에 이미 보인 말(삼복승 참고 · 💥/🎯 한 장)은 「뺀 인기말」로 쓰지 않는다 — 앞뒤 모순 방지
    shown = {x for t, _ in (ctx.get("trios_ref") or [])[:1] for x in t}
    shown |= {x for c in ((ref or {}).get("combos") or []) for x in c}
    cut = [n for n in inv[:3] if n not in inl and n != dark and n not in shown]
    locked_keirin = bool(lk and sp == "cycle")
    cut_n = None
    if cut and not locked_keirin:          # 굳은 경륜은 아래 💡 한 줄로 설명한다(같은 선수를 두 번 쓰지 않는다)
        n = cut_n = cut[0]
        r = []
        if n == ct:
            r.append("우리 점수는 높지만 조합에서 뺌")
        try:
            rp = P._placings(H.get(n) or {})
            if rp and rp[0] >= 5:
                r.append("지난번 %d등" % rp[0])
        except Exception:
            pass
        pa = (cp.get("paceAnalysis") or {}).get("counts") or {}
        if sp != "cycle" and (_i(pa.get("선행")) or 0) >= 4 and gait(n) == "선행":
            r.append("앞에 말이 많아 버티기 어려움")
        out.append("❌ %d번(인기 %d위) 뺌  %s" % (n, mr.get(n), " · ".join(r) or "우리 점수 낮음"))
    risk = []
    for n in [axis] + partners:
        for t, src, w in F.get(n, []):
            if w < 0 and easy_frag(t, sp):
                risk.append("%d번 %s" % (n, easy_frag(t, sp)))
    if risk:
        out.append("⚠ 조심  " + " · ".join(risk[:2]))

    # ═══ ③ 참고(💡) — 「더 자세히」 머리를 없애고 한 줄씩 ═══
    det = []
    trio_in = {x for c, _ in trios for x in c}
    for n in inv[:4]:
        if n in (axis, *partners) or n == dark or n == cut_n:
            continue
        if locked_keirin and n in trio_in:
            continue
        w = " · ".join(x for x in ((_team_note(n, lp) if sp == "cycle" else ""), _why(n, F, sp, 1)) if x)
        if locked_keirin:
            det.append("%d번(인기 %d위)은 3등에 와도 배당이 작아 삼복승에서 뺌%s"
                       % (n, mr[n], " · 우리 점수는 1위" if n == ct else ""))
        else:
            det.append("3등 후보 %d번(인기 %d위)%s" % (n, mr[n], ("  " + w) if w else ""))
        break
    # [2026-12-08 대표] 굳은 경주는 「1장만」이므로 뺀 짝 참고를 싣지 않는다(1+2 15.9배처럼 인기끼리도 아니었다)
    if not locked_keirin:
        recd = {c for c, _ in picks} | {tuple(x) for x in ((ref or {}).get("combos") or [])}
        kp = []
        for x in (cp.get("keyPairsRef") or []):
            if not isinstance(x, dict) or not x.get("combo"):
                continue
            c = _c(x["combo"])
            if len(c) != 2 or c in recd:
                continue
            o = odds_of(c, x.get("odds"))
            if o:
                kp.append("%d+%d %s배" % (c[0], c[1], o))
        if kp:
            det.append("추천에서 뺀 짝(참고)  %s" % "  ·  ".join(kp[:2]))
    # [2026-12-08 대표] 「돈이 크게 몰린 신호 N개」 줄은 뺀다 — 경주마다 같은 숫자(5)가 나와 회원에게 뜻이 없었다(원칙 18)
    if sp == "cycle" and lo is not None and lo < 2.0:
        det.append("이런 경륜(최저 복승 2배 미만) 9~11월 적중 10번 중 7번 · 배당은 낮음")
    out += ["💡 " + x for x in det]

    foot = ["", "※ 복승 = 두 %s가 1·2등 (순서 무관)" % pair_word]
    if trios or ctx.get("trios_ref"):
        foot[-1] += " · 삼복승 = 세 %s가 1·2·3등" % pair_word
    lines = rec + out
    # 길이 상한 — 💡 → 「왜」 끝줄 순으로 줄인다(추천 블록은 자르지 않는다)
    while len("\n".join(lines + foot)) > MAX_CHARS and len(lines) > len(rec):
        lines.pop()
    return {"lines": lines + foot, "dark": dark, "ref": ref, "split": bool(sl and ctx.get("split", True))}
