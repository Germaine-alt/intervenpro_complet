import 'package:dio/dio.dart';

class ErrorInterceptor extends Interceptor {
  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    String message = 'Une erreur réseau est survenue.';

    if (err.type == DioExceptionType.connectionTimeout ||
        err.type == DioExceptionType.receiveTimeout ||
        err.type == DioExceptionType.connectionError) {
      message = 'Aucune connexion internet. Vérifiez votre réseau.';
    } else if (err.response != null) {
      final statusCode = err.response!.statusCode;
      final data = err.response!.data;
      final isLogin = err.requestOptions.path.contains('/auth/login');

      if (data is Map && data['detail'] != null) {
        message = data['detail'].toString();
      } else if (data is Map && data['message'] != null) {
        message = data['message'].toString();
      } else if (statusCode == 400 && data is Map && data.isNotEmpty) {
        final first = data.values.first;
        message = first is List && first.isNotEmpty
            ? first.first.toString()
            : first.toString();
      } else if (statusCode == 401) {
        message = isLogin
            ? 'Identifiant ou mot de passe incorrect.'
            : 'Session expirée. Veuillez vous reconnecter.';
      } else if (statusCode == 403) {
        message = 'Accès refusé ou abonnement entreprise expiré.';
      }
    }

    handler.next(
      DioException(
        requestOptions: err.requestOptions,
        response: err.response,
        type: err.type,
        error: message,
      ),
    );
  }
}
