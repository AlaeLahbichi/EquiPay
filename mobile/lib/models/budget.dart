import 'package:flutter/material.dart';

import '../l10n/i18n.dart';

enum BudgetKind { income, expense }

/// Catégorie du budget : une des catégories de l'app (Logement, Courses…) ou une catégorie créée
/// par l'utilisateur. Les catégories de l'app peuvent être renommées ou masquées ; celles de
/// l'utilisateur peuvent aussi être supprimées. Les personnalisations sont dans [BudgetCategories].
class BudgetCategory {
  const BudgetCategory._(this.name, this._label, this.icon, this.color, {this.income = false})
    : custom = false,
      iconKey = null;

  /// Catégorie créée par l'utilisateur (clé « c_… »).
  BudgetCategory.custom({
    required this.name,
    required String label,
    required String this.iconKey,
    required this.color,
    required this.income,
  }) : _label = label, // ignore: prefer_initializing_formals (paramètre nommé public, champ privé)
       icon = budgetIcons[iconKey] ?? Icons.label_rounded,
       custom = true;

  /// Clé enregistrée dans la base (logement, courses… ou c_…).
  final String name;
  final String _label;
  final IconData icon;
  final Color color;
  final bool income;
  final bool custom;
  final String? iconKey;

  static const logement = BudgetCategory._('logement', 'Logement', Icons.home_rounded, Color(0xFF0D9488));
  static const courses = BudgetCategory._('courses', 'Courses', Icons.shopping_cart_rounded, Color(0xFF16A34A));
  static const transport = BudgetCategory._('transport', 'Transport', Icons.directions_car_rounded, Color(0xFF2563EB));
  static const factures = BudgetCategory._('factures', 'Factures', Icons.receipt_long_rounded, Color(0xFF0891B2));
  static const abonnements = BudgetCategory._(
    'abonnements',
    'Abonnements',
    Icons.subscriptions_rounded,
    Color(0xFF7C3AED),
  );
  static const sante = BudgetCategory._('sante', 'Santé', Icons.local_hospital_rounded, Color(0xFFDC2626));
  static const restaurants = BudgetCategory._('restaurants', 'Restaurants', Icons.restaurant_rounded, Color(0xFFEA580C));
  static const loisirs = BudgetCategory._('loisirs', 'Loisirs', Icons.sports_esports_rounded, Color(0xFFDB2777));
  static const shopping = BudgetCategory._('shopping', 'Shopping', Icons.shopping_bag_rounded, Color(0xFFC026D3));
  static const education = BudgetCategory._('education', 'Éducation', Icons.school_rounded, Color(0xFF4F46E5));
  static const famille = BudgetCategory._('famille', 'Famille', Icons.family_restroom_rounded, Color(0xFFCA8A04));
  static const credit = BudgetCategory._('credit', 'Crédit', Icons.credit_card_rounded, Color(0xFF475569));
  static const epargne = BudgetCategory._('epargne', 'Épargne', Icons.savings_rounded, Color(0xFF059669));
  static const autre = BudgetCategory._('autre', 'Autre', Icons.more_horiz_rounded, Color(0xFF64748B));
  // Revenus
  static const salaire = BudgetCategory._('salaire', 'Salaire', Icons.payments_rounded, Color(0xFF059669), income: true);
  static const prime = BudgetCategory._('prime', 'Prime', Icons.emoji_events_rounded, Color(0xFFCA8A04), income: true);
  static const freelance = BudgetCategory._(
    'freelance',
    'Freelance',
    Icons.laptop_mac_rounded,
    Color(0xFF2563EB),
    income: true,
  );
  static const loyerPercu = BudgetCategory._(
    'loyerPercu',
    'Loyer perçu',
    Icons.apartment_rounded,
    Color(0xFF0D9488),
    income: true,
  );
  static const aide = BudgetCategory._('aide', 'Aides', Icons.volunteer_activism_rounded, Color(0xFFDB2777), income: true);
  static const autreRevenu = BudgetCategory._(
    'autreRevenu',
    'Autre revenu',
    Icons.add_card_rounded,
    Color(0xFF64748B),
    income: true,
  );

  /// Catégories de l'app (dépenses puis revenus).
  static const values = <BudgetCategory>[
    logement, courses, transport, factures, abonnements, sante, restaurants, loisirs, shopping, //
    education, famille, credit, epargne, autre, salaire, prime, freelance, loyerPercu, aide, autreRevenu,
  ];

  BudgetKind get kind => income ? BudgetKind.income : BudgetKind.expense;

  /// Nom affiché : celui choisi par l'utilisateur, sinon le nom traduit de l'app.
  String get label => custom ? _label : (BudgetCategories.renamed[name] ?? _label.tr);

