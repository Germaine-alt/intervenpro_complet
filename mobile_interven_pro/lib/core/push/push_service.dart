import 'dart:async';

import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/missions/providers/mission_provider.dart';
import '../../features/missions/screens/mission_detail_screen.dart';
import '../../features/notification/providers/notification_provider.dart';
import '../config/api_config.dart';
import '../network/dio_client.dart';
import '../network/session.dart';

final pushServiceProvider = Provider<PushService>((ref) => PushService(ref));

/// Notifications push (Firebase Cloud Messaging).
///
/// - [ecouter]                    : une fois, au démarrage de l'app (app.dart)
/// - [demarrerSession]            : après un login ou une session valide (auth_provider)
/// - [arreterSession]             : au logout, AVANT de révoquer les tokens (auth_provider)
/// - [ouvrirMessageEnAttente]     : quand l'écran d'accueil est affiché (main_scaffold)
class PushService {
  PushService(this._ref);

  final Ref _ref;

  bool _ecoute = false;
  bool _sessionPrete = false;
  RemoteMessage? _enAttente;
  StreamSubscription<String>? _refreshSub;

  // ---------------------------------------------------------------------------
  // Écoute des messages
  // ---------------------------------------------------------------------------
  void ecouter() {
    if (_ecoute) return;
    _ecoute = true;
    try {
      // App ouverte : FCM n'affiche rien tout seul, on montre un bandeau.
      FirebaseMessaging.onMessage.listen(_auPremierPlan);
      // App en arrière-plan, l'utilisateur touche la notification.
      FirebaseMessaging.onMessageOpenedApp.listen(_surClic);
      // App fermée, lancée en touchant la notification.
      FirebaseMessaging.instance.getInitialMessage().then((message) {
        if (message != null) _surClic(message);
      });
    } catch (e) {
      debugPrint('Push : écoute impossible ($e)');
    }
  }

  void _surClic(RemoteMessage message) {
    _enAttente = message;
    if (_sessionPrete) ouvrirMessageEnAttente();
  }

  void _auPremierPlan(RemoteMessage message) {
    if (!_sessionPrete) return;
    // Met à jour le badge et la liste des missions (nouvelle mission assignée…).
    _ref.read(notificationsProvider.notifier).loadNotifications();
    _ref.read(missionsProvider.notifier).refreshChanges();

    final contexte = navigatorKey.currentContext;
    final notification = message.notification;
    if (contexte == null || notification == null) return;

    final texte = [
      notification.title,
      notification.body,
    ].whereType<String>().where((s) => s.isNotEmpty).join('\n');

    ScaffoldMessenger.maybeOf(contexte)?.showSnackBar(
      SnackBar(
        content: Text(texte),
        duration: const Duration(seconds: 6),
        behavior: SnackBarBehavior.floating,
        action: SnackBarAction(
          label: 'Voir',
          onPressed: () => _ouvrir(message.data),
        ),
      ),
    );
  }

  /// Ouvre la mission d'une notification touchée avant que la session soit prête
  /// (app fermée). Appelé par l'écran d'accueil une fois affiché.
  Future<void> ouvrirMessageEnAttente() async {
    final message = _enAttente;
    if (message == null || !_sessionPrete) return;
    _enAttente = null;
    await _ouvrir(message.data);
  }

  Future<void> _ouvrir(Map<String, dynamic> data) async {
    if (data['type_objet'] != 'intervention') return;
    final id = int.tryParse('${data['objet_id'] ?? ''}');
    if (id == null) return;

    // La mission vient peut-être d'être assignée : on recharge la liste d'abord.
    await _ref.read(missionsProvider.notifier).refreshChanges();
    final existe = _ref.read(missionsProvider).missions.any((m) => m.id == id);
    if (!existe) return;

    navigatorKey.currentState?.push(
      MaterialPageRoute(builder: (_) => MissionDetailScreen(missionId: id)),
    );
  }

  // ---------------------------------------------------------------------------
  // Enregistrement de l'appareil auprès de Django
  // ---------------------------------------------------------------------------

  /// À appeler SANS await : la demande de permission attend la réponse de l'utilisateur.
  Future<void> demarrerSession() async {
    _sessionPrete = true;
    try {
      final messaging = FirebaseMessaging.instance;
      final permission = await messaging.requestPermission();
      if (permission.authorizationStatus == AuthorizationStatus.denied) return;

      final token = await messaging.getToken();
      if (token == null) return;
      if (kDebugMode) debugPrint('FCM token : $token');

      await _envoyerToken(token);
      _refreshSub ??= messaging.onTokenRefresh.listen(
        (nouveau) => _envoyerToken(nouveau).catchError((_) {}),
      );
    } catch (e) {
      debugPrint('Push : enregistrement impossible ($e)');
    }
  }

  Future<void> _envoyerToken(String token) async {
    await _ref
        .read(dioProvider)
        .post(
          ApiConfig.appareils,
          data: {'token': token, 'plateforme': 'android'},
        );
  }

  /// À appeler avant la révocation des tokens de connexion : l'appel API
  /// a encore besoin d'être authentifié.
  Future<void> arreterSession() async {
    _sessionPrete = false;
    _enAttente = null;
    await _refreshSub?.cancel();
    _refreshSub = null;
    try {
      await () async {
        final messaging = FirebaseMessaging.instance;
        final token = await messaging.getToken();
        if (token != null) {
          await _ref
              .read(dioProvider)
              .delete(ApiConfig.appareils, data: {'token': token});
        }
        await messaging.deleteToken();
      }().timeout(const Duration(seconds: 6));
    } catch (e) {
      debugPrint(
        'Push : désinscription impossible ($e)',
      ); // ne bloque jamais la déconnexion
    }
  }
}
