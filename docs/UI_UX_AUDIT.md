# FinSight React frontend — UI/UX audit

Date: 2026-12-08 · Method: ui-ux-pro-max (priority rules 1→10) · Code: `frontend/` on `FinSight_React+FastApi`
Tested live at 1024×768 desktop and 375×812 mobile, signed in as a local test account with the example ledger loaded.
Not to be confused with `PAGE_ANALYSIS_AND_OPTIMIZATION.md`, which covers the legacy Streamlit UI.

**Status:** P0 #1–4 fixed in commit dca3c75 (with #9 skip link, #10 reduced motion and #12 drawer focus handling). The rest is open.

## Verdict

A solid base. The teal token system, CSS modules, labelled form fields, focus ring, `aria-pressed` segmented control and labelled icon buttons are all good. The problems are mostly **first-run experience, mobile data views, and contrast and size details**, plus a few chart-legibility issues. No rewrite is needed. Fix in place.

Keep the teal brand. The skill's generic fintech palette (gold and purple on dark) doesn't fit FinSight's established identity. Its **pattern** advice does apply: app shell, KPI strip, filterable table with a detail panel.

---

## P0 — Fix first (user-facing breakage)

| # | Issue | Where | Evidence | Fix |
|---|---|---|---|---|
| 1 | **Default Overview period shows nothing.** It defaults to "30 days", and when the latest data is older, every KPI reads `$0.00`, the charts are empty, and a warning banner appears. The first screen a user sees looks broken. | `pages/Overview.tsx`, API default period | At 30 days: income and spending $0.00, "No income or spending recorded" | When the period has 0 rows but the ledger has data, fall back automatically to the newest period that has data (or Year) and say so in a quiet line ("Showing Sept 2026, your latest activity"). |
| 2 | **Mobile ledger hides the Amount column and the actions.** The table scrolls sideways inside its wrapper, so at 375px only Date, Description and Category show. Amount, the most important column, is off-screen. | `components/ui.tsx` `DataTable`, `Transactions.tsx` | Mobile screenshot | Below 640px, render rows as cards: description and amount on line 1, date · category on line 2, actions behind a "⋯" menu. Or at minimum pin the Amount column and drop Type into a badge. |
| 3 | **Sidebar "This month" insight contradicts the page.** It reads "No spending recorded yet" while the Overview shows $8,234 for the year. | `AppShell.tsx` insight query hardcodes `period=Month` | Desktop screenshots | Use the same smart period as #1, or hide the card when the month is empty. |
| 4 | **Donut legend labels are truncated to unreadable stubs.** "H…", "Tra…", "Heal…" in the ~300px column. | `Overview.tsx` legend, `Overview.module.css` | Year view at 1024px | Stack the legend in one column with the full category name and the amount right-aligned, or let the column grow (`minmax(320px, 1fr)`). |

## P1 — Accessibility (CRITICAL category)

| # | Issue | Fix |
|---|---|---|
| 5 | `--faint #94a3b8` on white ≈ **2.6:1**, used for the sidebar section titles at **11px**. Fails WCAG 1.4.3. | Darken to `#64748b` and raise to 12px. |
| 6 | `--muted #64748b` on `--canvas #f6f8f7` ≈ 4.4:1, just under AA for captions on the page background. | Change `--muted` to `#5b6b80` (≈5:1), or keep captions on white surfaces. |
| 7 | Spending series `#f87171` on white ≈ 2.8:1, under the 3:1 minimum for non-text graphics. | Use `#ef4444` or `#dc2626`, or add a pattern or outline. |
| 8 | Row edit and delete buttons are **37×30px**, under the 44×44 touch target. | Use `min-height: 40px; min-width: 40px` on desktop and 44 on touch (`@media (pointer: coarse)`). |
| 9 | No **skip link**, even though `<main id="main">` exists. | Add a visually hidden "Skip to content" link as the first focusable element. |
| 10 | No `prefers-reduced-motion` handling (spinner, sidebar slide). | Add a global reduced-motion block that sets transitions and animations to ~0. |
| 11 | The placeholder dot in the nav is a `<span aria-label>` with no role, so screen readers ignore it. | Add visually hidden text "(preview)" instead. |
| 12 | The mobile drawer doesn't trap focus and doesn't close on Esc. | Close on Esc, move focus into the drawer when it opens, and return it to the menu button when it closes. |

