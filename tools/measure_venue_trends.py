# -*- coding: utf-8 -*-
"""경기장 경향 카드 — 경기장마다 「어떤 말·선수가 들어오나」 (읽기 전용 · 2026-12-11)

대표 2026-12-11 「진행해」(reports/쌓인 데이터로 할 수 있는 것 2026-12-08.md #6)
목적: 예상평·방송·유튜브의 **설명 재료**. 예측 우위를 주장하지 않는다(시장이 이미 반영하는지는 따로 잰다).

재는 것
  경륜  ⓐ 1착 決まり手(逃げ·捲り·差し·マーク) 비율  ⓑ 1착 선수 신고 각질(逃·両·追) — 출주 비중 대비 배수
  지방  ⓐ 1·2착 말의 각질(선행형·추격형·평지형…) — 출주 비중 대비 배수  ⓑ 마번 안쪽⅓·바깥쪽⅓ 1·2착 비중
  공통  ⓒ 5분 전 시장 최저 복승 적중률(인기 신뢰도)  ⓓ 정답 복승 공식 배당 중앙 · 10배+ 비율(거칠기)
원칙
  · 원칙 30: 각질은 결손이 있다 → 경기장마다 **보유율**을 함께 낸다. 보유율 70% 미만이면 그 칸은 「판정 불가」
  · 원칙 1: 경주 수 n<40 경기장은 빼고, 배수는 이항 95% 구간이 1을 벗어날 때만 ★ 표시
  · 원칙 25: 경기장 토큰은 확장 별칭표(chrome-extension/track_alias.js = app.py _TRACK_GROUPS)로 합친다
  · 원칙 16: 파일은 날짜 접두로만 고른다
사용: python tools/measure_venue_trends.py 2026_10_12 2026_12_10 [--md 출력.md] [--json 출력.json]
"""
import os, sys, io, re, json, glob, gzip, math, argparse, collections, statistics as st

ROOT = os.environ.get("LIVE_BOARD_BASE") or "C:/Users/Administrator/Desktop/경마분석서버"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OFFICIAL_SRC = {"oddspark", "netkeiba", "keirinjp", "keirin.jp", "keiba.go.jp", "keiba"}
KIMA = {"逃げ": "도주", "捲り": "젖히기", "差し": "추입", "マーク": "마크"}


def jload(p):
    for q in (p, p + ".gz"):
        if os.path.exists(q):
            try:
                return json.load(gzip.open(q, "rt", encoding="utf-8") if q.endswith(".gz") else io.open(q, encoding="utf-8"))
            except Exception:
                return None
    return None


def alias_map():
    try:
        s = io.open(os.path.join(HERE, "chrome-extension", "track_alias.js"), encoding="utf-8").read()
        return json.loads(re.search(r"KB_TRACK_ALIAS\s*=\s*(\{.*?\});", s, re.S).group(1))
    except Exception:
        return {}


AL = alias_map()


def venue(tok, kind=None):
    if kind == "c":       # 경륜은 종목이 이미 갈렸으므로 「…경륜」 꼬리표(이중소속 분리용)를 떼어 같은 경륜장을 합친다
        tok = re.sub(r"경륜$", "", tok)
        tok = {"小松島": "고마쓰시마"}.get(tok, tok)
    return AL.get(tok, AL.get(tok.lower(), tok))


def qmap(q):
    m = {}
    try:
        it = q.items() if isinstance(q, dict) else [("+".join(map(str, e["combo"])), e["odds"]) for e in q]
        for k, v in it:
            ns = tuple(sorted(int(x) for x in str(k).replace("-", "+").split("+")))
            o = float(v)
            if o > 0 and len(ns) == 2:
                m[ns] = min(o, m.get(ns, o))
    except Exception:
        pass
    return m


