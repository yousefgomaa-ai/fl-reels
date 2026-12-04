// Every number in the site Story is checked against a second source before it is written (owner, 2026-12-04: «اهم شي
// يكون في الية للتاكد من المعلومة اللي علي الموقع قبل النشر»): the site's own API (what the page shows) against ESPN's
// public feeds. A pick that does not agree exactly is never used.
const API = 'https://api.football-legend.com';
const ESPN = 'https://site.api.espn.com/apis';
// Leagues ESPN carries under the same slug as ours.
export const CHECK_LEAGUES = ['uefa.champions', 'eng.1', 'esp.1', 'ita.1', 'ger.1', 'fra.1', 'uefa.europa', 'uefa.europa.conf', 'ksa.1', 'por.1', 'ned.1', 'tur.1',
  'eng.2', 'eng.3', 'esp.2', 'ita.2', 'ger.2', 'fra.2', 'sco.1', 'bel.1', 'usa.1', 'mex.1', 'bra.1', 'arg.1', 'eng.fa', 'eng.league_cup', 'esp.copa_del_rey', 'ita.coppa_italia', 'ger.dfb_pokal', 'fra.coupe_de_france'];
async function get(u) {
  for (let i = 0; i < 3; i++) {
    try { const r = await fetch(u, { headers: { 'User-Agent': 'Mozilla/5.0' }, signal: AbortSignal.timeout(30000) }); if (r.ok) return await r.json(); } catch (e) { /* again */ }
    await new Promise((r) => setTimeout(r, 3000));
  }
  return null;
}
const STOP = new Set(['fc', 'cf', 'afc', 'sc', 'ac', 'as', 'ssc', 'rcd', 'cd', 'de', 'club', 'calcio', 'the', 'and', '1', 'sv', 'vfl', 'vfb', 'tsg', 'fk', 'sk', 'ud', 'rc', 'us', 'ogc', 'losc', 'stade', 'real', 'sporting', 'saudi']);
const toks = (s) => new Set(String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/&/g, ' ').split(/[^a-z0-9]+/).filter((w) => w.length > 1 && !STOP.has(w)));
const sim = (a, b) => { const x = toks(a), y = toks(b); let n = 0; for (const w of x) if (y.has(w)) n++; return n / Math.max(1, Math.min(x.size, y.size)); };
const ymd = (ms) => new Date(ms).toISOString().slice(0, 10).replace(/-/g, '');
// A finished match from the day before (Cairo) in a checked league, biggest league first, whose teams, state and score
// ESPN confirms. Answers { url, checks } or null.
export async function pickVerifiedMatch(now, skip = new Set()) {
  for (const back of [1, 2]) {
    const d = ymd(now - back * 86400000), list = await get(`${API}/matches?date=${d}`);
    const evs = (list?.events || []).filter((e) => CHECK_LEAGUES.includes(e.leagueSlug) && e.fixture?.status?.state === 'post' && Number.isFinite(Number(e.goals?.home)) && !skip.has(e.id))
      .sort((a, b) => CHECK_LEAGUES.indexOf(a.leagueSlug) - CHECK_LEAGUES.indexOf(b.leagueSlug));
    for (const e of evs) {
      const ko = Date.parse(e.fixture.date), home = e.teams.home.name, away = e.teams.away.name;
      let ok = null;
      for (const dd of new Set([ymd(ko), ymd(ko - 86400000)])) {
        const sb = await get(`${ESPN}/site/v2/sports/soccer/${e.leagueSlug}/scoreboard?dates=${dd}`);
        for (const ev of sb?.events || []) {
          const cs = ev.competitions?.[0]?.competitors || [], h = cs.find((c) => c.homeAway === 'home'), a = cs.find((c) => c.homeAway === 'away');
          if (!h || !a || ev.status?.type?.state !== 'post') continue;
          // either way round (a source can swap home and away); every name and both goals must agree
          const same = sim(home, h.team.displayName) >= 0.5 && sim(away, a.team.displayName) >= 0.5;
          const swap = sim(home, a.team.displayName) >= 0.5 && sim(away, h.team.displayName) >= 0.5;
          if (same && Number(h.score) === Number(e.goals.home) && Number(a.score) === Number(e.goals.away)) ok = ev;
          else if (swap && Number(a.score) === Number(e.goals.home) && Number(h.score) === Number(e.goals.away)) ok = ev;
          else if (same || swap) { console.log('score differs:', home, away, e.goals, '| ESPN', h.score, a.score); ok = false; }
          if (ok !== null) break;
        }
        if (ok !== null) break;
      }
      if (!ok) { if (ok === null) console.log('not on ESPN:', e.leagueSlug, home, away); continue; }
      const day = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date(ko)).replace(/-/g, '');
      return { id: e.id, url: `/match/${e.leagueSlug}/${day}/${encodeURIComponent(e.id)}`, alt: `/match/${e.leagueSlug}/${ymd(ko)}/${encodeURIComponent(e.id)}`, goals: [Number(e.goals.home), Number(e.goals.away)],
        checks: [`${home} ${e.goals.home}-${e.goals.away} ${away}: نهاية المباراة والنتيجة مطابقة لـ ESPN`] };
    }
  }
  return null;
}
// The whole table (every side's games and points) against ESPN's. Answers { checks } or null.
export async function verifyStandings(slug) {
  const ours = await get(`${API}/standings?league=${slug}`), theirs = await get(`${ESPN}/v2/sports/soccer/${slug}/standings`);
  const rows = ours?.groups?.[0]?.standings || [], ent = theirs?.children?.[0]?.standings?.entries || [];
  if (rows.length < 10 || ent.length !== rows.length) { console.log('standings: sizes', rows.length, ent.length); return null; }
  for (const r of rows) {
    const best = ent.map((x) => [sim(r.teamName, x.team.displayName), x]).sort((a, b) => b[0] - a[0])[0];
    if (!best || best[0] < 0.5) { console.log('standings: no ESPN row for', r.teamName); return null; }
    const st = Object.fromEntries(best[1].stats.map((y) => [y.name, y.value]));
    if (Number(st.gamesPlayed) !== Number(r.played) || Number(st.points) !== Number(r.points)) {
      console.log('standings differ:', r.teamName, r.played, r.points, '| ESPN', st.gamesPlayed, st.points); return null;
    }
  }
  return { leader: rows[0], checks: [`الترتيب كاملًا (${rows.length} فريقًا): المباريات والنقاط مطابقة لـ ESPN`] };
}
// ---- Live checks (owner, 2026-12-04: «ماتش قمة شغال او لايف ماتشات او كارت الواجهة») ----
// ESPN's event for one of ours: same league, same teams (either way round); answers [event, swapped] or null.
async function espnTwin(e) {
  const ko = Date.parse(e.fixture.date);
  for (const dd of new Set([ymd(ko), ymd(ko - 86400000)])) {
    const sb = await get(`${ESPN}/site/v2/sports/soccer/${e.leagueSlug}/scoreboard?dates=${dd}`);
    for (const ev of sb?.events || []) {
      const cs = ev.competitions?.[0]?.competitors || [], h = cs.find((c) => c.homeAway === 'home'), a = cs.find((c) => c.homeAway === 'away');
      if (!h || !a) continue;
      if (sim(e.teams.home.name, h.team.displayName) >= 0.5 && sim(e.teams.away.name, a.team.displayName) >= 0.5) return { ev, h, a };
      if (sim(e.teams.home.name, a.team.displayName) >= 0.5 && sim(e.teams.away.name, h.team.displayName) >= 0.5) return { ev, h: a, a: h };
    }
  }
  return null;
}
async function ourEvent(id, kickoff) {
  const ko = Date.parse(kickoff);
  for (const d of new Set([ymd(ko), ymd(ko + 3 * 3600000), ymd(ko - 3 * 3600000)])) {
    const e = (await get(`${API}/matches?date=${d}`))?.events?.find((x) => String(x.id) === String(id));
    if (e) return e;
  }
  return null;
}
const nm = (t) => t?.nameAr || t?.name || '';
// The day's big match while it is on: on, and the same score, on both sides (a goal can reach one feed a little before
// the other: three looks a minute apart).
export async function verifyLiveMatch(id, kickoff) {
  for (let t = 0; t < 3; t++) {
    const e = await ourEvent(id, kickoff);
    // STORY_ALLOW_POST: a test run on a finished match (never set by the API)
    const want = process.env.STORY_ALLOW_POST ? ['in', 'post'] : ['in'];
    if (!e || !want.includes(e.fixture?.status?.state)) { console.log('big match not on:', e?.fixture?.status); return null; }
    const tw = await espnTwin(e);
    if (!tw) { console.log('big match not on ESPN'); return null; }
    if (want.includes(tw.ev.status?.type?.state) && Number(tw.h.score) === Number(e.goals.home) && Number(tw.a.score) === Number(e.goals.away))
      return { e, goals: [Number(e.goals.home), Number(e.goals.away)], names: [nm(e.teams.home), nm(e.teams.away)],
        // ESPN's goals (scorer and minute), for the events tab the shot shows
        clock: tw.ev.status?.type?.state === 'post' ? 'انتهت' : (tw.ev.status?.displayClock || ''),
        scorers: (tw.ev.competitions?.[0]?.details || []).filter((d) => d.scoringPlay).map((d) => ({ name: d.athletesInvolved?.[0]?.displayName || '', minute: d.clock?.displayValue || '', away: String(d.team?.id || '') === String(tw.a.team?.id || '') })),
        checks: [`${e.teams.home.name} ${e.goals.home}-${e.goals.away} ${e.teams.away.name}: الماتش شغال والنتيجة مطابقة لـ ESPN وقت التصوير`] };
    console.log('live score differs:', e.goals, '| ESPN', tw.h.score, tw.a.score, tw.ev.status?.type?.state);
    await new Promise((r) => setTimeout(r, 60000));
  }
  return null;
}
// The day's big match before it starts (the hero card): the same teams and kick-off as ESPN (two minutes either way).
export async function verifyUpcoming(id, kickoff) {
  const e = await ourEvent(id, kickoff);
  if (!e) return null;
  if (e.fixture?.status?.state === 'in') return verifyLiveMatch(id, kickoff);
  const tw = await espnTwin(e);
  if (!tw || Math.abs(Date.parse(tw.ev.date) - Date.parse(e.fixture.date)) > 2 * 60000) { console.log('kick-off differs or not on ESPN', e.fixture.date, tw?.ev?.date); return null; }
  return { e, names: [nm(e.teams.home), nm(e.teams.away)], checks: [`${e.teams.home.name} × ${e.teams.away.name}: الفريقين وميعاد الماتش مطابقين لـ ESPN`] };
}
// The live page: every match on in a league ESPN carries has ESPN's score; the others are named as not checked.
export async function verifyLivePage(now) {
  for (let t = 0; t < 3; t++) {
    const days = new Set([ymd(now), ymd(now - 6 * 3600000)]), live = [];
    for (const d of days) for (const e of (await get(`${API}/matches?date=${d}`))?.events || []) if (e.fixture?.status?.state === 'in' && !live.some((x) => x.id === e.id)) live.push(e);
    const ours = live.filter((e) => CHECK_LEAGUES.includes(e.leagueSlug)), rest = live.length - ours.length;
    if (!ours.length) { console.log('no live match to check'); return null; }
    // a different score stops the shot; a match ESPN does not list under that league is named as not checked
    let bad = null, ok = 0;
    const good = [];
    const missing = [];
    for (const e of ours) {
      const tw = await espnTwin(e);
      if (!tw) { missing.push(`${e.teams.home.name} × ${e.teams.away.name}`); continue; }
      if (Number(tw.h.score) !== Number(e.goals.home) || Number(tw.a.score) !== Number(e.goals.away)) { bad = [e, tw]; break; }
      ok++; good.push({ e, clock: tw.ev.status?.displayClock || '' });
    }
    if (!bad && ok) return { matches: good, checks: [`${ok} ماتش لايف: النتايج مطابقة لـ ESPN وقت التصوير`],
      unchecked: [...(missing.length ? [`مش لاقيه على ESPN: ${missing.join('، ')}`] : []), ...(rest ? [`${rest} ماتش لايف تاني (دوريات مش على ESPN)`] : [])] };
    if (bad) console.log('live score differs:', bad[0].leagueSlug, bad[0].teams.home.name, bad[0].goals.home, '-', bad[0].goals.away, bad[0].teams.away.name, '| ESPN', bad[1].h.score, '-', bad[1].a.score, bad[1].ev.status?.type?.detail);
    else console.log('no live match found on ESPN:', missing.join(', '));
    await new Promise((r) => setTimeout(r, 60000));
  }
  return null;
}
