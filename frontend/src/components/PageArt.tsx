import styles from "./PageArt.module.css";

export type ArtKind = "overview" | "transactions" | "insights" | "planning" | "account" | "admin";

/** Small moving drawings for page headers, one per area of the app. Decoration only. */
export function PageArt({ kind }: { kind: ArtKind }) {
  return (
    <svg className={styles.art} viewBox="0 0 220 130" aria-hidden="true" focusable="false">
      {kind === "transactions" && (
        <g>
          {[0, 1, 2, 3].map((row) => (
            <g key={row} className={styles.slide} style={{ animationDelay: `${row * 0.12}s` }}>
              <rect x="22" y={12 + row * 28} width="176" height="22" rx="7" fill="rgb(255 255 255 / 0.12)" />
              <circle cx="36" cy={23 + row * 28} r="6" fill={row % 2 ? "#5eead4" : "#7ba3f5"} />
              <rect x="50" y={20 + row * 28} width={62 + ((row * 17) % 34)} height="6" rx="3" fill="rgb(255 255 255 / 0.55)" />
              <rect x={170 - (row % 2) * 8} y={20 + row * 28} width={18 + (row % 2) * 8} height="6" rx="3" fill={row % 2 ? "#fbbf24" : "#fff"} />
            </g>
          ))}
        </g>
      )}

      {(kind === "insights" || kind === "overview") && (
        <g>
          {[46, 72, 58, 88, 66, 104].map((height, i) => (
            <rect key={i} className={styles.grow} style={{ animationDelay: `${i * 0.08}s` }} x={20 + i * 32} y={120 - height} width="18" height={height} rx="5" fill={i % 2 ? "rgb(123 163 245 / 0.55)" : "rgb(255 255 255 / 0.18)"} />
          ))}
          <path className={styles.draw} d="M29 82 L61 56 L93 68 L125 34 L157 50 L189 14" pathLength="1" fill="none" stroke="#5eead4" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
          <circle className={styles.pulse} cx="189" cy="14" r="6" fill="#5eead4" />
        </g>
      )}

      {kind === "planning" && (
        <g>
          <circle className={styles.pulse} cx="164" cy="52" r="42" fill="none" stroke="rgb(255 255 255 / 0.18)" strokeWidth="2" />
          <circle cx="164" cy="52" r="28" fill="none" stroke="rgb(255 255 255 / 0.3)" strokeWidth="2" />
          <circle cx="164" cy="52" r="14" fill="rgb(94 234 212 / 0.35)" />
          <path className={styles.dash} d="M14 114 C50 114 52 82 86 82 S120 98 138 76 L160 56" fill="none" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" />
          {[[14, 114], [86, 82], [128, 86]].map(([x, y], i) => (
            <circle key={i} className={styles.bob} style={{ animationDelay: `${i * 0.3}s` }} cx={x} cy={y} r="6" fill="#7ba3f5" />
          ))}
          <path className={styles.bob} d="M164 52 L164 18 L192 26 L164 36" fill="#fbbf24" stroke="#fbbf24" strokeWidth="2" strokeLinejoin="round" />
        </g>
      )}

      {kind === "account" && (
        <g>
          <circle cx="148" cy="65" r="52" fill="none" stroke="rgb(255 255 255 / 0.16)" strokeWidth="2" />
          <g className={styles.orbit}>
            <circle cx="148" cy="13" r="7" fill="#5eead4" />
            <circle cx="96" cy="65" r="5" fill="#fbbf24" />
            <circle cx="186" cy="101" r="6" fill="#7ba3f5" />
          </g>
          <circle cx="148" cy="52" r="17" fill="rgb(255 255 255 / 0.85)" />
          <path d="M118 100 C120 78 134 74 148 74 S176 78 178 100 Z" fill="rgb(255 255 255 / 0.6)" />
        </g>
      )}

      {kind === "admin" && (
        <g>
          <path className={styles.dash} d="M30 96 L80 40 L128 82 L178 28 M80 40 L178 28 M30 96 L128 82 L192 104" fill="none" stroke="rgb(255 255 255 / 0.45)" strokeWidth="1.8" />
          {[[30, 96], [80, 40], [128, 82], [178, 28], [192, 104]].map(([x, y], i) => (
            <circle key={i} className={styles.pulse} style={{ animationDelay: `${i * 0.25}s` }} cx={x} cy={y} r={i % 2 ? 10 : 7} fill={["#7ba3f5", "#5eead4", "#fff", "#fbbf24", "#7ba3f5"][i]} />
          ))}
        </g>
      )}
    </svg>
  );
}
