import 'package:url_launcher/url_launcher.dart';

class ExternalLauncher {
  /// Ouvre le composeur téléphonique
  static Future<void> callPhone(String phoneNumber) async {
    final cleaned = phoneNumber.replaceAll(RegExp(r'\s+'), '');
    final uri = Uri(scheme: 'tel', path: cleaned);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri);
    }
  }

  /// Ouvre une discussion WhatsApp directe (format +228 XX XX XX XX)
  static Future<void> openWhatsApp(
    String phoneNumber, {
    String? message,
  }) async {
    // Garde uniquement les chiffres (ex: 22890123456)
    final digits = phoneNumber.replaceAll(RegExp(r'[^0-9]'), '');
    final encodedMsg = message != null
        ? '?text=${Uri.encodeComponent(message)}'
        : '';
    final uri = Uri.parse('https://wa.me/$digits$encodedMsg');

    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  /// Ouvre Google Maps sur l'adresse ou les coordonnées GPS
  static Future<void> openMaps({
    required String address,
    double? lat,
    double? lng,
  }) async {
    final Uri uri;
    if (lat != null && lng != null) {
      uri = Uri.parse(
        'https://www.google.com/maps/search/?api=1&query=$lat,$lng',
      );
    } else {
      uri = Uri.parse(
        'https://www.google.com/maps/search/?api=1&query=${Uri.encodeComponent(address)}',
      );
    }
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }
}
