// #2673: Live three-client shared world-clock verification:
//   - Installed signed Windows 0.2.17 (via PlayerBridge + KeyShot on private Win32 desktop)
//   - Ordinary desktop web browser client (Playwright Chromium 1280x720, pointer: fine)
//   - Mobile web client (Playwright Chromium Pixel 7 touch profile, pointer: coarse, maxTouchPoints > 0)
// All three connect to the same isolated local Worker (cloudflare/dev.mjs behind relay.mjs).
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium, devices } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const [SITE, RELAY, BRIDGE_DIR, CUE_DIR, SHOT_DIR, OUT_JSON] = process.argv.slice(2);
if (!OUT_JSON) {
  throw new Error('usage: verify.mjs <site> <relay> <bridgeDir> <cueDir> <shotDir> <outJson>');
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const worldStampOf = (d) => Math.round(Date.UTC(d.year, d.month - 1, d.date) + d.hour * 36e5);
const fmtCivil = (ms) => new Date(ms).toISOString().replace('T', ' ').replace('Z', '');

async function waitFor(label, fn, timeoutMs = 45000, intervalMs = 150) {
  const deadline = Date.now() + timeoutMs;
  let last;
  while (Date.now() < deadline) {
    last = await fn();
    if (last?.ok) return last;
    await sleep(intervalMs);
  }
  throw new Error(`Timed out waiting for ${label}: ${JSON.stringify(last)}`);
}

async function readBridgeCsv(filename, key = 'Packet') {
  try {
    const raw = (await fs.readFile(path.join(BRIDGE_DIR, filename), 'utf8')).replace(/^\uFEFF/, '');
    const re = new RegExp(`"${key}","((?:""|[^"])*)"`);
    const m = raw.match(re);
    if (!m) return null;
    return m[1].replace(/""/g, '"');
  } catch (e) {
    if (e.code === 'ENOENT' || e.code === 'EBUSY' || e.code === 'EACCES') return null;
    throw e;
  }
}

async function readWindowsClock() {
  const packet = await readBridgeCsv('world-time.csv', 'Packet');
  if (!packet) return null;
  const f = packet.split('\\t');
  if (f.length !== 6) return null;
  const [ver, q, stamp, receivedAt, paused, spool] = f.map(Number);
  if (![ver, q, stamp, receivedAt, paused, spool].every(Number.isFinite)) return null;
  const rate = spool !== 0 ? spool * 5400 : paused ? 0 : 1;
  const now = Date.now();
  const projectedStamp = Math.round(stamp + Math.max(0, now - receivedAt) * rate);
  return { raw: packet, ver, q, stamp, receivedAt, paused, spool, rate, sampledAt: now, projectedStamp };
}

async function readWindowsPeers() {
  const packet = await readBridgeCsv('peers.csv', 'Packet');
  const visitorsStr = await readBridgeCsv('peers.csv', 'Visitors');
  if (!packet) return null;
  const rows = packet.split('\\n').map((r) => r.split('\\t'));
  const ownId = rows[0]?.[0] === '1' ? (rows[0][1] || '') : '';
  const peers = rows
    .slice(1)
    .filter((r) => r.length >= 10 && r[0] !== 'b' && r[0] !== 'k')
    .map((r) => ({ id: r[0], name: r[1], away: r[9] === '1' }));
  return { ownId, visitors: visitorsStr != null ? Number(visitorsStr) : null, peers };
}

async function fetchTrace() {
  const r = await fetch(`${RELAY}/__trace`);
  assert.equal(r.status, 200);
  return r.json();
}

async function touchCue(name) {
  await fs.writeFile(path.join(CUE_DIR, name), new Date().toISOString() + '\n');
}

async function waitMark(name, timeoutMs = 45000) {
  return waitFor(`mark ${name}`, async () => {
    try {
      const txt = await fs.readFile(path.join(SHOT_DIR, 'marks.txt'), 'utf8');
      const lines = txt.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
      return { ok: lines.includes(name), lines };
    } catch (e) {
      if (e.code === 'ENOENT') return { ok: false, lines: [] };
      throw e;
    }
  }, timeoutMs, 200);
}

async function openWebClient(browser, { label, name, at, mobile }) {
  const ctx = await browser.newContext(
    mobile
      ? { ...devices['Pixel 7'], viewport: { width: 915, height: 412 }, deviceScaleFactor: 1, locale: 'sv-SE' }
      : { viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1, locale: 'sv-SE' },
  );
  await ctx.addInitScript(({ playerName }) => {
    localStorage.setItem('lunden.name', playerName);
  }, { playerName: name });
  const page = await ctx.newPage();
  const pageErrors = [];
  page.on('pageerror', (e) => { pageErrors.push(e.message); console.error(`[${label} pageerror]`, e.message); });
  const url = `${SITE}/?test=lazy&shot&weather=clear&mess=0&at=${at}&cloud=${encodeURIComponent(RELAY)}`;
  await page.goto(url, { waitUntil: 'domcontentloaded' });

  await waitFor(`${label} app & timeSync ready`, async () => {
    const info = await page.evaluate(() => {
      const app = window.__app;
      if (!app?.ghosts || !app?.timeSync || !app?.day) {
        return { ready: false, loadingStep: window.__lundenLoading?.name ?? null };
      }
      return {
        ready: true,
        connected: app.ghosts.connected,
        me: app.ghosts.me,
        capable: app.timeSync.capable,
        q: app.timeSync.q,
        disabled: app.timeSync.disabled,
        coarse: matchMedia('(pointer: coarse)').matches,
        touchPoints: navigator.maxTouchPoints,
        touchEnabled: !!app.touch?.enabled,
        isPhoneDevice: !!app.isPhoneDevice,
      };
    });
    return { ok: !!(info?.ready && info.connected && info.me && info.capable && !info.disabled), info };
  }, 180000, 300);

  // Keep both web clients connected (clockPanel.open feeds ghosts.keepConnected) while Windows boots.
  await page.evaluate(() => {
    window.__app.showClock(true);
    window.__app.clockPanel.render();
  });

  // Instrument production TimeSync.onApply & TimeSync.receive without changing any behavior.
  const profile = await page.evaluate(() => {
    const app = window.__app;
    const ts = app.timeSync;
    const log = { applies: [], receives: [], notices: [] };
    const origApply = ts.onApply;
    const origReceive = ts.receive.bind(ts);
    const origNotice = ts.notice;
    ts.onApply = () => {
      const d = app.day;
      log.applies.push({
        at: Date.now(),
        q: ts.q,
        stamp: Math.round(Date.UTC(d.year, d.month - 1, d.date) + d.hour * 36e5),
        paused: !!d.paused,
        spool: d.spool,
      });
      return origApply();
    };
    ts.notice = (text) => {
      log.notices.push({ at: Date.now(), text });
      return origNotice(text);
    };
    ts.receive = (m, who = null) => {
      const before = log.applies.length;
      const ret = origReceive(m, who);
      log.receives.push({
        at: Date.now(),
        q: m?.q ?? null,
        stamp: m?.stamp ?? null,
        p: m?.p ?? null,
        s: m?.s ?? null,
        who: who ? (who.name || 'peer') : null,
        why: m?.why ?? null,
        applied: log.applies.length > before,
      });
      return ret;
    };
    window.__clockProbe = log;
    return {
      me: app.ghosts.me,
      q: ts.q,
      coarse: matchMedia('(pointer: coarse)').matches,
      touchPoints: navigator.maxTouchPoints,
      touchEnabled: !!app.touch?.enabled,
      viewport: { width: innerWidth, height: innerHeight, dpr: devicePixelRatio },
    };
  });

  if (mobile) {
    assert.equal(profile.coarse, true, 'Mobile profile must have pointer: coarse');
    assert.ok(profile.touchPoints > 0, 'Mobile profile must have maxTouchPoints > 0');
  } else {
    assert.equal(profile.coarse, false, 'Desktop profile must have pointer: fine');
    assert.equal(profile.touchPoints, 0, 'Desktop profile must have maxTouchPoints === 0');
  }

  return { ctx, page, label, name, profile, pageErrors };
}

async function readWebClock(client) {
  return client.page.evaluate(() => {
    const app = window.__app;
    const d = app.day;
    const now = Date.now();
    // Advance day with 0 dt so sharedTime projects cleanly from realAt right now.
    d.update(0);
    app.clockPanel.render();
    const stamp = Math.round(Date.UTC(d.year, d.month - 1, d.date) + d.hour * 36e5);
    return {
      sampledAt: now,
      connected: app.ghosts.connected,
      me: app.ghosts.me,
      q: app.timeSync.q,
      capable: app.timeSync.capable,
      year: d.year,
      month: d.month,
      date: d.date,
      hour: d.hour,
      paused: !!d.paused,
      spool: d.spool,
      stamp,
      panelTime: document.querySelector('#clock-panel .time')?.textContent?.trim() ?? '',
      panelInfo: document.querySelector('#clock-panel .info')?.textContent?.trim() ?? '',
      others: [...app.ghosts.others.values()].map((g) => ({ id: g.id, name: g.name, away: !!g.away })),
      applyCount: window.__clockProbe.applies.length,
      receiveCount: window.__clockProbe.receives.length,
      noticeCount: window.__clockProbe.notices.length,
    };
  });
}

async function captureWebShot(client, filename) {
  await client.page.evaluate(() => {
    const app = window.__app;
    app.day.update(0);
    app.showClock(true);
    app.clockPanel.render();
    app.renderer.shadowMap.enabled = true;
    app.quality.set(app.quality.max, 'shot');
    app.renderer.shadowMap.needsUpdate = true;
    app.detail().last.set(1e9, 0, 0);
    app.detail().update(app.camera);
    app.testMode.draw();
  });
  await client.page.screenshot({ path: path.join(SHOT_DIR, filename), animations: 'disabled', timeout: 60000 });
  await client.page.evaluate(() => {
    const app = window.__app;
    app.renderer.shadowMap.enabled = false;
    app.quality.set(0, 'shot');
  });
}

async function sampleAll(desktop, mobile) {
  const [trace, desk, mob, win] = await Promise.all([
    fetchTrace(),
    readWebClock(desktop),
    readWebClock(mobile),
    readWindowsClock(),
  ]);
  const auth = trace.authoritative;
  const authAt = (t) => {
    const rate = auth.s !== 0 ? auth.s * 5400 : auth.p ? 0 : 1;
    return Math.round(auth.stamp + Math.max(0, t - auth.at) * rate);
  };
  return {
    sampledIso: new Date().toISOString(),
    authoritative: {
      q: auth.q,
      p: auth.p,
      s: auth.s,
      projectedStamp: auth.projectedStamp,
      civil: fmtCivil(auth.projectedStamp),
    },
    desktop: {
      q: desk.q,
      paused: desk.paused,
      stamp: desk.stamp,
      civil: fmtCivil(desk.stamp),
      errorVsWorkerMs: desk.stamp - authAt(desk.sampledAt),
      panelTime: desk.panelTime,
      panelInfo: desk.panelInfo,
      applyCount: desk.applyCount,
      noticeCount: desk.noticeCount,
    },
    mobile: {
      q: mob.q,
      paused: mob.paused,
      stamp: mob.stamp,
      civil: fmtCivil(mob.stamp),
      errorVsWorkerMs: mob.stamp - authAt(mob.sampledAt),
      panelTime: mob.panelTime,
      panelInfo: mob.panelInfo,
      applyCount: mob.applyCount,
      noticeCount: mob.noticeCount,
    },
    windows: {
      q: win.q,
      paused: win.paused === 1,
      stamp: win.stamp,
      receivedAt: win.receivedAt,
      projectedStamp: win.projectedStamp,
      civil: fmtCivil(win.projectedStamp),
      errorVsWorkerMs: win.projectedStamp - authAt(win.sampledAt),
    },
  };
}

async function main() {
  const report = { startedAt: new Date().toISOString(), phases: {} };
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROME_PATH,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-background-timer-throttling'],
  });
  let desktop, mobile;
  try {
    console.log('[1] Opening Desktop web and Mobile web clients first (before launching Windows 0.2.17)...');
    [desktop, mobile] = await Promise.all([
      openWebClient(browser, { label: 'desktop', name: 'Dator', at: '1.6,-8.0,180,8,0', mobile: false }),
      openWebClient(browser, { label: 'mobile', name: 'Mobil', at: '4.2,-8.0,180,8,0', mobile: true }),
    ]);
    await waitFor('Desktop and Mobile connected together', async () => {
      const [desk, mob] = await Promise.all([readWebClock(desktop), readWebClock(mobile)]);
      return {
        ok: desk.connected && mob.connected && desk.others.some((p) => p.id === mob.me) && mob.others.some((p) => p.id === desk.me),
        desk: { me: desk.me, q: desk.q, others: desk.others },
        mob: { me: mob.me, q: mob.q, others: mob.others },
      };
    }, 30000, 200);
    console.log('[1] Desktop & Mobile connected! Launching Signed Windows 0.2.17...');
    await touchCue('cue-00-launch-windows');
    await waitMark('ready', 150000);

    // Wait until all 3 clients see each other in the same room and have initial clock q=0.
    const joined = await waitFor('all 3 clients in same room', async () => {
      const [winPeers, winClock, desk, mob] = await Promise.all([
        readWindowsPeers(),
        readWindowsClock(),
        readWebClock(desktop),
        readWebClock(mobile),
      ]);
      const ok = !!(
        winPeers?.ownId &&
        winPeers.visitors === 3 &&
        winClock &&
        desk.connected &&
        mob.connected &&
        desk.others.length === 2 &&
        mob.others.length === 2 &&
        desk.others.some((p) => p.id === winPeers.ownId && !p.away) &&
        mob.others.some((p) => p.id === winPeers.ownId && !p.away) &&
        desk.q === winClock.q &&
        mob.q === winClock.q
      );
      return { ok, winPeers, winClock, desk: { me: desk.me, q: desk.q, others: desk.others }, mob: { me: mob.me, q: mob.q, others: mob.others } };
    }, 60000, 250);

    const ids = {
      windows: joined.winPeers.ownId,
      desktop: joined.desk.me,
      mobile: joined.mob.me,
    };
    const traceAtJoin = await fetchTrace();
    const welcomeTmSends = traceAtJoin.trace.filter((e) => e.dir === 'c->w' && e.type === 'tm');
    assert.equal(welcomeTmSends.length, 0, 'No client may send tm on initial welcome');
    report.profiles = { desktop: desktop.profile, mobile: mobile.profile };
    report.initialIds = ids;
    report.phases.phase1_initialJoin = {
      q: joined.winClock.q,
      visitors: joined.winPeers.visitors,
      welcomeTmSends: welcomeTmSends.length,
      convergence: await sampleAll(desktop, mobile),
    };
    console.log('[1] All 3 joined:', ids, 'q=', joined.winClock.q);

    // Phase 2: Shared pause 3s before midnight (2026-04-15 23:59:57.000, p=1) + duplicate-tm check.
    console.log('[2] Setting shared pause at 2026-04-15 23:59:57.000 from Desktop web...');
    const targetPausedStamp = Date.UTC(2026, 3, 15, 23, 59, 57, 0);
    const midnightStamp = Date.UTC(2026, 3, 16, 0, 0, 0, 0);
    const beforePauseApplies = {
      desktop: (await readWebClock(desktop)).applyCount,
      mobile: (await readWebClock(mobile)).applyCount,
    };
    await desktop.page.evaluate((stamp) => {
      const app = window.__app;
      const t = new Date(stamp);
      Object.assign(app.day, {
        year: t.getUTCFullYear(),
        month: t.getUTCMonth() + 1,
        date: t.getUTCDate(),
        hour: t.getUTCHours() + t.getUTCMinutes() / 60 + (t.getUTCSeconds() + t.getUTCMilliseconds() / 1000) / 3600,
        paused: true,
        spool: 0,
        realAt: Date.now(),
      });
      app.day.update(0);
      app.clockPanel.render();
      if (!app.timeSync.local('set')) throw new Error('desktop timeSync.local(set) returned false');
    }, targetPausedStamp);

    const pausedQ = joined.winClock.q + 1;
    await waitFor(`all 3 converged to paused q=${pausedQ}`, async () => {
      const [desk, mob, win] = await Promise.all([readWebClock(desktop), readWebClock(mobile), readWindowsClock()]);
      return {
        ok: desk.q === pausedQ && mob.q === pausedQ && win?.q === pausedQ && desk.paused && mob.paused && win.paused === 1,
        desk: { q: desk.q, paused: desk.paused, stamp: desk.stamp },
        mob: { q: mob.q, paused: mob.paused, stamp: mob.stamp },
        win: win ? { q: win.q, paused: win.paused, stamp: win.stamp } : null,
      };
    });

    await sleep(1200);
    const pausedSample = await sampleAll(desktop, mobile);
    assert.equal(pausedSample.desktop.stamp, targetPausedStamp, 'Desktop drifted while paused');
    assert.equal(pausedSample.mobile.stamp, targetPausedStamp, 'Mobile drifted while paused');
    assert.equal(pausedSample.windows.projectedStamp, targetPausedStamp, 'Windows drifted while paused');
    assert.equal(pausedSample.desktop.applyCount - beforePauseApplies.desktop, 1, 'Desktop must apply q=1 once');
    assert.equal(pausedSample.mobile.applyCount - beforePauseApplies.mobile, 1, 'Mobile must apply q=1 once');

    // Explicit duplicate tm injection test at q=pausedQ.
    console.log('[2b] Injecting duplicate tm frame for q=' + pausedQ + ' to all 3 clients...');
    const preDupWin = await readWindowsClock();
    const preDupDesk = await readWebClock(desktop);
    const preDupMob = await readWebClock(mobile);
    const dupRes = await fetch(`${RELAY}/__dup-tm`, { method: 'POST' });
    assert.equal(dupRes.status, 200);
    const dupInfo = await dupRes.json();
    await sleep(600);
    const postDupWin = await readWindowsClock();
    const postDupDesk = await readWebClock(desktop);
    const postDupMob = await readWebClock(mobile);
    // Non-sender web peer (Mobile) and Signed Windows (PlayerRoom.cs) must strictly ignore duplicate tm at same q.
    assert.equal(postDupMob.applyCount, preDupMob.applyCount, 'Mobile (non-sender) must ignore duplicate tm');
    assert.equal(postDupMob.noticeCount, preDupMob.noticeCount, 'Mobile must not show duplicate notice');
    assert.equal(postDupDesk.noticeCount, preDupDesk.noticeCount, 'Desktop must not show duplicate notice');
    assert.equal(postDupWin.raw, preDupWin.raw, 'Windows world-time.csv must ignore duplicate tm');
    const desktopDupExtraApplies = postDupDesk.applyCount - preDupDesk.applyCount;
    if (desktopDupExtraApplies > 0) {
      console.log(`[2b] NOTE (recorded finding): sender Desktop re-applied synthetic duplicate tm (+${desktopDupExtraApplies}, notices +0) because ghosts.js passes who=null when m.i===me and timesync.js:28 guards on who.`);
    }

    report.phases.phase2_sharedPauseAndDuplicateCheck = {
      targetStamp: targetPausedStamp,
      targetCivil: fmtCivil(targetPausedStamp),
      pausedHoldMs: 1200,
      convergence: pausedSample,
      applyDeltaOnEdit: {
        desktop: pausedSample.desktop.applyCount - beforePauseApplies.desktop,
        mobile: pausedSample.mobile.applyCount - beforePauseApplies.mobile,
      },
      duplicateTmTest: {
        injected: dupInfo.injected,
        targetCount: dupInfo.targets.length,
        extraApplies: {
          desktopSender: desktopDupExtraApplies,
          mobilePeer: postDupMob.applyCount - preDupMob.applyCount,
          windowsCsvChanged: postDupWin.raw !== preDupWin.raw,
        },
        extraNotices: {
          desktop: postDupDesk.noticeCount - preDupDesk.noticeCount,
          mobile: postDupMob.noticeCount - preDupMob.noticeCount,
        },
        note: desktopDupExtraApplies > 0
          ? 'Finding: src/timesync.js:28 checks `m.q === this.q && who && !m.why`, while src/ghosts.js:845 passes `who = null` when `m.i === this.me`, so a synthetic duplicate tm frame replayed to the original sender re-runs onApply (0 notices, 0 echo sends); non-sender Mobile and Signed Windows 0.2.17 both ignore it.'
          : 'All three clients ignored the synthetic duplicate tm frame.',
      },
    };
    console.log('[2] Shared pause & duplicate suppression OK!');

    // Phase 3a: Signed Windows disconnect (ESCAPE -> pause menu -> 4100 away) & reconnect on SAME revision q=1.
    console.log('[3a] Disconnecting Signed Windows 0.2.17 via ESCAPE pause menu (same revision q=' + pausedQ + ')...');
    const winClockBeforeDisconnect = await readWindowsClock();
    await touchCue('cue-01-escape-pause');
    await waitMark('paused-in-game', 20000);

    await waitFor('Windows marked away (4100) on peers and Visitors=0', async () => {
      const [desk, mob, winPeers, winClock] = await Promise.all([
        readWebClock(desktop),
        readWebClock(mobile),
        readWindowsPeers(),
        readWindowsClock(),
      ]);
      const dWin = desk.others.find((p) => p.id === ids.windows);
      const mWin = mob.others.find((p) => p.id === ids.windows);
      return {
        ok: !!(dWin?.away === true && mWin?.away === true && winClock?.q === pausedQ),
        dWin, mWin, winPeers, winClock,
      };
    }, 25000, 250);
    const winClockWhileAway = await readWindowsClock();
    assert.equal(winClockWhileAway.raw, winClockBeforeDisconnect.raw, 'Windows world-time.csv must persist anchor while disconnected');

    await sleep(1000);
    console.log('[3a] Reconnecting Signed Windows 0.2.17 via ESCAPE resume...');
    await touchCue('cue-02-escape-resume');
    await waitMark('resumed-in-game', 20000);

    const winReconnected = await waitFor('Windows reconnected with SAME id & reanchored same revision', async () => {
      const [winPeers, winClock, desk, mob] = await Promise.all([
        readWindowsPeers(),
        readWindowsClock(),
        readWebClock(desktop),
        readWebClock(mobile),
      ]);
      const dWin = desk.others.find((p) => p.id === ids.windows);
      const mWin = mob.others.find((p) => p.id === ids.windows);
      return {
        ok: !!(
          winPeers?.ownId === ids.windows &&
          winPeers.visitors === 3 &&
          winClock?.q === pausedQ &&
          winClock.receivedAt > winClockBeforeDisconnect.receivedAt &&
          dWin?.away === false &&
          mWin?.away === false
        ),
        winPeers, winClock, dWin, mWin,
      };
    }, 30000, 250);

    // Phase 3b: Mobile web disconnect (start/pause menu -> 4100 away) & reconnect on SAME revision q=1.
    console.log('[3b] Disconnecting Mobile web via pause overlay (same revision q=' + pausedQ + ')...');
    const mobNoticesBefore = (await readWebClock(mobile)).noticeCount;
    const deskNoticesBefore = (await readWebClock(desktop)).noticeCount;
    await mobile.page.evaluate(() => {
      window.__app.showClock(false);
      window.__app.showOverlay(true);
    });
    await waitFor('Mobile marked away on Desktop & Windows', async () => {
      const [desk, mob, winPeers] = await Promise.all([readWebClock(desktop), readWebClock(mobile), readWindowsPeers()]);
      const dMob = desk.others.find((p) => p.id === ids.mobile);
      return { ok: !!(mob.connected === false && dMob?.away === true && winPeers?.visitors === 2), mobConnected: mob.connected, dMob, visitors: winPeers?.visitors };
    }, 20000, 200);

    await sleep(800);
    console.log('[3b] Reconnecting Mobile web...');
    await mobile.page.evaluate(() => window.__app.resumeFromMenu());
    const mobReconnected = await waitFor('Mobile reconnected with SAME id & same revision', async () => {
      const [desk, mob, winPeers] = await Promise.all([readWebClock(desktop), readWebClock(mobile), readWindowsPeers()]);
      const dMob = desk.others.find((p) => p.id === ids.mobile);
      return {
        ok: !!(mob.connected && mob.me === ids.mobile && mob.q === pausedQ && mob.paused && dMob?.away === false && winPeers?.visitors === 3),
        mob: { connected: mob.connected, me: mob.me, q: mob.q, paused: mob.paused, noticeCount: mob.noticeCount },
        dMob,
        visitors: winPeers?.visitors,
      };
    }, 25000, 200);
    assert.equal(mobReconnected.mob.noticeCount, mobNoticesBefore, 'Silent same-revision welcome must not emit peer notice on Mobile');
    assert.equal((await readWebClock(desktop)).noticeCount, deskNoticesBefore, 'Mobile reconnect must not emit clock notice on Desktop');

    const traceAfterReconnect = await fetchTrace();
    const joinEventsAfterInit = traceAfterReconnect.trace.filter((e) => e.type === 'j' && (e.peerId === ids.windows || e.peerId === ids.mobile));
    const leaveEvents = traceAfterReconnect.trace.filter((e) => e.type === 'x');
    const close4100 = traceAfterReconnect.trace.filter((e) => e.type === 'close' && e.code === 4100);
    assert.equal(leaveEvents.length, 0, 'Away disconnect/reconnect must not emit x leave events');
    assert.ok(close4100.length >= 2, 'Expected 4100 away close for both Windows and Mobile');

    report.phases.phase3_disconnectReconnectSameRevision = {
      revision: pausedQ,
      windows: {
        idBefore: ids.windows,
        idAfter: winReconnected.winPeers.ownId,
        idUnchanged: winReconnected.winPeers.ownId === ids.windows,
        receivedAtBefore: winClockBeforeDisconnect.receivedAt,
        receivedAtAfter: winReconnected.winClock.receivedAt,
        reanchoredSameRevision: winReconnected.winClock.receivedAt > winClockBeforeDisconnect.receivedAt,
        anchorRetainedWhileAway: winClockWhileAway.raw === winClockBeforeDisconnect.raw,
      },
      mobile: {
        idBefore: ids.mobile,
        idAfter: mobReconnected.mob.me,
        idUnchanged: mobReconnected.mob.me === ids.mobile,
        qAfter: mobReconnected.mob.q,
        silentWelcomeNoticesAdded: mobReconnected.mob.noticeCount - mobNoticesBefore,
      },
      awayClose4100Count: close4100.length,
      leaveEventCount: leaveEvents.length,
      windowsJoinEventsTotal: joinEventsAfterInit.filter((e) => e.peerId === ids.windows).length,
      mobileJoinEventsTotal: joinEventsAfterInit.filter((e) => e.peerId === ids.mobile).length,
      convergence: await sampleAll(desktop, mobile),
    };
    console.log('[3] Disconnect & reconnect on same revision OK (identities preserved)!');

    // Phase 4: Shared resume from Mobile UI & advance across midnight (2026-04-15 -> 2026-04-16).
    console.log('[4] Unpausing from Mobile web ClockPanel UI to cross midnight...');
    const runningQ = pausedQ + 1;
    await mobile.page.evaluate(() => {
      window.__app.showClock(true);
      window.__app.clockPanel.render();
    });
    await mobile.page.click('#clock-panel [data-act="play"]');

    await waitFor(`all 3 running on q=${runningQ} and crossed midnight into 2026-04-16`, async () => {
      const [desk, mob, win] = await Promise.all([readWebClock(desktop), readWebClock(mobile), readWindowsClock()]);
      const ok = !!(
        desk.q === runningQ &&
        mob.q === runningQ &&
        win?.q === runningQ &&
        !desk.paused &&
        !mob.paused &&
        win.paused === 0 &&
        desk.stamp >= midnightStamp + 2500 &&
        mob.stamp >= midnightStamp + 2500 &&
        win.projectedStamp >= midnightStamp + 2500
      );
      return {
        ok,
        desk: { q: desk.q, date: `${desk.year}-${desk.month}-${desk.date}`, stamp: desk.stamp },
        mob: { q: mob.q, date: `${mob.year}-${mob.month}-${mob.date}`, stamp: mob.stamp },
        win: win ? { q: win.q, projectedStamp: win.projectedStamp } : null,
      };
    }, 25000, 250);

    const afterMidnightSample = await sampleAll(desktop, mobile);
    assert.ok(afterMidnightSample.desktop.stamp >= midnightStamp, 'Desktop must cross midnight');
    assert.ok(afterMidnightSample.mobile.stamp >= midnightStamp, 'Mobile must cross midnight');
    assert.ok(afterMidnightSample.windows.projectedStamp >= midnightStamp, 'Windows must cross midnight');
    assert.ok(Math.abs(afterMidnightSample.desktop.errorVsWorkerMs) <= 250, `Desktop drift too high: ${afterMidnightSample.desktop.errorVsWorkerMs}`);
    assert.ok(Math.abs(afterMidnightSample.mobile.errorVsWorkerMs) <= 250, `Mobile drift too high: ${afterMidnightSample.mobile.errorVsWorkerMs}`);
    assert.ok(Math.abs(afterMidnightSample.windows.errorVsWorkerMs) <= 250, `Windows drift too high: ${afterMidnightSample.windows.errorVsWorkerMs}`);

    console.log('[4] Capturing matched after-midnight screenshots...');
    await touchCue('cue-03-shot-after-midnight');
    await waitMark('shot-after-midnight', 30000);
    await captureWebShot(desktop, 'desktop-after-midnight.png');
    await captureWebShot(mobile, 'mobile-after-midnight.png');

    report.phases.phase4_resumeAcrossMidnight = {
      revision: runningQ,
      midnightStamp,
      midnightCivil: fmtCivil(midnightStamp),
      convergence: afterMidnightSample,
    };
    console.log('[4] Midnight rollover & screenshots OK!', afterMidnightSample.desktop.civil, 'errs(ms):', {
      desktop: afterMidnightSample.desktop.errorVsWorkerMs,
      mobile: afterMidnightSample.mobile.errorVsWorkerMs,
      windows: afterMidnightSample.windows.errorVsWorkerMs,
    });

    // Phase 5: Shared daylight jump (2026-04-16 13:30 paused) from Desktop ClockPanel UI + matched daylight shots.
    console.log('[5] Setting shared daylight 13:30 + pause from Desktop ClockPanel UI...');
    await desktop.page.evaluate(() => {
      window.__app.showClock(true);
      window.__app.clockPanel.render();
    });
    await desktop.page.click('#clock-panel [data-act="type"]');
    await desktop.page.fill('#clock-input', '1330');
    await desktop.page.click('#clock-set button[type="submit"]');
    const daylightRunQ = runningQ + 1;
    await waitFor(`daylight q=${daylightRunQ}`, async () => {
      const [desk, mob, win] = await Promise.all([readWebClock(desktop), readWebClock(mobile), readWindowsClock()]);
      return { ok: desk.q === daylightRunQ && mob.q === daylightRunQ && win?.q === daylightRunQ, desk: desk.q, mob: mob.q, win: win?.q };
    });
    await sleep(450); // respect TimeSync 300ms clientEvery
    await desktop.page.click('#clock-panel [data-act="play"]');
    const daylightPausedQ = daylightRunQ + 1;
    await waitFor(`daylight paused q=${daylightPausedQ}`, async () => {
      const [desk, mob, win] = await Promise.all([readWebClock(desktop), readWebClock(mobile), readWindowsClock()]);
      return {
        ok: desk.q === daylightPausedQ && mob.q === daylightPausedQ && win?.q === daylightPausedQ && desk.paused && mob.paused && win.paused === 1,
        desk: { q: desk.q, paused: desk.paused }, mob: { q: mob.q, paused: mob.paused }, win: win ? { q: win.q, paused: win.paused } : null,
      };
    });

    await sleep(1500); // let Unreal BP_LundenSky + lighting settle cleanly to midday sun
    const daylightSample = await sampleAll(desktop, mobile);
    assert.equal(daylightSample.desktop.errorVsWorkerMs, 0, 'Desktop paused daylight must match Worker exactly');
    assert.equal(daylightSample.mobile.errorVsWorkerMs, 0, 'Mobile paused daylight must match Worker exactly');
    assert.equal(daylightSample.windows.errorVsWorkerMs, 0, 'Windows paused daylight must match Worker exactly');

    console.log('[5] Capturing matched daylight screenshots...');
    await touchCue('cue-04-shot-daylight');
    await waitMark('shot-daylight', 30000);
    await captureWebShot(desktop, 'desktop-daylight.png');
    await captureWebShot(mobile, 'mobile-daylight.png');

    const finalTrace = await fetchTrace();
    const tmClientSends = finalTrace.trace.filter((e) => e.dir === 'c->w' && e.type === 'tm');
    const desktopProbe = await desktop.page.evaluate(() => window.__clockProbe);
    const mobileProbe = await mobile.page.evaluate(() => window.__clockProbe);

    report.phases.phase5_daylightPaused = {
      revision: daylightPausedQ,
      convergence: daylightSample,
    };
    report.summary = {
      passed: true,
      finalRevision: daylightPausedQ,
      totalClientTmSends: tmClientSends.length,
      expectedClientTmSends: 4, // q=1 pause, q=2 unpause, q=3 13:30, q=4 pause
      allIdentitiesUnchanged: true,
      pageErrors: { desktop: desktop.pageErrors, mobile: mobile.pageErrors },
      desktopProbe,
      mobileProbe,
    };
    assert.equal(tmClientSends.length, 4, `Expected exactly 4 client tm sends, got ${tmClientSends.length}`);
    assert.equal(desktop.pageErrors.length, 0, `Desktop page errors: ${desktop.pageErrors.join('; ')}`);
    assert.equal(mobile.pageErrors.length, 0, `Mobile page errors: ${mobile.pageErrors.join('; ')}`);

    report.finishedAt = new Date().toISOString();
    await fs.writeFile(OUT_JSON, JSON.stringify({ report, wireTrace: finalTrace }, null, 2) + '\n');
    console.log('WORLD_CLOCK_2673_OK', JSON.stringify({
      finalRevision: daylightPausedQ,
      ids,
      afterMidnightErrorsMs: {
        desktop: afterMidnightSample.desktop.errorVsWorkerMs,
        mobile: afterMidnightSample.mobile.errorVsWorkerMs,
        windows: afterMidnightSample.windows.errorVsWorkerMs,
      },
      daylightErrorsMs: {
        desktop: daylightSample.desktop.errorVsWorkerMs,
        mobile: daylightSample.mobile.errorVsWorkerMs,
        windows: daylightSample.windows.errorVsWorkerMs,
      },
    }));
  } finally {
    await touchCue('cue-05-done').catch(() => {});
    if (desktop) await desktop.ctx.close().catch(() => {});
    if (mobile) await mobile.ctx.close().catch(() => {});
    await browser.close().catch(() => {});
  }
}

main().catch((err) => {
  console.error('WORLD_CLOCK_2673_FAIL:', err);
  process.exit(1);
});
