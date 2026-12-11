// Render a board HTML file (already templated for one theme) and dump each giskard window frame:
// a screenshot of the window and every data-ui region inside it, relative to the window.
// usage: node board_dump.cjs board.html outdir
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [src, out, root = 'giskard-window'] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: 1 });
  await p.goto('file://' + path.resolve(src));
  await p.evaluate(() => document.fonts.ready);
  const frames = await p.evaluate((root) => {
    const os = w => w.querySelector('[data-ui="headerbar"]') ? 'gnome' : 'windows';
    return [...document.querySelectorAll(`[data-ui="${root}"]`)].map((w, i) => {
      const r = w.getBoundingClientRect();
      const regions = [...w.querySelectorAll('[data-ui]')].map(e => {
        const q = e.getBoundingClientRect();
        return { name: e.dataset.ui, x: q.x - r.x, y: q.y - r.y, w: q.width, h: q.height,
                 hidden: q.width === 0 || q.height === 0 };
      }).filter(e => !e.hidden);
      let el = w, label = '';
      while (el && !label) { el = el.parentElement; const h = el && el.querySelector(':scope > span, :scope > h3, :scope > h2'); if (h && h.textContent.includes('·')) label = h.textContent; }
      return { index: i, os: os(w), label, w: r.width, h: r.height, regions };
    });
  }, root);
  const els = await p.$$(`[data-ui="${root}"]`);
  for (let i = 0; i < els.length; i++) await els[i].screenshot({ path: path.join(out, `frame-${i}.png`) });
  fs.writeFileSync(path.join(out, 'frames.json'), JSON.stringify(frames, null, 1));
  await b.close();
})();
