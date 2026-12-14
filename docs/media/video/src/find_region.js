// Finds where a narrated figure sits on a result card (1600x900) and returns its box as fractions.
// Looks, in order, at: a chart bar with its labels, a figure tile, then words in the card text.
(keys) => {
  const esc = (k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = (k) => new RegExp("(?<![\\d.])" + esc(k) + (k.includes(".") ? "\\d?" : "") + "(?![\\d])");
  const union = (rs) =>
    rs.reduce((a, r) => [Math.min(a[0], r.left), Math.min(a[1], r.top), Math.max(a[2], r.right), Math.max(a[3], r.bottom)], [1e9, 1e9, -1e9, -1e9]);
  const bar = (k) => {
    for (const t of document.querySelectorAll("svg text.val")) {
      if (!re(k).test(t.textContent)) continue;
      const tb = t.getBoundingClientRect();
      const cx = tb.left + tb.width / 2;
      const svg = t.ownerSVGElement;
      const bars = [...svg.querySelectorAll("rect.bar")].map((r) => r.getBoundingClientRect());
      const labs = [...svg.querySelectorAll("text.lab")].map((l) => l.getBoundingClientRect());
      const rs = [tb];
      const col = bars.filter((rb) => cx >= rb.left - 2 && cx <= rb.right + 2);
      if (col.length) {
        // vertical bars: the bar under the value and the label beneath it
        rs.push(...col);
        const bx = col[0].left + col[0].width / 2;
        rs.push(...labs.filter((lb) => Math.abs(lb.left + lb.width / 2 - bx) < col[0].width && lb.top > tb.top));
      } else {
        // horizontal bars: the bar and the label on the same row
        const ov = (a, b) => Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0;
        rs.push(...bars.filter((rb) => ov(tb, rb)), ...labs.filter((lb) => ov(tb, lb)));
      }
      return union(rs);
    }
    return null;
  };
  const tile = (k) => {
    for (const t of document.querySelectorAll(".tile")) {
      if (re(k).test(t.querySelector(".v").textContent)) {
        const b = t.getBoundingClientRect();
        return [b.left, b.top, b.right, b.bottom];
      }
    }
    return null;
  };
  const text = (k) => {
    for (const el of document.querySelectorAll(".statement, .lead, .tile .l")) {
      const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = w.nextNode())) {
        const m = re(k).exec(n.textContent);
        if (m) {
          const r = document.createRange();
          r.setStart(n, m.index);
          r.setEnd(n, m.index + m[0].length);
          return union([...r.getClientRects()]);
        }
      }
    }
    return null;
  };
  for (const level of [bar, tile, text]) {
    for (const k of keys) {
      const hit = level(k);
      if (hit) return [hit[0] / 1600, hit[1] / 900, hit[2] / 1600, hit[3] / 900];
    }
  }
  return null;
}
