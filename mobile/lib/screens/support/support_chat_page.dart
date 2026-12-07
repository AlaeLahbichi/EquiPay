import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../models/budget.dart';
import '../../models/user_profile.dart';
import '../../services/activity_repository.dart';
import '../../services/assistant_service.dart';
import '../../services/budget_repository.dart';
import '../../l10n/i18n.dart';
import '../../utils/money.dart';

class _Message {
  _Message(this.text, {required this.fromUser, this.question});

  String text;
  final bool fromUser;
  bool failed = false;

  /// Question à laquelle répond ce message (pour l'avis 👍 / 👎)
  final String? question;

  /// Avis donné : 1, -1 ou null
  int? rating;
  bool streaming = false;

  /// Boutons proposés par l'assistant (ouvrir un voyage, le budget, ajouter une charge mensuelle)
  List<AssistantAction> actions = const [];
}

/// Discussion avec l'assistant EquiPay (connexion facultative).
/// Connecté, l'assistant liste aussi les voyages, détaille un voyage, ouvre sa page, résume le budget
/// du mois et propose d'ajouter des charges mensuelles (ajout seulement après confirmation).
class SupportChatPage extends StatefulWidget {
  const SupportChatPage({
    super.key,
    required this.assistant,
    this.user,
    this.onOpenActivity,
    this.onOpenBudget,
    this.budget,
  });

  final AssistantService assistant;
  final UserProfile? user;

  /// Ouvre la page d'un voyage (bouton « Ouvrir » ou demande « ouvre Marrakech »).
  final Future<void> Function(BuildContext context, String activityId)? onOpenActivity;

  /// Ferme la discussion et affiche l'onglet Budget.
  final void Function(BuildContext context)? onOpenBudget;

  /// Budget où ajouter les charges mensuelles proposées (par défaut : BudgetRepository.instance).
  final BudgetRepository? budget;

  static const suggestions = [
    'Comment créer une activité ?',
    'Comment rejoindre une activité avec un code ?',
    'Qui peut modifier une dépense ?',
    'Comment inviter un spectateur ?',
  ];

  /// Suggestions en plus pour un utilisateur connecté : ses voyages et son budget
  static const accountSuggestions = [
    'Liste mes voyages',
    'Mes dépenses de ce mois-ci',
    'Ajoute Netflix 65 MAD chaque mois le 5',
  ];

  @override
  State<SupportChatPage> createState() => _SupportChatPageState();
}

class _SupportChatPageState extends State<SupportChatPage> {
  final _messages = <_Message>[];
  final _input = TextEditingController();
  final _scroll = ScrollController();
  var _waiting = false;

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _send(String text) async {
    final question = text.trim();
    if (question.isEmpty || _waiting) return;
    _input.clear();
    // Mémoire : les derniers échanges réussis accompagnent la question
    final history = [
      for (final m in _messages)
        if (!m.failed) ChatTurn(fromUser: m.fromUser, text: m.text),
    ];
    final reply = _Message('', fromUser: false, question: question)..streaming = true;
    setState(() {
      _messages.add(_Message(question, fromUser: true));
      _waiting = true;
    });
    _scrollToEnd();
    try {
      await for (final partial in widget.assistant.ask(question, history: history)) {
        if (!mounted) return;
        setState(() {
          if (reply.text.isEmpty) _messages.add(reply); // la bulle « écrit… » laisse place au texte
          reply
            ..text = partial.text
            ..actions = partial.actions;
        });
        _scrollToEnd();
      }
      if (reply.text.isEmpty) throw AssistantException(tr('L\'assistant est indisponible.'));
    } catch (e) {
      if (!mounted) return;
      setState(() {
        if (!_messages.contains(reply)) _messages.add(reply);
        reply
          ..text = e.toString()
          ..failed = true;
      });
    }
    if (!mounted) return;
    setState(() {
      reply.streaming = false;
      _waiting = false;
    });
    _scrollToEnd();
    // « Ouvre Marrakech », « ouvre mon budget » : la page s'ouvre sans toucher le bouton
    final auto = reply.failed ? null : reply.actions.where((a) => a.auto).firstOrNull;
    if (auto != null) _run(auto);
  }

  /// Bouton d'action sous une réponse.
  void _run(AssistantAction action) {
    switch (action.type) {
      case 'open_activity' when action.id != null && widget.onOpenActivity != null:
        widget.onOpenActivity!(context, action.id!);
      case 'open_budget' when widget.onOpenBudget != null:
        widget.onOpenBudget!(context);
    }
  }