def t5(oh):
    best = None
    for s in (oh.get("archive_snapshots") or []) + (oh.get("snapshots") or []):
        if not isinstance(s, dict) or not s.get("quinella"):
            continue
        if s.get("odds_suspect") or s.get("baseline_reset") or s.get("next_race_blocked"):
            continue
        src = str(s.get("source") or s.get("src") or "")
        if src and src not in OFFICIAL_SRC:
            continue
        mb = s.get("minutes_before")
        if isinstance(mb, (int, float)) and 4 <= mb <= 6:
            best = s
    return best


def ratio_ci(hit, n, base):
    """관측 비율 hit/n 의 기대(base) 대비 배수 + 95% 구간(Wilson)."""
    if not n or not base:
        return None
    p = hit / n
    z = 1.96
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"x": p / base, "lo": (c - h) / base, "hi": (c + h) / base, "p": p, "n": n, "hit": hit}


def collect(d0, d1):
    V = collections.defaultdict(lambda: {"kind": None, "n": 0, "fav_n": 0, "fav_hit": 0, "pays": [],
                                         "kima": collections.Counter(), "kima_n": 0,
                                         "sty_field": collections.Counter(), "sty_win": collections.Counter(),
                                         "sty_top2": collections.Counter(), "sty_cov": [0, 0],
                                         "gate_top2": collections.Counter(), "gate_field": collections.Counter(),
                                         "dates": set()})
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "analysis_log", "2026_*.json*"))):
        b = os.path.basename(f).replace(".gz", "")[:-5]
        if not (d0 <= b[:10] <= d1):
            continue
        a = jload(f.replace(".gz", ""))
        if not a:
            continue
        sp, cat = a.get("sport"), str(a.get("category") or "")
        kind = "c" if sp == "cycle" else ("h" if (sp == "horse" and cat == "japan_local") else None)
        if not kind:
            continue
        res = a.get("result") or {}
        try:
            w1, w2 = int(res["1st"]), int(res["2nd"])
        except Exception:
            continue
        tok = b[11:].rsplit("_", 1)[0]
        v = V[(kind, venue(tok, kind))]
        v["kind"] = kind
        v["n"] += 1
        v["dates"].add(b[:10])
        top2 = tuple(sorted((w1, w2)))
        pay = (res.get("payouts") or {}).get("quinella")
        try:
            pay = float(pay)
            if pay > 0:
                v["pays"].append(pay)
        except Exception:
            pass
        oh = jload(os.path.join(ROOT, "data", "odds_history", b + ".json"))
        s5 = t5(oh) if oh else None
        board_nos = set()
        if s5:
            qm = qmap(s5.get("quinella"))
            for c in qm:
                board_nos.update(c)
            if qm:
                v["fav_n"] += 1
                v["fav_hit"] += min(qm, key=qm.get) == top2
        ents = [e for e in ((a.get("raw_profile") or {}).get("entries") or []) if isinstance(e, dict) and e.get("no")]
        nos = sorted(int(e["no"]) for e in ents)
        field = len(nos) or int((a.get("raw_profile") or {}).get("fieldSize") or 0)
        if kind == "c":
            km = res.get("winKimarite")
            if km in KIMA:
                v["kima"][KIMA[km]] += 1
                v["kima_n"] += 1
            key = "declaredStyle"
            lab = {"逃": "자력(逃)", "両": "자력·추입(両)", "追": "추입(追)"}
        else:
            key = "styleType"
            lab = None
        have = [e for e in ents if e.get(key)]
        v["sty_cov"][0] += len(have)
        v["sty_cov"][1] += len(ents)
        if ents and len(have) == len(ents):     # 그 경주 전원 보유일 때만 비중 계산(원칙 30 — 결손 경주를 섞지 않는다)
            for e in ents:
                s = lab.get(e[key], e[key]) if lab else e[key]
                v["sty_field"][s] += 1
                if int(e["no"]) == w1:
                    v["sty_win"][s] += 1
                if int(e["no"]) in (w1, w2):
                    v["sty_top2"][s] += 1
            v["sty_field"]["_races"] += 1
        # 🔴 마번대 출주 수는 배당판(5분 전 공식 복승판에 나온 마번)으로만 센다.
        #    출마표 부분수집 경주에서 「이긴 바깥 마번만 분모에 들어가는」 생존 편향이 1차 측정에서 바깥 ×1.1~1.5 를 만들었다(원칙 30)
        bf = sorted(board_nos)
        if kind == "h" and len(bf) >= 6 and w1 in board_nos and w2 in board_nos and bf == list(range(1, len(bf) + 1)):
            field = len(bf)
            v["gate_races"] = v.get("gate_races", 0) + 1
            third = field / 3.0
            for no in range(1, field + 1):
                g = "안쪽" if no <= third else ("바깥" if no > field - third else "가운데")
                v["gate_field"][g] += 1
                if no in (w1, w2):
                    v["gate_top2"][g] += 1
    return V


