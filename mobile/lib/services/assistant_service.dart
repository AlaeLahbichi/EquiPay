import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config/env.dart';
import '../l10n/i18n.dart';

/// Un message déjà échangé, renvoyé à l'assistant pour qu'il suive la conversation.
class ChatTurn {
  const ChatTurn({required this.fromUser, required this.text});

  final bool fromUser;
  final String text;

  Map<String, String> toJson() => {'role': fromUser ? 'user' : 'assistant', 'content': text};
}

/// Bouton proposé par l'assistant sous sa réponse.
///   * open_activity : ouvrir la page d'un voyage (`id`, `name`) ; `auto` : ouverte tout de suite ;
///   * open_budget : ouvrir l'onglet Budget ;
///   * add_recurring : ajouter une charge ou un revenu mensuel (`kind`, `name`, `amount`, `category`,
///     `day`, `currency`), seulement si l'utilisateur confirme.
class AssistantAction {
  const AssistantAction(this.type, [this.data = const {}]);

  factory AssistantAction.fromJson(Map<String, dynamic> json) => AssistantAction(json['type'] as String? ?? '', json);

  final String type;
  final Map<String, dynamic> data;

  bool get auto => data['auto'] == true;
  String? get id => data['id'] as String?;
  String get name => data['name'] as String? ?? '';
  double get amount => (data['amount'] as num?)?.toDouble() ?? 0;
  int get day => (data['day'] as num?)?.toInt() ?? 1;
  String get currency => data['currency'] as String? ?? 'MAD';
  bool get income => data['kind'] == 'income';
  String? get category => data['category'] as String?;
}

/// Réponse reçue jusque-là : texte complet et boutons proposés.
class AssistantReply {
  const AssistantReply(this.text, [this.actions = const []]);

  final String text;
  final List<AssistantAction> actions;
}

/// Assistant EquiPay (modèle servi par l'API Python). Utilisable sans être connecté.
abstract class AssistantService {
  /// Réponse envoyée au fil de l'eau : chaque élément est le texte complet reçu jusque-là,
  /// avec les actions déjà reçues.
  Stream<AssistantReply> ask(String message, {List<ChatTurn> history = const []});

  /// Avis 👍 (1) / 👎 (-1) sur une réponse. Un échec est silencieux.
  Future<void> feedback({required String question, required String answer, required int rating});
}

class AssistantException implements Exception {
  const AssistantException(this.message);

  final String message;

  @override
  String toString() => message;
}

class HttpAssistantService implements AssistantService {
  HttpAssistantService({required this.token, http.Client? client}) : _http = client ?? http.Client();

  /// Jeton de l'utilisateur connecté : l'échange est alors gardé dans son historique.
  final String? Function() token;
  final http.Client _http;

  /// Derniers messages envoyés avec la question (l'API en garde 6).
  static const historyLength = 6;

  Map<String, String> _headers() {
    final jwt = token();
    return {'Content-Type': 'application/json', if (jwt != null) 'Authorization': 'Bearer $jwt'};
  }

  @override
  Stream<AssistantReply> ask(String message, {List<ChatTurn> history = const []}) async* {
    if (Env.apiUrl.isEmpty) {
      throw AssistantException(tr('Assistant non configuré (API_URL manquant dans env.json).'));
    }
    final recent = history.length > historyLength ? history.sublist(history.length - historyLength) : history;
    final request = http.Request('POST', Uri.parse('${Env.apiUrl}/chat/stream'))
      ..headers.addAll(_headers())
      ..body = jsonEncode({'message': message, 'history': [for (final t in recent) t.toJson()]});

    final http.StreamedResponse res;
    try {
      res = await _http.send(request).timeout(const Duration(seconds: 60));
    } on TimeoutException {
      throw AssistantException(tr('L\'assistant met trop de temps à répondre. Réessaie.'));
    } catch (_) {
      throw AssistantException(tr('Impossible de joindre l\'assistant. Vérifie ta connexion.'));
    }
    if (res.statusCode == 401) {
      throw AssistantException(tr('Ta session a expiré. Reconnecte-toi puis réessaie.'));
    }
    if (res.statusCode != 200) {
      throw AssistantException(tr('L\'assistant est indisponible.'));
    }

    // Une ligne JSON par morceau : {"delta": …} ou {"action": …}, puis {"done": true, "answer": …} ou {"error": …}
    var text = '';
    final actions = <AssistantAction>[];
    try {
      final lines = res.stream
          .transform(utf8.decoder)
          .transform(const LineSplitter())
          .timeout(const Duration(seconds: 60));
      await for (final line in lines) {
        if (line.trim().isEmpty) continue;
        final event = jsonDecode(line) as Map<String, dynamic>;
        if (event['error'] is String) throw AssistantException(event['error'] as String);
        if (event['delta'] is String) {
          text += event['delta'] as String;
          yield AssistantReply(text.trimLeft(), List.of(actions));
        }
        if (event['action'] is Map) {
          actions.add(AssistantAction.fromJson(Map<String, dynamic>.from(event['action'] as Map)));
          yield AssistantReply(text.trimLeft(), List.of(actions));
        }
        if (event['done'] == true && event['answer'] is String) {
          yield AssistantReply((event['answer'] as String).trim(), List.of(actions));
        }
      }
    } on AssistantException {
      rethrow;
    } on TimeoutException {
      throw AssistantException(tr('L\'assistant met trop de temps à répondre. Réessaie.'));
    } catch (_) {
      if (text.isEmpty) throw AssistantException(tr('Impossible de joindre l\'assistant. Vérifie ta connexion.'));
    }
  }

  @override
  Future<void> feedback({required String question, required String answer, required int rating}) async {
    if (Env.apiUrl.isEmpty) return;
    try {
      await _http
          .post(
            Uri.parse('${Env.apiUrl}/chat/feedback'),
            headers: _headers(),
            body: jsonEncode({'question': question, 'answer': answer, 'rating': rating}),
          )
          .timeout(const Duration(seconds: 15));
    } catch (_) {
      // Avis perdu : sans conséquence pour l'utilisateur
    }
  }
}
