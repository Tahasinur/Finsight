# Datasets

FinSight AI trains and evaluates its models on five public datasets. Each one has
a single job; they describe different people, so they are **never merged** into
one table. Raw files live in `data/raw/` and derived files in `data/processed/`.
Both folders are git-ignored; the loaders download files on first use and check
each one against a recorded SHA-256 checksum.

| Dataset | Real or synthetic | Licence | Job | Loader |
|---|---|---|---|---|
| UCI Default of Credit Card Clients | Real (Taiwan, 2005) | CC BY 4.0 | Risk Score (main supervised model) | `ml/data.py` |
| PKDD'99 Financial ("Berka") | Real (Czech bank, 1993–1998) | Not stated; public research data | Spending Profile clusters; ledger-based loan risk | `ml/berka_data.py` |
| MoneyData | Real (one UK customer, 2015–2022) | CC BY 4.0 | Real-world test set for Smart Categorization | `ml/text_data.py` |
| US Bank Transaction Categories v2 | Synthetic | MIT | Training set for Smart Categorization | `ml/text_data.py` |
| PersonaLedger (identity-theft, 3 months) | Synthetic | CC BY 4.0 | Scoring the Unusual Transaction Flag | `ml/anomaly_data.py` |

## 1. UCI Default of Credit Card Clients

- 30,000 card holders; 23 features (credit limit, age, education, 6 months of
  repayment status, bill amounts and payments); target: default next month (22.1%).
- Sex and marital status are dropped before modelling (fairness).
- Source: https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients
- Cite: Yeh, I. (2009). *Default of Credit Card Clients* [Dataset]. UCI Machine
  Learning Repository. https://doi.org/10.24432/C55S3H
- Get it: `python -m ml.data`

## 2. PKDD'99 Financial ("Berka")

- About 4,500 accounts, 1 million transactions, 682 loans with outcomes
  (A/C = paid or paying on time; B/D = unpaid or in debt; 76 bad).
- Transactions carry a direction, an operation (card, cash, transfer) and a
  purpose (household, insurance, loan payment, pension…); Czech codes are
  translated by the loader.
- **Leakage rule:** loan features use only transactions dated before the loan.
  Using later rows makes the task trivially easy (accounts that went negative
  after the loan are, by definition, the bad loans) and the result meaningless.
- Source: https://relational.fel.cvut.cz/dataset/Financial
- Cite: Berka, P. (2000). Guide to the Financial Data Set. *PKDD 2000 Discovery
  Challenge*, Lyon, 87–92.
- No licence is stated. The data was released publicly for a research challenge
  and is used here for research and teaching only, with citation.

**Getting it (one-time, on your own computer).** The repository serves the data
only from a MariaDB server on port 3306, which cloud sandboxes usually cannot
reach. Either:

```bash
pip install pandas sqlalchemy pymysql
```

```bash
python scripts/export_berka.py
```

or use MySQL Workbench with the guest login shown on the dataset page and export
each table of the `financial` database (`account, client, disp, trans, loan,
order, card, district`) as CSV into `data/raw/berka/<table>.csv`. The loader also
accepts the original 1999 `.asc` files.

## 3. MoneyData (real transaction descriptions)

- 6,567 transactions from one anonymised UK retail bank customer, July 2015 to
  July 2022: date, bank transaction type, description, debit/credit, balance and
  a hand-assigned category.
- 3,797 rows (58%) carry a category with an equivalent in FinSight's label set;
  the rest (savings, cash, transfers, payments to people) are left out of scoring.
- Excel stored dates with day ≤ 12 as real dates with day and month swapped; the
  loader swaps them back and checks the result runs in transaction order.
- Source: https://data.mendeley.com/datasets/dnxtg6n4rv (CC BY 4.0)
- Cite: Firat, E. E., Vytla, D., Vasudeva, N., Jiang, Z., & Laramee, R. S. (2023).
  MoneyVis: Open Bank Transaction Data for Visualization and Beyond. *EuroVis
  Short Papers*. https://doi.org/10.2312/evs.20231052
- Get it: `python -m ml.text_data`

## 4. US Bank Transaction Categories v2 (synthetic descriptions)

- 68,000 descriptions in real US bank-statement formats with real merchant names,
  17 categories; the transactions themselves are generated.
- Mapped onto FinSight's 10 categories; "Transfer" rows are dropped (64,000 kept).
- Train/test split is grouped by merchant so no merchant appears on both sides.
  A random split scores ~99.9% accuracy purely by memorising merchant names; a
  merchant-grouped split scores ~93.5%; the real MoneyData set ~64.5%.
- Source: https://huggingface.co/datasets/DoDataThings/us-bank-transaction-categories-v2 (MIT)
- Get it: `python -m ml.text_data`

## 5. PersonaLedger identity-theft benchmark (synthetic)

- About 34,500 simulated card holders, three months each (~160 purchases), with
  one day of another simulated user's purchases mixed in and labelled (~1.1% of rows).
- Used only to measure the unsupervised anomaly flag; card repayments are removed.
- Source: https://huggingface.co/datasets/capitalone/PersonaLedger (CC BY 4.0)
- Cite: Yuan, D., et al. (2026). PersonaLedger: Generating Realistic Financial
  Transactions with Persona Conditioned LLMs and Rule Grounded Feedback.
  arXiv:2601.03149.
- Get it: `python -m ml.anomaly_data`

## Limits to keep in mind

- The real datasets are old (1990s, 2005) or narrow (one person). They show how
  the methods behave on real records, not how today's users behave.
- Results on synthetic data describe simulated behaviour and are reported
  separately from results on real data.
