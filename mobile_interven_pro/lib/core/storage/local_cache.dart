import 'dart:convert';

import 'package:hive_ce/hive.dart';

class LocalCacheService {
  final Box _missionsBox = Hive.box('missions_cache');

  /// File d'attente d'envoi : uniquement des rapports SOUMIS (avec uuid_client).
  final Box _pendingRapportsBox = Hive.box('rapports_pending');

  /// Brouillons « Enregistrer » : boîte séparée, jamais comptée ni envoyée.
  final Box _draftsBox = Hive.box('rapports_drafts');
  final Box _settingsBox = Hive.box('settings_box');

  // --- Cache des missions ---
  Future<void> cacheMissions(
    List<Map<String, dynamic>> missionsJson, {
    String? curseur,
  }) async {
    await _missionsBox.put('cached_list', jsonEncode(missionsJson));
    await _settingsBox.put('last_sync', DateTime.now().toIso8601String());
    if (curseur != null) {
      await _settingsBox.put('missions_curseur', curseur);
    } else {
      await _settingsBox.delete('missions_curseur');
    }
  }

  /// Plus récent `updated_at` reçu du serveur : point de départ du prochain rafraîchissement léger.
  String? getMissionsCurseur() =>
      _settingsBox.get('missions_curseur') as String?;

  /// Les rapports en attente d'envoi ne sont PAS touchés.
  Future<void> clearMissionsCache() async {
    await _missionsBox.delete('cached_list');
    await _settingsBox.delete('missions_curseur');
    await _settingsBox.delete('last_sync');
  }

  List<Map<String, dynamic>> getCachedMissions() {
    final raw = _missionsBox.get('cached_list');
    if (raw == null) return [];
    final List decoded = jsonDecode(raw as String);
    return decoded.cast<Map<String, dynamic>>();
  }

  DateTime? getLastSyncTime() {
    final raw = _settingsBox.get('last_sync');
    return raw != null ? DateTime.tryParse(raw as String) : null;
  }

  // --- File d'attente des rapports hors-ligne ---
  Future<void> savePendingRapport(
    int missionId,
    Map<String, dynamic> payload,
  ) async {
    await _pendingRapportsBox.put(missionId.toString(), jsonEncode(payload));
  }

  Map<String, dynamic>? getPendingRapport(int missionId) {
    final raw = _pendingRapportsBox.get(missionId.toString());
    return raw != null
        ? jsonDecode(raw as String) as Map<String, dynamic>
        : null;
  }

  /// Un élément est « en attente d'envoi » seulement s'il est soumis (pas un
  /// ancien brouillon) et au bon format (uuid_client présent) : c'est
  /// exactement ce que SyncManager sait envoyer. Le compteur affiché et la
  /// synchronisation parlent donc de la même chose.
  bool _isSendable(Map<String, dynamic> item) =>
      item['is_draft'] != true && item['uuid_client'] != null;

  List<Map<String, dynamic>> getAllPendingRapports() {
    return _pendingRapportsBox.values
        .map((e) => jsonDecode(e as String) as Map<String, dynamic>)
        .where(_isSendable)
        .toList();
  }

  int get pendingCount => getAllPendingRapports().length;

  Future<void> removePendingRapport(int missionId) async {
    await _pendingRapportsBox.delete(missionId.toString());
  }

  // --- Brouillons (sauvegarde locale du formulaire) ---
  Future<void> saveDraft(int missionId, Map<String, dynamic> draftJson) async {
    await _draftsBox.put(missionId.toString(), jsonEncode(draftJson));
  }

  Map<String, dynamic>? getDraft(int missionId) {
    final raw = _draftsBox.get(missionId.toString());
    if (raw == null) return null;
    try {
      return jsonDecode(raw as String) as Map<String, dynamic>;
    } catch (_) {
      return null; // brouillon illisible : on repart d'un formulaire vide
    }
  }

  Future<void> removeDraft(int missionId) async {
    await _draftsBox.delete(missionId.toString());
  }
}