  /// Nom d'origine (catégories de l'app), pour proposer de le rétablir.
  String get defaultLabel => custom ? _label : _label.tr;

  /// « Autre » et « Autre revenu » restent toujours : elles reçoivent les mouvements des catégories supprimées.
  bool get removable => name != autre.name && name != autreRevenu.name;

  bool get hidden => !custom && BudgetCategories.hidden.contains(name);

  /// Catégorie qui reprend les mouvements de celle-ci si elle est supprimée.
  BudgetCategory get fallback => income ? autreRevenu : autre;

  /// Catégories proposées pour ce type : celles de l'app non masquées, puis celles de l'utilisateur.
  static List<BudgetCategory> of(BudgetKind kind) => [
    ...values.where((c) => c.kind == kind && !c.hidden),
    ...BudgetCategories.custom.where((c) => c.kind == kind),
  ];

  static BudgetCategory fromName(String? name) =>
      values.where((c) => c.name == name).firstOrNull ??
      BudgetCategories.custom.where((c) => c.name == name).firstOrNull ??
      BudgetCategory.autre;

  @override
  bool operator ==(Object other) => other is BudgetCategory && other.name == name;

  @override
  int get hashCode => name.hashCode;

  @override
  String toString() => 'BudgetCategory($name)';
}

/// Icônes proposées pour une catégorie créée (clé enregistrée dans la base → icône).
const budgetIcons = <String, IconData>{
  'label': Icons.label_rounded,
  'pets': Icons.pets_rounded,
  'child': Icons.child_care_rounded,
  'sport': Icons.fitness_center_rounded,
  'beauty': Icons.spa_rounded,
  'clothes': Icons.checkroom_rounded,
  'gift': Icons.card_giftcard_rounded,
  'travel': Icons.flight_rounded,
  'coffee': Icons.local_cafe_rounded,
  'fuel': Icons.local_gas_station_rounded,
  'phone': Icons.phone_iphone_rounded,
  'internet': Icons.wifi_rounded,
  'electricity': Icons.bolt_rounded,
  'water': Icons.water_drop_rounded,
  'repair': Icons.build_rounded,
  'car': Icons.directions_car_rounded,
  'bus': Icons.directions_bus_rounded,
  'books': Icons.menu_book_rounded,
  'music': Icons.music_note_rounded,
  'games': Icons.sports_esports_rounded,
  'health': Icons.medical_services_rounded,
  'charity': Icons.volunteer_activism_rounded,
  'tax': Icons.account_balance_rounded,
  'work': Icons.work_rounded,
  'invest': Icons.trending_up_rounded,
  'cash': Icons.payments_rounded,
  'home': Icons.home_rounded,
  'food': Icons.fastfood_rounded,
};

/// Couleurs proposées pour une catégorie créée (palette de l'app).
const budgetColors = <Color>[
  Color(0xFF0D9488), Color(0xFF16A34A), Color(0xFF2563EB), Color(0xFF0891B2), Color(0xFF7C3AED), //
  Color(0xFFDC2626), Color(0xFFEA580C), Color(0xFFDB2777), Color(0xFFC026D3), Color(0xFF4F46E5),
  Color(0xFFCA8A04), Color(0xFF475569),
];

String colorHex(Color c) => (c.toARGB32() & 0xFFFFFF).toRadixString(16).padLeft(6, '0').toUpperCase();

/// Personnalisation d'une catégorie enregistrée dans la base (table budget_categories).
class BudgetCategoryRow {
  const BudgetCategoryRow({
    required this.key,
    required this.kind,
    this.name,
    this.icon,
    this.color,
    this.hidden = false,
  });

  /// Clé de la catégorie (de l'app : logement… ; créée : c_…).
  final String key;
  final BudgetKind kind;

  /// Nom choisi (null : nom de l'app).
  final String? name;
  final String? icon;

  /// Couleur RRGGBB.
  final String? color;
  final bool hidden;

  bool get custom => key.startsWith('c_');

  factory BudgetCategoryRow.fromRow(Map<String, dynamic> r) => BudgetCategoryRow(
    key: r['key'] as String,
    kind: BudgetKind.values.byName(r['kind'] as String),
    name: r['name'] as String?,
    icon: r['icon'] as String?,
    color: r['color'] as String?,
    hidden: r['hidden'] as bool? ?? false,
  );

  Map<String, Object?> toRow() => {
    'key': key,
    'kind': kind.name,
    'name': (name ?? '').trim().isEmpty ? null : name!.trim(),
    'icon': icon,
    'color': color,
    'hidden': hidden,
  };