def summarize(V, n_min=40):
    out = []
    tot = {"c": {"fav": [0, 0], "pays": []}, "h": {"fav": [0, 0], "pays": []}}
    for (k, vn), v in V.items():
        tot[k]["fav"][0] += v["fav_hit"]
        tot[k]["fav"][1] += v["fav_n"]
        tot[k]["pays"] += v["pays"]
    for (k, vn), v in sorted(V.items(), key=lambda x: (x[0][0], -x[1]["n"])):
        if v["n"] < n_min:
            continue
        r = {"kind": k, "venue": vn, "n": v["n"], "days": len(v["dates"])}
        base_fav = tot[k]["fav"][0] / tot[k]["fav"][1] if tot[k]["fav"][1] else None
        r["fav"] = ratio_ci(v["fav_hit"], v["fav_n"], base_fav)
        P = v["pays"]
        r["pay_med"] = st.median(P) if P else None
        r["pay10"] = (sum(1 for x in P if x >= 10) / len(P)) if P else None
        r["pay_n"] = len(P)
        cov = v["sty_cov"][0] / v["sty_cov"][1] if v["sty_cov"][1] else 0
        r["sty_cov"] = cov
        r["sty_races"] = v["sty_field"]["_races"]
        sty = {}
        nr = v["sty_field"]["_races"]
        if cov >= 0.7 and nr >= n_min:
            fld = sum(c for s, c in v["sty_field"].items() if s != "_races")
            for s, c in v["sty_field"].items():
                if s == "_races" or c < 20:
                    continue
                share = c / fld
                # 1착: 경주당 1두 → 기대 = 출주 비중 · 1·2착: 경주당 2두 → 기대 = 출주 비중
                sty[s] = {"share": share, "win": ratio_ci(v["sty_win"][s], nr, share),
                          "top2": ratio_ci(v["sty_top2"][s], 2 * nr, share)}
        r["style"] = sty
        if k == "c" and v["kima_n"] >= n_min:
            r["kima"] = {s: v["kima"][s] / v["kima_n"] for s in KIMA.values()}
            r["kima_n"] = v["kima_n"]
        if k == "h" and v["gate_field"]:
            gf = sum(v["gate_field"].values())
            r["gate"] = {g: ratio_ci(v["gate_top2"][g], 2 * v.get("gate_races", 0), v["gate_field"][g] / gf) for g in ("안쪽", "가운데", "바깥")}
        out.append(r)
    allk = {}
    for k in ("c", "h"):
        F, Wn, nr = collections.Counter(), collections.Counter(), 0
        for (kk, vn), v in V.items():
            if kk != k:
                continue
            nr += v["sty_field"]["_races"]
            for st_, c in v["sty_field"].items():
                if st_ != "_races":
                    F[st_] += c
            Wn.update(v["sty_win"])
        fld = sum(F.values())
        style_all = {st_: (Wn[st_] / nr) / (c / fld) for st_, c in F.items() if nr and fld and c >= 50}
        P = tot[k]["pays"]
        allk[k] = {"fav": (tot[k]["fav"][0] / tot[k]["fav"][1]) if tot[k]["fav"][1] else None,
                   "fav_n": tot[k]["fav"][1], "pay_med": st.median(P) if P else None,
                   "pay10": (sum(1 for x in P if x >= 10) / len(P)) if P else None, "style_win": style_all}
        ks = [V[x]["kima"] for x in V if x[0] == "c"] if k == "c" else []
        if ks:
            c = collections.Counter()
            for x in ks:
                c.update(x)
            n = sum(c.values())
            allk[k]["kima"] = {s: c[s] / n for s in KIMA.values()} if n else None
    return out, allk


