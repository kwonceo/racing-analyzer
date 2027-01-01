# -*- coding: utf-8 -*-
"""유튜브 채널 첫 화면 그림 — 배너 · 프로필 · 썸네일 · 적중 내역 · 소개 영상(2027-01-01 대표 「대문부터 싹다 변경해봐」).

사용  python tools/youtube/channel_front.py 자료.json 출력폴더 [banner profile thumb wall cards trailer]
자료  {"month","races","hit","cases":[kakao_cards.collect() 결과…],"hits":[{"md","venue","no","combo","pay"}…]}

방향  다른 경마 채널은 사람 사진·말·남색과 금색·「1위」 문구가 대부분이고, 맞았다는 말을 경주가 끝난 뒤에 한다.
      우리는 경주 5분 전에 실제로 나간 카톡이 있다. 그래서 첫 화면 전체를 그 카톡으로 만든다(노랑 · 검정 · 흰 말풍선 · 빨간 도장).
      카카오톡 로고는 쓰지 않는다. 그림에 나오는 조합·시각·배당은 모두 실제 기록이다.
"""
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kakao_cards import page, shoot, card, bubble, ampm, is_hit, rk_name, E, YEL, RED, FOOT   # noqa: E402


def _md(x):
    return "%d/%d" % tuple(int(v) for v in x.split("_")[-2:])


def _plus(x):
    return x.replace("-", "+")


def banner(D):
    """2560x1440. 휴대폰에서도 보이는 가운데 1546x423 안에 글을 모두 넣고, 바깥은 실제 적중 기록으로 채운다."""
    c = D["cases"][0]
    k = "+".join(str(x) for x in sorted(c["order"][:2]))
    H = sorted(D["hits"], key=lambda h: -h["pay"])
    chip = lambda h: "<i>%s %s %d경주 <b>%s</b> %.1f배</i>" % (_md(h["md"]), E(h["venue"]), h["no"], _plus(h["combo"]), h["pay"])
    rows = "".join("<div class=r style='margin-left:%dpx'>%s</div>" % (-(i * 173 % 420), "".join(chip(H[(i * 11 + j) % len(H)]) for j in range(8))) for i in range(15))
    css = """body{background:%s}.w{position:absolute;inset:0;overflow:hidden;padding-top:6px}.r{display:flex;gap:18px;margin-bottom:18px;height:78px}
.r i{font-style:normal;background:#F3D400;border-radius:22px;padding:0 30px;font:500 32px/78px PX;white-space:nowrap;color:#4a4200}.r b{font-weight:700}
.s{position:absolute;left:470px;top:488px;width:1620px;height:464px;background:%s;border-radius:40px;box-shadow:0 0 50px 50px %s}
.in{position:absolute;left:507px;top:508px;width:1546px;height:424px}
h1{position:absolute;left:30px;top:40px;font-size:128px;line-height:1.1}.p{position:absolute;left:34px;top:336px;font-weight:700;font-size:38px;white-space:nowrap}
.bub{position:absolute;left:968px;top:54px;width:520px;height:252px;padding:30px 36px;border-radius:38px}.bub .a{font-weight:700;font-size:33px}.bub .b{font:400 104px/1.15 BH;letter-spacing:-.02em;white-space:nowrap}
.bub .b small{font-size:62px}.bub .c{font-size:28px}.stamp{position:absolute;left:1120px;top:272px;font-size:76px;border-width:10px}
""" % (YEL, YEL, YEL)
    b = ("<div class=w>%s</div><div class=s></div><div class=in><h1>경주 5분 전,\n이미 보냈습니다</h1><p class=p>맞은 카톡도 빗나간 카톡도 그대로 공개합니다</p>"
         "<div class=bub><p class=a>%s</p><p class=b>%s <small>%s</small></p><p class=c>%s 보냄</p></div><span class=stamp>%.1f배 적중</span></div>"
         % (rows, E(rk_name(c)), k, D.get("sent_odds", "47.9배"), ampm(c["sent"]), c["pay"]))
    return page(2560, 1440, css, b)


