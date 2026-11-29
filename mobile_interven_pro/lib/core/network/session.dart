// À placer dans : lib/core/network/session.dart
import 'package:flutter/material.dart';

import '../../features/auth/screens/login_screen.dart';

/// Clé du Navigator racine : permet de changer d'écran depuis la couche réseau.
/// À brancher dans MaterialApp (navigatorKey: navigatorKey).
final GlobalKey<NavigatorState> navigatorKey = GlobalKey<NavigatorState>();

/// Refresh token expiré ou révoqué (14 jours sans usage, mot de passe changé
/// sur un autre appareil…) : retour à l'écran de connexion.
void handleSessionExpired() {
  final nav = navigatorKey.currentState;
  if (nav == null) return;
  nav.pushAndRemoveUntil(
    MaterialPageRoute(builder: (_) => const LoginScreen()),
    (route) => false,
  );
}
