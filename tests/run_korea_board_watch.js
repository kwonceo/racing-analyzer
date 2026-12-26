/* [한국 배당판 멈춤 감시] 끝난 경주에 머문 한국 탭을 다음 경주로 넘어갈 때까지 새로고침하는가.
 * 원칙 12 — 실제 background.js 를 통째로 실행하고 시계·탭만 가짜로 준다.
 * 원칙 17 — 새로고침해야 하는 경우와 하면 안 되는 경우를 둘 다 본다.
 * 실행: node tests/run_korea_board_watch.js [다른 background.js 경로]
 */
const fs = require('fs'), path = require('path'), vm = require('vm');
const file = process.argv[2] || path.join(__dirname, '..', 'chrome-extension', 'background.js');
const src = fs.readFileSync(file, 'utf8');
const MIN = 60000, T0 = new Date(2026, 11, 26, 10, 30, 0).getTime();   // 발주 10:35
const POST = T0 + 5 * MIN;
const flush = async () => { for (let i = 0; i < 60; i++) await Promise.resolve(); };

/* board(now, lastReload) → { rk, rem, sig } | null(응답 없음) */
async function sim({ board, minutes, start = T0, url = 'https://x.dke-d11diw.site/user_frame.php?PLACE_TYPE=H', store = {}, plan = true, planOk = () => true, notify = true, tab = {} }) {
  let now = start, lastReload = start, had = false, told = '';
  const reloads = [], alarms = {}, ev = () => { const f = []; return { addListener: (x) => f.push(x), f }; };
  const onAlarm = ev(), onMessage = ev();
  const T = Object.assign({ id: 7, url }, tab);
  class D extends Date { constructor(...a) { if (a.length) super(...a); else super(now); } static now() { return now; } }
  const chrome = {
    storage: { local: {
      get: (d, cb) => { const o = Object.assign({}, typeof d === 'object' ? d : {}); for (const k in o) if (k in store) o[k] = JSON.parse(JSON.stringify(store[k])); if (cb) cb(o); return Promise.resolve(o); },
      set: (o, cb) => { Object.assign(store, JSON.parse(JSON.stringify(o))); if (cb) cb(); return Promise.resolve(); },
      remove: async () => {} }, onChanged: ev() },
    alarms: { create: (n, o) => { alarms[n] = { at: o.when || now + o.periodInMinutes * MIN, p: o.periodInMinutes }; }, clear: async (n) => { delete alarms[n]; }, get: async (n) => alarms[n], onAlarm },
    tabs: { query: async () => [T], update: async (id, o) => Object.assign(T, o), create: () => {},
      reload: async () => { reloads.push(now); lastReload = now; had = false; T.discarded = false; },
      sendMessage: async (id, m) => { const b = T.discarded ? null : board(now, lastReload); if (!b) throw new Error('no receiver'); return m.type === 'BOARD_RK' ? { raceKey: b.rk, rem: b.rem, sig: b.sig, odds: b.odds } : null; },
      onUpdated: ev(), onRemoved: ev(), onActivated: ev() },
    runtime: { onMessage, onInstalled: ev(), onStartup: ev(), getPlatformInfo: () => {}, getURL: (x) => x, lastError: null },
    notifications: { create: () => {}, onButtonClicked: ev(), onClicked: ev() },
    action: { setBadgeText: () => {}, setBadgeBackgroundColor: () => {} }, windows: { onRemoved: ev() }, scripting: {},
  };
  const fetch = async () => { if (!planOk(now)) throw new Error('timeout'); return ({ ok: true, json: async () => (plan ? { ymd: '20261226', tracks: [{ venue: '서울', category: 'korea', races: [{ raceNo: 1, planEpoch: POST / 1000 }, { raceNo: 2, planEpoch: (POST + 25 * MIN) / 1000 }] }] } : {}) }); };
  const quiet = { log() {}, warn() {}, error() {}, info() {} };
  vm.runInNewContext(src, { chrome, fetch, console: quiet, Date: D, setInterval: () => 1, clearInterval() {}, setTimeout: () => 1, clearTimeout() {}, AbortSignal, URL, URLSearchParams, self: {} });
  await flush();
  for (; now < start + minutes * MIN; now += 10000) {
    // content.js _finishWatchdog 와 같은 규칙: 카운트다운이 있다가 사라지면 한 번 알린다
    const b = board(now, lastReload);
    if (notify && b) { if (b.rem > 5000) had = true; else if (had && told !== b.rk) { had = false; told = b.rk; onMessage.f.forEach((f) => f({ type: 'RACE_FINISHED', raceKey: b.rk }, { tab: T }, () => {})); } }
    await flush();
    for (const n of Object.keys(alarms)) if (alarms[n].at <= now) { const a = alarms[n]; if (a.p) a.at = now + a.p * MIN; else delete alarms[n]; onAlarm.f.forEach((f) => f({ name: n })); await flush(); }
  }
  const end = board(now, lastReload);
  return { reloads, rk: end && end.rk, tab: T, store };
}
const live = (rk, post) => (now) => ({ rk, rem: post - now > 0 ? post - now : null, sig: rk + Math.floor(Math.min(now, post) / 45000) });
/* 새로고침해야만, 그리고 openAt 이후에만 다음 경주가 뜨는 배당판 */
const sticky = (openAt) => (now, last) => (last >= openAt ? live('서울 2경주', POST + 25 * MIN)(now) : live('서울 1경주', POST)(now));

