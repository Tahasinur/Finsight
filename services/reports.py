"""PDF reports for saved results, drawn with matplotlib (already a dependency).

A report is built from what was saved when the tool ran, so a download always matches
what the person saw then.
"""

from __future__ import annotations

import textwrap
from datetime import date, datetime, timezone
from io import BytesIO
from threading import Lock

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Rectangle

from utils.calculations import format_currency

NAVY, BLUE, INK, MUTED, LINE, PANEL = "#101f3c", "#1a4fd0", "#101828", "#5d6b82", "#e4e7ec", "#f5f8fe"
GOOD, WARN, BAD = "#067647", "#a15c07", "#c0352b"
WIDTH, HEIGHT = 8.27, 11.69  # A4 in inches
LEFT, RIGHT = 0.7, WIDTH - 0.7
TOP, BOTTOM = HEIGHT - 1.35, 0.9
_DRAW_LOCK = Lock()


class Page:
    """Writes down the page from the top, starting a new page when it runs out. Units are inches."""

    def __init__(self, title: str, subtitle: str):
        self.title, self.subtitle = title, subtitle
        self.figures: list[Figure] = []
        self._new()

    def _new(self) -> None:
        self.figure = Figure(figsize=(WIDTH, HEIGHT))
        self.axes = self.figure.add_axes((0, 0, 1, 1))
        self.axes.set_xlim(0, WIDTH)
        self.axes.set_ylim(0, HEIGHT)
        self.axes.axis("off")
        self.figures.append(self.figure)
        self.axes.add_patch(Rectangle((0, HEIGHT - 0.95), WIDTH, 0.95, color=NAVY, lw=0))
        for x, height, colour in [(LEFT, 0.13, "#7ba3f5"), (LEFT + 0.09, 0.22, "#3b76ee"), (LEFT + 0.18, 0.31, "#ffffff")]:
            self.axes.add_patch(Rectangle((x, HEIGHT - 0.66), 0.062, height, color=colour, lw=0))
        self._text(LEFT + 0.38, HEIGHT - 0.52, "FinSight", 16, "#ffffff", bold=True)
        self._text(RIGHT, HEIGHT - 0.52, self.title, 11, "#c9d8fb", align="right")
        self.y = TOP

    def _text(self, x, y, text, size=10, colour=INK, bold=False, align="left"):
        # parse_math=False: "$" is money here, not a formula.
        self.axes.text(x, y, str(text), fontsize=size, color=colour, fontweight="bold" if bold else "normal", ha=align, va="center", parse_math=False)

    def need(self, height: float) -> None:
        if self.y - height < BOTTOM:
            self._new()

    def heading(self, text: str) -> None:
        self.need(0.9)
        self.y -= 0.12
        self._text(LEFT, self.y, text, 12.5, NAVY, bold=True)
        self.axes.plot([LEFT, RIGHT], [self.y - 0.17, self.y - 0.17], color=LINE, lw=1)
        self.y -= 0.42

    def paragraph(self, text: str, colour: str = INK, size: float = 10) -> None:
        for line in textwrap.wrap(str(text), width=int(92 * 10 / size)) or [""]:
            self.need(0.22)
            self._text(LEFT, self.y, line, size, colour)
            self.y -= 0.21
        self.y -= 0.06

    def hero(self, label: str, value: str, note: str, colour: str) -> None:
        self.need(1.5)
        self.axes.add_patch(FancyBboxPatch((LEFT, self.y - 1.18), RIGHT - LEFT, 1.26, boxstyle="round,pad=0,rounding_size=0.08", color=PANEL, lw=0))
        self.axes.add_patch(Rectangle((LEFT, self.y - 1.18), 0.07, 1.26, color=colour, lw=0))
        self._text(LEFT + 0.3, self.y - 0.14, label, 10, MUTED)
        self._text(LEFT + 0.3, self.y - 0.55, value, 26, colour, bold=True)
        self._text(LEFT + 0.3, self.y - 0.97, note, 9.5, INK)
        self.y -= 1.5

    def bar(self, label: str, share: float, text: str, colour: str) -> None:
        self.need(0.3)
        self._text(LEFT, self.y, label, 9.5)
        self.axes.add_patch(Rectangle((LEFT + 2.5, self.y - 0.05), 2.9, 0.1, color=LINE, lw=0))
        self.axes.add_patch(Rectangle((LEFT + 2.5, self.y - 0.05), 2.9 * max(0.0, min(1.0, share)), 0.1, color=colour, lw=0))
        self._text(RIGHT, self.y, text, 9.5, MUTED, align="right")
        self.y -= 0.29

    def table(self, headers: list[str], rows: list[list], widths: list[float], numeric: tuple[int, ...] = ()) -> None:
        total = RIGHT - LEFT
        starts = [LEFT]
        for width in widths[:-1]:
            starts.append(starts[-1] + total * width)

        def draw(cells, bold=False, colour=INK, shade=False):
            wrapped = [textwrap.wrap(str(c), width=max(6, int(total * widths[i] * 13.5))) or [""] for i, c in enumerate(cells)]
            height = 0.17 * max(len(w) for w in wrapped) + 0.13
            if self.y - height < BOTTOM:
                self._new()
                draw(headers, True, MUTED, True)
            if shade:
                self.axes.add_patch(Rectangle((LEFT, self.y - height + 0.11), total, height, color=PANEL, lw=0))
            for i, lines in enumerate(wrapped):
                x = starts[i] + total * widths[i] - 0.08 if i in numeric else starts[i] + 0.08
                for n, line in enumerate(lines):
                    self._text(x, self.y - 0.17 * n, line, 9, colour, bold=bold, align="right" if i in numeric else "left")
            self.y -= height
            self.axes.plot([LEFT, RIGHT], [self.y + 0.11, self.y + 0.11], color=LINE, lw=0.6)

        self.need(0.8)
        draw(headers, True, MUTED, True)
        for row in rows:
            draw(row)
        self.y -= 0.15

    def finish(self) -> bytes:
        count = len(self.figures)
        for number, figure in enumerate(self.figures, start=1):
            axes = figure.axes[0]
            axes.plot([LEFT, RIGHT], [0.68, 0.68], color=LINE, lw=0.8)
            axes.text(LEFT, 0.45, f"{self.subtitle} · Educational guidance, not financial advice.", fontsize=8, color=MUTED, va="center", parse_math=False)
            axes.text(RIGHT, 0.45, f"Page {number} of {count}", fontsize=8, color=MUTED, va="center", ha="right")
        buffer = BytesIO()
        with PdfPages(buffer, metadata={"Title": f"FinSight {self.title}", "Creator": "FinSight"}) as pdf:
            for figure in self.figures:
                pdf.savefig(figure)
        return buffer.getvalue()