  /// Nouvelle clé pour une catégorie créée.
  static String newKey() => 'c_${DateTime.now().microsecondsSinceEpoch.toRadixString(36)}';
}

/// Catégories personnalisées de l'utilisateur connecté (rechargées avec le budget).
class BudgetCategories {
  BudgetCategories._();

  static List<BudgetCategory> custom = const [];
  static Set<String> hidden = const {};
  static Map<String, String> renamed = const {};

  static void apply(List<BudgetCategoryRow> rows) {
    custom = [
      for (final r in rows)
        if (r.custom && !r.hidden)
          BudgetCategory.custom(
            name: r.key,
            label: r.name ?? r.key,
            iconKey: r.icon ?? 'label',
            color: Color(0xFF000000 | (int.tryParse(r.color ?? '', radix: 16) ?? 0x64748B)),
            income: r.kind == BudgetKind.income,
          ),
    ];
    hidden = {
      for (final r in rows)
        if (!r.custom && r.hidden) r.key,
    };
    renamed = {
      for (final r in rows)
        if (!r.custom && (r.name ?? '').trim().isNotEmpty) r.key: r.name!.trim(),
    };
  }
}

/// Réglages du budget de l'utilisateur.
class BudgetSettings {
  const BudgetSettings({required this.currency, required this.payday, this.reminders = true});

  final String currency;

  /// Jour de paie (1 à 31 ; adapté aux mois plus courts).
  final int payday;

  /// Rappels des charges à payer et du jour de paie.
  final bool reminders;

  factory BudgetSettings.fromRow(Map<String, dynamic> r) => BudgetSettings(
    currency: (r['currency'] as String).trim(),
    payday: (r['payday'] as num).toInt(),
    reminders: r['reminders'] as bool? ?? true,
  );

  Map<String, Object?> toRow() => {'currency': currency, 'payday': payday, 'reminders': reminders};
}

/// Revenu ou charge qui revient chaque mois (salaire, loyer, abonnement…).
class BudgetRecurring {
  const BudgetRecurring({
    required this.id,
    required this.kind,
    required this.name,
    required this.amount,
    required this.category,
    required this.day,
    this.active = true,
  });

  final String id;
  final BudgetKind kind;
  final String name;
  final double amount;
  final BudgetCategory category;

  /// Jour du mois (paie, prélèvement…).
  final int day;
  final bool active;

  /// Date dans le mois donné (le 31 devient le 30 ou le 28 selon le mois).
  DateTime dateIn(DateTime month) {
    final last = DateTime(month.year, month.month + 1, 0).day;
    return DateTime(month.year, month.month, day.clamp(1, last));
  }

  factory BudgetRecurring.fromRow(Map<String, dynamic> r) => BudgetRecurring(
    id: r['id'] as String,
    kind: BudgetKind.values.byName(r['kind'] as String),
    name: r['name'] as String,
    amount: _num(r['amount']),
    category: BudgetCategory.fromName(r['category'] as String?),
    day: (r['day'] as num).toInt(),
    active: r['active'] as bool? ?? true,
  );

  Map<String, Object?> toRow() => {
    'kind': kind.name,
    'name': name.trim(),
    'amount': amount,
    'category': category.name,
    'day': day,
    'active': active,
  };
}

/// Mouvement du mois : dépense, revenu, charge payée ou salaire reçu.
class BudgetEntry {
  const BudgetEntry({
    required this.id,
    required this.kind,
    required this.name,
    required this.amount,
    required this.category,
    required this.date,
    this.recurringId,
    this.note,
  });

  final String id;
  final BudgetKind kind;
  final String name;
  final double amount;
  final BudgetCategory category;
  final DateTime date;

  /// Charge ou revenu régulier réglé par ce mouvement.
  final String? recurringId;
  final String? note;

  factory BudgetEntry.fromRow(Map<String, dynamic> r) => BudgetEntry(
    id: r['id'] as String,
    kind: BudgetKind.values.byName(r['kind'] as String),
    name: r['name'] as String,
    amount: _num(r['amount']),
    category: BudgetCategory.fromName(r['category'] as String?),
    date: DateTime.parse(r['entry_date'] as String),
    recurringId: r['recurring_id'] as String?,
    note: r['note'] as String?,
  );

  Map<String, Object?> toRow() => {
    'kind': kind.name,
    'name': name.trim(),
    'amount': amount,
    'category': category.name,
    'entry_date': isoDate(date),
    'recurring_id': recurringId,
    'note': (note ?? '').trim().isEmpty ? null : note!.trim(),
  };
}

