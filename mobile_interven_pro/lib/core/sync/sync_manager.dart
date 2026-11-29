import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../network/dio_client.dart';
import '../storage/local_cache.dart';
import 'rapport_uploader.dart';

final localCacheProvider = Provider<LocalCacheService>((ref) {
  return LocalCacheService();
});

final syncManagerProvider = Provider<SyncManager>((ref) {
  return SyncManager(
    dio: ref.watch(dioProvider),
    cache: ref.watch(localCacheProvider),
  );
});

class SyncManager {
  final Dio dio;
  final LocalCacheService cache;
  StreamSubscription<List<ConnectivityResult>>? _subscription;

  SyncManager({required this.dio, required this.cache});

  void startListening() {
    _subscription?.cancel();
    _subscription = Connectivity().onConnectivityChanged.listen((results) {
      final isOnline = results.any((r) => r != ConnectivityResult.none);
      if (isOnline && cache.pendingCount > 0) {
        syncPendingRapports();
      }
    });
  }

  Future<bool> hasConnection() async {
    final results = await Connectivity().checkConnectivity();
    return results.any((r) => r != ConnectivityResult.none);
  }

  /// Rejoue les rapports mis en file hors ligne. Retourne le nombre envoyés.
  /// - Les brouillons (is_draft) restent sur le téléphone : jamais envoyés.
  /// - Les anciens éléments sans uuid_client (ancien format de l'app) sont ignorés :
  ///   en développement, videz les données de l'app pour les supprimer.
  /// - En cas d'échec, le job reste dans Hive pour un prochain essai.
  Future<int> syncPendingRapports() async {
    final pendingList = cache.getAllPendingRapports();
    var syncedCount = 0;

    for (final item in pendingList) {
      if (item['is_draft'] == true) continue;
      if (item['uuid_client'] == null) continue;

      final missionId = item['mission_id'] as int;
      try {
        await RapportUploader.upload(dio, item);
        await cache.removePendingRapport(missionId);
        syncedCount++;
      } catch (_) {
        // On conserve le job dans Hive : l'envoi est idempotent, on peut le rejouer.
      }
    }
    return syncedCount;
  }

  void dispose() {
    _subscription?.cancel();
  }
}
