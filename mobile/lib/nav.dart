// Drawer layout, same pages, slugs and sections as the web sidebar (frontend/src/nav.ts).

import 'package:material_ui/material_ui.dart';

import 'pages/admin_console.dart';
import 'pages/budget_helper.dart';
import 'pages/clean_my_data.dart';
import 'pages/finsight_ai.dart';
import 'pages/goals.dart';
import 'pages/model_evaluation.dart';
import 'pages/money_rules.dart';
import 'pages/overview.dart';
import 'pages/profile.dart';
import 'pages/risk_score.dart';
import 'pages/settings.dart';
import 'pages/should_i_buy.dart';
import 'pages/smart_categorization.dart';
import 'pages/spending_profile.dart';
import 'pages/transactions.dart';
import 'pages/unusual_transactions.dart';

class NavPage {
  const NavPage(this.slug, this.label, this.icon, this.section, this.builder, {this.adminOnly = false});

  final String slug;
  final String label;
  final IconData icon;
  final String section;
  final WidgetBuilder builder;
  final bool adminOnly;
}

final navPages = <NavPage>[
  NavPage('overview', 'Overview', Icons.home_outlined, 'Workspace', (_) => const OverviewPage()),
  NavPage('transactions', 'Transactions', Icons.receipt_long_outlined, 'Workspace', (_) => const TransactionsPage()),
  NavPage('data', 'Clean My Data', Icons.cleaning_services_outlined, 'Workspace', (_) => const CleanMyDataPage()),
  NavPage('spending', 'Spending Profile', Icons.pie_chart_outline, 'Insights', (_) => const SpendingProfilePage()),
  NavPage('risk', 'Risk Score', Icons.speed_outlined, 'Insights', (_) => const RiskScorePage()),
  NavPage('unusual', 'Unusual Transactions', Icons.warning_amber_outlined, 'Insights', (_) => const UnusualTransactionsPage()),
  NavPage('categorize', 'Smart Categorization', Icons.sell_outlined, 'Insights', (_) => const SmartCategorizationPage()),
  NavPage('buy', 'Should I Buy This?', Icons.shopping_cart_outlined, 'Plan & decide', (_) => const ShouldIBuyPage()),
  NavPage('budget', 'Budget Helper', Icons.account_balance_wallet_outlined, 'Plan & decide', (_) => const BudgetHelperPage()),
  NavPage('rules', 'Money Rules', Icons.rule_outlined, 'Plan & decide', (_) => const MoneyRulesPage()),
  NavPage('goals', 'Goals', Icons.flag_outlined, 'Plan & decide', (_) => const GoalsPage()),
  NavPage('ai', 'FinSight AI', Icons.auto_awesome_outlined, 'FinSight AI', (_) => const FinSightAiPage()),
  NavPage('settings', 'Settings', Icons.settings_outlined, 'Account', (_) => const SettingsPage()),
  NavPage('profile', 'Profile', Icons.person_outline, 'Account', (_) => const ProfilePage()),
  NavPage('admin', 'Admin Console', Icons.admin_panel_settings_outlined, 'Admin', (_) => const AdminConsolePage(), adminOnly: true),
  NavPage('model-evaluation', 'Model Evaluation', Icons.analytics_outlined, 'Admin', (_) => const ModelEvaluationPage(), adminOnly: true),
];

NavPage pageBySlug(String slug) => navPages.firstWhere((page) => page.slug == slug, orElse: () => navPages.first);

/// Pages grouped by section, hiding admin pages from non-admins.
List<(String, List<NavPage>)> navSections({required bool isAdmin}) {
  final grouped = <(String, List<NavPage>)>[];
  for (final page in navPages) {
    if (page.adminOnly && !isAdmin) continue;
    if (grouped.isNotEmpty && grouped.last.$1 == page.section) {
      grouped.last.$2.add(page);
    } else {
      grouped.add((page.section, [page]));
    }
  }
  return grouped;
}
