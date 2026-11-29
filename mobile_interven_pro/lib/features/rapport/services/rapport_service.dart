import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/dio_client.dart';
import '../../../core/storage/local_cache.dart';
import '../../../core/sync/rapport_uploader.dart';
import '../../../core/sync/sync_manager.dart';
import '../models/rapport_model.dart';

final rapportServiceProvider = Provider<RapportService>((ref) {
  return RapportService(
    dio: ref.watch(dioProvider),
    cache: ref.watch(localCacheProvider),
  );
});

class RapportService {
  final Dio dio;
  final LocalCacheService cache;

  RapportService({required this.dio, required this.cache});

  /// Sauvegarde locale en brouillon (bouton « Enregistrer » de la maquette).
  /// Les brouillons vivent dans leur propre boîte Hive : ils ne sont jamais
  /// envoyés au serveur, ne comptent pas dans « en attente » et n'écrasent
  /// plus un rapport déjà mis en file d'envoi pour la même mission.
  Future<void> saveDraftLocally(RapportDraft draft) async {
    await cache.saveDraft(draft.missionId, draft.toDraftJson());
  }

  /// Construit le « job » d'envoi. Si un envoi a déjà été mis en file pour cette
  /// mission, on réutilise ses uuid : un renvoi met à jour au lieu de dupliquer.
  Map<String, dynamic> _buildJob(RapportDraft draft) {
    final existing = cache.getPendingRapport(draft.missionId);
    String? previousUuid;
    final knownPhotoUuids = <String, String>{};

    if (existing != null) {
      if (existing['uuid_client'] is String) {
        previousUuid = existing['uuid_client'] as String;
      }
      final oldPhotos = existing['photos'];
      if (oldPhotos is List) {
        for (final p in oldPhotos) {
          if (p is Map && p['path'] != null && p['uuid'] != null) {
            knownPhotoUuids[p['path'].toString()] = p['uuid'].toString();
          }
        }
      }
    }

    Map<String, dynamic> photo(String path, String type) => {
      'path': path,
      'type': type,
      'uuid': knownPhotoUuids[path] ?? newUuidV4(),
    };

    final signer = draft.signerName.trim();

    return {
      'mission_id': draft.missionId,
      'mission_reference': draft.missionReference,
      'is_draft': false,
      'uuid_client': previousUuid ?? newUuidV4(),
      'redige_le': DateTime.now().toUtc().toIso8601String(),
      'payload': {
        'diagnostic': draft.diagnostic,
        'travaux_realises': draft.travauxRealises,
        'observations': draft.observations,
        'nom_signataire': signer,
        'pieces': draft.piecesUtilisees
            .map((p) => {'designation': p.name, 'quantite': p.quantity})
            .toList(),
      },
      'signature_b64': draft.hasSignature
          ? base64Encode(draft.signatureBytes!)
          : null,
      'photos': [
        ...draft.photosAvantPaths.map((p) => photo(p, 'avant')),
        ...draft.photosApresPaths.map((p) => photo(p, 'apres')),
      ],
    };
  }

  /// Réseau coupé, session expirée (401) ou serveur en panne (5xx) : on réessaiera.
  /// Les autres refus (400 validation, 403 abonnement expiré, 404…) ne se
  /// règlent pas en attendant : on les remonte à l'utilisateur.
  bool _shouldQueue(DioException e) {
    final code = e.response?.statusCode;
    return e.response == null ||
        e.type == DioExceptionType.connectionTimeout ||
        e.type == DioExceptionType.receiveTimeout ||
        e.type == DioExceptionType.sendTimeout ||
        e.type == DioExceptionType.connectionError ||
        code == 401 ||
        (code != null && code >= 500);
  }

  /// Retourne true si le rapport est bien arrivé sur le serveur (et soumis),
  /// false s'il a été mis en file d'attente hors ligne.
  /// Lève un message (String) si le serveur le refuse définitivement.
  Future<bool> submitRapport(RapportDraft draft) async {
    final job = _buildJob(draft);
    try {
      await RapportUploader.upload(dio, job);
      await cache.removePendingRapport(draft.missionId);
      return true;
    } on DioException catch (e) {
      if (_shouldQueue(e)) {
        await cache.savePendingRapport(draft.missionId, job);
        return false;
      }
      throw e.error?.toString() ?? 'Le serveur a refusé le rapport.';
    }
  }
}