def _money(value) -> str:
    return "-" if value is None else format_currency(float(value))


# ---------------------------------------------------------------- one section per kind of result

def _risk(page: Page, payload: dict) -> None:
    result, inputs = payload["result"], payload["inputs"]
    probability = result["probability"]
    colour = BAD if result["flagged"] else WARN if probability >= result["base_rate"] * 0.75 else GOOD
    page.hero(
        "Estimated chance of a missed card repayment next month",
        f"{probability:.0%}  {result['band']} risk",
        f"Average card holder: {result['base_rate']:.0%}. Warning line: {result['threshold']:.0%}.",
        colour,
    )
    page.heading("What moved the score")
    largest = max([abs(r["effect"]) for r in result["reasons"]] + [0.01])
    for reason in result["reasons"]:
        effect = reason["effect"]
        label = "no change" if abs(effect) < 0.005 else f"{'raises' if effect > 0 else 'lowers'} {abs(effect) * 100:.0f} points"
        page.bar(reason["factor"], abs(effect) / largest, label, BAD if effect > 0 else GOOD)
    page.heading("History used")
    page.paragraph(f"Credit limit {inputs['credit_limit']:,.0f} · Age {inputs['age']} · Education: {inputs['education']}", MUTED)
    page.table(
        ["Month", "Bill", "Paid", "Status"],
        [[m["month"], f"{m['bill']:,.2f}", f"{m['paid']:,.2f}", m["status"]] for m in inputs["history"]],
        [0.22, 0.24, 0.24, 0.30],
        numeric=(1, 2),
    )
    page.heading("About this estimate")
    page.paragraph(
        f"Model: {result['model']}, calibrated; test ROC-AUC {result['test_roc_auc']:.3f} (0.5 is guessing, 1.0 is perfect). "
        "Learned from 30,000 card holders in Taiwan (2005). Sex and marital status are never used. It describes people like those in the data and says nothing certain about one person.",
        MUTED,
        9,
    )


def _purchase(page: Page, payload: dict) -> None:
    verdict = payload["prediction"]["verdict"]
    colour = {"Strong Yes": GOOD, "Cautious Yes": WARN, "Better Wait": WARN, "No": BAD}.get(verdict, BLUE)
    page.hero(f"{payload['item_name']} · {_money(payload['price'])}", verdict, f"Available balance entered: {_money(payload['balance'])}", colour)
    page.heading("Checks")
    page.table(
        ["Result", "Check", "Detail"],
        [[{"pass": "Pass", "warn": "Watch", "fail": "Fail"}.get(c["status"], "Not set"), c["check"], c["detail"]] for c in payload["checks"]],
        [0.12, 0.27, 0.61],
    )
    impact, goal = payload.get("goal_impact"), payload.get("goal")
    if impact and goal:
        page.heading("Goal impact")
        extra = "saving pace not set" if impact["extra_months"] is None else f"{impact['extra_months']} extra month(s)"
        page.paragraph(f"{goal['goal_name']}: {extra}; {_money(impact['extra_monthly_savings'])} more per month would offset the purchase.")
    if payload.get("alternative"):
        page.heading("Alternative")
        page.paragraph(payload["alternative"])