def profile(D):
    css = """body{background:%s}.b{position:absolute;left:96px;top:160px;width:608px;height:400px;background:#111;border-radius:120px}
.b:after{content:'';position:absolute;left:130px;bottom:-212px;border:110px solid transparent;border-top-color:#111;border-left-width:20px;border-right-width:150px}
.b p{font:400 236px/400px BH;color:%s;text-align:center;letter-spacing:-.05em;white-space:nowrap}""" % (YEL, YEL)
    return page(800, 800, css, "<div class=b><p>5분전</p></div>")


TH = """.row{position:absolute}.bub{padding:30px 38px}.bub p{white-space:nowrap}.a{font-weight:700;font-size:32px}.b{font:400 108px/1.1 BH;letter-spacing:-.02em}.b small{font-size:64px}
.c{font-size:28px}.ft{position:absolute;left:0;right:0;bottom:0;background:#111;color:#fff;font-weight:700;font-size:30px;padding:16px 48px}
"""


def thumb_live(D):
    css = TH + "body{background:%s}h1{position:absolute;left:48px;top:150px;font-size:150px;line-height:1.08}.lv{position:absolute;left:48px;top:48px;background:%s;color:#fff;font:400 48px/1 BH;padding:16px 26px 12px;border-radius:10px}.k{position:absolute;left:52px;top:508px;font-weight:700;font-size:44px}" % (YEL, RED)
    return page(1280, 720, css, "<span class=lv>실시간</span><h1>배당이 뚝<br>떨어진 말은?</h1><p class=k>경주가 끝나면 5분 전 카톡을 공개합니다</p><svg style='position:absolute;right:60px;top:60px' width=300 height=500 viewBox='0 0 300 500'><path d='M90 0h120v300h90L150 500 0 300h90z' fill='#E0241B'/></svg><div class=ft>한국경마 · 일본경마 · 일본경륜</div>")


def thumb_hit(c, odds):
    k = "+".join(str(x) for x in sorted(c["order"][:2]))
    hit = is_hit(c)
    css = TH + """body{background:%s}h1{position:absolute;left:48px;top:44px;font-size:142px;line-height:1.06}
.row{left:80px;top:374px}.bub{width:560px}.stamp{position:absolute;right:56px;top:432px;font-size:96px;border-width:12px}.ft{font-weight:500;font-size:24px}""" % (YEL if hit else "#D9D9D6")
    return page(1280, 720, css, "<h1>%s,<br>%s</h1><div class=row><div class=bub><p class=a>%s 카톡</p><p class=b>%s <small>%s</small></p></div></div><span class='stamp%s'>%s</span><div class=ft>%s</div>" % (
        ampm(c["sent"]), "진짜 보냈습니다" if hit else "이건 빗나갔습니다", E(rk_name(c)), k if hit else "+".join(map(str, c["picks"][0])), odds, "" if hit else " no", "%.1f배 적중" % c["pay"] if hit else "빗나감", FOOT))