  List<Widget> _actionsOf(_Message m) {
    if (m.fromUser || m.failed || m.streaming) return const [];
    return [
      for (final a in m.actions)
        switch (a.type) {
          'open_activity' when widget.onOpenActivity != null => ActionChip(
            avatar: const Icon(Icons.luggage_rounded, size: 18),
            label: Text(tr('Ouvrir « {0} »', [a.name])),
            onPressed: () => _run(a),
          ),
          'open_budget' when widget.onOpenBudget != null => ActionChip(
            avatar: const Icon(Icons.account_balance_wallet_rounded, size: 18),
            label: Text(tr('Ouvrir le budget')),
            onPressed: () => _run(a),
          ),
          'add_recurring' => _RecurringCard(
            action: a,
            repository: widget.budget ?? BudgetRepository.instance,
            onOpenBudget: widget.onOpenBudget == null ? null : () => widget.onOpenBudget!(context),
          ),
          _ => const SizedBox.shrink(),
        },
    ];
  }

  /// Avis 👍 / 👎 sur une réponse (une seule fois par réponse).
  void _rate(_Message message, int rating) {
    if (message.rating != null || message.question == null) return;
    setState(() => message.rating = rating);
    widget.assistant.feedback(question: message.question!, answer: message.text, rating: rating);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(tr('Merci pour ton avis !'))));
  }

  /// Renvoie la dernière question après une erreur.
  void _retry() {
    final last = _messages.lastWhere((m) => m.fromUser);
    setState(() {
      _messages
        ..removeLast() // l'erreur
        ..removeLast(); // la question, renvoyée ci-dessous
    });
    _send(last.text);
  }

  /// Bulle « écrit… » tant que le premier morceau de la réponse n'est pas arrivé
  bool get _showTyping => _waiting && (_messages.isEmpty || _messages.last.fromUser);

  void _scrollToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scroll.hasClients) return;
      _scroll.animateTo(
        _scroll.position.maxScrollExtent,
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeOut,
      );
    });
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        centerTitle: false,
        titleSpacing: 0,
        title: Row(
          children: [
            const _AssistantAvatar(size: 38),
            const SizedBox(width: 10),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(tr('Assistant EquiPay'), style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                Text(_waiting ? tr('écrit…') : tr('Support · en ligne'), style: TextStyle(fontSize: 12, color: colors.primary)),
              ],
            ),
          ],
        ),
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: _messages.isEmpty
                  ? _Welcome(
                      name: widget.user?.displayName.split(' ').first,
                      connected: widget.user != null,
                      onPick: _send,
                    )
                  : ListView.builder(
                      controller: _scroll,
                      padding: const EdgeInsets.fromLTRB(12, 12, 12, 12),
                      itemCount: _messages.length + (_showTyping ? 1 : 0),
                      itemBuilder: (_, i) {
                        if (i == _messages.length) return const _TypingBubble();
                        final m = _messages[i];
                        final isLast = i == _messages.length - 1;
                        return _Bubble(
                          message: m,
                          actions: _actionsOf(m),
                          onRetry: m.failed && isLast ? _retry : null,
                          onRate: !m.fromUser && !m.failed && !m.streaming && m.question != null
                              ? (rating) => _rate(m, rating)
                              : null,
                        );
                      },
                    ),
            ),
            if (widget.user == null)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Text(
                  tr('Connecte-toi pour garder l\'historique de tes conversations.'),
                  style: TextStyle(fontSize: 12, color: colors.onSurfaceVariant),
                ),
              ),
            _Composer(controller: _input, enabled: !_waiting, onSend: _send),
          ],
        ),
      ),
    );
  }
}

class _Welcome extends StatelessWidget {
  const _Welcome({required this.name, required this.connected, required this.onPick});