def _budget(page: Page, payload: dict) -> None:
    result = payload["result"]
    feasible = result["feasible"]
    page.hero("Monthly income", _money(payload["monthly_income"]), "A plan fits these limits." if feasible else "No plan fits these inputs.", GOOD if feasible else BAD)
    if not feasible:
        page.paragraph(result.get("explanation", ""))
        return
    page.heading("Suggested monthly allocation")
    page.table(
        ["Category", "Requested", "Allocated"],
        [[key.replace("_", " ").title(), _money(payload["targets"].get(key, 0)), _money(amount)] for key, amount in result["allocations"].items()],
        [0.5, 0.25, 0.25],
        numeric=(1, 2),
    )
    page.paragraph(f"Total allocated {_money(result['total_allocation'])}; unallocated {_money(result['remaining_amount'])}; optional spending limit {_money(result['discretionary_cap'])}.")


def _goal(page: Page, payload: dict) -> None:
    result = payload["result"]
    if not result["feasible"]:
        page.hero(result["goal_name"], "No route yet", f"Target {_money(result['target_amount'])}", BAD)
        page.paragraph(result.get("explanation", ""))
        return
    page.hero(result["goal_name"], f"{result['path_length']} months", f"Target {_money(result['target_amount'])}", GOOD)
    page.heading("Monthly plan")
    page.table(
        ["Month", "Saving", "Cumulative", "Remaining"],
        [[str(s.get("month", ""))[:7], _money(s.get("monthly_saving")), _money(s.get("savings")), _money(s.get("remaining_target"))] for s in result["selected_path"]],
        [0.28, 0.24, 0.24, 0.24],
        numeric=(1, 2, 3),
    )


def _rules(page: Page, payload: dict) -> None:
    rules = payload["rules"]
    triggered = sum(1 for r in rules if r["result"] == "Triggered")
    page.hero("Financial rules review", f"{triggered} of {len(rules)} triggered", "Each rule and what it suggests is listed below.", WARN if triggered else GOOD)
    page.table(
        ["Rule", "Result", "Priority", "Recommendation"],
        [[r["rule_id"], r["result"], r["priority"], r["recommendation"]] for r in rules],
        [0.09, 0.16, 0.12, 0.63],
    )


KINDS = {
    "risk_score": ("Risk Score", _risk),
    "purchase_advisor": ("Purchase Check", _purchase),
    "budget_optimizer": ("Budget Plan", _budget),
    "goal_planner": ("Goal Plan", _goal),
    "rule_advisor": ("Financial Rules", _rules),
}


def _prepared_for(name: str, created_at: str | None) -> str:
    stamp = (created_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))[:16]
    return f"Prepared for {name} · {stamp} UTC"


def result_report(module: str, payload: dict, name: str, created_at: str | None) -> bytes:
    """One saved result as a PDF. Raises KeyError for a result saved in an older shape."""
    title, draw = KINDS[module]
    with _DRAW_LOCK:
        page = Page(f"{title} report", _prepared_for(name, created_at))
        draw(page, payload)
        return page.finish()


def summary_report(name: str, summary: dict | None, runs: list[dict]) -> bytes:
    """The month's figures followed by the newest result of each tool."""
    with _DRAW_LOCK:
        page = Page("Financial report", _prepared_for(name, None))
        if summary:
            page.hero(
                f"Latest month: {date.fromisoformat(str(summary['month'])[:10]).strftime('%B %Y')}",
                f"{_money(summary['remaining_balance'])} left over",
                f"Income {_money(summary['income'])} · Spending {_money(summary['expenses'])}",
                GOOD if summary["remaining_balance"] >= 0 else BAD,
            )
        else:
            page.paragraph("No dated transactions yet.", MUTED)
        for run in runs:
            title, draw = KINDS[run["module"]]
            page.need(2.4)
            page.heading(title)
            try:
                draw(page, run["payload"])
            except (KeyError, TypeError, ValueError):
                page.paragraph("Saved by an earlier version; run the tool again to include it.", MUTED)
        if not runs:
            page.paragraph("Run a risk score, purchase check, budget, goal plan or rule review to add it here.", MUTED)
        return page.finish()
