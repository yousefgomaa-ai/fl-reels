// node stick/guide/pdf.js  -> stick/guide/TWO-PATHS-PRODUCTION.pdf
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + path.join(__dirname, 'TWO-PATHS-PRODUCTION.html'), { waitUntil: 'load' });
  await p.pdf({ path: path.join(__dirname, 'TWO-PATHS-PRODUCTION.pdf'), format: 'A4', printBackground: true,
                margin: { top: '12mm', bottom: '12mm', left: '10mm', right: '10mm' } });
  await b.close();
  console.log('pdf done');
})();
