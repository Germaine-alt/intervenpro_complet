import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config/api_config.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/storage/local_cache.dart';
import '../../../core/sync/sync_manager.dart';
import '../models/mission_model.dart';

final missionServiceProvider = Provider<MissionService>((ref) {
  return MissionService(
    dio: ref.watch(dioProvider),
    cache: ref.watch(localCacheProvider),
  );
});

class MissionService {
  final Dio dio;
  final LocalCacheService cache;

  MissionService({required this.dio, required this.cache});

  /// Statut d'interface -> étape de progression Django.
  /// « terminee » n'a pas d'étape : c'est la soumission du rapport
  /// (soumettre=true) qui termine l'intervention côté serveur.
  static const Map<String, String> _etapes = {
    'en_route': MissionEtape.depart,
    'arrive': MissionEtape.arrivee,
    'en_cours': MissionEtape.commencer,
  };

  bool _isNetworkError(DioException e) =>
      e.response == null ||
      e.type == DioExceptionType.connectionTimeout ||
      e.type == DioExceptionType.receiveTimeout ||
      e.type == DioExceptionType.sendTimeout ||
      e.type == DioExceptionType.connectionError;

  List<MissionModel> _toModels(List<Map<String, dynamic>> rawList) {
    return rawList
        // Une mission annulée n'a plus rien à faire dans la liste du technicien.
        .where((j) => j['statut'] != 'annulee')
        .map(MissionModel.fromJson)
        .toList();
  }

  /// Charge toutes les pages (l'API pagine par 25), avec ou sans filtre.
  Future<List<Map<String, dynamic>>> _chargerPages({
    Map<String, dynamic>? params,
  }) async {
    final all = <Map<String, dynamic>>[];
    String? url = ApiConfig.missions;
    var query = params;
    var pages = 0;

    while (url != null && pages < 20) {
      final response = await dio.get(url, queryParameters: query);
      query = null; // l'URL « next » reprend déjà les filtres
      final data = response.data;

      if (data is Map<String, dynamic> && data['results'] is List) {
        all.addAll((data['results'] as List).cast<Map<String, dynamic>>());
        url = data['next'] as String?;
      } else if (data is List) {
        all.addAll(data.cast<Map<String, dynamic>>());
        url = null;
      } else {
        url = null;
      }
      pages++;
    }
    return all;
  }

  /// Plus récent `updated_at` parmi [items] et [precedent] (null si le serveur n'en envoie pas).
  static String? _curseur(
    List<Map<String, dynamic>> items, [
    String? precedent,
  ]) {
    String? meilleur = precedent;
    DateTime? meilleureDate = precedent == null
        ? null
        : DateTime.tryParse(precedent);
    for (final m in items) {
      final brut = m['updated_at']?.toString();
      final date = brut == null ? null : DateTime.tryParse(brut);
      if (date == null) continue;
      if (meilleureDate == null || date.isAfter(meilleureDate)) {
        meilleureDate = date;
        meilleur = brut;
      }
    }
    return meilleur;
  }

  /// Chargement COMPLET : remplace tout le cache.
  Future<List<MissionModel>> fetchMissions() async {
    try {
      final all = await _chargerPages();
      await cache.cacheMissions(all, curseur: _curseur(all));
      return _toModels(all);
    } on DioException catch (e) {
      if (_isNetworkError(e)) {
        final cached = cache.getCachedMissions();
        if (cached.isNotEmpty) return _toModels(cached);
      }
      throw e.error?.toString() ?? 'Impossible de charger les missions.';
    }
  }

  /// Chargement LÉGER : seulement ce qui a changé depuis la dernière synchro,
  /// fusionné dans le cache. Sans point de repère, fait un chargement complet.
  Future<List<MissionModel>> fetchMissionsModifiees() async {
    final depuis = cache.getMissionsCurseur();
    if (depuis == null) return fetchMissions();

    try {
      final changements = await _chargerPages(
        params: {'modifie_depuis': depuis},
      );
      final fusion = <dynamic, Map<String, dynamic>>{
        for (final m in cache.getCachedMissions()) m['id']: m,
      };
      for (final m in changements) {
        fusion[m['id']] = m;
      }
      final all = fusion.values.toList()
        ..sort(
          (a, b) => (b['date_prevue'] ?? '').toString().compareTo(
            (a['date_prevue'] ?? '').toString(),
          ),
        );

      await cache.cacheMissions(all, curseur: _curseur(changements, depuis));
      return _toModels(all);
    } on DioException catch (e) {
      if (_isNetworkError(e)) {
        final cached = cache.getCachedMissions();
        if (cached.isNotEmpty) return _toModels(cached);
      }
      throw e.error?.toString() ?? 'Impossible de charger les missions.';
    }
  }

  Future<MissionModel> fetchMission(int missionId) async {
    try {
      final response = await dio.get(ApiConfig.missionDetail(missionId));
      return MissionModel.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de charger la mission.';
    }
  }

  /// Fait avancer la mission. Lève un message d'erreur (String) si Django refuse.
  Future<MissionModel> updateStatus(int missionId, String newStatus) async {
    if (newStatus == 'terminee') {
      // Pas d'appel de progression : on relit l'état réel côté serveur.
      return fetchMission(missionId);
    }

    final etape = _etapes[newStatus];
    if (etape == null) {
      throw 'Statut inconnu : $newStatus';
    }

    try {
      final response = await dio.post(
        ApiConfig.missionProgression(missionId, etape),
      );
      return MissionModel.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de mettre à jour la mission.';
    }
  }
}
