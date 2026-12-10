import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { Icon, type AnyIcon } from "../components/Icon";
import { Logo } from "../components/Logo";
import styles from "./Landing.module.css";

const FEATURES: { icon: AnyIcon; title: string; text: string }[] = [
  { icon: "list", title: "One clean ledger", text: "Add transactions or import a bank CSV. Categories are suggested from each description, and nothing changes until you accept." },
  { icon: "gauge", title: "Repayment risk, explained", text: "A calibrated estimate of a missed card payment, with the factors that raised or lowered it." },
  { icon: "cart", title: "Check before you buy", text: "Test a price against your balance, spending, goals and risk. Every check is shown." },
  { icon: "flag", title: "Plans you can follow", text: "Monthly budgets and savings routes towards a goal, searched and laid out step by step." },
];

const STEPS = [
  ["Add your money", "Import a statement or type transactions in. Your data stays on this installation."],
  ["See the picture", "Balance, spending by category, unusual payments and your spending profile."],
  ["Decide with reasons", "Run a risk score or purchase check, then download the result as a PDF."],
];

/** Fades sections in as they scroll into view. Content is visible anyway where this isn't supported. */
function useReveal() {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const targets = root.current?.querySelectorAll<HTMLElement>("[data-reveal]") ?? [];
    if (typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add(styles.shown);
            observer.unobserve(entry.target);
          }
        }
      },
      { threshold: 0.15 },
    );
    targets.forEach((target) => {
      target.classList.add(styles.hidden);
      observer.observe(target);
    });
    return () => observer.disconnect();
  }, []);
  return root;
}

/** A drawing of the product, not anyone's data. */
function Preview() {
  return (
    <figure className={styles.preview} aria-label="Illustration of the FinSight dashboard">
      <div className={styles.panel}>
        <div className={styles.panelTop}>
          <div>
            <div className={styles.panelLabel}>Balance</div>
            <div className={styles.panelValue}>$11,535</div>
          </div>
          <span className={styles.up}>▲ 8.2%</span>
        </div>
        <svg className={styles.chart} viewBox="0 0 320 110" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id="heroFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#3b76ee" stopOpacity="0.35" />
              <stop offset="100%" stopColor="#3b76ee" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path className={styles.area} d="M0 88 C40 80 55 62 92 66 S150 88 188 58 S250 30 320 18 L320 110 L0 110 Z" fill="url(#heroFill)" />
          <path className={styles.line} d="M0 88 C40 80 55 62 92 66 S150 88 188 58 S250 30 320 18" pathLength="1" fill="none" stroke="#1a4fd0" strokeWidth="3" strokeLinecap="round" />
        </svg>
        <div className={styles.bars} aria-hidden="true">
          {[42, 66, 52, 80, 58, 90, 70].map((height, index) => (
            <span key={index} style={{ height: `${height}%`, animationDelay: `${0.5 + index * 0.08}s` }} />
          ))}
        </div>
      </div>

      <div className={`${styles.chip} ${styles.chipRisk}`}>
        <svg viewBox="0 0 44 44" width="44" height="44" aria-hidden="true">
          <circle cx="22" cy="22" r="18" fill="none" stroke="#e4e7ec" strokeWidth="5" />
          <circle className={styles.ring} cx="22" cy="22" r="18" pathLength="100" fill="none" stroke="#0e9384" strokeWidth="5" strokeLinecap="round" transform="rotate(-90 22 22)" />
        </svg>
        <div>
          <b>14% risk</b>
          <span>Low · missed payment</span>
        </div>
      </div>
      <div className={`${styles.chip} ${styles.chipBuy}`}>
        <span className={styles.chipIcon}>
          <Icon name="cart" size={18} />
        </span>
        <div>
          <b>Cautious yes</b>
          <span>Purchase check</span>
        </div>
      </div>
    </figure>
  );
}

export function Landing() {
  const root = useReveal();
  return (
    <div className={styles.page} ref={root}>
      <div className={styles.hero}>
        <div className={styles.glow} aria-hidden="true" />
        <header className={styles.nav}>
          <Link to="/" aria-label="FinSight home" className={styles.brand}>
            <Logo light animated />
          </Link>
          <nav className={styles.navLinks} aria-label="Account">
            <Link to="/login" className={styles.quiet}>
              Sign in
            </Link>
            <Link to="/register" className={styles.cta}>
              Get started
            </Link>
          </nav>
        </header>

        <div className={styles.heroBody}>
          <div className={styles.copy}>
            <span className={styles.badge}>Personal finance, explained</span>
            <h1>
              Know where your money <em>stands</em>, before you spend it.
            </h1>
            <p>Track transactions, estimate repayment risk and plan your goals in one private dashboard. Every result shows how it was reached.</p>
            <div className={styles.actions}>
              <Link to="/register" className={styles.primary}>
                Create free account
              </Link>
              <Link to="/login" className={styles.secondary}>
                Sign in
              </Link>
            </div>
            <ul className={styles.facts}>
              <li>
                <b>30,000</b> real credit records behind the risk model
              </li>
              <li>
                <b>PDF</b> reports of every result
              </li>
              <li>
                <b>Local</b> data, no bank connection
              </li>
            </ul>
          </div>
          <Preview />
        </div>
      </div>

      <main>
        <section className={styles.section} aria-labelledby="features">
          <h2 id="features" data-reveal>
            Everything you need to decide well
          </h2>
          <div className={styles.features}>
            {FEATURES.map((feature, index) => (
              <article key={feature.title} className={styles.feature} data-reveal style={{ transitionDelay: `${index * 80}ms` }}>
                <span className={styles.featureIcon}>
                  <Icon name={feature.icon} size={20} />
                </span>
                <h3>{feature.title}</h3>
                <p>{feature.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className={styles.section} aria-labelledby="how">
          <h2 id="how" data-reveal>
            Three steps
          </h2>
          <ol className={styles.steps}>
            {STEPS.map(([title, text], index) => (
              <li key={title} data-reveal style={{ transitionDelay: `${index * 100}ms` }}>
                <span>{index + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className={styles.band} data-reveal>
          <h2>Start with your own numbers</h2>
          <p>Create an account and load the example ledger to look around first.</p>
          <Link to="/register" className={styles.primary}>
            Get started
          </Link>
        </section>
      </main>

      <footer className={styles.footer}>
        <Logo size={26} />
        <p>A university project. Educational guidance, not financial advice.</p>
      </footer>
    </div>
  );
}
