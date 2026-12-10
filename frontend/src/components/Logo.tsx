import styles from "./Logo.module.css";

/** Three rising bars and a marker: progress you can read at a glance. */
export function LogoMark({ size = 32, animated = false }: { size?: number; animated?: boolean }) {
  return (
    <svg className={animated ? styles.animated : undefined} width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="8" fill="#101f3c" />
      <rect className={styles.bar1} x="7" y="18" width="4.4" height="7" rx="1.2" fill="#7ba3f5" />
      <rect className={styles.bar2} x="13.8" y="13.5" width="4.4" height="11.5" rx="1.2" fill="#3b76ee" />
      <rect className={styles.bar3} x="20.6" y="9" width="4.4" height="16" rx="1.2" fill="#ffffff" />
      <circle className={styles.dot} cx="22.8" cy="5.6" r="1.9" fill="#32d583" />
    </svg>
  );
}

export function Logo({ size = 32, light = false, animated = false }: { size?: number; light?: boolean; animated?: boolean }) {
  return (
    <span className={light ? styles.lockupLight : styles.lockup}>
      <LogoMark size={size} animated={animated} />
      <span className={styles.word}>FinSight</span>
    </span>
  );
}
