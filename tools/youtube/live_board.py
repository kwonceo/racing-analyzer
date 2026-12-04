# -*- coding: utf-8 -*-
"""
유튜브 실시간 방송 화면 (2026-12-04 대표 승인 · 1단계)

  경륜 · 지방경마 두 경주를 한 화면(1920×1080)에 나란히 띄운다. OBS 「브라우저 소스」로 잡는다.
  실행  python -u tools/youtube/live_board.py        → http://127.0.0.1:8014/   (127.0.0.1 전용)
        LIVE_BOARD_PORT 로 포트 변경 · ?c=<경륜 경주키>&h=<경마 경주키> 로 수동 고정

  🔒 원칙 (docs/youtube_plan.html)
   ① 배당은 공식 공개 출처만(SRC_ALLOW). 사설 배당판(private 등)은 읽지 않는다 → 계수 blocked_src
   ② 화면으로 나가는 모든 글자를 금칙어 검사(BANNED) → 걸리면 그 칸을 비운다 → 계수 banned_hit
   ③ 회원 카톡·발송 기록 파일은 열지 않는다. 분석기 픽은 대시보드의 축·복승 메인만(맛보기)
   ④ 본 서버(8011)·추천 경로 무변경 — 저장 파일 읽기만(서버에 요청하지 않는다)

  데이터
   일정     data/today_schedule.json (서버가 저장 · 파일 읽기만)
   픽       data/analysis_log/<날짜>_<경주>.json corePicks 의 축(keyHorses[0])·복승 1순위(맛보기)
   배당     data/odds_history/<날짜>_<경주>.json 의 snapshots (src 허용 목록만)
   💰       logs/late_drop/<YYYYMMDD>.jsonl (마감 2분 급락 알림 · ok=true)
   결과     odds_history.result (1st/2nd/3rd · payouts.quinella)
"""
import os, sys, io, json, time, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ODDS_DIR = os.path.join(BASE, "data", "odds_history")
LATE_DIR = os.path.join(BASE, "logs", "late_drop")
PORT = int(os.environ.get("LIVE_BOARD_PORT", "8014"))
SHOW_PICKS = True            # 대표 「최초에는 픽을 맛보기로 띄운다」 · 끄려면 False
HOLD_AFTER_POST = 300        # 발주 뒤 결과까지 이 시간(초) 동안 그 경주를 유지

SRC_ALLOW = {"oddspark", "netkeiba", "keirinjp", "keirin.jp", "keiba.go.jp", "keiba"}
BANNED = ["사세요", "사라", "확실", "보장", "무조건", "필승", "대박", "private", "asyukk",
          "place_type", "http", "www.", ".com", ".kr", "사설"]
_JRA = ("도쿄", "나카야마", "교토", "한신", "추쿄", "니가타", "후쿠시마", "삿포로")
STAT = {"blocked_src": 0, "banned_hit": 0, "sched_fail": 0}


def _today():
    return time.strftime("%Y_%m_%d")


def _clean(s):
    """금칙어가 있으면 빈 문자열(원칙 ②)."""
    s = "" if s is None else str(s)
    low = s.lower()
    for w in BANNED:
        if w in low:
            STAT["banned_hit"] += 1
            return ""
    return s