/// Objectif d'épargne.
class BudgetGoal {
  const BudgetGoal({required this.id, required this.name, required this.target, required this.saved, this.deadline});

  final String id;
  final String name;
  final double target;
  final double saved;
  final DateTime? deadline;

  double get progress => target <= 0 ? 0 : (saved / target).clamp(0, 1).toDouble();
  bool get reached => saved >= target;

  /// Somme à mettre de côté chaque mois pour atteindre l'objectif à temps (null sans échéance).
  double? monthlyNeeded(DateTime now) {
    final d = deadline;
    if (d == null || reached) return null;
    final months = (d.year - now.year) * 12 + d.month - now.month;
    return (target - saved) / (months < 1 ? 1 : months);
  }

  factory BudgetGoal.fromRow(Map<String, dynamic> r) => BudgetGoal(
    id: r['id'] as String,
    name: r['name'] as String,
    target: _num(r['target']),
    saved: _num(r['saved']),
    deadline: r['deadline'] == null ? null : DateTime.parse(r['deadline'] as String),
  );

  Map<String, Object?> toRow() => {
    'name': name.trim(),
    'target': target,
    'saved': saved,
    'deadline': deadline == null ? null : isoDate(deadline!),
  };
}

/// Ligne du mois pour une charge ou un revenu régulier : déjà réglé ou encore à venir.
class PlannedItem {
  const PlannedItem({required this.recurring, required this.date, this.entry});

  final BudgetRecurring recurring;
  final DateTime date;

  /// Mouvement qui l'a réglé (null : pas encore payé / reçu).
  final BudgetEntry? entry;

  bool get done => entry != null;
}

/// Calculs d'un mois : revenus, dépenses, reste à vivre, dépenses par catégorie.
class BudgetMonth {
  BudgetMonth({
    required DateTime month,
    required this.entries,
    required List<BudgetRecurring> recurring,
    this.limits = const {},
  }) : month = DateTime(month.year, month.month) {
    final byRecurring = {
      for (final e in entries)
        if (e.recurringId != null) e.recurringId!: e,
    };
    planned = [
      for (final r in recurring)
        if (r.active || byRecurring.containsKey(r.id))
          PlannedItem(recurring: r, date: r.dateIn(this.month), entry: byRecurring[r.id]),
    ]..sort((a, b) => a.date.compareTo(b.date));
  }

  final DateTime month;
  final List<BudgetEntry> entries;
  final Map<BudgetCategory, double> limits;
  late final List<PlannedItem> planned;

  double _sum(BudgetKind kind) => entries.where((e) => e.kind == kind).fold(0, (s, e) => s + e.amount);

  double _pending(BudgetKind kind) =>
      planned.where((p) => !p.done && p.recurring.kind == kind).fold(0, (s, p) => s + p.recurring.amount);

  /// Revenus reçus ce mois-ci.
  double get income => _sum(BudgetKind.income);

  /// Dépenses faites ce mois-ci.
  double get spent => _sum(BudgetKind.expense);

  /// Revenus réguliers pas encore reçus (salaire à venir…).
  double get incomeToCome => _pending(BudgetKind.income);

  /// Charges fixes pas encore payées.
  double get billsToPay => _pending(BudgetKind.expense);

  /// Ce qui restera à la fin du mois : revenus (reçus et à venir) − dépenses (faites et charges à venir).
  double get leftToLive => income + incomeToCome - spent - billsToPay;

  /// Jours restants dans le mois (aujourd'hui compris), 0 pour un mois passé.
  int daysLeft(DateTime now) {
    final today = DateTime(now.year, now.month, now.day);
    final end = DateTime(month.year, month.month + 1, 0);
    if (today.isAfter(end)) return 0;
    final start = today.isBefore(month) ? month : today;
    return end.difference(start).inDays + 1;
  }

  /// Dépenses par catégorie, de la plus grosse à la plus petite.
  List<MapEntry<BudgetCategory, double>> get byCategory {
    final totals = <BudgetCategory, double>{};
    for (final e in entries.where((e) => e.kind == BudgetKind.expense)) {
      totals[e.category] = (totals[e.category] ?? 0) + e.amount;
    }
    for (final c in limits.keys) {
      totals.putIfAbsent(c, () => 0);
    }
    return totals.entries.toList()..sort((a, b) => b.value.compareTo(a.value));
  }

  double spentIn(BudgetCategory category) => entries
      .where((e) => e.kind == BudgetKind.expense && e.category == category)
      .fold(0, (s, e) => s + e.amount);
}

String isoDate(DateTime d) =>
    '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

double _num(Object? v) => (v as num?)?.toDouble() ?? double.tryParse('$v') ?? 0;
