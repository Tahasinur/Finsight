// Response shapes returned by the FastAPI backend (api/routers/*).

export type Role = "user" | "admin";
export type Period = "Month" | "30days" | "Year";

export interface User {
  user_id: string;
  email: string;
  display_name: string;
  role: Role;
  has_avatar: boolean;
  created_at: string | null;
}

export interface Transaction {
  transaction_id: string;
  date: string | null;
  type: "income" | "expense" | null;
  category: string | null;
  amount: number | null;
  description: string | null;
}

export interface Categories {
  income: string[];
  expense: string[];
}

export interface Overview {
  period: Period;
  /** Set when the saved default period was empty and the API picked a shorter one that has rows. */
  fallback_from: Period | null;
  today: string;
  start: string;
  end: string;
  ledger_rows: number;
  latest_transaction: string | null;
  period_rows: number;
  previous_rows: number;
  previous_start: string;
  previous_end: string;
  weekday: { day: string; count: number; spending: number }[];
  trend: { month: string; income: number; spending: number; savings_rate: number | null }[];
  balance: number;
  initial_balance: number;
  income: number;
  expenses: number;
  net_flow: number;
  savings_rate: number | null;
  previous: { income: number; expenses: number; net_flow: number; savings_rate: number | null };
  cash_flow: { kind: "cumulative" | "monthly"; points: { label: string; income: number; spending: number }[] };
  spending: { category: string; amount: number }[];
  recent: Transaction[];
  goals: { goal_id: string; goal_name: string; target_amount: number; current_savings: number; deadline_date: string }[];
  insight: { title: string; text: string } | null;
}

export interface Table {
  total: number;
  columns: string[];
  rows: Record<string, unknown>[];
}

export interface Goal {
  goal_id: string;
  goal_name: string;
  target_amount: number;
  current_savings: number;
  monthly_saving_limit: number;
  deadline_date: string;
}

export interface RuleRow {
  rule_id: string;
  condition: string;
  current_value: number | null;
  threshold: number | null;
  result: string;
  recommendation: string;
  priority: string;
  details: string;
}

export interface Thresholds {
  savings_low: number;
  savings_healthy: number;
  discretionary: number;
  burn_rate_income: number;
  debt_income: number;
}

export interface ModelPrediction {
  predicted_class: string;
  probabilities: Record<string, number>;
}

export interface PurchaseCheck {
  check: string;
  status: "pass" | "warn" | "fail" | "unknown";
  detail: string;
}

export interface PurchaseRun {
  item_name: string;
  price: number;
  balance: number;
  category?: string;
  prediction: { verdict: string };
  checks: PurchaseCheck[];
  consumer_type: string;
  risk: { probability: number; band: string; flagged: boolean } | null;
  goal: Goal | null;
  goal_impact: {
    extra_months: number | null;
    extra_monthly_savings: number;
    months_to_deadline: number;
  } | null;
  alternative: string | null;
  reasons?: string[];
  stale?: boolean;
}

export interface RiskResult {
  probability: number;
  band: string;
  flagged: boolean;
  threshold: number;
  base_rate: number;
  model: string;
  test_roc_auc: number;
  reasons: { factor: string; effect: number }[];
  features?: Record<string, number>;
}

export interface BudgetResult {
  feasible: boolean;
  status: string;
  allocations: Record<string, number>;
  total_allocation: number;
  remaining_amount: number;
  discretionary_cap: number;
  constraints: Record<string, boolean>;
  statistics: { nodes_explored: number; feasible_solutions: number; forward_check_prunes: number; backtracks: number };
  explanation: string;
}

export interface BudgetRun {
  monthly_income: number;
  targets: Record<string, number>;
  result: BudgetResult;
  stale: boolean;
}

export interface GoalPathStep {
  month: string;
  monthly_saving: number;
  savings: number;
  remaining_target: number;
  disruption_penalty: number;
  g?: number;
  h?: number;
  f?: number;
}

export interface GoalResult {
  feasible: boolean;
  status: string;
  goal_name: string;
  target_amount: number;
  selected_path: GoalPathStep[];
  explored_states: Record<string, unknown>[];
  initial_state: Record<string, unknown>;
  nodes_explored: number;
  path_length: number;
  final_cost: number | null;
  goal_month: string | null;
  explanation: string;
}

export interface GoalRun {
  goal_name: string;
  deadline: string;
  reaches_after_deadline?: boolean;
  saved_goal_id: string | null;
  result: GoalResult;
  stale: boolean;
}

export interface RulesRun {
  rules: RuleRow[];
  stale: boolean;
}
