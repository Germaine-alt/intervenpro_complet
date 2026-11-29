import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/dio_client.dart';
import '../models/user_model.dart';
import '../services/auth_service.dart';

import 'dart:async';

import '../../../core/push/push_service.dart';
import '../../../core/sync/sync_manager.dart';
import '../../missions/providers/mission_provider.dart';
import '../../notification/providers/notification_provider.dart';

class AuthState {
  final UserModel? user;
  final bool isLoading;
  final String? error;

  const AuthState({this.user, this.isLoading = false, this.error});

  bool get isAuthenticated => user != null;

  AuthState copyWith({
    UserModel? user,
    bool? isLoading,
    String? error,
    bool clearUser = false,
  }) {
    return AuthState(
      user: clearUser ? null : (user ?? this.user),
      isLoading: isLoading ?? this.isLoading,
      error: error,
    );
  }
}

class AuthNotifier extends Notifier<AuthState> {
  @override
  AuthState build() => const AuthState();

  /// Vérifie au démarrage si un token valide est déjà stocké
  Future<bool> checkSession() async {
    final storage = ref.read(secureStorageProvider);
    final token = await storage.getAccessToken();
    if (token == null || token.isEmpty) return false;

    try {
      final service = ref.read(authServiceProvider);
      final user = await service.fetchProfile();
      if (!user.isTechnicien) {
        // Session ouverte avant la restriction : on la ferme.
        await service.logout();
        return false;
      }
      state = state.copyWith(user: user);
      unawaited(ref.read(pushServiceProvider).demarrerSession());
      return true;
    } catch (_) {
      return false;
    }
  }

  Future<bool> login({
    required String identifier,
    required String password,
    required bool rememberMe,
  }) async {
    state = state.copyWith(isLoading: true, error: null);
    try {
      final user = await ref
          .read(authServiceProvider)
          .login(
            identifier: identifier,
            password: password,
            rememberMe: rememberMe,
          );
      state = state.copyWith(user: user, isLoading: false);
      await ref.read(localCacheProvider).clearMissionsCache();
      ref.invalidate(missionsProvider);
      ref.invalidate(notificationsProvider);
      unawaited(ref.read(pushServiceProvider).demarrerSession());
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  Future<bool> sendPasswordReset(String identifier) async {
    state = state.copyWith(isLoading: true, error: null);
    try {
      await ref.read(authServiceProvider).requestPasswordReset(identifier);
      state = state.copyWith(isLoading: false);
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  Future<bool> updateProfile({
    required String firstName,
    required String lastName,
    required String phone,
    required String email,
  }) async {
    state = state.copyWith(isLoading: true, error: null);
    try {
      final user = await ref
          .read(authServiceProvider)
          .updateProfile(
            firstName: firstName,
            lastName: lastName,
            phone: phone,
            email: email,
          );
      state = state.copyWith(user: user, isLoading: false);
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  /// Utilisateur connecté : le service enregistre les nouveaux tokens
  /// (les autres appareils sont déconnectés par le serveur).
  Future<bool> changePassword({
    required String oldPassword,
    required String newPassword,
  }) async {
    state = state.copyWith(isLoading: true, error: null);
    try {
      await ref
          .read(authServiceProvider)
          .changePassword(oldPassword: oldPassword, newPassword: newPassword);
      state = state.copyWith(isLoading: false);
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  /// Étape 2 : code reçu par e-mail + nouveau mot de passe.
  Future<bool> confirmPasswordReset({
    required String identifier,
    required String code,
    required String newPassword,
  }) async {
    state = state.copyWith(isLoading: true, error: null);
    try {
      await ref
          .read(authServiceProvider)
          .confirmPasswordReset(
            identifier: identifier,
            code: code,
            newPassword: newPassword,
          );
      state = state.copyWith(isLoading: false);
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  Future<void> logout() async {
    await ref.read(pushServiceProvider).arreterSession();
    await ref.read(authServiceProvider).logout();
    await ref.read(localCacheProvider).clearMissionsCache();
    state = state.copyWith(clearUser: true, error: null);
  }
}

final authProvider = NotifierProvider<AuthNotifier, AuthState>(
  AuthNotifier.new,
);