def wall(D, per=46):
    """10배 이상 적중을 하나도 빼지 않고 배당 순으로 싣는다."""
    H = sorted(D["hits"], key=lambda h: (-h["pay"], h["md"]))
    P = [H[i:i + per] for i in range(0, len(H), per)]
    out = []
    for n, p in enumerate(P):
        cell = lambda h: "<div class='x%s'><em>%s</em><span>%s %d</span><b>%s</b><u>%.1f배</u></div>" % (" g" if h["pay"] >= 20 else "", _md(h["md"]), E(h["venue"]), h["no"], _plus(h["combo"]), h["pay"])
        half = (len(p) + 1) // 2
        css = """body{background:%s;padding:48px 52px 0}h1{font-size:76px}.s{font-size:27px;margin:14px 0 20px}.g2{display:flex;gap:26px}.g2>div{flex:1}
.x{display:flex;align-items:center;height:40px;border-top:2px solid rgba(0,0,0,.28);font-size:23px;white-space:nowrap}.x em{font-style:normal;width:80px}.x span{flex:1}.x b{width:76px;font-weight:700}
.x u{text-decoration:none;font:400 29px/1 BH;width:104px;text-align:right}.g u{color:%s}.ft{position:absolute;left:52px;right:52px;bottom:26px;font-size:21px}.pg{position:absolute;right:52px;top:60px;font-weight:700;font-size:28px}""" % (YEL, RED)
        out.append(page(1080, 1350, css, "<span class=pg>%d / %d</span><h1>%s 카톡,\n10배 이상 맞은 %d경주</h1><p class=s>카톡을 보낸 %s경주 가운데 %s경주는 맞고 <b>%s경주는 빗나갔습니다.</b><br>한 경주에 여러 조합을 보냅니다. 일본 지방경마와 경륜, 공식 복승 배당 기준입니다.</p><div class=g2><div>%s</div><div>%s</div></div><p class=ft>%s</p>" % (
            n + 1, len(P), D["month"], len(H), format(D["races"], ","), format(D["hit"], ","), format(D["races"] - D["hit"], ","),
            "".join(map(cell, p[:half])), "".join(map(cell, p[half:])), FOOT)))
    return out


