import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Icon, type AnyIcon } from "../components/Icon";
import { money } from "../lib/format";
import styles from "./OverviewHero.module.css";

/** Counts up to the value once, unless the person has asked for less motion. */
function useCountUp(target: number, duration = 700): number {
  const still = typeof window.matchMedia !== "function" || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const [value, setValue] = useState(still ? target : 0);
  useEffect(() => {
    if (still) {
      setValue(target);
      return;
    }
    let frame = 0;
    const started = performance.now();
    const step = (now: number) => {
      const progress = Math.min(1, (now - started) / duration);
      setValue(target * (1 - (1 - progress) ** 3));
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    // Background tabs pause animation frames; make sure the real figure still lands.
    const settle = window.setTimeout(() => setValue(target), duration + 100);
    return () => {
      cancelAnimationFrame(frame);
      window.clearTimeout(settle);
    };
  }, [target, duration, still]);
  return value;
}

const QUICK: { to: string; label: string; icon: AnyIcon }[] = [
  { to: "/transactions?add=1", label: "Add transaction", icon: "plus" },
  { to: "/buy", label: "Check a purchase", icon: "cart" },
  { to: "/risk", label: "Risk score", icon: "gauge" },
  { to: "/ai", label: "Financial brief", icon: "spark" },
];

function greeting(hour: number): string {
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
}

export function OverviewHero({ name, dateLine, balance, note, switcher }: { name: string; dateLine: string; balance: number; note: string; switcher: ReactNode }) {
  const shown = useCountUp(balance);
  const first = name.trim().split(/\s+/)[0] || "there";
  return (
    <section className={styles.hero} aria-label="Summary">
      <div className={styles.top}>
        <div>
          <p className={styles.date}>{dateLine}</p>
          <h1 className={styles.hello}>
            {greeting(new Date().getHours())}, {first}
          </h1>
        </div>
        <div className={styles.switcher}>{switcher}</div>
      </div>
      <div className={styles.balanceLabel}>Current balance</div>
      <div className={styles.balance}>
        <span aria-hidden="true">{money(shown)}</span>
        <span className="visually-hidden">{money(balance)}</span>
      </div>
      <p className={styles.note}>{note}</p>
      <nav className={styles.quick} aria-label="Quick actions">
        {QUICK.map((action) => (
          <Link key={action.to} to={action.to} className={styles.action}>
            <Icon name={action.icon} size={17} />
            {action.label}
          </Link>
        ))}
      </nav>
    </section>
  );
}
