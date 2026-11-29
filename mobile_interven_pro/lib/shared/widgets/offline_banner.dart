import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key});

  @override
  Widget build(BuildContext context) {
    return StreamBuilder<List<ConnectivityResult>>(
      stream: Connectivity().onConnectivityChanged,
      builder: (context, snapshot) {
        final results = snapshot.data;
        final isOffline =
            results != null &&
            results.every((r) => r == ConnectivityResult.none);

        if (!isOffline) return const SizedBox.shrink();

        return Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          color: AppColors.warningBg,
          child: const Row(
            children: [
              Icon(
                Icons.wifi_off_rounded,
                size: 18,
                color: AppColors.warningOrange,
              ),
              SizedBox(width: 10),
              Expanded(
                child: Text(
                  'Mode hors connexion — Vos rapports seront synchronisés dès le retour du réseau.',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: AppColors.warningOrange,
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}