# ── 소개 영상 30초 ────────────────────────────────────────────────────────────
def trailer_html(D):
    c, m = D["cases"][0], next(x for x in D["cases"] if not is_hit(x))
    body = bubble(c)[0]
    k = "+".join(str(x) for x in sorted(c["order"][:2]))
    top = [x for x in D["cases"] if is_hit(x)][1:6]
    tot = "<div class=tot><p class=b>%s, 10배 이상 %d경주</p><p>카톡을 보낸 %s경주 가운데 %s경주는 빗나갔습니다</p></div>" % (D["month"], len(D["hits"]), format(D["races"], ","), format(D["races"] - D["hit"], ","))
    pops = "".join("<div class='bub pop' id=p%d style='left:%dpx;top:%dpx'><p class=a>%s · %s 보냄</p><p class=b>%s <small>%.1f배 적중</small></p></div>" % (
        i, 130 + (i % 2) * 850, 250 + (i // 2) * 250, E(rk_name(x)), ampm(x["sent"]), "+".join(str(v) for v in sorted(x["order"][:2])), x["pay"]) for i, x in enumerate(top))
    css = """body{background:%(y)s}section{position:absolute;inset:0;opacity:0}h1{font-size:150px;line-height:1.12}.mid{position:absolute;left:130px;top:330px}
#s2 .bub{position:absolute;left:150px;top:120px;width:1010px;padding:36px 44px;font-size:33px;line-height:1.46}#s2 .gap{height:16px}#s2 .bub p{opacity:0}mark{background:transparent;color:inherit;border-radius:8px;padding:2px 10px;font-weight:700}mark.on{background:%(r)s;color:#fff}
.side{position:absolute;left:1240px;top:150px;width:600px}.side .l{font-weight:700;font-size:38px}.side .t{font:400 150px/1.15 BH;white-space:nowrap}.side .o{font:400 150px/1.15 BH;white-space:nowrap}
#res{position:absolute;left:1240px;top:480px}#res .stamp{font-size:92px;border-width:11px;margin-top:20px}
.pop{position:absolute;width:780px;padding:26px 36px;opacity:0}.pop .a{font-weight:700;font-size:30px;white-space:nowrap}.pop .b{font:400 92px/1.15 BH;white-space:nowrap}.pop small{font-size:54px;color:%(r)s}
#s3 .tot{position:absolute;left:986px;top:770px;font-weight:700;font-size:33px;white-space:nowrap}.tot .b{font:400 66px/1.3 BH}
#s4{background:#D9D9D6}#s4 .bub{position:absolute;left:150px;top:470px;width:880px;padding:34px 42px;font-size:36px}#s4 h1{position:absolute;left:130px;top:110px;font-size:130px}#s4 .stamp{position:absolute;left:1180px;top:540px;font-size:130px;border-width:14px}#s4 .q{position:absolute;left:1180px;top:760px;font-weight:700;font-size:38px}
#s5 .f{position:absolute;left:134px;bottom:60px;font-size:30px}#s5 .d{font-weight:700;font-size:52px;margin-top:40px}
""" % {"y": YEL, "r": RED}
    picks = "".join("<p>%s</p>" % E(" · ".join("+".join(map(str, p)) for p in m["picks"][i:i + 3])) for i in range(0, len(m["picks"]), 3))
    b = """<section id=s0><h1 class=mid>맞았다는 말은\n경주가 끝나면\n누구나 합니다</h1></section>
<section id=s1><h1 class=mid>그래서\n경주 전에 보낸 카톡을\n그대로 보여 드립니다</h1></section>
<section id=s2><div class=bub>%s</div><div class=side><p class=l>%s</p><p class=t id=clk></p><p class=l id=lbl></p></div><div id=res><p class=l style='font-weight:700;font-size:38px'>공식 결과</p><p style="font:400 130px/1.15 BH;white-space:nowrap">%s</p><span class=stamp id=st>%.1f배 적중</span></div></section>
<section id=s3><h1 style='position:absolute;left:130px;top:70px;font-size:110px'>5분 전 카톡에 그대로 있었습니다</h1>%s</section>
<section id=s4><h1>빗나간 카톡도\n숨기지 않습니다</h1><div class=bub><p style='font-weight:700'>%s · %s 보냄</p>%s</div><span class='stamp no' id=no>빗나감</span><p class=q>공식 결과 %s</p></section>
<section id=s5><div class=mid style='top:270px'><h1>경주 5분 전,\n이미 보냈습니다</h1><p class=d>경주가 끝나면 카톡 원문을 매일 공개합니다</p></div><p class=f>%s</p></section>""" % (
        body, E(rk_name(c)), " - ".join(map(str, c["order"])), c["pay"], pops + tot, E(rk_name(m)), ampm(m["sent"]), picks, " - ".join(map(str, m["order"])), FOOT)
    sec = lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60 + int(s[6:])
    js = """<script>
const A=%d,B=%d,$=i=>document.getElementById(i),cl=x=>Math.max(0,Math.min(1,x)),eo=x=>1-Math.pow(1-cl(x),3);
const T=[[0,3.2],[3.2,6.6],[6.6,17],[17,22],[22,26],[26,30]];
const pop=(e,x)=>{const k=eo(x/.22);e.style.opacity=cl(x/.1);e.style.transform='scale('+(.7+.3*k)+')'};
const slam=(e,x)=>{e.style.opacity=x>0?1:0;e.style.transform='rotate(-7deg) scale('+(1+1.4*(1-eo(x/.18)))+')'};
window.draw=t=>{T.forEach(([a,b],i)=>{$('s'+i).style.opacity=(t>=a&&t<b)||(i==5&&t>=b)?1:0});
 let u=t-6.6,P=document.querySelectorAll('#s2 .bub p');P.forEach((p,i)=>p.style.opacity=u>.15+i*.09?1:0);
 const run=cl((u-3)/3.2),s=Math.round(A+(B-A)*run),f=x=>String(x).padStart(2,'0');
 $('clk').textContent=(Math.floor(s/3600)>12?Math.floor(s/3600)-12:Math.floor(s/3600))+':'+f(Math.floor(s/60)%%60)+':'+f(s%%60);
 $('lbl').textContent=run<=0?'카톡을 보낸 시각':run<1?'발주까지 '+Math.floor((B-s)/60)+'분 '+f((B-s)%%60)+'초':'발주';
 $('res').style.opacity=u>7?1:0;document.querySelectorAll('mark').forEach(m=>m.className=u>7.5?'on':'');slam($('st'),u-7.9);
 for(let i=0;i<%d;i++)pop($('p'+i),t-17.5-i*.55);slam($('no'),t-23.3)}
</script>""" % (sec(c["sent"]), sec(c["post"]), len(top))
    return page(1920, 1080, css, b + js)


def trailer(D, out, fps=30, dur=30):
    """프레임을 그려 mp4 로 묶는다. node 의 playwright 와 ffmpeg 가 필요하다(운영 PC 에서는 만들지 않는다)."""
    import math, struct, tempfile, wave
    t = tempfile.mkdtemp(prefix="trailer_")
    with open(os.path.join(t, "a.html"), "w", encoding="utf-8") as f:
        f.write(trailer_html(D))
    js = ("const{chromium}=require('playwright');(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1920,height:1080}});"
          "await p.goto('file://%s/a.html');await p.evaluate(()=>document.fonts.ready);for(let i=0;i<%d;i++){await p.evaluate(t=>draw(t),i/%d);"
          "await p.screenshot({path:'%s/f'+String(i).padStart(4,'0')+'.jpg',type:'jpeg',quality:92})}await b.close()})()" % (t, fps * dur, fps, t))
    subprocess.run(["node", "-e", js], check=True)
    sr = 44100
    S = [0.0] * (sr * dur)

    def tone(at, freqs, ln, vol, decay):
        for i in range(int(ln * sr)):
            j = int(at * sr) + i
            if j < len(S):
                x = i / sr
                S[j] += vol * math.exp(-x * decay) * sum(math.sin(2 * math.pi * f * x) for f in freqs) / len(freqs)
    for at in (0.1, 3.3):
        tone(at, [196], .5, .25, 7)
    tone(6.7, [880], .16, .3, 22), tone(6.84, [1174], .3, .3, 14)
    for i in range(16):
        tone(9.6 + i * .2, [1400], .03, .12, 120)
    for at in (14.5, 23.3):
        tone(at, [62, 93, 124], .5, .8, 11)
    for i in range(5):
        tone(17.5 + i * .55, [880 + 110 * i, 1320 + 165 * i], .25, .28, 16)
    tone(26.1, [392, 494, 587], 1.6, .35, 2.4)
    with wave.open(os.path.join(t, "a.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 30000)) for s in S))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(fps), "-i", t + "/f%04d.jpg", "-i", t + "/a.wav", "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
    return out


def main(a):
    if len(a) < 2:
        raise SystemExit(__doc__)
    D, out, want = json.load(open(a[0], encoding="utf-8")), a[1], a[2:] or ["banner", "profile", "thumb", "wall", "cards", "trailer"]
    o = lambda n: os.path.join(out, n)
    if "banner" in want:
        shoot(banner(D), o("1_배너.png"), 2560, 1440)
    if "profile" in want:
        shoot(profile(D), o("2_프로필.png"), 800, 800)
    if "thumb" in want:
        shoot(thumb_live(D), o("3_썸네일_실시간.png"), 1280, 720)
        shoot(thumb_hit(D["cases"][0], "47.9배"), o("3_썸네일_적중.png"), 1280, 720)
        shoot(thumb_hit(D["cases"][-1], "8.8배"), o("3_썸네일_빗나감.png"), 1280, 720)
    if "wall" in want:
        for i, p in enumerate(wall(D)):
            shoot(p, o("5_적중내역_%d.png" % (i + 1)), 1080, 1350)
    if "cards" in want:
        for i, c in enumerate(D["cases"]):
            shoot(card(c), o("4_카톡_%d_%s_%s.png" % (i + 1, c["rk"].replace(" ", "_"), "적중" if is_hit(c) else "빗나감")), 1080, 1350)
    if "trailer" in want:
        trailer(D, o("6_채널소개영상.mp4"))


if __name__ == "__main__":
    main(sys.argv[1:])