def _scrub(o):
    if isinstance(o, dict):
        return {k: _scrub(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_scrub(v) for v in o]
    if isinstance(o, str):
        return _clean(o)
    return o


SCHED_FILE = os.path.join(BASE, "data", "today_schedule.json")
ALOG_DIR = os.path.join(BASE, "data", "analysis_log")


def _cards():
    """오늘 일정 = 서버가 저장한 data/today_schedule.json(파일 읽기 · 서버 부하 0).
    ⚠ /api/multi/dashboard 는 응답 18~60초+ 라 쓰지 않는다(2026-12-04 실측 · 연결 끊김 1회)."""
    try:
        with io.open(SCHED_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        STAT["sched_fail"] = STAT.get("sched_fail", 0) + 1
        return []
    if str(d.get("ymd")) != time.strftime("%Y%m%d"):
        return []
    out = []
    for tr in d.get("tracks") or []:
        sp = tr.get("sport")
        kind = "c" if sp == "cycle" else ("h" if sp == "horse" and tr.get("category") == "japan_local" else None)
        if not kind:
            continue
        for rc in tr.get("races") or []:
            if not rc.get("postEpoch"):
                continue
            out.append({"kind": kind, "venue": tr.get("venue"), "raceNo": rc.get("raceNo"),
                        "postTime": rc.get("postTime"), "postEpoch": float(rc["postEpoch"]),
                        "raceKey": "%s %s경주" % (tr.get("venue"), rc.get("raceNo"))})
    return out


def _alog_picks(rk):
    p = os.path.join(ALOG_DIR, "%s_%s.json" % (_today(), rk.replace(" ", "_")))
    try:
        with io.open(p, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    cp = d.get("corePicks") or {}
    kh = cp.get("keyHorses") or d.get("keyHorses") or []
    fq = cp.get("finalQuinellas") or []
    pair = fq[0].get("combo") if fq and isinstance(fq[0], dict) else None
    if not kh and not pair:
        return None
    return {"axis": kh[0] if kh else None, "pair": pair}


def _odds_doc(rk):
    p = os.path.join(ODDS_DIR, "%s_%s.json" % (_today(), rk.replace(" ", "_")))
    if not os.path.exists(p):
        return None
    for _ in range(3):
        try:
            with io.open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            time.sleep(0.15)          # 서버가 쓰는 중일 수 있다 — 읽기만 하므로 다시 시도
    return None


def _support(q):
    """복승 배당 → 말별 지지율(%) = 그 말이 든 조합의 1/배당 합 ÷ 전체 합 × 2."""
    acc, tot = {}, 0.0
    for k, v in (q or {}).items():
        try:
            a, b = [int(x) for x in str(k).split("+")]
            iv = 1.0 / float(v)
        except Exception:
            continue
        if iv <= 0:
            continue
        tot += iv
        acc[a] = acc.get(a, 0.0) + iv
        acc[b] = acc.get(b, 0.0) + iv
    if tot <= 0:
        return {}
    return {h: round(100.0 * x / (2 * tot), 2) for h, x in acc.items()}


def _money(rk):
    p = os.path.join(LATE_DIR, time.strftime("%Y%m%d") + ".jsonl")
    if not os.path.exists(p):
        return None
    hit = None
    try:
        with io.open(p, encoding="utf-8") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except Exception:
                    continue
                if e.get("rk") == rk and e.get("ok"):
                    hit = e
    except Exception:
        return None
    if not hit:
        return None
    cnt = {}
    for pk in hit.get("picks") or []:
        for h in pk.get("combo") or []:
            cnt[h] = cnt.get(h, 0) + 1
    if not cnt:
        return None
    # 카톡 문구(tools/late_drop.lines)와 같은 기준 — 급락 조합 2개 이상 · 한 말이 2번 이상일 때만 「N번」
    top = max(cnt.items(), key=lambda x: x[1])
    horse = top[0] if (len(hit.get("picks") or []) >= 2 and top[1] >= 2) else None
    return {"horse": horse, "combos": [pk.get("combo") for pk in hit.get("picks") or []][:3],
            "at": time.strftime("%H:%M:%S", time.localtime(hit.get("t") or 0))}


def _race_view(card):
    rk = card.get("raceKey")
    d = _odds_doc(rk) or {}
    snaps = []
    for s in d.get("snapshots") or []:
        if s.get("src") not in SRC_ALLOW:
            STAT["blocked_src"] += 1
            continue
        if not s.get("quinella"):
            continue
        snaps.append(s)
    post = d.get("deadline_epoch") or card.get("postEpoch") or time.time()
    series, latest, before = {}, {}, {}
    pre = [s for s in snaps if (s.get("t") or 0) <= post + 30]
    for s in pre[-40:]:
        sup = _support(s.get("quinella"))
        for h, v in sup.items():
            series.setdefault(h, []).append([round((s.get("t") or 0) - post), v])
    if pre:
        latest = pre[-1].get("quinella") or {}
        tl = pre[-1].get("t") or 0
        old = [s for s in pre if (s.get("t") or 0) <= tl - 300]
        before = (old[-1] if old else pre[0]).get("quinella") or {}
    top = sorted(((k, v) for k, v in latest.items() if isinstance(v, (int, float)) and v > 0),
                 key=lambda x: x[1])[:8]
    rows = [{"pair": k.replace("+", "-"), "odds": v, "prev": before.get(k)} for k, v in top]
    last_sup = _support(latest)
    lead = sorted(last_sup.items(), key=lambda x: -x[1])[:5]
    lead_set = {h for h, _ in lead}
    res = d.get("result") or {}
    result = None
    if res.get("1st"):
        result = {"order": [res.get("1st"), res.get("2nd"), res.get("3rd")],
                  "quinella": (res.get("payouts") or {}).get("quinella")}
    picks = _alog_picks(rk) if SHOW_PICKS else None
    venue = re.sub(r"경륜$", "", str(card.get("venue") or rk.split(" ")[0]))
    return {
        "rk": rk, "venue": venue, "no": card.get("raceNo"), "postTime": card.get("postTime"),
        "post": post, "rows": rows,
        "series": {str(h): series.get(h, []) for h in lead_set},
        "lead": [[h, v] for h, v in lead], "money": _money(rk), "result": result, "picks": picks,
        "ticks": len(pre),
    }


def _pick(kind, fixed=None):
    cards = [c for c in _cards() if c["kind"] == kind]
    if fixed:
        for c in cards:
            if c["raceKey"] == fixed:
                return c
    now = time.time()
    live = [c for c in cards if c["postEpoch"] - now >= -HOLD_AFTER_POST]
    return min(live, key=lambda c: c["postEpoch"]) if live else None


def state(qs):
    out = {"now": time.time(), "c": None, "h": None,
           "stat": dict(STAT)}
    for k in ("c", "h"):
        card = _pick(k, (qs.get(k) or [None])[0])
        if card:
            try:
                out[k] = _race_view(card)
            except Exception as e:
                print("[방송화면] 경주 구성 실패:", card.get("raceKey"), str(e)[:120])
    return _scrub(out)


PAGE = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<title>LIVE BOARD</title>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@600;800&family=Noto+Sans+KR:wght@500;700;900&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0}
html,body{width:1920px;height:1080px;overflow:hidden;background:#0b1118;color:#eef2f6;font-family:"Noto Sans KR","Manrope",sans-serif}
.top{height:70px;display:flex;align-items:center;justify-content:space-between;padding:0 36px;border-bottom:2px solid #1d2733}
.top b{font:900 30px "Noto Sans KR"}.top span{font:600 22px Manrope;color:#8fa1b3}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:20px 28px;height:952px}
.p{background:#121a24;border-radius:14px;display:grid;grid-template-rows:96px 1fr 120px;overflow:hidden;position:relative}
.ph{display:flex;align-items:center;justify-content:space-between;padding:0 28px;background:#18222e}
.sp{font:700 20px "Noto Sans KR";padding:4px 12px;border-radius:6px;margin-right:14px}
.sp.c{background:#2f6fd6}.sp.h{background:#1f9d5c}
.rn{font:900 38px "Noto Sans KR"}
.cd{font:800 52px Manrope;color:#ffd84a;font-variant-numeric:tabular-nums}
.cd.off{color:#8fa1b3;font-size:34px}
.body{display:grid;grid-template-columns:1.25fr 1fr;gap:18px;padding:18px 22px 10px}
.lbl{font:700 17px "Noto Sans KR";color:#8fa1b3;margin-bottom:8px}
svg{width:100%;height:520px;display:block}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font:700 19px Manrope;margin-top:6px}
.legend i{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:6px;vertical-align:-1px}
table{width:100%;border-collapse:collapse}
td{padding:9px 6px;font:800 25px Manrope;border-bottom:1px solid #1f2a36}
td.o{text-align:right;font-variant-numeric:tabular-nums}
td.a{width:36px;text-align:center;font-size:20px}
.up{color:#ff7a7a}.dn{color:#5fd39a}
.foot{padding:12px 24px;display:flex;flex-direction:column;gap:8px;justify-content:center;background:#0f161f}
.pk{font:700 22px "Noto Sans KR";color:#cfd8e2}.pk b{color:#ffd84a;font-size:26px}
.band{position:absolute;left:0;right:0;bottom:120px;padding:16px 26px;font:900 32px "Noto Sans KR";display:none}
.band.money{background:#ffd84a;color:#101418;display:block}
.band.res{background:#eef2f6;color:#101418;display:block}
.empty{display:flex;align-items:center;justify-content:center;height:100%;color:#5d6e80;font:700 28px "Noto Sans KR"}
.disc{position:absolute;left:0;right:0;bottom:0;height:38px;line-height:38px;text-align:center;font:500 17px "Noto Sans KR";color:#7f91a3;background:#0b1118}
</style></head><body>
<div class="top"><b>실시간 배당 흐름</b><span id="clock"></span></div>
<div class="grid"><div class="p" id="pc"></div><div class="p" id="ph"></div></div>
<div class="disc">정보·연구용 화면 · 베팅 권유가 아닙니다 · 배당은 공식 공개 배당 기준</div>
<script>
{
const COL=["#ffd84a","#5fa8ff","#ff7a7a","#5fd39a","#c79bff"];
const esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let S=null,T0=0;
const qs=location.search;
function chart(v){
  const W=520,H=520,L=46,R=12,Tp=14,B=36;
  const ser=v.series||{};const hs=(v.lead||[]).map(x=>String(x[0]));
  let xs=[],ys=[];hs.forEach(h=>(ser[h]||[]).forEach(p=>{xs.push(p[0]);ys.push(p[1])}));
  if(xs.length<2)return '<div class="empty" style="height:520px">배당 수집 대기</div>';
  const x0=Math.min(...xs,-600),x1=Math.max(...xs,0),y1=Math.ceil(Math.max(...ys)/5)*5,y0=0;
  const X=x=>L+(x-x0)/(x1-x0||1)*(W-L-R),Y=y=>Tp+(1-(y-y0)/(y1-y0||1))*(H-Tp-B);
  let g='';for(let y=0;y<=y1;y+=Math.max(5,Math.round(y1/5/5)*5)){g+=`<line x1="${L}" x2="${W-R}" y1="${Y(y)}" y2="${Y(y)}" stroke="#1f2a36"/><text x="${L-8}" y="${Y(y)+6}" fill="#6f8293" font-size="16" text-anchor="end" font-family="Manrope">${y}%</text>`}
  [-600,-300,0].forEach(t=>{if(t>=x0&&t<=x1)g+=`<text x="${X(t)}" y="${H-10}" fill="#6f8293" font-size="16" text-anchor="middle" font-family="Manrope">${t===0?"발주":(t/60)+"분"}</text>`});
  hs.forEach((h,i)=>{const p=(ser[h]||[]).map(q=>X(q[0]).toFixed(1)+","+Y(q[1]).toFixed(1)).join(" ");
    if(p)g+=`<polyline points="${p}" fill="none" stroke="${COL[i%5]}" stroke-width="${i===0?4:3}" stroke-linejoin="round"/>`});
  return `<svg viewBox="0 0 ${W} ${H}">${g}</svg><div class="legend">${(v.lead||[]).map((x,i)=>`<span><i style="background:${COL[i%5]}"></i>${esc(x[0])}번 ${esc(x[1].toFixed(1))}%</span>`).join("")}</div>`;
}
function panel(el,v,kind){
  const name=kind==="c"?"경륜":"지방경마";
  if(!v){el.innerHTML=`<div class="ph"><div><span class="sp ${kind}">${name}</span></div></div><div class="empty">다음 경주 대기 중</div><div class="foot"></div>`;return}
  const rows=(v.rows||[]).map(r=>{let a="",c="";if(r.prev){if(r.odds<r.prev*0.93){a="▼";c="dn"}else if(r.odds>r.prev*1.07){a="▲";c="up"}}
    return `<tr><td>${esc(r.pair)}</td><td class="a ${c}">${a}</td><td class="o">${esc(r.odds)}</td></tr>`}).join("");
  let foot="";
  if(v.picks&&(v.picks.axis||v.picks.pair)){foot+=`<div class="pk">분석기 맛보기 · 축 <b>${esc(v.picks.axis||"-")}번</b>`+(v.picks.pair?` · 복승 <b>${esc(v.picks.pair.join("-"))}</b>`:"")+`</div>`}
  foot+=`<div class="pk" style="font-size:18px;color:#7f91a3">공식 배당 ${esc(v.ticks)}틱 · 발주 ${esc(v.postTime||"")}</div>`;
  let band="";
  if(v.result){const o=v.result.order.filter(x=>x!=null).join(" - ");band=`<div class="band res">결과 ${esc(o)}`+(v.result.quinella?` · 복승 ${esc(v.result.quinella)}배`:"")+`</div>`}
  else if(v.money&&v.money.horse){band=`<div class="band money">💰 ${esc(v.money.horse)}번에 돈이 몰렸습니다</div>`}
  else if(v.money&&(v.money.combos||[]).length){band=`<div class="band money">💰 마감 직전 복승 ${esc(v.money.combos.map(c=>(c||[]).join("-")).join(" · "))}에 돈이 몰렸습니다</div>`}
  el.innerHTML=`<div class="ph"><div style="display:flex;align-items:center"><span class="sp ${kind}">${name}</span><span class="rn">${esc(v.venue)} ${esc(v.no||"")}R</span></div><div class="cd" data-post="${esc(v.post)}"></div></div>
  <div class="body"><div><div class="lbl">말별 복승 지지율 (발주 10분 전 →)</div>${chart(v)}</div><div><div class="lbl">복승 인기 순위 · 5분 전 대비</div><table>${rows}</table></div></div>
  <div class="foot">${foot}</div>${band}`;
}
function tick(){
  const now=S?S.now+(Date.now()-T0)/1000:Date.now()/1000;
  document.getElementById("clock").textContent=new Date(now*1000).toLocaleTimeString("ko-KR",{hour12:false});
  document.querySelectorAll(".cd").forEach(e=>{const p=+e.dataset.post;if(!p){e.textContent="";return}
    const s=Math.round(p-now);if(s>0){e.classList.remove("off");e.textContent=String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")}
    else{e.classList.add("off");e.textContent="발주 후"}});
}
async function load(){
  try{const r=await fetch("/api/state"+qs,{cache:"no-store"});S=await r.json();T0=Date.now();
    panel(document.getElementById("pc"),S.c,"c");panel(document.getElementById("ph"),S.h,"h");tick()}catch(e){}
}
load();setInterval(load,5000);setInterval(tick,1000);
}
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if u.path == "/api/state":
            try:
                return self._send(200, json.dumps(state(parse_qs(u.query)), ensure_ascii=False),
                                  "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)[:200]}), "application/json")
        if u.path == "/api/stat":
            return self._send(200, json.dumps(STAT, ensure_ascii=False), "application/json; charset=utf-8")
        self._send(404, "not found", "text/plain")


def main():
    print("[방송화면] http://127.0.0.1:%d  (경륜·지방경마 2분할 · 공식 배당만)" % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()


if __name__ == "__main__":
    main()