def star(rc):
    if not rc:
        return ""
    return "★" if (rc["lo"] > 1 or rc["hi"] < 1) else ""


def kstar(p, base, n):
    """경기장 비율 p 가 종목 전체 base 와 이항 2σ 넘게 다르면 ★"""
    if not base or not n or base in (0, 1):
        return ""
    z = (p - base) / math.sqrt(base * (1 - base) / n)
    return "★" if abs(z) >= 1.96 else ""


DISP = {"小松島": "고마쓰시마"}


def render_cards(out, allk, d0, d1, out_dir):
    """종목별 세로 카드 1장 — 경기장 한 줄씩(경주 많은 순 상위 14) · ★ 칸만 색칠"""
    import subprocess, tempfile, html as H
    sys.path.insert(0, os.path.join(HERE, "tools", "youtube"))
    import money_flow as MF
    exe = MF._browser()
    pngs = []
    for k, nm in (("c", "경륜"), ("h", "지방경마")):
        a = allk[k]
        R = [r for r in out if r["kind"] == k][:12]
        trs = []
        for r in R:
            fav = r["fav"]
            fav_cls = ("up" if fav and fav["lo"] > 1 else ("dn" if fav and fav["hi"] < 1 else "")) if fav else ""
            cells = ['<td class="vn">%s<span>%d경주</span></td>' % (H.escape(DISP.get(r["venue"], r["venue"])), r["n"]),
                     '<td class="%s">%s</td>' % (fav_cls, ("%.0f%%" % (100 * fav["p"])) if fav else "—"),
                     '<td>%.1f배</td>' % (r["pay_med"] or 0)]
            if k == "c":
                for sname in ("도주", "젖히기", "추입"):
                    p = (r.get("kima") or {}).get(sname)
                    base = (a.get("kima") or {}).get(sname)
                    st_ = kstar(p, base, r.get("kima_n")) if p is not None else ""
                    cls = ("up" if p > base else "dn") if st_ else ""
                    cells.append('<td class="%s">%s</td>' % (cls, ("%.0f%%" % (100 * p)) if p is not None else "—"))
            else:
                d = (r.get("style") or {}).get("선행형")
                cls = ("up" if d and d["win"]["lo"] > 1 and d["win"]["x"] > (a["style_win"] or {}).get("선행형", 1) * 1.1 else "") if d else ""
                cells.append('<td class="%s">%s</td>' % (cls, ("×%.1f" % d["win"]["x"]) if d else "—"))
                g = r.get("gate") or {}
                for gn in ("안쪽", "바깥"):
                    x = g.get(gn)
                    cls = ("up" if x and x["lo"] > 1 else ("dn" if x and x["hi"] < 1 else "")) if x else ""
                    cells.append('<td class="%s">%s</td>' % (cls, ("×%.2f" % x["x"]) if x else "—"))
            trs.append("<tr>%s</tr>" % "".join(cells))
        head = (["경기장", "인기 적중", "정답 배당"] + (["도주", "젖히기", "추입"] if k == "c" else ["선행 1착", "안쪽", "바깥"]))
        if k == "c":
            note = ("전체: 인기 적중 %.0f%% · 정답 배당 중앙 %.1f배 · 1착 결정수 도주 %.0f%% · 젖히기 %.0f%% · 추입 %.0f%%"
                    % (100 * a["fav"], a["pay_med"], 100 * a["kima"]["도주"], 100 * a["kima"]["젖히기"], 100 * a["kima"]["추입"]))
            expl = "결정수 = 1착 선수의 이긴 방법 · 색칠 = 전체와 통계적으로 다른 칸(95%)"
        else:
            note = ("전체: 인기 적중 %.0f%% · 정답 배당 중앙 %.1f배 · 선행형 1착 ×%.1f(출주 비중 대비)"
                    % (100 * a["fav"], a["pay_med"], (a["style_win"] or {}).get("선행형", 0)))
            expl = "선행 1착 = 선행형 말의 1착 비중 ÷ 출주 비중 · 안쪽/바깥 = 마번 ⅓씩 1·2착 배수 · 색칠 = 95% 구간이 1을 벗어난 칸"
        css = """*{box-sizing:border-box} html,body{margin:0;background:#0f1115;color:#f2f2f2;font-family:'Malgun Gothic',sans-serif}
        .wrap{width:1080px;height:1920px;padding:60px 44px 0;position:relative}
        h1{margin:0;text-align:center;font-size:72px;color:#f5c542;font-weight:800;letter-spacing:-2px}
        .per{text-align:center;color:#8b93a1;font-size:32px;margin:10px 0 18px} .note{text-align:center;color:#aab2bf;font-size:25px;margin-bottom:22px}
        table{width:100%;border-collapse:collapse;font-size:33px} th{color:#8b93a1;font-weight:400;font-size:25px;padding:10px 4px;border-bottom:2px solid #262b35}
        td{padding:13px 4px;border-bottom:1px solid #262b35;text-align:center} td.vn{text-align:left;font-weight:800;font-size:34px}
        td.vn span{display:block;font-size:20px;color:#8b93a1;font-weight:400} td.up{color:#0f1115;background:#f5c542;font-weight:800;border-radius:10px}
        td.dn{color:#f2f2f2;background:#3b4a6b;font-weight:800;border-radius:10px}
        .foot{position:absolute;bottom:34px;left:40px;right:40px;text-align:center;color:#8b93a1;font-size:22px;line-height:1.55}"""
        body = ('<div class="wrap"><h1>%s 경기장 성격표</h1><div class="per">%s ~ %s · 공식 결과 · 경주 40+ 경기장</div>'
                '<div class="note">%s</div><table><tr>%s</tr>%s</table>'
                '<div class="foot">인기 적중 = 발주 약 5분 전 가장 싼 복승 조합이 맞은 비율 · 정답 배당 = 맞은 복승의 공식 배당 중앙<br>%s<br>'
                '경기장 성향을 설명하는 기록이며 예측·베팅 권유가 아닙니다</div></div>'
                % (nm, d0.replace("_", "."), d1[5:].replace("_", "."), note,
                   "".join("<th>%s</th>" % h for h in head), "".join(trs), expl))
        page = '<!doctype html><html><head><meta charset="utf-8"><style>%s</style></head><body>%s</body></html>' % (css, body)
        os.makedirs(out_dir, exist_ok=True)
        hp = os.path.join(out_dir, "venue_%s_%s_%s.html" % (k, d0, d1))
        io.open(hp, "w", encoding="utf-8").write(page)
        png = hp[:-5] + ".png"
        if exe:
            d = tempfile.mkdtemp(prefix="ytv_")
            subprocess.run([exe, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                            "--user-data-dir=" + os.path.join(d, "prof"), "--force-device-scale-factor=1",
                            "--window-size=1080,1920", "--screenshot=" + os.path.abspath(png),
                            "file:///" + hp.replace("\\", "/")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        pngs.append(png if os.path.exists(png) else hp)
    return pngs


def md(out, allk, d0, d1):
    L = ["# 경기장 경향 카드 %s ~ %s" % (d0, d1), "",
         "도구 `tools/measure_venue_trends.py` · 읽기 전용 · 예측 우위가 아니라 **설명 재료**다(시장이 반영하는지 미측정).", "",
         "- 표본: analysis_log 결과(1·2착) 보유 · 경주 40+ 경기장 · 경기장 토큰은 확장 별칭표로 합침",
         "- 인기 신뢰도 = 5분 전(≈4분 전) 공식 배당판 최저 복승이 정답인 비율 · 배당 = result.payouts(공식)",
         "- 배수 = 그 각질(마번대)의 1·2착 비중 ÷ 출주 비중 · ★ = 95% 구간이 1을 벗어남 · 각질 보유율 70% 미만 경기장은 각질 칸 생략(원칙 30)", ""]
    for k, nm in (("c", "경륜"), ("h", "지방경마")):
        a = allk[k]
        L.append("## %s — 전체 기준: 인기 신뢰도 %s (n=%d) · 정답 복승 중앙 %s배 · 10배+ %s" % (
            nm, "%.1f%%" % (100 * a["fav"]) if a["fav"] else "—", a["fav_n"],
            "%.1f" % a["pay_med"] if a["pay_med"] else "—", "%.0f%%" % (100 * a["pay10"]) if a["pay10"] is not None else "—"))
        if a.get("style_win"):
            L.append("전체 각질 1착 배수(출주 비중 대비): " + " · ".join("%s ×%.2f" % (x, y) for x, y in sorted(a["style_win"].items(), key=lambda t: -t[1])))
        if k == "c" and a.get("kima"):
            L.append("전체 1착 決まり手: " + " · ".join("%s %.0f%%" % (s, 100 * p) for s, p in a["kima"].items()))
        L.append("")
        for r in [x for x in out if x["kind"] == k]:
            fav = r["fav"]
            L.append("### %s · %d경주(%d일)" % (r["venue"], r["n"], r["days"]))
            L.append("- 인기 신뢰도 %s (전체 대비 ×%.2f%s · n=%d) · 정답 복승 중앙 %.1f배 · 10배+ %.0f%%" % (
                "%.1f%%" % (100 * fav["p"]) if fav else "—", fav["x"] if fav else 0, star(fav), fav["n"] if fav else 0,
                r["pay_med"] or 0, 100 * (r["pay10"] or 0)))
            if r.get("kima"):
                L.append("- 1착 決まり手(n=%d): " % r["kima_n"] + " · ".join(
                    "%s %.0f%%%s" % (s, 100 * p, kstar(p, allk["c"]["kima"].get(s), r["kima_n"])) for s, p in r["kima"].items() if s != "마크"))
            if r["style"]:
                L.append("- 각질(보유 %.0f%% · 전원 보유 %d경주): " % (100 * r["sty_cov"], r["sty_races"]) + " · ".join(
                    "%s 출주 %.0f%% → 1착 ×%.2f%s · 1·2착 ×%.2f%s" % (s, 100 * d["share"], d["win"]["x"], star(d["win"]),
                                                                  d["top2"]["x"], star(d["top2"]))
                    for s, d in sorted(r["style"].items(), key=lambda x: -x[1]["share"])))
            else:
                L.append("- 각질: 판정 불가(보유 %.0f%% · 전원 보유 %d경주)" % (100 * r["sty_cov"], r["sty_races"]))
            if r.get("gate"):
                L.append("- 마번 1·2착 배수: " + " · ".join("%s ×%.2f%s" % (g, d["x"], star(d)) for g, d in r["gate"].items() if d))
            L.append("")
    return "\n".join(L)


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("d0")
    ap.add_argument("d1")
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--min", type=int, default=40)
    ap.add_argument("--png", action="store_true", help="<BASE>/youtube_out/venue/ 에 종목별 세로 카드")
    a = ap.parse_args()
    V = collect(a.d0, a.d1)
    out, allk = summarize(V, a.min)
    text = md(out, allk, a.d0, a.d1)
    if a.md:
        io.open(a.md, "w", encoding="utf-8").write(text)
    if a.json:
        io.open(a.json, "w", encoding="utf-8").write(json.dumps({"from": a.d0, "to": a.d1, "all": allk, "venues": out},
                                                                ensure_ascii=False, indent=1))
    print(text)
    if a.png:
        for p in render_cards(out, allk, a.d0, a.d1, os.path.join(ROOT, "youtube_out", "venue")):
            print(p)


if __name__ == "__main__":
    main()
