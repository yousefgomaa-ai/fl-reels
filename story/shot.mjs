// The site's daily Story (owner, 2026-12-04: «عايز صور حيه من داخل الموقع»): a real screenshot of one of
// football-legend.com's pages on a phone, one feature a day in turn, framed in 1080x1920 with an MSA title.
// Writes stories/<Cairo day>.jpg and stories/today.json; the API posts it to the Arabic Facebook page and Instagram.
import fs from 'node:fs';
import { createRequire } from 'node:module';
const { chromium, devices } = createRequire(import.meta.url)('playwright');
const SITE = 'https://football-legend.com';
// path 'match': the home page's first match link (the big-match card first).
const FEATURES = [
  { path: '/', title: 'مباريات اليوم لحظة بلحظة', sub: 'أكثر من 40 بطولة عربية وأوروبية وأفريقية' },
  { path: 'match', title: 'صفحة كاملة لكل مباراة', sub: 'الإحصائيات والتشكيلة والأحداث في مكان واحد' },
  { path: '/standings', title: 'ترتيب الدوريات محدثًا', sub: 'جداول الدوريات كلها في مكان واحد' },
  { path: '/news', title: 'أخبار وتقارير من كتابتنا', sub: 'تقرير بعد كل مباراة كبرى' },
  { path: '/live', title: 'المباريات المباشرة الآن', sub: 'النتيجة لحظة بلحظة' },
  { path: '/games', title: 'ألعاب كرة قدم يومية', sub: 'لعبة جديدة كل يوم ونقاطك تتجمع' },
  { path: '/fantasy/epl', title: 'فانتازي الدوري الإنجليزي', sub: 'الأسعار والامتلاك وتشكيلة الجولة' },
  { path: '/channels', title: 'القنوات الناقلة', sub: 'اعرف أين تشاهد مباراتك في بلدك' },
  { path: '/predict', title: 'توقع نتائج مباريات اليوم', sub: 'واجمع النقاط في قائمة المتصدرين' },
];
const now = Date.now(), day = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo' }).format(new Date(now));
const k = Number(process.env.STORY_INDEX ?? (Math.floor(Date.parse(day + 'T00:00:00Z') / 86400000) % FEATURES.length));
const f = FEATURES[k % FEATURES.length];
const browser = await chromium.launch(process.env.PW_CHROME ? { executablePath: process.env.PW_CHROME } : {});
const ctx = await browser.newContext({ ...devices['iPhone 13'], locale: 'ar-EG', timezoneId: 'Africa/Cairo' });
// Arabic always (the server picks the visitor's country's language, and the runner is abroad), no first-visit tour.
await ctx.addCookies([{ name: 'fl_lang', value: 'ar', domain: 'football-legend.com', path: '/', secure: true }]);
await ctx.addInitScript(() => { try { localStorage.setItem('fl_tour_seen', '1'); localStorage.setItem('ftm_lang', 'ar'); } catch (e) { /* */ } });
const page = await ctx.newPage();
const ar = (u) => { const x = new URL(u, SITE); x.searchParams.set('lang', 'ar'); return x.href; };
let url = ar(SITE + f.path);
if (f.path === 'match') {
  await page.goto(ar(SITE + '/'), { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(4000);
  const href = await page.evaluate(() => [...document.querySelectorAll('a[href*="/match/"]')].map((a) => a.getAttribute('href'))[0] || '');
  url = href ? ar(href) : ar(SITE + '/');
}
// A page that failed to load its data is never posted: tried three times, then the run fails and nothing is written.
// (not «تعذر تحديد بلدك»: the runner is abroad, the TV channels tab says so)
const BAD = /Couldn't load|could not be refreshed|تعذر (تحميل|تحديث|جلب)|مقدرناش|لم نتمكن|حدث خطأ|No news yet|لا توجد أخبار/i;
let shot = null;
for (let t = 0; t < 3 && !shot; t++) {
  await page.goto(url, { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(6000);
  const text = String(await page.evaluate(() => document.body.innerText).catch(() => '')).replace(/[\u064B-\u0652]/g, '');
  if (BAD.test(text) && !process.env.STORY_LOOSE) {
    const at = text.search(BAD);
    console.log('page not ready:', url, '|', text.slice(Math.max(0, at - 60), at + 120).replace(/\s+/g, ' '));
    fs.mkdirSync('debug', { recursive: true }); await page.screenshot({ path: `debug/try${t}.png` }).catch(() => {});
    await page.waitForTimeout(20000); continue;
  }
  // The TV channels block says «تعذر تحديد بلدك» to a runner abroad: left out of the shot.
  await page.evaluate(() => {
    for (const el of document.querySelectorAll('body *')) {
      if (el.children.length || !/تعذ.?ر تحديد بلدك|موقعك المكتشف/.test(el.textContent || '')) continue;
      let box = el; while (box.parentElement && !/قنوات البث/.test(box.parentElement.textContent || '')) box = box.parentElement;
      (box.parentElement && box.parentElement !== document.body ? box.parentElement : box).style.display = 'none';
    }
  }).catch(() => {});
  await page.waitForTimeout(500);
  shot = await page.screenshot({ type: 'png' });
}
if (!shot) { console.error('::error::the page did not load its data'); process.exit(1); }
await browser.close();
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
.url{position:absolute;top:1740px;left:50%;transform:translateX(-50%);background:#fff;color:#0a0e22;font:800 46px/1 Tajawal;padding:22px 54px;border-radius:60px;direction:ltr;white-space:nowrap}</style></head>
<body><div class="brand">FOOTBALL LEGENDS</div><div class="hd"><div class="t">${esc(f.title)}</div><div class="s">${esc(f.sub)}</div></div>
<div class="ph"><img src="data:image/png;base64,${shot.toString('base64')}"></div><div class="live">لقطة حية من الموقع</div><div class="url">football-legend.com</div></body></html>`, { waitUntil: 'networkidle' });
await p2.evaluate(() => document.fonts.ready);
fs.mkdirSync('stories', { recursive: true });
await p2.screenshot({ path: `stories/${day}.jpg`, type: 'jpeg', quality: 88 });
await b2.close();
fs.writeFileSync('stories/today.json', JSON.stringify({ day, feature: k, path: f.path, url, title: f.title, file: `stories/${day}.jpg`, at: now }) + '\n');
console.log('story', day, k, url);
