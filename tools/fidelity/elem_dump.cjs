// Screenshot every element with one data-ui name on a board (already templated for one theme), with the
// chain of data-ui names around it, so the scorer can tell which state each copy shows.
// usage: node elem_dump.cjs board.html outdir name   (writes name-i.png, name-i-behind.png, name.json)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [src, out, name] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1, reducedMotion: 'reduce' });   // a full-screen board is 1920 x 1080; still pictures, as the app with reduce-motion
  await p.goto('file://' + path.resolve(src));
  await p.evaluate(() => document.fonts.ready);
  const els = await p.$$(`[data-ui="${name}"]`);
  const info = [];
  for (let i = 0; i < els.length; i++) {
    // snap to whole pixels: a board element at y = 3205.9 would be drawn blurred across two rows
    await els[i].evaluate(e => { const r = e.getBoundingClientRect();
      e.style.translate = `${Math.round(r.x) - r.x}px ${Math.round(r.y) - r.y}px`; });
    const d = await els[i].evaluate(e => {
      const r = e.getBoundingClientRect(), chain = [];
      for (let a = e.parentElement; a; a = a.parentElement) if (a.dataset && a.dataset.ui) chain.push(a.dataset.ui);
      let el = e, label = '';
      while (el && !label) { el = el.parentElement; const h = el && el.querySelector(':scope > span, :scope > h3, :scope > h2'); if (h && h.textContent.includes('·')) label = h.textContent; }
      const kids = [...e.querySelectorAll('[data-ui]')].map(k => { const q = k.getBoundingClientRect();
        return { name: k.dataset.ui, x: q.x - r.x, y: q.y - r.y, w: q.width, h: q.height, text: k.innerText }; });
      return { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height, chain, label, text: e.innerText, regions: kids };
    });
    if (!d.w || !d.h) continue;
    await els[i].screenshot({ path: path.join(out, `${name}-${i}.png`) });
    // what is behind it (the element hidden), for parts of the app drawn see-through
    await els[i].evaluate(e => { e.dataset.vis = e.style.visibility; e.style.visibility = 'hidden'; });
    await p.screenshot({ path: path.join(out, `${name}-${i}-behind.png`), fullPage: true,
                         clip: { x: d.x, y: d.y, width: d.w, height: d.h } });
    await els[i].evaluate(e => { e.style.visibility = e.dataset.vis; });
    info.push({ index: i, ...d });
  }
  fs.writeFileSync(path.join(out, `${name}.json`), JSON.stringify(info, null, 1));
  await b.close();
})();
