// À placer dans : lib/core/sync/rapport_uploader.dart
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:dio/dio.dart';

import '../config/api_config.dart';

/// UUID v4 (sans dépendance externe). Sert d'identifiant d'idempotence :
/// renvoyer le même uuid_client met à jour le rapport/la photo au lieu de les dupliquer.
String newUuidV4() {
  final r = Random.secure();
  final b = List<int>.generate(16, (_) => r.nextInt(256));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  String h(int i) => b[i].toRadixString(16).padLeft(2, '0');
  return '${h(0)}${h(1)}${h(2)}${h(3)}-${h(4)}${h(5)}-${h(6)}${h(7)}-'
      '${h(8)}${h(9)}-${h(10)}${h(11)}${h(12)}${h(13)}${h(14)}${h(15)}';
}

/// Envoie un rapport complet à Django en 3 temps :
///   1. POST JSON  /interventions/{id}/rapport/         -> texte + pièces (brouillon serveur)
///   2. POST multipart /interventions/{id}/rapport/photos/ -> une requête par photo
///   3. POST /interventions/{id}/rapport/ avec soumettre=true (+ signature en multipart)
///      -> le serveur marque le rapport soumis ET passe l'intervention à « terminée ».
///
/// Toutes les étapes sont idempotentes (uuid_client) : on peut rejouer tout le job
/// après une coupure sans créer de doublons.
///
/// Format du job (sérialisable en JSON pour la file hors ligne) :
/// {
///   'mission_id': int, 'is_draft': false, 'uuid_client': String, 'redige_le': ISO8601,
///   'payload': {diagnostic, travaux_realises, observations, nom_signataire,
///               pieces: [{designation, quantite}]},
///   'signature_b64': String?,
///   'photos': [{'path': String, 'type': 'avant'|'apres', 'uuid': String}]
/// }
class RapportUploader {
  static Options get _multipart =>
      Options(contentType: Headers.multipartFormDataContentType);

  /// Retourne le nombre de photos ignorées car le fichier n'existe plus sur le téléphone.
  static Future<int> upload(Dio dio, Map<String, dynamic> job) async {
    final missionId = job['mission_id'] as int;
    final uuid = job['uuid_client'] as String;
    final payload = Map<String, dynamic>.from(job['payload'] as Map);
    final photos = ((job['photos'] as List?) ?? const []).cast<Map>();
    final signatureB64 = job['signature_b64'] as String?;
    final nomSignataire = (payload['nom_signataire'] ?? '').toString().trim();

    // 1) Contenu du rapport (pas encore soumis)
    await dio.post(
      ApiConfig.missionRapport(missionId),
      data: {
        'uuid_client': uuid,
        if (job['redige_le'] != null) 'redige_le': job['redige_le'],
        ...payload,
        'soumettre': false,
      },
    );

    // 2) Photos avant / après
    var skipped = 0;
    for (final photo in photos) {
      final path = photo['path'].toString();
      final file = File(path);
      if (!file.existsSync()) {
        skipped++;
        continue;
      }
      final form = FormData.fromMap({
        'uuid_client': photo['uuid'].toString(),
        'type': photo['type'].toString(),
        'fichier': await MultipartFile.fromFile(
          path,
          filename: path.split(Platform.pathSeparator).last,
        ),
      });
      await dio.post(
        ApiConfig.missionRapportPhotos(missionId),
        data: form,
        options: _multipart,
      );
    }

    // 3) Soumission (+ signature : champ image, donc multipart)
    if (signatureB64 != null && signatureB64.isNotEmpty) {
      final form = FormData.fromMap({
        'uuid_client': uuid,
        'soumettre': 'true',
        if (nomSignataire.isNotEmpty) 'nom_signataire': nomSignataire,
        'signature': MultipartFile.fromBytes(
          base64Decode(signatureB64),
          filename: 'signature_$missionId.png',
        ),
      });
      await dio.post(
        ApiConfig.missionRapport(missionId),
        data: form,
        options: _multipart,
      );
    } else {
      await dio.post(
        ApiConfig.missionRapport(missionId),
        data: {'uuid_client': uuid, 'soumettre': true},
      );
    }

    return skipped;
  }
}
