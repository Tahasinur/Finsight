// Typed shapes for the records shared across screens (users and ledger rows).
// Page-specific responses are read with the helpers in json.dart instead.

import 'json.dart';

class User {
  User({
    required this.userId,
    required this.email,
    required this.displayName,
    required this.role,
    this.hasAvatar = false,
    this.createdAt,
  });

  factory User.fromJson(Map<String, dynamic> json) => User(
        userId: json['user_id'] as String,
        email: json['email'] as String,
        displayName: (json['display_name'] as String?) ?? '',
        role: (json['role'] as String?) ?? 'user',
        hasAvatar: json['has_avatar'] == true,
        createdAt: json['created_at'] as String?,
      );

  final String userId;
  final String email;
  final String displayName;
  final String role;
  final bool hasAvatar;
  final String? createdAt;

  bool get isAdmin => role == 'admin';
}

class Transaction {
  Transaction({
    required this.id,
    required this.date,
    required this.type,
    required this.category,
    required this.amount,
    required this.description,
  });

  factory Transaction.fromJson(Map<String, dynamic> json) => Transaction(
        id: '${json['transaction_id']}',
        date: json['date'] == null ? null : DateTime.tryParse('${json['date']}'),
        type: json['type'] as String?,
        category: json['category'] as String?,
        amount: numOrNull(json['amount']),
        description: json['description'] as String?,
      );

  final String id;
  final DateTime? date;
  final String? type;
  final String? category;
  final double? amount;
  final String? description;

  bool get isIncome => type == 'income';
}

class NewTransaction {
  NewTransaction({
    required this.date,
    required this.type,
    required this.category,
    required this.amount,
    required this.description,
  });

  final DateTime date;
  final String type;
  final String category;
  final double amount;
  final String description;

  Map<String, dynamic> toJson() => {
        'date': isoDate(date),
        'type': type,
        'category': category,
        'amount': amount,
        'description': description,
      };
}

class Ledger {
  Ledger({required this.transactions, required this.incomeCategories, required this.expenseCategories});

  factory Ledger.fromJson(Map<String, dynamic> json) {
    final categories = asMap(json['categories']);
    return Ledger(
      transactions: asMaps(json['transactions']).map(Transaction.fromJson).toList(),
      incomeCategories: asStrings(categories['income']),
      expenseCategories: asStrings(categories['expense']),
    );
  }

  final List<Transaction> transactions;
  final List<String> incomeCategories;
  final List<String> expenseCategories;
}
