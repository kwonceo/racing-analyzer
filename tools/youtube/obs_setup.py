# -*- coding: utf-8 -*-
"""OBS 방송 설정 묶음 — 장면 4개와 출력 설정을 OBS 폴더에 넣는다(2026-12-25 대표 「준비할 것 다 챙겨」).
사용  python tools/youtube/obs_setup.py            넣기(OBS 가 꺼져 있을 때만 · 있던 같은 이름 파일은 .bak_<시각> 으로 남긴다)
      python tools/youtube/obs_setup.py --dry DIR  DIR 에만 만들어 본다
장면  1 시작대기 · 2 본방송(8014) · 3 한국경마(8016) · 4 방송종료
출력  1920×1080 30fps · 6000kbps · x264 veryfast(이 PC 의 GT 1030 은 NVENC 하드웨어 인코더가 없다) · 키프레임 2초 · 소리 128kbps
🔒 스트림 키는 넣지 않는다 — 대표가 OBS 설정 → 방송 에서 직접 넣는다."""
import io, json, os, shutil, subprocess, sys, time

BASE = os.environ.get("LIVE_BOARD_BASE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KIT = os.path.join(BASE, "youtube_out", "launch")
NAME = "Broadcast"           # 파일·프로필 이름은 영문(OBS 가 한글 이름 파일을 바꿔 저장하는 문제를 피한다)
SCENES = [("1 시작대기", "대기 화면", {"is_local_file": True, "local_file": os.path.join(KIT, "시작대기.html").replace("\\", "/")}),
          ("2 본방송", "본방송 화면", {"url": "http://127.0.0.1:8014/"}),
          ("3 한국경마", "한국경마 화면", {"url": "http://127.0.0.1:8016/"}),
          ("4 방송종료", "종료 화면", {"is_local_file": True, "local_file": os.path.join(KIT, "방송종료.html").replace("\\", "/")})]


def collection():
    src = []
    for scene, name, st in SCENES:
        src.append({"id": "browser_source", "versioned_id": "browser_source", "name": name, "enabled": True, "muted": True, "volume": 1.0,
                    "settings": dict({"width": 1920, "height": 1080, "fps": 30, "fps_custom": True, "shutdown": False,
                                      "restart_when_active": scene.startswith(("1", "4")), "reroute_audio": False}, **st)})
        src.append({"id": "scene", "versioned_id": "scene", "name": scene, "enabled": True, "muted": False, "volume": 1.0,
                    "settings": {"custom_size": False, "id_counter": 1, "items": [
                        {"name": name, "id": 1, "visible": True, "locked": True, "rot": 0.0, "align": 5,
                         "pos": {"x": 0.0, "y": 0.0}, "scale": {"x": 1.0, "y": 1.0}, "bounds_type": 2, "bounds_align": 0,
                         "bounds": {"x": 1920.0, "y": 1080.0}, "crop_left": 0, "crop_top": 0, "crop_right": 0, "crop_bottom": 0}]}})
    return {"name": NAME, "current_scene": SCENES[0][0], "current_program_scene": SCENES[0][0],
            "scene_order": [{"name": s[0]} for s in SCENES], "sources": src, "groups": [],
            "current_transition": "페이드", "transition_duration": 300, "transitions": [], "saved_projectors": [], "quick_transitions": []}


BASIC = """[General]
Name=%s

[Output]
Mode=Simple
Reconnect=true
RetryDelay=2
MaxRetries=100

[SimpleOutput]
VBitrate=6000
ABitrate=128
StreamEncoder=x264
Preset=veryfast
UseAdvanced=true
x264Settings=keyint=60
RecQuality=Stream
RecFormat2=mkv
FilePath=%s

[Video]
BaseCX=1920
BaseCY=1080
OutputCX=1920
OutputCY=1080
FPSType=0
FPSCommon=30

[Audio]
SampleRate=48000
ChannelSetup=Stereo
"""


def ini_set(path, sec, kv):
    """ini 의 [sec] 안 키만 바꾼다(나머지 줄은 그대로)."""
    lines = io.open(path, encoding="utf-8-sig").read().splitlines() if os.path.exists(path) else []
    kv, out, cur, done = dict(kv), [], None, False
    for ln in lines + ["[__end__]"]:
        if ln.startswith("["):
            if cur == sec:
                while out and not out[-1].strip():
                    out.pop()
                out += ["%s=%s" % x for x in kv.items()] + [""]
                done = True
            cur = ln.strip()[1:-1]
        elif cur == sec and ln.split("=", 1)[0] in kv:
            ln = "%s=%s" % (ln.split("=", 1)[0], kv.pop(ln.split("=", 1)[0]))
        out.append(ln)
    out.pop()
    if not done:
        out += ["[%s]" % sec] + ["%s=%s" % x for x in kv.items()] + [""]
    io.open(path, "w", encoding="utf-8", newline="\r\n").write("\n".join(out))


def main():
    dry = sys.argv[sys.argv.index("--dry") + 1] if "--dry" in sys.argv else None
    root = dry or os.path.join(os.environ["APPDATA"], "obs-studio")
    if not dry and "obs64.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe"], capture_output=True).stdout.decode("cp949", "ignore"):
        raise SystemExit("OBS 가 켜져 있습니다 — 끄고 다시 실행하세요(켜 둔 채 넣으면 OBS 가 끌 때 덮어쓴다).")
    rec = os.path.join(BASE, "youtube_out", "recordings")
    prof, scn = os.path.join(root, "basic", "profiles", NAME), os.path.join(root, "basic", "scenes")
    for d in (prof, scn, rec if not dry else prof):
        os.makedirs(d, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    for p in (os.path.join(prof, "basic.ini"), os.path.join(scn, NAME + ".json"), os.path.join(root, "user.ini"), os.path.join(root, "global.ini")):
        if os.path.exists(p):
            shutil.copy2(p, p + ".bak_" + stamp)
    io.open(os.path.join(prof, "basic.ini"), "w", encoding="utf-8", newline="\r\n").write(BASIC % (NAME, rec.replace("\\", "/")))
    io.open(os.path.join(scn, NAME + ".json"), "w", encoding="utf-8").write(json.dumps(collection(), ensure_ascii=False, indent=1))
    pick = {"Profile": NAME, "ProfileDir": NAME, "SceneCollection": NAME, "SceneCollectionFile": NAME}
    ini_set(os.path.join(root, "user.ini"), "Basic", pick)
    ini_set(os.path.join(root, "user.ini"), "General", {"FirstRun": "true", "ConfirmOnExit": "true"})
    ini_set(os.path.join(root, "user.ini"), "BasicWindow", {"WarnBeforeStartingStream": "true", "WarnBeforeStoppingStream": "true"})
    print("넣음:", root)


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    main()
