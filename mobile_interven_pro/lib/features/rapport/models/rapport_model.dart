import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

class UsedPartItem {
  final String name;
  final int quantity;

  const UsedPartItem({required this.name, required this.quantity});

  Map<String, dynamic> toJson() => {'nom': name, 'quantite': quantity};

  factory UsedPartItem.fromJson(Map<String, dynamic> json) => UsedPartItem(
    name: (json['nom'] ?? '').toString(),
    quantity: (json['quantite'] ?? 1) as int,
  );
}

class RapportDraft {
  final int missionId;
  final String missionReference;
  final String diagnostic;
  final String travauxRealises;
  final List<UsedPartItem> piecesUtilisees;
  final String observations;
  final List<String> photosAvantPaths;
  final List<String> photosApresPaths;
  final Uint8List? signatureBytes;
  final String signerName;

  const RapportDraft({
    required this.missionId,
    required this.missionReference,
    this.diagnostic = '',
    this.travauxRealises = '',
    this.piecesUtilisees = const [],
    this.observations = '',
    this.photosAvantPaths = const [],
    this.photosApresPaths = const [],
    this.signatureBytes,
    this.signerName = '',
  });

  /// Format du brouillon stocké dans Hive (boîte « rapports_drafts »).
  Map<String, dynamic> toDraftJson() => {
    'mission_id': missionId,
    'diagnostic': diagnostic,
    'travaux_realises': travauxRealises,
    'observations': observations,
    'pieces_utilisees': piecesUtilisees.map((e) => e.toJson()).toList(),
    'photos_avant': photosAvantPaths,
    'photos_apres': photosApresPaths,
    'signature_b64': hasSignature ? base64Encode(signatureBytes!) : null,
    'nom_signataire': signerName,
    'saved_at': DateTime.now().toIso8601String(),
  };

  /// Recharge un brouillon. Les photos dont le fichier n'existe plus sur le
  /// téléphone (cache vidé) sont ignorées plutôt que de casser l'envoi.
  factory RapportDraft.fromDraftJson(
    Map<String, dynamic> json, {
    required int missionId,
    required String missionReference,
  }) {
    List<String> existingPaths(dynamic raw) => (raw is List ? raw : const [])
        .map((e) => e.toString())
        .where((p) => File(p).existsSync())
        .toList();

    final sig = json['signature_b64'];
    return RapportDraft(
      missionId: missionId,
      missionReference: missionReference,
      diagnostic: (json['diagnostic'] ?? '').toString(),
      travauxRealises: (json['travaux_realises'] ?? '').toString(),
      observations: (json['observations'] ?? '').toString(),
      piecesUtilisees: ((json['pieces_utilisees'] as List?) ?? const [])
          .whereType<Map>()
          .map((e) => UsedPartItem.fromJson(Map<String, dynamic>.from(e)))
          .toList(),
      photosAvantPaths: existingPaths(json['photos_avant']),
      photosApresPaths: existingPaths(json['photos_apres']),
      signatureBytes: sig is String && sig.isNotEmpty
          ? base64Decode(sig)
          : null,
      signerName: (json['nom_signataire'] ?? '').toString(),
    );
  }

  int get totalPhotosCount => photosAvantPaths.length + photosApresPaths.length;

  bool get hasSignature => signatureBytes != null && signatureBytes!.isNotEmpty;

  /// Calcule le nombre de sections complétées sur 5 (Maquette : "3 sections sur 5 complétées")
  int get completedSectionsCount {
    int count = 0;
    if (diagnostic.trim().isNotEmpty) count++;
    if (travauxRealises.trim().isNotEmpty) count++;
    if (piecesUtilisees.isNotEmpty) count++;
    if (observations.trim().isNotEmpty) count++;
    if (totalPhotosCount > 0 || hasSignature) count++;
    return count;
  }

  RapportDraft copyWith({
    String? diagnostic,
    String? travauxRealises,
    List<UsedPartItem>? piecesUtilisees,
    String? observations,
    List<String>? photosAvantPaths,
    List<String>? photosApresPaths,
    Uint8List? signatureBytes,
    bool clearSignature = false,
    String? signerName,
  }) {
    return RapportDraft(
      missionId: missionId,
      missionReference: missionReference,
      diagnostic: diagnostic ?? this.diagnostic,
      travauxRealises: travauxRealises ?? this.travauxRealises,
      piecesUtilisees: piecesUtilisees ?? this.piecesUtilisees,
      observations: observations ?? this.observations,
      photosAvantPaths: photosAvantPaths ?? this.photosAvantPaths,
      photosApresPaths: photosApresPaths ?? this.photosApresPaths,
      signatureBytes: clearSignature
          ? null
          : (signatureBytes ?? this.signatureBytes),
      signerName: signerName ?? this.signerName,
    );
  }
}
