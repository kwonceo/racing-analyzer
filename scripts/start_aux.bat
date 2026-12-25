@echo off
setlocal
REM ============================================================
REM  보조 프로세스를 띄운다 (8011 서버와 별개 · 없을 때만).
REM   . 8012 tools\forecast_ui.py        전적표 분석 화면
REM   . 8013 tools\review_ui.py          대표 복기 화면(3층)
REM   . 8014 tools\youtube\live_board.py 유튜브 방송 화면(OBS 브라우저 소스) - 2026-12-05 추가
REM   .      tools\form_forecast.py --daemon   경마 자동 예측 - 2026-11-08 자동시작 제외(대표 「원할 때만」 · opus 하루 약 10달러)
REM   .      tools\keirin_forecast.py --daemon 경륜 자동 예측 - 2026-11-08 자동시작 제외(필요하면 8012 화면에서 누를 때만)
REM   .      tools\\youtube\\proof_ledger.py --loop --push  증거 장부(경주 전 지문 -> GitHub) - 2026-12-08 추가(사용자 세션이어야 push 된다)
REM   .      tools\\preview7.py --live  예상평 7줄 실시간 기록·채점 - 2026-12-08 추가
REM   .      tools\youtube\broadcast_watch.py --loop  방송 화면 지킴이(8014·8016 이 죽으면 되살림) - 2026-12-25 추가
REM  2026-09-25 신설 - 재부팅·다운 뒤 넷 다 꺼진 채 남아 있던 것(9/09 이후 예측 12건뿐).
REM  start_server_only.bat 이 부팅 때 이것을 부른다. 사람이 직접 실행해도 된다.
REM  중복 기동 방지: 포트(8012·8013)는 LISTENING, 데몬은 명령줄로 확인한다.
REM ============================================================
cd /d "%~dp0.."
set "PY=C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=py"
set "LOGDIR=%CD%\logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$env:PYTHONIOENCODING='utf-8'; $root='%CD%'; $py='%PY%'; $log='%LOGDIR%\autostart.log';" ^
  "$procs = Get-CimInstance Win32_Process -Filter \"name='python.exe'\" | ForEach-Object { $_.CommandLine };" ^
  "$jobs = @(" ^
  "  @{tag='8012'; args='-u tools/forecast_ui.py';           key='forecast_ui.py';   out='forecast_ui'}," ^
  "  @{tag='8013'; args='-u tools/review_ui.py';             key='review_ui.py';     out='review_ui'}," ^
  "  @{tag='8014'; args='-u tools/youtube/live_board.py';    key='live_board.py';    out='live_board'}," ^
  "  @{tag='8016'; args='-u tools/youtube/korea_board.py';   key='korea_board.py';   out='korea_board'}," ^
  "  @{tag='watch'; args='-u tools/youtube/broadcast_watch.py --loop'; key='broadcast_watch.py --loop'; out='broadcast_watch'}," ^
  "  @{tag='proof'; args='-u tools/youtube/proof_ledger.py --loop --push'; key='proof_ledger.py'; out='proof_ledger'}," ^
  "  @{tag='pv7';   args='-u tools/preview7.py --live';     key='preview7.py';      out='preview7_live'}" ^
  ");" ^
  "foreach ($j in $jobs) {" ^
  "  $running = $procs | Where-Object { $_ -and $_ -match [regex]::Escape($j.key) };" ^
  "  if ($running) { Add-Content $log ('[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] AUX SKIP ' + $j.tag + ' already running'); continue }" ^
  "  Start-Process -FilePath $py -ArgumentList $j.args -WorkingDirectory $root -RedirectStandardOutput ($root + '\logs\' + $j.out + '.out') -RedirectStandardError ($root + '\logs\' + $j.out + '.err') -WindowStyle Hidden;" ^
  "  Add-Content $log ('[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] AUX START ' + $j.tag);" ^
  "}"
exit /b 0