(async () => {
  let ok = 0, n = 0;
  const check = (name, pass, info) => { n++; ok += pass ? 1 : 0; console.log(`  ${pass ? '✅' : '🔴'} ${name} · ${info}`); };
  let r = await sim({ board: sticky(POST + MIN), minutes: 12 });
  check('바로 넘어가는 판', r.rk === '서울 2경주' && r.reloads.length <= 3, `${r.rk} · 새로고침 ${r.reloads.length}회`);
  r = await sim({ board: sticky(POST + 20 * MIN), minutes: 29 });
  check('🔴 20분 뒤에야 넘어가는 판(이번 증상)', r.rk === '서울 2경주', `${r.rk} · 새로고침 ${r.reloads.length}회`);
  r = await sim({ board: sticky(POST + 6 * MIN), minutes: 20, notify: false });
  check('마감 통지를 놓친 판', r.rk === '서울 2경주', r.rk);
  r = await sim({ board: sticky(POST + 6 * MIN), minutes: 20, notify: false, plan: false });
  check('마감 통지·일정표 둘 다 없는 판', r.rk === '서울 2경주', r.rk);
  r = await sim({ board: (now, last) => { const b = sticky(POST + 8 * MIN)(now, last); return last > POST && now - last < 90000 && b.rk === '서울 1경주' ? { rk: '', rem: null, sig: '' } : b; }, minutes: 25 });
  check('새로고침 직후 경주 이름이 안 읽히는 판', r.rk === '서울 2경주', r.rk);
  r = await sim({ board: (now, last) => (last > T0 ? live('서울 1경주', POST)(now) : null), minutes: 4 });
  check('응답 없는 판(확장 갱신 뒤 F5 안 함)', r.rk === '서울 1경주' && r.reloads.length === 1, `새로고침 ${r.reloads.length}회`);
  r = await sim({ board: live('서울 1경주', POST), minutes: 1, tab: { discarded: true } });
  check('크롬이 재운 탭', r.reloads.length === 1 && r.tab.autoDiscardable === false, `새로고침 ${r.reloads.length}회`);
  const frozen = (now, last) => (last > T0 ? live('서울 1경주', POST)(now) : { rk: '서울 1경주', rem: 200000, sig: 'x' });
  r = await sim({ board: frozen, minutes: 4.5 });
  check('화면이 멈춘 판', r.reloads.length === 1, `새로고침 ${r.reloads.length}회`);
  // ── 12-26 서울 6경주 실물: 끝난 화면에 다른 경주의 남은시간이 계속 보이고(0이 되면 다음 것으로 튐) 배당 한 칸이 깜빡인다 ──
  const other = (now) => { const p = [16, 25, 40, 55, 70].map((m) => POST + m * MIN).find((x) => x > now + 5000); return p - now; };
  const seoul6 = (now, last) => {
    if (last >= POST + 4 * MIN) return live('서울 2경주', POST + 25 * MIN)(now);
    const o = Array.from({ length: 55 }, (_, i) => String(6 + i + (now < POST + 2.3 * MIN && i === 3 ? Math.floor(now / 40000) % 9 / 10 : 0)));
    if (Math.floor(now / 30000) % 2) o[7] = '';
    return { rk: '서울 1경주', rem: now < POST ? POST - now : other(now), sig: o.slice(0, 40).join('|'), odds: o };
  };
  r = await sim({ board: seoul6, minutes: 13 });
  check('🔴 다른 경주 남은시간이 보이는 끝난 판', r.rk === '서울 2경주' && r.reloads[0] <= POST + 6 * MIN, `${r.rk} · 발주 ${((r.reloads[0] - POST) / MIN).toFixed(1)}분 뒤 첫 새로고침`);
  r = await sim({ board: seoul6, minutes: 20, planOk: () => false });
  check('🔴 거기에 일정표까지 못 읽을 때(49분 멈춤)', r.rk === '서울 2경주', `${r.rk} · 발주 ${((r.reloads[0] - POST) / MIN).toFixed(1)}분 뒤 첫 새로고침`);
  r = await sim({ board: seoul6, minutes: 13, planOk: (n) => n > T0 + 2 * MIN });
  check('일정표를 처음에 못 읽어도 1분 뒤 다시', r.rk === '서울 2경주' && r.reloads[0] <= POST + 6 * MIN, r.rk);
  check('기록이 남는다', (r.store.koreaWatchLog || []).some((e) => e.why === '전환' && e.from === '서울 1경주'), `${(r.store.koreaWatchLog || []).length}건`);
  // ── 건드리면 안 되는 경우 ──
  r = await sim({ board: live('서울 1경주', POST), minutes: 4.9 });
  check('진행 중 경주는 새로고침 안 함', r.reloads.length === 0, `새로고침 ${r.reloads.length}회`);
  r = await sim({ board: live('서울 1경주', POST + 8 * MIN), minutes: 12 });
  check('발주가 8분 늦어진 경주는 새로고침 안 함', r.reloads.length === 0, `새로고침 ${r.reloads.length}회`);
  r = await sim({ board: () => ({ rk: '서울 1경주', rem: null, sig: 'x' }), minutes: 60, start: POST - 90 * MIN });
  check('발주 한참 전 배당이 멈춘 판은 새로고침 안 함', r.reloads.length === 0, `새로고침 ${r.reloads.length}회`);
  r = await sim({ board: sticky(POST + MIN), minutes: 20, store: { autoNextRace: false } });
  check('자동전환을 끄면 새로고침 안 함', r.reloads.length === 0, `새로고침 ${r.reloads.length}회`);
  r = await sim({ board: sticky(POST + MIN), minutes: 20, url: 'https://x.dke-d11diw.site/user_frame.php?PLACE_TYPE=J' });
  check('일본 탭 1개는 종전대로(자동전송 꺼짐 = 안 함)', r.reloads.length === 0, `새로고침 ${r.reloads.length}회`);
  r = await sim({ board: live('서울 1경주', POST), minutes: 180 });
  check('끝내 안 넘어가도 계속하되 간격이 늘어난다', r.reloads.length > 15 && r.reloads.length < 70 && r.reloads.at(-1) > POST + 160 * MIN, `175분 새로고침 ${r.reloads.length}회`);
  console.log(`\n  ${ok}/${n}`);
  process.exit(ok === n ? 0 : 1);
})();
