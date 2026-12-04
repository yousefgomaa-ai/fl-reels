// The site's daily Story (owner, 2026-12-04: «عايز صور حيه من داخل الموقع»): a real screenshot of one of
// football-legend.com's pages on a phone, framed in 1080x1920 with an MSA title. Started by the API (story.yml inputs);
// writes stories/<day>-<kind>-<n>.jpg and stories/today.json; the owner approves it on Telegram before it is posted.
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { verifyLiveMatch, verifyUpcoming, verifyLivePage } from './verify.mjs';
const { chromium, devices } = createRequire(import.meta.url)('playwright');
const SITE = 'https://football-legend.com';
// The kind comes from the server (owner, 2026-12-04: «ماتش قمة شغال او لايف ماتشات او كارت الواجهة او لعبة من الالعاب
// ... فنتازي و قيم تشكيلة»), with the day's big match for the live kinds. Every fact the shot shows is checked first
// (verify.mjs); what cannot be checked is listed for the owner, who approves the Story on Telegram.
const KIND = process.env.STORY_KIND || 'game', MATCH = process.env.STORY_MATCH || '', LEAGUE = process.env.STORY_LEAGUE || '', KICKOFF = process.env.STORY_KICKOFF || '';
const now = Date.now(), day = process.env.STORY_DAY || new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date(now));
const dayN = Math.floor(Date.parse(day + 'T00:00:00Z') / 86400000);
const browser = await chromium.launch(process.env.PW_CHROME ? { executablePath: process.env.PW_CHROME } : {});
const ctx = await browser.newContext({ ...devices['iPhone 13'], locale: 'ar-EG', timezoneId: 'Africa/Cairo' });
// Arabic always (the server picks the visitor's country's language, and the runner is abroad), no first-visit tour.
await ctx.addCookies([{ name: 'fl_lang', value: 'ar', domain: 'football-legend.com', path: '/', secure: true }]);
await ctx.addInitScript(() => { try { localStorage.setItem('fl_tour_seen', '1'); localStorage.setItem('ftm_lang', 'ar'); } catch (e) { /* */ } });
const page = await ctx.newPage();
const ar = (u) => { const x = new URL(u, SITE); x.searchParams.set('lang', 'ar'); return x.href; };
let pageTextCache = '';
const pageText = async () => pageTextCache = String(await page.evaluate(() => document.body.innerText).catch(() => '')).replace(/[\u064B-\u0652]/g, '');
// A page that failed to load its data is never posted.
// (not «تعذر تحديد بلدك»: the runner is abroad, the TV channels tab says so)
// a login wall is never a Story either (owner, 2026-12-04: the game page showed «سجّل دخول عشان تلعب»: «بالعقل دي ستوري تنزل»)
const BAD = /Couldn't load|could not be refreshed|تعذر (تحميل|تحديث|جلب|حساب)|مقدرناش|لم نتمكن|حدث خطأ|No news yet|لا توجد أخبار|سجل دخول عشان تلعب|سجل الدخول عشان تلعب/i;
// Opens the page and checks what it shows against the checked facts (domCheck); answers the screenshot or null.
async function shoot(url, domCheck, scroll = 0, act = null) {
  for (let t = 0; t < 3; t++) {
    const res = await page.goto(url, { waitUntil: 'networkidle', timeout: 60000 }).catch(() => null);
    await page.waitForTimeout(6000);
    const text = await pageText();
    if (!res || res.status() >= 400) { console.log('page status', res && res.status(), url); return null; }
    if (BAD.test(text)) {
      const at = text.search(BAD);
      console.log('page not ready:', url, '|', text.slice(Math.max(0, at - 60), at + 120).replace(/\s+/g, ' '));
      fs.mkdirSync('debug', { recursive: true }); await page.screenshot({ path: `debug/try${t}.png` }).catch(() => {});
      await page.waitForTimeout(20000); continue;
    }
    let shown = text;
    if (act) { await act().catch(() => {}); await page.waitForTimeout(5000); shown = await pageText(); }
    if (domCheck && !domCheck(shown)) { console.log('the page does not show the checked facts:', url); fs.mkdirSync('debug', { recursive: true }); await page.screenshot({ path: 'debug/mismatch.png' }).catch(() => {}); return null; }
    // The TV channels block says «تعذر تحديد بلدك» to a runner abroad: left out of the shot.
    await page.evaluate(() => {
      for (const el of document.querySelectorAll('body *')) {
        if (el.children.length || !/تعذ.?ر تحديد بلدك|موقعك المكتشف/.test(el.textContent || '')) continue;
        let box = el; while (box.parentElement && !/قنوات البث/.test(box.parentElement.textContent || '')) box = box.parentElement;
        (box.parentElement && box.parentElement !== document.body ? box.parentElement : box).style.display = 'none';
      }
      // the floating buttons (my team, chat, games) sat over the table's numbers
      for (const el of document.querySelectorAll('#myteam-fab, #chat-fab, #games-fab, .tour-offer')) el.style.display = 'none';
    }).catch(() => {});
    if (scroll) await page.evaluate((y) => window.scrollBy(0, y), scroll).catch(() => {});
    await page.waitForTimeout(scroll ? 1500 : 500);
    return page.screenshot({ type: 'png' });
  }
  return null;
}
let shot = null, url = '', checks = [], unchecked = [], f = null, vd = null;
const cairoYmd = (ms) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date(ms)).replace(/-/g, '');
const scoreOn = ([g1, g2]) => (text) => new RegExp(`(^|\\D)(${g1}\\s*[:\\-]\\s*${g2}|${g2}\\s*[:\\-]\\s*${g1})(\\D|$)`).test(text);
if (KIND === 'bigmatch') {
  const v = vd = await verifyLiveMatch(MATCH, KICKOFF);
  if (v) {
    f = { title: 'ماتش القمة لايف الآن', sub: `${v.names[0]} ضد ${v.names[1]}` };
    for (const d of [cairoYmd(Date.parse(KICKOFF)), new Date(Date.parse(KICKOFF)).toISOString().slice(0, 10).replace(/-/g, '')]) {
      // the events tab (owner, 2026-12-04: «هات مثلا الاحداث بدل نظرة عامة اللي مش جايبة معلومات»): every ESPN goal, its
      // scorer and minute, must be on it, and the score in the header
      const goalsOn = (text) => scoreOn(v.goals)(text) && v.scorers.length === v.goals[0] + v.goals[1]
        && v.scorers.every((g) => g.name && text.includes(g.name) && text.includes(g.minute));
      const events = () => page.evaluate(() => { const b = [...document.querySelectorAll('button, [role=tab], .tab, .match-tab')].find((x) => x.textContent.trim() === 'الأحداث'); if (b) b.click(); });
      url = ar(`/match/${LEAGUE}/${d}/${encodeURIComponent(MATCH)}`); shot = await shoot(url, goalsOn, 0, events);
      // an events tab with almost nothing on it (owner, 2026-12-04: «لو حاجة مش جايبة معلومات اصنعها انت»): our own card instead
      if (shot && (pageTextCache.match(/\d+'/g) || []).length < 2) { console.log('events tab too thin: our own card'); shot = null; }
      if (shot) { checks = [...v.checks, ...(v.scorers.length ? [`الأهداف (${v.scorers.map((g) => `${g.name} ${g.minute}`).join('، ')}): مطابقة لـ ESPN`] : ['مفيش أهداف لسه، زي ESPN'])]; unchecked = ['الكروت والتبديلات في تاب الأحداث (من ESPN نفسه، ماتراجعتش من مصدر تاني)']; break; }
    }
    if (!shot) checks = [...v.checks, ...(v.scorers.length ? [`الأهداف (${v.scorers.map((g) => `${g.name} ${g.minute}`).join('، ')}): مطابقة لـ ESPN`] : ['مفيش أهداف لسه، زي ESPN'])];
  }
} else if (KIND === 'live') {
  const v = vd = await verifyLivePage(now);
  if (v) { f = { title: 'المباريات المباشرة الآن', sub: 'النتيجة لحظة بلحظة' }; url = ar('/live'); shot = await shoot(url, null); checks = v.checks; unchecked = shot ? v.unchecked : []; }
} else if (KIND === 'hero') {
  const v = vd = await verifyUpcoming(MATCH, KICKOFF);
  if (v) {
    f = { title: 'ماتش اليوم على واجهة الموقع', sub: `${v.names[0]} ضد ${v.names[1]}` };
    url = ar('/'); shot = await shoot(url, v.goals ? scoreOn(v.goals) : null);
    if (shot) {
      checks = v.checks;
      // the card shows the owner's pick or the biggest match: said when it is not this one
      const onCard = await page.evaluate((id) => !![...document.querySelectorAll('a[href*="/match/"]')].slice(0, 3).find((a) => a.href.includes(id)), MATCH).catch(() => false);
      const named = v.names.every((n) => n && (pageTextCache || '').includes(n));
      // the card shows another match: our own card of this one instead (every fact on it checked)
      if (!onCard && !named) { console.log('hero card shows another match: our own card'); shot = null; }
    }
    checks = v.checks;
  }
} else if (KIND === 'fantasy') {
  f = { title: 'فانتازي الدوري الإنجليزي', sub: 'الأسعار والنقاط والامتلاك وتشكيلة الجولة' }; url = ar('/fantasy/epl'); shot = await shoot(url, null);
  if (shot) { checks = ['الصفحة حمّلت بياناتها كاملة']; unchecked = ['أرقام الفانتازي (الأسعار والنقاط) زي ما الموقع بيقراها من موقع الدوري الإنجليزي الرسمي']; } else checks = ['كارت بمزايا الصفحة: من غير أرقام']; 
} else if (KIND === 'analyze') {
  f = { title: 'قيّم تشكيلتك في الفانتازي', sub: 'درجة لتشكيلتك من 100 والكابتن الأنسب' }; url = ar('/fantasy/analyze'); shot = await shoot(url, null);
  if (shot) checks = ['صفحة أداة: من غير نتايج أو أرقام'];
} else {
  // the games page itself, scrolled to its game cards: a game opened alone asks a visitor to log in first
  f = { title: 'الألعاب اليومية', sub: 'العب كل يوم واجمع النقاط في قائمة المتصدرين' }; url = ar('/games'); shot = await shoot(url, null, 400);
  if (shot) checks = ['صفحة ألعاب: من غير نتايج أو أرقام'];
}
// a test run can ask for the card (test=card)
if (process.env.STORY_ALLOW_POST === 'card') shot = null;
await browser.close();
// Our own card when the page brought too little or could not be shot (owner, 2026-12-04: «لو حاجة مش جايبة معلومات اصنعها
// انت ... اهم حاجة تنزل مظبوط»): drawn from the checked facts only (vd), or, for the pages without facts, from what the
// page offers. A live kind whose facts did not check out gets nothing at all.
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const crest = (t) => (t?.logo ? `<img class="cr" src="${esc(t.logo)}">` : '<div class="cr"></div>');
const tName = (t) => esc(t?.nameAr || t?.name || '');
const kickAr = (ms) => new Intl.DateTimeFormat('ar-EG-u-nu-latn', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit' }).format(new Date(ms));
const list = (rows) => `<div class="ls">${rows.map((r) => `<div class="li"><span class="dot"></span>${esc(r)}</div>`).join('')}</div>`;
let card = '';
if (!shot) {
  if (KIND === 'bigmatch' && vd) {
    const e = vd.e;
    card = `<div class="lg">${esc(e.league?.name?.ar || '')}</div><div class="mt"><div class="tm">${crest(e.teams.home)}<b>${tName(e.teams.home)}</b></div>
<div class="sc"><div class="nums"><span>${vd.goals[0]}</span><i>-</i><span>${vd.goals[1]}</span></div><small>${esc(vd.clock || '')}</small></div><div class="tm">${crest(e.teams.away)}<b>${tName(e.teams.away)}</b></div></div>
${vd.scorers.length ? `<div class="gl">${vd.scorers.map((g) => `<div class="g ${g.away ? 'a' : 'h'}">⚽ <b>${esc(g.minute)}</b> <span dir="ltr">${esc(g.name)}</span></div>`).join('')}</div>` : '<div class="nog">لا أهداف حتى الآن</div>'}
<div class="cta">تابع المباراة لحظة بلحظة على الموقع</div>`;
  } else if (KIND === 'live' && vd?.matches?.length) {
    card = `<div class="lv">${vd.matches.slice(0, 6).map(({ e, clock }) => `<div class="lr"><div class="ll">${esc(e.league?.name?.ar || '')}</div><div class="lrow"><div class="lt">${crest(e.teams.home)}<b>${tName(e.teams.home)}</b></div><div class="ls2"><span>${e.goals.home}</span><i>-</i><span>${e.goals.away}</span><small>${esc(clock)}</small></div><div class="lt">${crest(e.teams.away)}<b>${tName(e.teams.away)}</b></div></div></div>`).join('')}</div>`;
    unchecked = [];
  } else if (KIND === 'hero' && vd) {
    const e = vd.e;
    card = `<div class="lg">${esc(e.league?.name?.ar || '')}</div><div class="mt"><div class="tm">${crest(e.teams.home)}<b>${tName(e.teams.home)}</b></div><div class="sc"><div class="vs">×</div></div><div class="tm">${crest(e.teams.away)}<b>${tName(e.teams.away)}</b></div></div>
<div class="when">اليوم • ${esc(kickAr(Date.parse(e.fixture.date)))} بتوقيت القاهرة</div><div class="cta">تابعها لحظة بلحظة على الموقع</div>`;
  } else if (KIND === 'game') {
    card = list(['شبكة الكورة', 'من هو اللاعب؟', 'مسار المسيرة', 'النجم الخفي', 'ركلات الترجيح', 'خمّن النتيجة التاريخية', 'أعلى أم أقل؟', 'المسابقة اليومية']) + '<div class="cta">لعبة جديدة كل يوم ونقاطك في قائمة المتصدرين</div>';
    checks = ['كارت بأسماء ألعاب الموقع: من غير أرقام'];
  } else if (KIND === 'fantasy') {
    card = list(['أسعار اللاعبين وتغيّرها الليلة', 'نسب امتلاك اللاعبين', 'تشكيلة الجولة', 'الغيابات والإصابات', 'الدوري المصغّر']) + '<div class="cta">كل أدوات الفانتازي في مكان واحد</div>';
    checks = ['كارت بمزايا صفحة الفانتازي: من غير أرقام']; unchecked = [];
  } else if (KIND === 'analyze') {
    card = list(['درجة لتشكيلتك من 100', 'الكابتن الأنسب للجولة', 'خطة تبديلات لثلاث جولات', 'نصائح استخدام الرقائق', 'قارن تشكيلتك بتشكيلة صديقك']) + '<div class="cta">اكتب رقم فريقك واعرف تقييمه فورًا</div>';
    checks = ['كارت بمزايا أداة التقييم: من غير أرقام'];
  }
  if (!card) { console.error('::error::the shot or its check failed:', KIND); process.exit(1); }
  f ||= { title: KIND, sub: '' };
  console.log('our own card:', KIND);
}
const live = KIND === 'bigmatch' || KIND === 'live' || (KIND === 'hero' && checks.some((c) => c.includes('شغال')));
const clock = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit' }).format(new Date(now));
const dayAr = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(now));
// The frame: the screenshot in a phone outline between the title and the address, kept off the top and bottom 250px.
const b2 = await chromium.launch(process.env.PW_CHROME ? { executablePath: process.env.PW_CHROME } : {});
const p2 = await b2.newPage({ viewport: { width: 1080, height: 1920 } });
await p2.setContent(`<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@500;800&display=block" rel="stylesheet">
<style>*{margin:0;box-sizing:border-box}body{width:1080px;height:1920px;background:radial-gradient(circle at 50% 30%,#2a1f6e 0,#0a0e22 55%,#05070f 100%);font-family:Tajawal,sans-serif;color:#fff;overflow:hidden;position:relative}
.brand{position:absolute;top:150px;width:100%;text-align:center;font:800 40px/1 Tajawal;letter-spacing:8px;background:linear-gradient(90deg,#22e9ff,#ff2f97);-webkit-background-clip:text;color:transparent;direction:ltr}
.hd{position:absolute;top:200px;height:190px;width:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:14px;padding:0 50px;text-align:center}
.t{font:800 60px/1.15 Tajawal}.s{font:500 38px/1.3 Tajawal;color:#ffd23f}
.ph{position:absolute;left:50%;top:420px;transform:translateX(-50%);width:600px;height:1255px;border-radius:70px;background:#000;padding:18px;box-shadow:0 0 0 4px #2c3570,0 40px 120px rgba(255,47,151,.35),0 0 90px rgba(34,233,255,.25)}
.ph img{width:100%;height:100%;object-fit:fill;border-radius:54px;display:block}
.live{position:absolute;top:384px;left:50%;transform:translateX(-50%);white-space:nowrap;background:#ff2f97;font:800 30px/1 Tajawal;padding:12px 22px;border-radius:30px;z-index:2}
.cb{position:absolute;left:60px;top:440px;width:960px;height:1220px;border-radius:56px;background:linear-gradient(180deg,rgba(20,26,60,.92),rgba(10,14,34,.92));box-shadow:0 0 0 3px #2c3570,0 40px 120px rgba(255,47,151,.3),0 0 90px rgba(34,233,255,.2);padding:70px 50px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:44px}
.lg{font:800 40px/1 Tajawal;color:#22e9ff}.mt{display:flex;align-items:center;justify-content:space-between;width:100%}.tm{width:300px;display:flex;flex-direction:column;align-items:center;gap:22px;text-align:center}.tm b{font:800 44px/1.2 Tajawal}
.cr{width:170px;height:170px;object-fit:contain}.sc{display:flex;flex-direction:column;align-items:center;gap:14px}.nums{display:flex;gap:18px;font:800 130px/1 Tajawal}.nums i{font-style:normal;color:#ff2f97}.sc small{font:800 38px/1 Tajawal;color:#ff2f97}.vs{font:800 110px/1 Tajawal;color:#ff2f97}
.gl{width:100%;display:flex;flex-direction:column;gap:18px}.g{font:500 40px/1.2 Tajawal;background:rgba(255,255,255,.06);border-radius:24px;padding:18px 28px}.g.a{text-align:left}.g b{color:#ffd23f}.nog{font:500 42px/1 Tajawal;color:#9aa3c7}
.when{font:800 48px/1.3 Tajawal;color:#ffd23f;text-align:center}.cta{margin-top:20px;font:800 40px/1.3 Tajawal;color:#fff;background:linear-gradient(90deg,#22e9ff33,#ff2f9733);border-radius:30px;padding:24px 34px;text-align:center}
.ls{width:100%;display:flex;flex-direction:column;gap:18px}.li{display:flex;align-items:center;gap:24px;font:800 42px/1.2 Tajawal;background:rgba(255,255,255,.06);border-radius:26px;padding:18px 32px}.dot{width:22px;height:22px;border-radius:50%;background:#ff2f97;flex:none}
.lv{width:100%;display:flex;flex-direction:column;gap:20px}.lr{background:rgba(255,255,255,.06);border-radius:28px;padding:18px 26px}.ll{font:500 28px/1 Tajawal;color:#22e9ff;margin-bottom:12px}.lrow{display:flex;align-items:center;justify-content:space-between}
.lt{width:330px;display:flex;align-items:center;gap:16px}.lt:last-child{flex-direction:row-reverse}.lt .cr{width:70px;height:70px}.lt b{font:800 34px/1.2 Tajawal}.ls2{display:flex;align-items:center;gap:10px;font:800 56px/1 Tajawal;flex-direction:row}.ls2 i{font-style:normal;color:#ff2f97}.ls2 small{font:800 26px/1 Tajawal;color:#ff2f97;margin-right:8px}
.dt{position:absolute;top:1692px;width:100%;text-align:center;font:500 28px/1 Tajawal;color:#9aa3c7}
.url{position:absolute;top:1745px;left:50%;transform:translateX(-50%);background:#fff;color:#0a0e22;font:800 46px/1 Tajawal;padding:22px 54px;border-radius:60px;direction:ltr;white-space:nowrap}</style></head>
<body><div class="brand">FOOTBALL LEGENDS</div><div class="hd"><div class="t">${esc(f.title)}</div><div class="s">${esc(f.sub)}</div></div>
${shot ? `<div class="ph"><img src="data:image/png;base64,${shot.toString('base64')}"></div><div class="live">لقطة حية من الموقع</div>` : `<div class="cb">${card}</div><div class="live">من موقعنا</div>`}<div class="dt">${esc(live ? `${dayAr} • ${clock} بتوقيت القاهرة` : dayAr)}</div><div class="url">football-legend.com</div></body></html>`, { waitUntil: 'networkidle' });
await p2.evaluate(() => document.fonts.ready);
fs.mkdirSync('stories', { recursive: true });
const file = `stories/${day}-${KIND}-${now % 100000}.jpg`;
await p2.screenshot({ path: file, type: 'jpeg', quality: 88 });
await b2.close();
// verified: the API asks the owner only for a shot whose facts were checked; checks and unchecked go with it.
fs.writeFileSync('stories/today.json', JSON.stringify({ day, kind: KIND, url, title: f.title, file, at: now, verified: true, own: !shot, checks, unchecked }) + '\n');
console.log('story', day, KIND, url, checks, unchecked);