  final String? name;
  final bool connected;
  final ValueChanged<String> onPick;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return ListView(
      padding: const EdgeInsets.fromLTRB(24, 32, 24, 16),
      children: [
        const Center(child: _AssistantAvatar(size: 84)),
        const SizedBox(height: 16),
        Text(
          name == null ? tr('Bonjour 👋') : tr('Bonjour {0} 👋', [name]),
          textAlign: TextAlign.center,
          style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800),
        ),
        const SizedBox(height: 6),
        Text(
          connected
              ? tr('Je suis l\'assistant EquiPay. Pose-moi une question sur l\'app, tes voyages ou ton budget du mois. Je peux aussi ouvrir un voyage ou ajouter une charge mensuelle.')
              : tr('Je suis l\'assistant EquiPay. Pose-moi une question sur l\'utilisation de l\'app.'),
          textAlign: TextAlign.center,
          style: TextStyle(color: colors.onSurfaceVariant),
        ),
        const SizedBox(height: 24),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final s in [
              if (connected) ...SupportChatPage.accountSuggestions,
              ...SupportChatPage.suggestions,
            ])
              ActionChip(
                label: Text(s.tr),
                onPressed: () => onPick(s.tr),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
              ),
          ],
        ),
      ],
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.message, this.onRetry, this.onRate, this.actions = const []});

  final _Message message;
  final List<Widget> actions;
  final VoidCallback? onRetry;
  final ValueChanged<int>? onRate;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    final mine = message.fromUser;
    final background = mine
        ? colors.primary
        : message.failed
        ? colors.errorContainer
        : colors.surfaceContainerHighest;
    final foreground = mine
        ? colors.onPrimary
        : message.failed
        ? colors.onErrorContainer
        : colors.onSurface;

    final bubble = Container(
      constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.75),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.only(
          topLeft: const Radius.circular(18),
          topRight: const Radius.circular(18),
          bottomLeft: Radius.circular(mine ? 18 : 4),
          bottomRight: Radius.circular(mine ? 4 : 18),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          SelectableText(message.text, style: TextStyle(color: foreground, fontSize: 15, height: 1.35)),
          if (onRetry != null)
            TextButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh_rounded, size: 18),
              label: Text(tr('Réessayer')),
              style: TextButton.styleFrom(foregroundColor: foreground, padding: EdgeInsets.zero),
            ),
          if (onRate != null)
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                for (final (rating, icon, filled, label) in [
                  (1, Icons.thumb_up_alt_outlined, Icons.thumb_up_alt, tr('Réponse utile')),
                  (-1, Icons.thumb_down_alt_outlined, Icons.thumb_down_alt, tr('Réponse pas utile')),
                ])
                  IconButton(
                    tooltip: label,
                    visualDensity: VisualDensity.compact,
                    iconSize: 18,
                    color: foreground.withValues(alpha: 0.7),
                    onPressed: message.rating == null ? () => onRate!(rating) : null,
                    icon: Icon(message.rating == rating ? filled : icon),
                  ),
              ],
            ),
        ],
      ),
    );

    // Apparition douce de chaque nouveau message
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0, end: 1),
      duration: const Duration(milliseconds: 250),
      curve: Curves.easeOut,
      builder: (_, t, child) => Opacity(
        opacity: t,
        child: Transform.translate(offset: Offset(0, 12 * (1 - t)), child: child),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Column(
          crossAxisAlignment: mine ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: mine ? MainAxisAlignment.end : MainAxisAlignment.start,
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                if (!mine) ...[const _AssistantAvatar(size: 28), const SizedBox(width: 6)],
                bubble,
              ],
            ),
            if (actions.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(left: 34, top: 6),
                child: Wrap(spacing: 8, runSpacing: 6, children: actions),
              ),
          ],
        ),
      ),
    );
  }
}

/// Bulle « l'assistant écrit… » avec trois points animés.
class _TypingBubble extends StatefulWidget {
  const _TypingBubble();

  @override
  State<_TypingBubble> createState() => _TypingBubbleState();
}

