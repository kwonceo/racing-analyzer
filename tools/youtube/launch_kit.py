# -*- coding: utf-8 -*-
"""유튜브 개시 묶음 — 채널 그림·썸네일·대기/종료 화면·제목·설명문을 <운영>/youtube_out/launch/ 에 만든다(2026-12-25 대표 「준비할 것 다 챙겨」).
사용  python tools/youtube/launch_kit.py [--channel "채널이름"] [--date 2026-12-26] [--venues "미즈사와·사가·코치"]
원칙  사설 배당판 이름·주소·화면 없음 · 권유/보장 표현 없음 · 숫자 자랑 없음(적중률·회수율을 그림에 넣지 않는다 — 기간마다 달라진다)"""
import argparse, datetime, io, os, subprocess, sys

BASE = os.environ.get("LIVE_BOARD_BASE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(BASE, "youtube_out", "launch")
CHROME = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe") if os.path.exists(p)), None)
CSS = """*{box-sizing:border-box;margin:0}html,body{width:%dpx;height:%dpx;overflow:hidden;background:#0b0f17;color:#e8eef6;
font-family:"Noto Sans KR","Malgun Gothic",sans-serif;font-variant-numeric:tabular-nums;position:relative}
.g{position:absolute;display:grid;gap:6px}.g i{font-style:normal;display:flex;align-items:center;justify-content:center;border-radius:8px;background:#1b2433;color:#5c6b82;font-weight:700}
.g i.h{background:#24324a;color:#93a1b5}.g i.b{background:#6b4a12;color:#ffd98a}.g i.y{background:#ffd23f;color:#111}.g i.gn{background:#17773f;color:#fff}.g i.o{background:transparent}
.lv{display:inline-block;background:#d92d2d;color:#fff;font-weight:900;border-radius:10px}"""


def grid(n, cell, fs, left, top, extra=""):
    """배당표 모양 무늬 — 숫자는 장식용(실제 배당 아님)이라 흐리게."""
    vals = {(1, 2): ("3.4", "y"), (1, 3): ("8.2", "gn"), (2, 3): ("12", "b"), (2, 5): ("7.1", "gn"), (3, 6): ("24", "b"), (1, 5): ("16", "")}
    out = ['<i class="o"></i>'] + ['<i class="h">%d</i>' % c for c in range(2, n + 1)]
    for r in range(1, n):
        out.append('<i class="h">%d</i>' % r)
        for c in range(2, n + 1):
            if c <= r:
                out.append('<i class="o"></i>')
            else:
                v, k = vals.get((r, c), (str((r * 37 + c * 53) % 180 + 20), ""))
                out.append('<i class="%s">%s</i>' % (k, v))
    return ('<div class="g" style="left:%dpx;top:%dpx;grid-template-columns:repeat(%d,%dpx);grid-auto-rows:%dpx;font-size:%dpx;%s">%s</div>'
            % (left, top, n, cell, int(cell * 0.72), fs, extra, "".join(out)))


def shot(name, w, h, body, png=True):
    html = '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>%s</title><style>%s</style></head><body>%s</body></html>' % (name, CSS % (w, h), body)
    p = os.path.join(OUT, name + ".html")
    io.open(p, "w", encoding="utf-8").write(html)
    if not png:
        return p
    o = os.path.join(OUT, name + ".png")
    if os.path.exists(o):
        os.remove(o)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--force-device-scale-factor=1",
                    "--user-data-dir=" + os.path.join(os.environ.get("TEMP", OUT), "launch_kit_prof"), "--window-size=%d,%d" % (w, h),
                    "--virtual-time-budget=3000", "--screenshot=" + o, "file:///" + p.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    os.remove(p)
    if not os.path.exists(o):
        raise SystemExit("그림을 못 만들었다: " + name)
    return o


TITLE = "[실시간] 일본 지방경마 배당 흐름 · {md} {venues}"
TEXT = """유튜브에 붙여 넣을 글 ({md}) — 필요한 부분만 복사하세요
==================================================

■ 방송 제목 (100자 이내)
{title}

■ 설명
일본 지방경마의 공식 공개 배당이 발주 직전까지 어떻게 움직이는지 보여 드리는 정보 방송입니다.

· 가로 번호와 세로 번호가 만나는 칸이 그 두 번호의 복승 배당입니다.
· 갈색 칸은 5분 사이 배당이 가장 많이 내려간 조합입니다.
· 초록 칸은 분석기가 고른 조합, 노란 칸은 결과입니다.
· 맞은 경주와 빗나간 경주를 모두 그대로 보여 드립니다.

정보·연구용 방송이며 마권 구매를 권하지 않습니다.
결과나 수익을 약속하지 않습니다. 과거 기록은 앞으로의 결과를 뜻하지 않습니다.
만 19세 이상만 시청해 주세요. 도박 문제 상담은 국번 없이 1336(24시간)입니다.

■ 태그
일본경마, 지방경마, 경마 배당, 배당 흐름, 경마 데이터, 실시간 배당, {tags}

■ 채팅창 고정 메시지
정보·연구용 방송입니다. 마권 구매를 권하지 않으며, 사이트·연락처 홍보와 대리 구매 이야기는 바로 지웁니다.

■ 채널 설명
한국 경마와 일본 지방경마·경륜의 배당이 발주 직전까지 어떻게 움직이는지 기록하고, 맞은 경주와 빗나간 경주를 함께 남기는 데이터 채널입니다.
정보·연구 목적이며 마권 구매를 권하지 않습니다.

■ 차단 단어 (스튜디오 → 설정 → 커뮤니티 → 자동 필터 → 차단된 단어에 한 번에 붙여 넣기)
토토, 사설, 먹튀, 충전, 환전, 첫충, 매충, 꽁머니, 총판, 대리구매, 대리베팅, 대리배팅, 픽방, 리딩방, 단톡, 오픈톡, 오픈채팅, 텔레그램, 텔레, 카톡문의, 문의주세요, 가입코드, 추천코드, 놀이터, 안전놀이터, 메이저사이트, 배팅사이트, 베팅사이트, 바카라, 카지노, 슬롯, 원금보장, 수익보장, bit.ly, t.me, open.kakao

■ 방송 설정 (스튜디오에서 고르는 값)
시청자층: 아니요, 아동용이 아닙니다
연령 제한: 예, 만 18세 이상만 시청
카테고리: 스포츠
공개 상태: 처음 10분은 「일부 공개」로 시험 → 이상 없으면 「공개」
지연 시간: 짧은 지연 (초저지연은 끊기기 쉽습니다)
DVR: 켬   채팅: 켬 (링크 차단 켬)
"""


# [2026-12-26] 한국 경마가 주인공인 날(--main korea). 🔴 한국 경주 전 배당은 마사회 공식 실시간값이 아니다 → 「공식 배당」이라고 쓰지 않는다
KOREA_SWAP = [
    ("일본 지방경마의 공식 공개 배당이 발주 직전까지 어떻게 움직이는지 보여 드리는 정보 방송입니다.",
     "한국 경마의 배당이 발주 직전까지 어떻게 움직이는지, 분석기가 어떤 말을 보는지 보여 드리는 정보 방송입니다."),
    ("· 가로 번호와 세로 번호가 만나는 칸이 그 두 번호의 복승 배당입니다.\n· 갈색 칸은 5분 사이 배당이 가장 많이 내려간 조합입니다.\n· 초록 칸은 분석기가 고른 조합, 노란 칸은 결과입니다.",
     "· 파란 번호는 분석기가 중심으로 본 말, 초록 칸은 분석기가 고른 복승 조합입니다.\n· 주황 테두리는 5분 사이 배당이 10% 넘게 내려간 조합입니다.\n· 경주 전 배당은 참고값이고, 결과 배당은 한국마사회 발표값입니다.\n· 추천은 발주 뒤에는 바꾸지 않습니다."),
    ("일본경마, 지방경마, 경마 배당", "한국경마, 경마 실시간, 경마 배당"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", default="")
    ap.add_argument("--date", default=(datetime.date.today() + datetime.timedelta(1)).isoformat())
    ap.add_argument("--venues", default="")
    ap.add_argument("--main", default="japan", choices=("japan", "korea"))
    a = ap.parse_args()
    kr = a.main == "korea"
    what = "한국 경마" if kr else "일본 지방경마"
    os.makedirs(OUT, exist_ok=True)
    d = datetime.date.fromisoformat(a.date)
    md = "%d월 %d일(%s)" % (d.month, d.day, "월화수목금토일"[d.weekday()])
    ch = a.channel.strip()
    small = '<div style="font-size:%dpx;color:#93a1b5;font-weight:700">%s</div>'
    # ① 썸네일 1280×720
    shot("썸네일", 1280, 720, grid(7, 92, 28, 640, 120) + '<div style="position:absolute;inset:0;background:linear-gradient(90deg,#0b0f17 47%,rgba(11,15,23,0) 66%)"></div>'
         '<div style="position:absolute;left:64px;top:84px"><span class="lv" style="font-size:40px;padding:6px 24px">LIVE</span>'
         '<div style="font-size:112px;font-weight:900;line-height:1.12;margin-top:34px">배당이<br><span style="color:#ffd23f">움직인다</span></div>'
         '<div style="font-size:46px;font-weight:700;margin-top:30px">' + what + ' 실시간</div>'
         + (small % (34, md + (" · " + a.venues if a.venues else ""))).replace("font-weight:700", "font-weight:700;margin-top:14px") + '</div>'
         + ('<div style="position:absolute;right:48px;bottom:32px;font-size:28px;font-weight:900;color:#c9d3e0">%s</div>' % ch if ch else ""))
    # ② 채널 배너 2560×1440 — 모든 기기에서 보이는 가운데 1546×423 안에만 글자를 둔다
    shot("채널배너", 2560, 1440, grid(24, 100, 26, 30, -40, "opacity:.35;")
         + '<div style="position:absolute;left:507px;top:508px;width:1546px;height:424px;background:#0b0f17;border-radius:24px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px">'
         '<div style="font-size:104px;font-weight:900;line-height:1.1">%s</div><div style="font-size:42px;color:#c9d3e0;font-weight:700">발주 직전까지 배당이 움직이는 모습을 그대로</div>'
         '<div style="font-size:30px;color:#93a1b5">한국 경마 · 일본 지방경마 · 경륜 · 정보·연구용</div></div>' % (ch or '실시간 <span style="color:#ffd23f">배당 흐름</span>'))
    # ③ 프로필 800×800 — 원으로 잘리므로 가운데에만
    shot("프로필", 800, 800, '<div style="position:absolute;inset:0;background:#131a26"></div>'
         '<svg style="overflow:visible;position:absolute;left:170px;top:190px" width="460" height="420" viewBox="0 0 460 420" fill="none"><path d="M20 70 150 180 250 130 400 330" stroke="#ffd23f" stroke-width="44" stroke-linecap="round" stroke-linejoin="round"/><path d="M300 350H420V230" stroke="#ffd23f" stroke-width="44" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    # ④ 시작 대기 / 종료 화면(OBS 로컬 파일 소스)
    head = '<div style="position:absolute;inset:0;background:linear-gradient(90deg,#0b0f17 55%,rgba(11,15,23,.15) 80%)"></div><div style="position:absolute;left:120px;top:300px">'
    note = '<div style="position:absolute;left:120px;bottom:72px;font-size:26px;color:#93a1b5">정보·연구용 방송 · 마권 구매를 권하지 않습니다 · 만 19세 이상 시청</div>'
    shot("시작대기", 1920, 1080, grid(7, 104, 28, 1130, 250, "opacity:.9;") + head +
         '<span class="lv" style="font-size:34px;padding:6px 22px">LIVE</span><div style="font-size:120px;font-weight:900;margin-top:28px">잠시 후 시작합니다</div>'
         '<div style="font-size:44px;color:#c9d3e0;font-weight:700;margin-top:24px">' + what + ' 실시간 배당 흐름</div></div>' + note, png=False)
    shot("방송종료", 1920, 1080, grid(7, 104, 28, 1130, 250, "opacity:.9;") + head +
         '<div style="font-size:120px;font-weight:900">오늘 방송을 마칩니다</div>'
         '<div style="font-size:44px;color:#c9d3e0;font-weight:700;margin-top:24px">맞은 경주도 빗나간 경주도 영상에 그대로 남깁니다</div></div>' + note, png=False)
    title = TITLE.format(md="%d/%d" % (d.month, d.day), venues=a.venues).strip()
    text = TEXT
    if kr:
        title = title.replace("일본 지방경마", "한국 경마")
        for x, y in KOREA_SWAP:
            assert x in text, x[:30]           # 본문을 고치면 여기도 함께 고친다
            text = text.replace(x, y)
    io.open(os.path.join(OUT, "제목_설명_태그.txt"), "w", encoding="utf-8-sig", newline="\r\n").write(
        text.format(md=md, title=title, tags=", ".join(v for v in a.venues.split("·") if v) or "일본 경주"))
    print("만듦:", OUT)
    for f in sorted(os.listdir(OUT)):
        print("  ", f, os.path.getsize(os.path.join(OUT, f)))


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()
