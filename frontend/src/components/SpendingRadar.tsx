import { useState, type CSSProperties } from "react";
import { Icon, type AnyIcon } from "./Icon";
import { money } from "../lib/format";
import styles from "./SpendingRadar.module.css";

export type SpendingSlice = { category: string; amount: number };

const COLORS = ["var(--green)", "var(--blue)", "var(--pink)", "var(--orange)", "var(--cyan)", "var(--violet)"];

// Geometry in SVG user units (viewBox is wider than tall so side labels have room).
const VIEW = { x: -150, y: -108, w: 300, h: 216 };
const R = 70; // outer ring
const HUB = 19; // centre hub radius
const BASE = HUB + 6; // where a 0 fraction lands, just clear of the hub so the dot stays visible
const LABEL_R = 82;
const RINGS = [0.25, 0.5, 0.75, 1];

const ICONS: [RegExp, AnyIcon][] = [
  [/hous|rent|mortgage|home/i, "home"],
  [/food|groc|dining|restaurant/i, "food"],
  [/transport|car|fuel|travel/i, "car"],
  [/health|medical|pharma|fitness/i, "heart"],
  [/educat|school|course|book/i, "book"],
  [/entertain|movie|stream|fun/i, "film"],
  [/shop/i, "cart"],
];
const iconFor = (category: string): AnyIcon => ICONS.find(([re]) => re.test(category))?.[1] ?? "tag";

/**
 * How far out a category's point sits, as a fraction (0–1) of the span between the hub and the outer ring.
 * `share` is this category's fraction of total spending; `maxShare` is the largest category's fraction.
 */
function radialFraction(share: number, maxShare: number): number {
  // TODO(human): choose the scale. Linear-to-max (below) is honest but crushes small categories toward the hub.
  return maxShare > 0 ? share / maxShare : 0;
}

function compact(value: number): string {
  return value >= 1000 ? `$${(value / 1000).toFixed(1).replace(/\.0$/, "")}k` : `$${Math.round(value)}`;
}

const pct = (share: number) => `${(share * 100).toFixed(share > 0 && share < 0.1 ? 1 : 0)}%`;
const toPct = (value: number, start: number, size: number) => ((value - start) / size) * 100;

export function SpendingRadar({ slices, total }: { slices: SpendingSlice[]; total: number }) {
  const [active, setActive] = useState<number | null>(null);
  const n = slices.length;
  const maxShare = Math.max(...slices.map((s) => s.amount / total));
  const angle = (i: number) => -Math.PI / 2 + (i * 2 * Math.PI) / n; // first axis points straight up, then clockwise
  const at = (i: number, r: number) => ({ x: Math.cos(angle(i)) * r, y: Math.sin(angle(i)) * r });

  const points = slices.map((s, i) => {
    const share = total > 0 ? s.amount / total : 0;
    const f = Math.min(1, Math.max(0, radialFraction(share, maxShare)));
    return { ...s, share, color: COLORS[i % COLORS.length], ...at(i, BASE + f * (R - BASE)) };
  });
  const ring = (f: number) => slices.map((_, i) => at(i, f * R)).map((p) => `${p.x},${p.y}`).join(" ");

  return (
    <div className={styles.wrap}>
      <svg className={styles.svg} viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`} aria-hidden="true">
        <defs>
          <radialGradient id="radar-fill" cx="0" cy="0" r={R} gradientUnits="userSpaceOnUse">
            <stop offset="0%" style={{ stopColor: points[0].color, stopOpacity: 0.05 }} />
            <stop offset="100%" style={{ stopColor: points[0].color, stopOpacity: 0.28 }} />
          </radialGradient>
          {points.map((p, i) => {
            const q = points[(i + 1) % n];
            return (
              <linearGradient key={i} id={`radar-edge-${i}`} gradientUnits="userSpaceOnUse" x1={p.x} y1={p.y} x2={q.x} y2={q.y}>
                <stop offset="0%" style={{ stopColor: p.color }} />
                <stop offset="100%" style={{ stopColor: q.color }} />
              </linearGradient>
            );
          })}
        </defs>

        {RINGS.map((f) => (
          <polygon key={f} points={ring(f)} className={styles.ring} />
        ))}
        {slices.map((_, i) => {
          const end = at(i, R);
          return <line key={i} x1={0} y1={0} x2={end.x} y2={end.y} className={styles.spoke} />;
        })}

        <g className={styles.shape}>
          <polygon points={points.map((p) => `${p.x},${p.y}`).join(" ")} fill="url(#radar-fill)" />
          {points.map((p, i) => {
            const q = points[(i + 1) % n];
            return <line key={i} x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke={`url(#radar-edge-${i})`} className={styles.edge} />;
          })}
          {points.map((p, i) => (
            <circle
              key={p.category}
              cx={p.x}
              cy={p.y}
              r={active === i ? 5.5 : 4}
              className={`${styles.dot} ${active === i ? styles.dotActive : ""}`}
              style={{ "--c": p.color } as CSSProperties}
            />
          ))}
        </g>

        <circle r={HUB} className={styles.hub} />
        <text y={-1} className={styles.hubValue}>
          {compact(total)}
        </text>
        <text y={8} className={styles.hubLabel}>
          total
        </text>
      </svg>

      <ul className={styles.labels} aria-label="Spending by category">
        {points.map((p, i) => {
          const a = angle(i);
          const cos = Math.cos(a);
          const sin = Math.sin(a);
          const side = cos > 0.15 ? styles.right : cos < -0.15 ? styles.left : styles.center;
          const vert = sin < -0.7 ? styles.above : sin > 0.7 ? styles.below : styles.middle;
          const left = toPct(cos * LABEL_R, VIEW.x, VIEW.w);
          // Never wider than the room between the anchor and the box edge on the side it grows toward.
          const room = side === styles.right ? 100 - left : side === styles.left ? left : 2 * Math.min(left, 100 - left);
          return (
            <li
              key={p.category}
              title={`${p.category}: ${money(p.amount, true)} (${pct(p.share)})`}
              className={`${styles.label} ${side} ${vert} ${active === i ? styles.labelActive : ""}`}
              style={{ left: `${left}%`, top: `${toPct(sin * LABEL_R, VIEW.y, VIEW.h)}%`, maxWidth: `${room}%`, "--c": p.color } as CSSProperties}
              onMouseEnter={() => setActive(i)}
              onMouseLeave={() => setActive(null)}
            >
              <span className={styles.icon}>
                <Icon name={iconFor(p.category)} size={18} />
              </span>
              <span className={styles.text}>
                <span className={styles.name}>{p.category}</span>
                <span className={styles.figures}>
                  <strong>{money(p.amount, true)}</strong>
                  <span className={styles.share}>{pct(p.share)}</span>
                </span>
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
