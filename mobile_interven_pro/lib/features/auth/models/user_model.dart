/// Utilisateur connecté, d'après GET /auth/me/ :
/// {id, identifiant, nom, prenom, telephone, email, role, entreprise: {id, nom, ...}}
class UserModel {
  final int id;
  final String
  role; // valeur brute renvoyée par Django : technicien, gerant, secretaire…
  final String fullName;
  final String firstName;
  final String lastName;
  final String email;
  final String phone;

  /// Django n'a pas de « spécialité » : on affiche le rôle (Technicien, Gérant…).
  final String specialty;
  final String companyName;
  final String? avatarUrl;

  const UserModel({
    required this.id,
    this.role = '',
    required this.fullName,
    this.firstName = '',
    this.lastName = '',
    required this.email,
    required this.phone,
    required this.specialty,
    required this.companyName,
    this.avatarUrl,
  });

  bool get isTechnicien => role == 'technicien';

  String get initials {
    final parts = fullName.trim().split(RegExp(r'\s+'));
    if (parts.isEmpty || parts.first.isEmpty) return '?';
    if (parts.length == 1) return parts.first[0].toUpperCase();
    return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
  }

  static String _roleLabel(String? role) {
    switch (role) {
      case 'technicien':
        return 'Technicien';
      case 'gerant':
        return 'Gérant';
      case 'secretaire':
        return 'Secrétaire';
      default:
        return 'Technicien';
    }
  }

  factory UserModel.fromJson(Map<String, dynamic> json) {
    final ent = json['entreprise'] is Map<String, dynamic>
        ? json['entreprise'] as Map<String, dynamic>
        : <String, dynamic>{};

    final prenom = (json['prenom'] ?? '').toString().trim();
    final nom = (json['nom'] ?? '').toString().trim();
    final full = '$prenom $nom'.trim();

    return UserModel(
      id: (json['id'] as num?)?.toInt() ?? 0,
      role: (json['role'] ?? '').toString(),
      fullName: full.isNotEmpty
          ? full
          : (json['identifiant'] ?? 'Technicien').toString(),
      firstName: prenom,
      lastName: nom,
      email: (json['email'] ?? '').toString(),
      phone: (json['telephone'] ?? '').toString(),
      specialty: _roleLabel(json['role']?.toString()),
      companyName: (ent['nom'] ?? '').toString(),
      avatarUrl: null,
    );
  }
}
