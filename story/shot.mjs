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
let shot = null, url = '', checks = [], unchecked = [], f = null;
const cairoYmd = (ms) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date(ms)).replace(/-/g, '');
const scoreOn = ([g1, g2]) => (text) => new RegExp(`(^|\\D)(${g1}\\s*[:\\-]\\s*${g2}|${g2}\\s*[:\\-]\\s*${g1})(\\D|$)`).test(text);
if (KIND === 'bigmatch') {
  const v = await verifyLiveMatch(MATCH, KICKOFF);
  if (v) {
    f = { title: 'ماتش القمة لايف الآن', sub: `${v.names[0]} ضد ${v.names[1]}` };
    for (const d of [cairoYmd(Date.parse(KICKOFF)), new Date(Date.parse(KICKOFF)).toISOString().slice(0, 10).replace(/-/g, '')]) {
      // the events tab (owner, 2026-12-04: «هات مثلا الاحداث بدل نظرة عامة اللي مش جايبة معلومات»): every ESPN goal, its
      // scorer and minute, must be on it, and the score in the header
      const goalsOn = (text) => scoreOn(v.goals)(text) && v.scorers.length === v.goals[0] + v.goals[1]
        && v.scorers.every((g) => g.name && text.includes(g.name) && text.includes(g.minute));
      const events = () => page.evaluate(() => { const b = [...document.querySelectorAll('button, [role=tab], .tab, .match-tab')].find((x) => x.textContent.trim() === 'الأحداث'); if (b) b.click(); });
      url = ar(`/match/${LEAGUE}/${d}/${encodeURIComponent(MATCH)}`); shot = await shoot(url, goalsOn, 0, events);
      if (shot) { checks = [...v.checks, ...(v.scorers.length ? [`الأهداف (${v.scorers.map((g) => `${g.name} ${g.minute}`).join('، ')}): مطابقة لـ ESPN`] : ['مفيش أهداف لسه، زي ESPN'])]; unchecked = ['الكروت والتبديلات في تاب الأحداث (من ESPN نفسه، ماتراجعتش من مصدر تاني)']; break; }
    }
  }
} else if (KIND === 'live') {
  const v = await verifyLivePage(now);
  if (v) { f = { title: 'المباريات المباشرة الآن', sub: 'النتيجة لحظة بلحظة' }; url = ar('/live'); shot = await shoot(url, null); if (shot) { checks = v.checks; unchecked = v.unchecked; } }
} else if (KIND === 'hero') {
  const v = await verifyUpcoming(MATCH, KICKOFF);
  if (v) {
    f = { title: 'ماتش اليوم على واجهة الموقع', sub: `${v.names[0]} ضد ${v.names[1]}` };
    url = ar('/'); shot = await shoot(url, v.goals ? scoreOn(v.goals) : null);
    if (shot) {
      checks = v.checks;
      // the card shows the owner's pick or the biggest match: said when it is not this one
      const onCard = await page.evaluate((id) => !![...document.querySelectorAll('a[href*="/match/"]')].slice(0, 3).find((a) => a.href.includes(id)), MATCH).catch(() => false);
      const named = v.names.every((n) => n && (pageTextCache || '').includes(n));
      if (!onCard && !named) unchecked.push('مش متأكد إن كارت الواجهة بيعرض نفس الماتش ده');
    }
  }
} else if (KIND === 'fantasy') {
  f = { title: 'فانتازي الدوري الإنجليزي', sub: 'الأسعار والنقاط والامتلاك وتشكيلة الجولة' }; url = ar('/fantasy/epl'); shot = await shoot(url, null);
  if (shot) { checks = ['الصفحة حمّلت بياناتها كاملة']; unchecked = ['أرقام الفانتازي (الأسعار والنقاط) زي ما الموقع بيقراها من موقع الدوري الإنجليزي الرسمي']; }
} else if (KIND === 'analyze') {
  f = { title: 'قيّم تشكيلتك في الفانتازي', sub: 'درجة لتشكيلتك من 100 والكابتن الأنسب' }; url = ar('/fantasy/analyze'); shot = await shoot(url, null);
  if (shot) checks = ['صفحة أداة: من غير نتايج أو أرقام'];
} else {
  // the games page itself, scrolled to its game cards: a game opened alone asks a visitor to log in first
  f = { title: 'الألعاب اليومية', sub: 'العب كل يوم واجمع النقاط في قائمة المتصدرين' }; url = ar('/games'); shot = await shoot(url, null, 330);
  if (shot) checks = ['صفحة ألعاب: من غير نتايج أو أرقام'];
}
if (!shot) { console.error('::error::the shot or its check failed:', KIND); process.exit(1); }
await browser.close();
const live = KIND === 'bigmatch' || KIND === 'live' || (KIND === 'hero' && checks.some((c) => c.includes('شغال')));
const clock = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { timeZone: 'Africa/Cairo', hour: 'numeric', minute: '2-digit' }).format(new Date(now));
const dayAr = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { timeZone: 'Africa/Cairo', day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(now));
// The frame: the screenshot in a phone outline between the title and the address, kept off the top and bottom 250px.
const b2 = await chromium.launch(process.env.PW_CHROME ? { executablePath: process.env.PW_CHROME } : {});
const p2 = await b2.newPage({ viewport: { width: 1080, height: 1920 } });
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
await p2.setContent(`<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@500;800&display=block" rel="stylesheet">
<style>*{margin:0;box-sizing:border-box}body{width:1080px;height:1920px;background:radial-gradient(circle at 50% 30%,#2a1f6e 0,#0a0e22 55%,#05070f 100%);font-family:Tajawal,sans-serif;color:#fff;overflow:hidden;position:relative}
.brand{position:absolute;top:150px;width:100%;text-align:center;font:800 40px/1 Tajawal;letter-spacing:8px;background:linear-gradient(90deg,#22e9ff,#ff2f97);-webkit-background-clip:text;color:transparent;direction:ltr}
.hd{position:absolute;top:200px;height:190px;width:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:14px;padding:0 50px;text-align:center}
.t{font:800 60px/1.15 Tajawal}.s{font:500 38px/1.3 Tajawal;color:#ffd23f}
.ph{position:absolute;left:50%;top:420px;transform:translateX(-50%);width:600px;height:1255px;border-radius:70px;background:#000;padding:18px;box-shadow:0 0 0 4px #2c3570,0 40px 120px rgba(255,47,151,.35),0 0 90px rgba(34,233,255,.25)}
.ph img{width:100%;height:100%;object-fit:fill;border-radius:54px;display:block}
.live{position:absolute;top:384px;left:50%;transform:translateX(-50%);white-space:nowrap;background:#ff2f97;font:800 30px/1 Tajawal;padding:12px 22px;border-radius:30px;z-index:2}
.dt{position:absolute;top:1692px;width:100%;text-align:center;font:500 28px/1 Tajawal;color:#9aa3c7}
.url{position:absolute;top:1745px;left:50%;transform:translateX(-50%);background:#fff;color:#0a0e22;font:800 46px/1 Tajawal;padding:22px 54px;border-radius:60px;direction:ltr;white-space:nowrap}</style></head>
<body><div class="brand">FOOTBALL LEGENDS</div><div class="hd"><div class="t">${esc(f.title)}</div><div class="s">${esc(f.sub)}</div></div>
<div class="ph"><img src="data:image/png;base64,${shot.toString('base64')}"></div><div class="live">لقطة حية من الموقع</div><div class="dt">${esc(live ? `${dayAr} • ${clock} بتوقيت القاهرة` : dayAr)}</div><div class="url">football-legend.com</div></body></html>`, { waitUntil: 'networkidle' });
await p2.evaluate(() => document.fonts.ready);
fs.mkdirSync('stories', { recursive: true });
const file = `stories/${day}-${KIND}-${now % 100000}.jpg`;
await p2.screenshot({ path: file, type: 'jpeg', quality: 88 });
await b2.close();
// verified: the API asks the owner only for a shot whose facts were checked; checks and unchecked go with it.
fs.writeFileSync('stories/today.json', JSON.stringify({ day, kind: KIND, url, title: f.title, file, at: now, verified: true, checks, unchecked }) + '\n');
console.log('story', day, KIND, url, checks, unchecked);
