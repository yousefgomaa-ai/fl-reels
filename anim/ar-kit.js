// Shared helpers of the Arabic reels (owner, 2026-12-22): league colours, the progress bar, the hook's motion.
const AR_THEMES = {
  'eng.1': ['#00ff85', '#4a0050', '#14001a', '#14001a'], 'esp.1': ['#ff7a2f', '#5a1015', '#12040a', '#1a0500'],
  'ita.1': ['#4f8dff', '#0d3388', '#020b22', '#020b22'], 'ger.1': ['#ff3040', '#2a2a30', '#050506', '#fff'],
  'fra.1': ['#c46bff', '#24243a', '#000', '#140020'], 'egy.1': ['#f5c542', '#8a0f18', '#1a0305', '#1a0305'],
  'ksa.1': ['#25e08a', '#0d4a33', '#03140d', '#03140d'], 'uefa.champions': ['#5fd0ff', '#10257a', '#020724', '#020724'],
  'uefa.europa': ['#ff9a1f', '#3a2410', '#0b0603', '#0b0603'], def: ['#22e9ff', '#13306f', '#050812', '#04101c'],
};
function arTheme(slug) { const [a, b, c, t] = AR_THEMES[slug] || AR_THEMES.def, s = document.body.style; s.setProperty('--a', a); s.setProperty('--b', b); s.setProperty('--c', c); s.setProperty('--t', t); }
const arCrest = (src, size, cls = '') => (src ? `<img class="crest ${cls}" src="${src}" style="width:${size}px;height:${size}px">` : `<span class="nocrest ${cls}" style="width:${size}px;height:${size}px"></span>`);
// the hook is already on screen at frame 0; it only settles (a punch from 1.12 to 1) and keeps breathing
const punch = (t, t0 = 0, d = .45, from = 1.12) => from - (from - 1) * ease((t - t0) / d);
const breathe = (t, amp = .025, sp = 3) => 1 + amp * Math.sin(t * sp);
const shake = (t, t0, d = .45, amp = 16) => { const k = t - t0; return k < 0 || k > d ? 0 : Math.sin(k * 70) * amp * (1 - k / d); };
function arBar() { const d = document.createElement('div'); d.className = 'pb'; d.innerHTML = '<i></i>'; document.body.appendChild(d); return (t) => { d.firstChild.style.width = (100 * Math.min(1, t / window.TOTAL)) + '%'; }; }
function arBrand() { const d = document.createElement('div'); d.className = 'brand'; d.innerHTML = 'FOOTBALL <i>LEGENDS</i>'; document.body.appendChild(d); }
// a slot-machine digit for the «؟ - ؟» reveals
const spin = (t, t0, final) => (t < t0 ? '؟' : t < t0 + .45 ? String(Math.floor((t * 37) % 10)) : String(final));
