import { useEffect, useRef } from "react";
import { Delaunay } from "d3-delaunay";

const SPACING = 104; // average distance between pieces, in px
const FADE = 190; // pieces grow from nothing to full size over this distance from the text
const FIND_EVERY = 6500; // ms that one piece stays picked out

const smooth = (t) => {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
};

function scatter(width, height) {
  const pieces = [];
  // One extra ring outside the edges, so the mosaic runs off the screen instead of ending.
  for (let y = -1; y <= height / SPACING + 1; y++) {
    for (let x = -1; x <= width / SPACING + 1; x++) {
      pieces.push({
        x: (x + 0.5 + (Math.random() - 0.5) * 0.95) * SPACING,
        y: (y + 0.5 + (Math.random() - 0.5) * 0.95) * SPACING,
        phase: Math.random() * Math.PI * 2,
        speed: 0.00016 + Math.random() * 0.00016,
        tone: Math.floor(Math.random() * 3),
        delay: Math.random() * 700,
      });
    }
  }
  return pieces;
}

// Irregular pieces drift around the search box, and every few seconds one is picked out in
// yellow. They clear away while `active` is false, so nothing moves while someone is typing.
export default function RestingMosaic({ active, theme }) {
  const canvasRef = useRef(null);
  const activeRef = useRef(active);
  const wake = useRef(() => {});

  useEffect(() => {
    activeRef.current = active;
    wake.current();
  }, [active]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const host = canvas.parentElement;
    const ctx = canvas.getContext("2d");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const css = getComputedStyle(document.documentElement);
    const tones = [1, 2, 3].map((n) => css.getPropertyValue(`--piece-${n}`));
    const yellow = css.getPropertyValue("--piece-found");

    let width = 0;
    let height = 0;
    let pieces = [];
    let keepClear = [];
    let found = null;
    let foundAt = 0;
    let presence = still ? 1 : 0;
    let frame = 0;
    let last = 0;
    const start = performance.now();

    function measure() {
      const box = host.getBoundingClientRect();
      if (box.width !== width || box.height !== height) {
        width = box.width;
        height = box.height;
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        pieces = scatter(width, height);
        found = null;
      }
      keepClear = [...host.querySelectorAll("[data-keep-clear]")].map((element) => {
        const r = element.getBoundingClientRect();
        return { left: r.left - box.left, right: r.right - box.left, top: r.top - box.top, bottom: r.bottom - box.top };
      });
    }

    function roomAt(x, y) {
      let nearest = Infinity;
      for (const r of keepClear) {
        const dx = Math.max(r.left - x, 0, x - r.right);
        const dy = Math.max(r.top - y, 0, y - r.bottom);
        nearest = Math.min(nearest, Math.hypot(dx, dy));
      }
      return smooth((nearest - 36) / FADE);
    }

    function trace(polygon, x, y, scale) {
      ctx.beginPath();
      for (const [px, py] of polygon) ctx.lineTo(x + (px - x) * scale, y + (py - y) * scale);
      ctx.closePath();
    }

    function draw(now) {
      ctx.clearRect(0, 0, width, height);
      const elapsed = now - start;
      for (const p of pieces) {
        const t = still ? 0 : elapsed * p.speed;
        p.cx = p.x + Math.cos(t * 2 + p.phase) * 26;
        p.cy = p.y + Math.sin(t * 1.4 + p.phase * 1.7) * 26;
        p.room = roomAt(p.cx, p.cy);
      }
      const cells = Delaunay.from(pieces, (p) => p.cx, (p) => p.cy)
        .voronoi([-SPACING * 2, -SPACING * 2, width + SPACING * 2, height + SPACING * 2]);

      if (!found || now - foundAt > FIND_EVERY) {
        const choices = pieces.filter((p) => p !== found && p.room > 0.75
          && p.cx > 40 && p.cx < width - 40 && p.cy > 40 && p.cy < height - 40);
        found = choices[Math.floor(Math.random() * choices.length)] || null;
        foundAt = now;
      }
      const age = now - foundAt;
      const glow = still ? 1 : smooth((age - 300) / 1100) * smooth((FIND_EVERY - 100 - age) / 1100);

      pieces.forEach((p, i) => {
        const arrived = still ? 1 : smooth((elapsed - p.delay) / 900);
        const scale = 0.95 * p.room * presence * arrived;
        const polygon = scale > 0.03 && cells.cellPolygon(i);
        if (!polygon) return;
        trace(polygon, p.cx, p.cy, scale);
        ctx.fillStyle = tones[p.tone];
        ctx.fill();
        if (p === found && glow > 0) {
          ctx.globalAlpha = glow;
          ctx.fillStyle = yellow;
          ctx.fill();
          ctx.globalAlpha = 1;
        }
      });
    }

    function tick(now) {
      const step = Math.min(now - last, 50) / 450;
      last = now;
      const goal = activeRef.current ? 1 : 0;
      presence = still ? goal : goal > presence ? Math.min(goal, presence + step) : Math.max(goal, presence - step);
      draw(now);
      frame = still || (presence === 0 && goal === 0) ? 0 : requestAnimationFrame(tick);
    }

    wake.current = () => {
      if (frame) return;
      last = performance.now();
      frame = requestAnimationFrame(tick);
    };

    const observer = new ResizeObserver(() => {
      measure();
      wake.current();
    });
    observer.observe(host);
    host.querySelectorAll("[data-keep-clear]").forEach((element) => observer.observe(element));
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      wake.current = () => {};
    };
  }, [theme]);

  return <canvas ref={canvasRef} className="mosaic" aria-hidden="true" />;
}
