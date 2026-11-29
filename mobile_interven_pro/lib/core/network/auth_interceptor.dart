import 'package:dio/dio.dart';

import '../config/api_config.dart';
import '../storage/secure_storage.dart';

enum _RefreshResult { ok, invalid, unreachable }

/// Ajoute le token à chaque requête et, sur un 401, rafraîchit le token puis
/// rejoue la requête UNE fois.
///
/// QueuedInterceptor : les erreurs sont traitées une par une. Si dix requêtes
/// reçoivent 401 en même temps, un seul refresh est fait ; les autres sont
/// simplement rejouées avec le nouveau token.
class AuthInterceptor extends QueuedInterceptor {
  final SecureStorageService _storage;

  /// Appelé quand le refresh token est expiré ou révoqué : il faut se reconnecter.
  final void Function()? onSessionExpired;

  AuthInterceptor(this._storage, {this.onSessionExpired});

  /// Routes sans token : un 401 y signifie « identifiants refusés », pas « session expirée ».
  static const _publicPaths = [
    '/auth/login',
    '/auth/refresh',
    '/auth/mot-de-passe/oublie',
    '/auth/mot-de-passe/reinitialiser',
  ];

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    final token = await _storage.getAccessToken();
    if (token != null && token.isNotEmpty) {
      options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final path = err.requestOptions.path;
    final isPublic = _publicPaths.any((p) => path.contains(p));

    if (err.response?.statusCode != 401 ||
        isPublic ||
        err.requestOptions.extra['auth_retried'] == true) {
      handler.next(err);
      return;
    }

    final current = await _storage.getAccessToken();
    if (current == null || current.isEmpty) {
      handler.next(err); // déjà déconnecté : rien à rafraîchir
      return;
    }

    var token = current;
    final sent = err.requestOptions.headers['Authorization']?.toString();

    if (sent == 'Bearer $current') {
      // Le token utilisé est toujours le nôtre : il est donc expiré.
      switch (await _refresh()) {
        case _RefreshResult.ok:
          token = (await _storage.getAccessToken()) ?? '';
        case _RefreshResult.invalid:
          await _storage.clearTokens();
          onSessionExpired?.call();
          handler.next(err);
          return;
        case _RefreshResult.unreachable:
          // Pas de réseau pendant le refresh : on ne déconnecte PAS l'utilisateur.
          handler.next(
            DioException(
              requestOptions: err.requestOptions,
              type: DioExceptionType.connectionError,
              error: err.error,
            ),
          );
          return;
      }
    }
    // Sinon : une requête précédente de la file a déjà rafraîchi le token.

    final opts = err.requestOptions;
    opts.headers['Authorization'] = 'Bearer $token';
    opts.extra['auth_retried'] = true;
    // Un FormData ne peut être envoyé qu'une fois : on en repart d'une copie.
    if (opts.data is FormData) {
      opts.data = (opts.data as FormData).clone();
    }

    try {
      // Dio « nu » : repasser par ce client re-bloquerait la file (deadlock).
      final response = await Dio().fetch(opts);
      handler.resolve(response);
    } on DioException catch (e) {
      handler.next(e);
    }
  }

  Future<_RefreshResult> _refresh() async {
    final refresh = await _storage.getRefreshToken();
    if (refresh == null || refresh.isEmpty) return _RefreshResult.invalid;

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
      final access = (data['access'] ?? '').toString();
      if (access.isEmpty) return _RefreshResult.invalid;

      // ROTATE_REFRESH_TOKENS = True : Django renvoie un NOUVEAU refresh token.
      await _storage.saveTokens(
        accessToken: access,
        refreshToken: (data['refresh'] ?? refresh).toString(),
      );
      return _RefreshResult.ok;
    } on DioException catch (e) {
      final code = e.response?.statusCode;
      return (code == 400 || code == 401)
          ? _RefreshResult.invalid
          : _RefreshResult.unreachable;
    }
  }
}
