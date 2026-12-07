import 'package:flutter/material.dart';

import '../../l10n/i18n.dart';
import '../../models/budget.dart';
import '../../services/activity_repository.dart';
import '../../services/budget_repository.dart';
import '../../utils/money.dart';
import 'budget_sheets.dart';

/// Gestion des catégories du budget : créer, renommer, fixer un budget maximum,
/// supprimer (catégories créées) ou masquer / rétablir (catégories de l'app).
class BudgetCategoriesPage extends StatefulWidget {
  const BudgetCategoriesPage({
    super.key,
    required this.currency,
    required this.canLimit,
    this.initialKind = BudgetKind.expense,
  });

  final String currency;

  /// Budget maximum par catégorie autorisé (offre Plus et au-delà).
  final bool canLimit;
  final BudgetKind initialKind;

  @override
  State<BudgetCategoriesPage> createState() => _BudgetCategoriesPageState();
}

class _BudgetCategoriesPageState extends State<BudgetCategoriesPage> {
  BudgetRepository get _repo => BudgetRepository.instance;

  Map<BudgetCategory, double> _limits = const {};
  var _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final rows = await _repo.categories();
      final limits = await _repo.limits();
      BudgetCategories.apply(rows);
      if (!mounted) return;
      setState(() {
        _limits = limits;
        _loading = false;
        _error = null;
      });
    } catch (e) {
      if (mounted) {
        setState(() {
          _loading = false;
          _error = friendlyError(e);
        });
      }
    }
  }

  Future<void> _edit(BudgetKind kind, [BudgetCategory? category]) async {
    final changed = await showCategorySheet(
      context,
      kind: kind,
      currency: widget.currency,
      canLimit: widget.canLimit,
      category: category,
      limit: category == null ? null : _limits[category],
    );
    if (changed) await _load();
  }

  Future<void> _restore(BudgetCategory category) async {
    try {
      await _repo.saveCategory(
        BudgetCategoryRow(key: category.name, kind: category.kind, name: BudgetCategories.renamed[category.name]),
      );
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(friendlyError(e))));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      initialIndex: widget.initialKind == BudgetKind.income ? 1 : 0,
      child: Builder(
        builder: (context) => Scaffold(
          appBar: AppBar(
            title: Text(tr('Catégories')),
            bottom: TabBar(
              tabs: [
                Tab(text: tr('Dépenses')),
                Tab(text: tr('Revenus')),
              ],
            ),
          ),
          floatingActionButton: FloatingActionButton.extended(
            heroTag: 'budget-category-add',
            onPressed: () => _edit(
              DefaultTabController.of(context).index == 1 ? BudgetKind.income : BudgetKind.expense,
            ),
            icon: const Icon(Icons.add_rounded),
            label: Text(tr('Nouvelle catégorie')),
          ),
          body: _loading
              ? const Center(child: CircularProgressIndicator())
              : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(_error!, textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        FilledButton.tonal(onPressed: _load, child: Text(tr('Réessayer'))),
                      ],
                    ),
                  ),
                )
              : TabBarView(children: [_list(BudgetKind.expense), _list(BudgetKind.income)]),
        ),
      ),
    );
  }

  Widget _list(BudgetKind kind) {
    final colors = Theme.of(context).colorScheme;
    final visible = BudgetCategory.of(kind);
    final hidden = BudgetCategory.values.where((c) => c.kind == kind && c.hidden).toList();
    return ListView(
      padding: const EdgeInsets.fromLTRB(0, 8, 0, 96),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
          child: Text(
            kind == BudgetKind.expense
                ? tr('Touche une catégorie pour la renommer, fixer son budget maximum ou la supprimer.')
                : tr('Touche une catégorie pour la renommer ou la supprimer.'),
            style: TextStyle(color: colors.onSurfaceVariant),
          ),
        ),
        for (final c in visible)
          ListTile(
            leading: CircleAvatar(
              backgroundColor: c.color.withValues(alpha: 0.14),
              child: Icon(c.icon, color: c.color),
            ),
            title: Text(c.label, style: const TextStyle(fontWeight: FontWeight.w600)),
            subtitle: kind == BudgetKind.income
                ? (c.custom ? Text(tr('Créée par toi')) : null)
                : Text(
                    _limits[c] == null
                        ? tr('Pas de maximum')
                        : tr('Maximum {0} / mois', [formatMoney(_limits[c]!, widget.currency)]),
                  ),
            trailing: const Icon(Icons.chevron_right_rounded),
            onTap: () => _edit(kind, c),
          ),
        if (hidden.isNotEmpty) ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 4),
            child: Text(tr('Catégories masquées'), style: const TextStyle(fontWeight: FontWeight.w700)),
          ),
          for (final c in hidden)
            ListTile(
              leading: CircleAvatar(
                backgroundColor: colors.surfaceContainerHighest,
                child: Icon(c.icon, color: colors.onSurfaceVariant),
              ),
              title: Text(c.label, style: TextStyle(color: colors.onSurfaceVariant)),
              trailing: TextButton(onPressed: () => _restore(c), child: Text(tr('Rétablir'))),
            ),
        ],
      ],
    );
  }
}
