import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/sync/sync_manager.dart' show localCacheProvider;
import '../models/rapport_model.dart';

class RapportNotifier extends Notifier<Map<int, RapportDraft>> {
  @override
  Map<int, RapportDraft> build() => {};

  /// Brouillon en mémoire, sinon celui enregistré sur le téléphone (Hive),
  /// sinon un formulaire vide. Ne modifie pas le state : sans danger à
  /// appeler depuis initState.
  RapportDraft getOrCreate(int missionId, String reference) {
    final inMemory = state[missionId];
    if (inMemory != null) return inMemory;

    final stored = ref.read(localCacheProvider).getDraft(missionId);
    if (stored != null) {
      return RapportDraft.fromDraftJson(
        stored,
        missionId: missionId,
        missionReference: reference,
      );
    }
    return RapportDraft(missionId: missionId, missionReference: reference);
  }

  /// À appeler une fois que le rapport est parti (envoyé ou mis en file
  /// d'envoi) : vide le brouillon en mémoire ET sur le téléphone, pour qu'il
  /// ne réapparaisse pas à la prochaine ouverture du formulaire.
  Future<void> clearDraft(int missionId) async {
    state = {...state}..remove(missionId);
    await ref.read(localCacheProvider).removeDraft(missionId);
  }

  void updateDraft(int missionId, RapportDraft updated) {
    state = {...state, missionId: updated};
  }

  void addPart(int missionId, String reference, UsedPartItem part) {
    final current = getOrCreate(missionId, reference);
    updateDraft(
      missionId,
      current.copyWith(piecesUtilisees: [...current.piecesUtilisees, part]),
    );
  }

  void removePart(int missionId, String reference, int index) {
    final current = getOrCreate(missionId, reference);
    final list = [...current.piecesUtilisees]..removeAt(index);
    updateDraft(missionId, current.copyWith(piecesUtilisees: list));
  }

  void setPhotos(
    int missionId,
    String reference, {
    required List<String> avant,
    required List<String> apres,
  }) {
    final current = getOrCreate(missionId, reference);
    updateDraft(
      missionId,
      current.copyWith(photosAvantPaths: avant, photosApresPaths: apres),
    );
  }

  void setSignature(
    int missionId,
    String reference, {
    Uint8List? bytes,
    required String signerName,
    bool clear = false,
  }) {
    final current = getOrCreate(missionId, reference);
    updateDraft(
      missionId,
      current.copyWith(
        signatureBytes: bytes,
        signerName: signerName,
        clearSignature: clear,
      ),
    );
  }
}

final rapportProvider =
    NotifierProvider<RapportNotifier, Map<int, RapportDraft>>(
      RapportNotifier.new,
    );