## P2 — Interaction & feedback

| # | Issue | Fix |
|---|---|---|
| 13 | Destructive actions use `window.confirm()` (Transactions delete, Goals archive, Admin copy). It's unstyled, and the button can't be hidden or focus-managed. | A small `ConfirmDialog` component using `<dialog>`, with the destructive button styled `.danger`. Better still, delete immediately and show an **Undo toast** for 6s. |
| 14 | Loading is a spinner plus text for every page, which causes layout shift when the content arrives. | Add skeleton blocks for KPI cards, charts and tables (reserve height to keep CLS low). |
| 15 | Success messages ("Transaction added.") appear inline at the top of the page and can be off-screen. | A shared toast region (`role="status"`, bottom-right on desktop, bottom on mobile). |
| 16 | Numeric fields default to `0` (Price on Should I Buy, Target price on Goals), so users have to delete the 0 before typing. | Start empty with a placeholder; validate on submit. Show a `$` prefix in the field. |
| 17 | Transactions filter: free-text search plus "All types" only. No date range or category filter, and the column headers can't be sorted. | Add category and date-range chips and sortable headers (`aria-sort`). |

## P3 — Layout, hierarchy & polish

| # | Issue | Fix |
|---|---|---|
| 18 | 16 nav items in 6 groups, 4 of them flagged "not connected". This is a long list with a lot of unfinished-feature noise. | Collapse the Insights placeholders under one "Insights (preview)" group, or move preview pages below the working ones. |
| 19 | The Overview KPI grid goes to 2×2 at 1024px with a large hero, so the charts start below the fold. | At ≥1024px use a compact KPI strip (4 across, smaller hero); keep the large hero only on mobile. |
| 20 | The Cash flow bar chart shows 12 months with data in only 4: thin bars crowded to the right. | Trim the x-axis to months with data (or the last 6), and widen bars (`barCategoryGap`). |
| 21 | Spending Profile, Should I Buy and FinSight AI all repeat the same 4 KPI cards (income, spending, savings rate, pattern). | Make one shared `KpiStrip` component and show it once per page, compactly. Each page should lead with its own job (e.g. the purchase form first on "Should I Buy"). |
| 22 | Body text is 15px. | Use 16px for the base and inputs (this also stops iOS zooming into inputs). |
| 23 | 75 inline `style={{…}}` uses and 9 raw hex values in page and component TSX. | Move them into module classes and tokens so theming and dark mode stay possible. |
| 24 | No dark mode. | Optional: the tokens are already centralised, so add a `[data-theme="dark"]` token set. |
| 25 | Dates in the table use ISO (`2026-09-28`) while the rest of the app uses "28 Sept". | Use one display format everywhere (`formatCell` "date"). |
| 26 | Logo is a plain "F" square. | Fine for a prototype; a simple SVG mark would lift perceived quality. |

## What's already good (keep)

- Design tokens centralised in `styles/tokens.css`; CSS modules with no global leakage.
- `Field` component wires `<label htmlFor>` correctly; visible labels, no placeholder-only labels.
- `:focus-visible` ring, `aria-pressed` on the segmented control, `aria-label="Edit Desk lamp"` on row buttons.
- Clear empty states with a next action ("No active goals yet. Plan one…").
- Honest model placeholders and disclaimers ("not financial advice").
- No horizontal page overflow at 375px or 1024px.

## Suggested order

1. P0 #1–4 (about half a day): this fixes the first impression.
2. P1 #5–12 (about half a day): mostly token and CSS changes plus the drawer behaviour.
3. P2 #13–16: shared `ConfirmDialog`, `Toast`, `Skeleton` primitives in `components/ui.tsx`.
4. P3 as time allows; #18, #19 and #21 give the largest visual gain.
