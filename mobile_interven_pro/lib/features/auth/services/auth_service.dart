import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config/api_config.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/storage/secure_storage.dart';
import '../models/user_model.dart';

final authServiceProvider = Provider<AuthService>((ref) {
  return AuthService(
    dio: ref.watch(dioProvider),
    storage: ref.watch(secureStorageProvider),
  );
});

class AuthService {
  final Dio dio;
  final SecureStorageService storage;

  AuthService({required this.dio, required this.storage});

  static const roleRefuseMessage =
      'Cette application est réservée aux techniciens. '
      'Gérants et secrétaires : connectez-vous depuis l’interface web.';

  Future<UserModel> login({
    required String identifier,
    required String password,
    required bool rememberMe,
  }) async {
    try {
      final response = await dio.post(
        ApiConfig.login,
        data: {'identifiant': identifier, 'password': password},
      );

      // SimpleJWT renvoie uniquement {access, refresh} : le profil vient de /auth/me/.
      final data = response.data as Map<String, dynamic>;
      final access = (data['access'] ?? '').toString();
      final refresh = (data['refresh'] ?? '').toString();
      if (access.isEmpty) throw 'Réponse de connexion invalide.';

      await storage.saveTokens(accessToken: access, refreshToken: refresh);

      // L'application mobile est réservée aux techniciens : gérants et
      // secrétaires utilisent l'interface web. On révoque la session ouverte.
      final user = await fetchProfile();
      if (!user.isTechnicien) {
        await logout();
        throw roleRefuseMessage;
      }

      if (rememberMe) {
        await storage.saveIdentifier(identifier);
      } else {
        await storage.clearIdentifier();
      }

      return user;
    } on DioException catch (e) {
      // SimpleJWT répond en anglais (« No active account found… ») : on le remplace.
      if (e.response?.statusCode == 401) {
        throw 'Identifiant ou mot de passe incorrect.';
      }
      throw e.error?.toString() ?? 'Connexion impossible.';
    }
  }

  Future<UserModel> fetchProfile() async {
    try {
      final response = await dio.get(ApiConfig.me);
      return UserModel.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de récupérer le profil.';
    }
  }

  /// PATCH /auth/me/ : nom, prénom, téléphone, e-mail (l'identifiant et le rôle
  /// ne se modifient pas ici). Retourne le profil mis à jour.
  Future<UserModel> updateProfile({
    required String firstName,
    required String lastName,
    required String phone,
    required String email,
  }) async {
    try {
      final response = await dio.patch(
        ApiConfig.me,
        data: {
          'prenom': firstName,
          'nom': lastName,
          'telephone': phone,
          'email': email,
        },
      );
      return UserModel.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de mettre à jour le profil.';
    }
  }

  /// Étape 1 : Django envoie un code à 6 chiffres PAR E-MAIL (valable 15 min).
  /// La réponse est la même que le compte existe ou non (voulu côté sécurité).
  /// Le compte doit avoir une adresse e-mail (champ email, ou identifiant = e-mail).
  Future<void> requestPasswordReset(String identifier) async {
    try {
      await dio.post(
        ApiConfig.passwordForgot,
        data: {'identifiant': identifier},
      );
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Erreur lors de l’envoi du code.';
    }
  }

  /// Étape 2 : code reçu + nouveau mot de passe.
  Future<void> confirmPasswordReset({
    required String identifier,
    required String code,
    required String newPassword,
  }) async {
    try {
      await dio.post(
        ApiConfig.passwordResetConfirm,
        data: {
          'identifiant': identifier,
          'code': code,
          'nouveau_password': newPassword,
        },
      );
    } on DioException catch (e) {
      throw e.error?.toString() ??
          'Impossible de réinitialiser le mot de passe.';
    }
  }

  /// Utilisateur connecté. Django déconnecte les autres appareils et renvoie
  /// de nouveaux tokens pour celui-ci : on les enregistre, sinon la session
  /// serait perdue au prochain refresh.
  Future<void> changePassword({
    required String oldPassword,
    required String newPassword,
  }) async {
    try {
      final response = await dio.post(
        ApiConfig.changePassword,
        data: {'ancien_password': oldPassword, 'nouveau_password': newPassword},
      );
      final data = response.data;
      final tokens = data is Map ? data['tokens'] : null;
      if (tokens is Map) {
        await storage.saveTokens(
          accessToken: tokens['access'].toString(),
          refreshToken: tokens['refresh'].toString(),
        );
      }
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de changer le mot de passe.';
    }
  }

  /// Échange le refresh token contre un nouvel access token (valable 30 min).
  /// Django fait tourner le refresh (ROTATE_REFRESH_TOKENS) : on enregistre le nouveau.
  /// Utilise un Dio « nu » pour ne pas repasser par les intercepteurs.
  /// Retourne false si le refresh est expiré/révoqué : il faut alors se reconnecter.
  Future<bool> refreshAccessToken() async {
    final refresh = await storage.getRefreshToken();
    if (refresh == null || refresh.isEmpty) return false;

    try {
      final plain = Dio(
        BaseOptions(
          baseUrl: ApiConfig.baseUrl,
          connectTimeout: ApiConfig.connectTimeout,
          receiveTimeout: ApiConfig.receiveTimeout,
          headers: {'Content-Type': 'application/json'},
        ),
      );
      final response = await plain.post(
        ApiConfig.refreshToken,
        data: {'refresh': refresh},
      );
      final data = response.data as Map<String, dynamic>;
      final newAccess = (data['access'] ?? '').toString();
      if (newAccess.isEmpty) return false;

      await storage.saveTokens(
        accessToken: newAccess,
        refreshToken: (data['refresh'] ?? refresh).toString(),
      );
      return true;
    } on DioException {
      return false;
    }
  }

  Future<void> logout() async {
    // Révoque le refresh token côté serveur (liste noire), sans bloquer la déconnexion.
    try {
      final refresh = await storage.getRefreshToken();
      if (refresh != null && refresh.isNotEmpty) {
        await dio.post(ApiConfig.logout, data: {'refresh': refresh});
      }
    } catch (_) {}
    await storage.clearTokens();
  }
}
