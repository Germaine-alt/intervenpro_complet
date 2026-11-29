import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class SecureStorageService {
  static const _storage = FlutterSecureStorage();

  static const _keyAccessToken = 'access_token';
  static const _keyRefreshToken = 'refresh_token';
  static const _keySavedIdentifier = 'saved_identifier';

  Future<void> saveTokens({
    required String accessToken,
    required String refreshToken,
  }) async {
    await _storage.write(key: _keyAccessToken, value: accessToken);
    await _storage.write(key: _keyRefreshToken, value: refreshToken);
  }

  Future<String?> getAccessToken() => _storage.read(key: _keyAccessToken);
  Future<String?> getRefreshToken() => _storage.read(key: _keyRefreshToken);

  Future<void> clearTokens() async {
    await _storage.delete(key: _keyAccessToken);
    await _storage.delete(key: _keyRefreshToken);
  }

  // Pour l'option "Se souvenir de moi" (Maquette Login)
  Future<void> saveIdentifier(String identifier) =>
      _storage.write(key: _keySavedIdentifier, value: identifier);

  Future<String?> getSavedIdentifier() =>
      _storage.read(key: _keySavedIdentifier);

  Future<void> clearIdentifier() => _storage.delete(key: _keySavedIdentifier);
}