class _TypingBubbleState extends State<_TypingBubble> with SingleTickerProviderStateMixin {
  late final _controller = AnimationController(vsync: this, duration: const Duration(milliseconds: 1000))..repeat();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          const _AssistantAvatar(size: 28),
          const SizedBox(width: 6),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
            decoration: BoxDecoration(
              color: colors.surfaceContainerHighest,
              borderRadius: const BorderRadius.only(
                topLeft: Radius.circular(18),
                topRight: Radius.circular(18),
                bottomRight: Radius.circular(18),
                bottomLeft: Radius.circular(4),
              ),
            ),
            child: AnimatedBuilder(
              animation: _controller,
              builder: (_, _) => Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  for (var i = 0; i < 3; i++)
                    Container(
                      margin: const EdgeInsets.symmetric(horizontal: 2.5),
                      width: 8,
                      height: 8,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: colors.onSurfaceVariant.withValues(
                          alpha: 0.3 + 0.7 * math.max(0, math.sin((_controller.value - i * 0.2) * 2 * math.pi)),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Composer extends StatelessWidget {
  const _Composer({required this.controller, required this.enabled, required this.onSend});

  final TextEditingController controller;
  final bool enabled;
  final ValueChanged<String> onSend;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 4, 8, 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          Expanded(
            child: TextField(
              controller: controller,
              minLines: 1,
              maxLines: 5,
              maxLength: 1000,
              textCapitalization: TextCapitalization.sentences,
              textInputAction: TextInputAction.send,
              onSubmitted: onSend,
              decoration: InputDecoration(
                hintText: tr('Écris ta question…'),
                counterText: '',
                filled: true,
                fillColor: colors.surfaceContainerHighest,
                contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(24), borderSide: BorderSide.none),
              ),
            ),
          ),
          const SizedBox(width: 6),
          ListenableBuilder(
            listenable: controller,
            builder: (_, _) => IconButton.filled(
              tooltip: tr('Envoyer'),
              iconSize: 22,
              style: IconButton.styleFrom(minimumSize: const Size(48, 48)),
              onPressed: enabled && controller.text.trim().isNotEmpty ? () => onSend(controller.text) : null,
              icon: const Icon(Icons.arrow_upward_rounded),
            ),
          ),
        ],
      ),
    );
  }
}

class _AssistantAvatar extends StatelessWidget {
  const _AssistantAvatar({required this.size});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      padding: EdgeInsets.all(size * 0.12),
      decoration: BoxDecoration(
        color: Colors.white,
        shape: BoxShape.circle,
        border: Border.all(color: Theme.of(context).colorScheme.outlineVariant),
      ),
      child: Image.asset('assets/branding/logo.png'),
    );
  }
}

/// Charge (ou revenu) mensuelle proposée par l'assistant : ajoutée seulement si l'utilisateur confirme.
class _RecurringCard extends StatefulWidget {
  const _RecurringCard({required this.action, required this.repository, this.onOpenBudget});

  final AssistantAction action;
  final BudgetRepository repository;
  final VoidCallback? onOpenBudget;

  @override
  State<_RecurringCard> createState() => _RecurringCardState();
}

class _RecurringCardState extends State<_RecurringCard> {
  var _saving = false;
  var _saved = false;
  String? _error;

  Future<void> _add() async {
    final a = widget.action;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await widget.repository.saveRecurring(
        BudgetRecurring(
          id: '',
          kind: a.income ? BudgetKind.income : BudgetKind.expense,
          name: a.name,
          amount: a.amount,
          category: BudgetCategory.fromName(a.category),
          day: a.day.clamp(1, 31),
        ),
      );
      BudgetRepository.changes.value++;
      if (mounted) setState(() => _saved = true);
    } catch (e) {
      if (mounted) setState(() => _error = friendlyError(e));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final a = widget.action;
    final colors = Theme.of(context).colorScheme;
    final category = BudgetCategory.fromName(a.category);
    return ConstrainedBox(
      constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.75),
      child: Card(
        margin: EdgeInsets.zero,
        elevation: 0,
        color: colors.surfaceContainerLow,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: colors.outlineVariant),
        ),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 12, 14, 10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  CircleAvatar(
                    radius: 18,
                    backgroundColor: category.color.withValues(alpha: 0.14),
                    child: Icon(category.icon, color: category.color, size: 20),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(a.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                        Text(
                          tr('{0} · le {1} de chaque mois', [
                            '${a.income ? '+' : '−'}${formatMoney(a.amount, a.currency)}',
                            '${a.day}',
                          ]),
                          style: TextStyle(color: colors.onSurfaceVariant, fontSize: 13),
                        ),
                        Text(category.label, style: TextStyle(color: colors.onSurfaceVariant, fontSize: 12)),
                      ],
                    ),
                  ),
                ],
              ),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(_error!, style: TextStyle(color: colors.error, fontSize: 13)),
                ),
              const SizedBox(height: 8),
              if (_saved)
                Row(
                  children: [
                    Icon(Icons.check_circle_rounded, color: colors.primary, size: 20),
                    const SizedBox(width: 6),
                    Expanded(child: Text(tr('Ajouté à ton budget'))),
                    if (widget.onOpenBudget != null)
                      TextButton(onPressed: widget.onOpenBudget, child: Text(tr('Voir'))),
                  ],
                )
              else
                FilledButton.icon(
                  onPressed: _saving ? null : _add,
                  icon: _saving
                      ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                      : const Icon(Icons.add_rounded),
                  label: Text(tr('Ajouter au budget')),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
