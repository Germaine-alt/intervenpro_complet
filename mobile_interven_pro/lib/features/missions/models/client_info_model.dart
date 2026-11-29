/// Infos client / adresse / équipement d'une mission.
///
/// Champs Django lus (InterventionSerializer) :
///  - client (id), client_nom, client_telephone, client_whatsapp
///  - adresse_detail   : {adresse, quartier, ville, latitude, longitude, libelle}
///  - equipement_detail: {type, marque, modele, numero_serie, emplacement}
class ClientInfoModel {
  final int id;
  final String name;
  final String phone;
  final String? whatsappPhone;
  final String address;
  final String? addressLandmark;
  final String? district;
  final double? latitude;
  final double? longitude;
  final String? equipmentName;
  final String? equipmentBrand;
  final String? equipmentModel;
  final String? equipmentSerial;
  final String? equipmentLocation;

  const ClientInfoModel({
    required this.id,
    required this.name,
    required this.phone,
    this.whatsappPhone,
    required this.address,
    this.addressLandmark,
    this.district,
    this.latitude,
    this.longitude,
    this.equipmentName,
    this.equipmentBrand,
    this.equipmentModel,
    this.equipmentSerial,
    this.equipmentLocation,
  });

  String get initials {
    final parts = name.trim().split(RegExp(r'\s+'));
    if (parts.isEmpty || parts.first.isEmpty) return 'CL';
    if (parts.length == 1) {
      return parts.first
          .substring(0, parts.first.length >= 2 ? 2 : 1)
          .toUpperCase();
    }
    return '${parts.first[0]}${parts[1][0]}'.toUpperCase();
  }

  static String? _nonEmpty(dynamic value) {
    final s = value?.toString().trim();
    return (s == null || s.isEmpty) ? null : s;
  }

  static Map<String, dynamic> _asMap(dynamic value) =>
      value is Map<String, dynamic> ? value : <String, dynamic>{};

  factory ClientInfoModel.fromJson(Map<String, dynamic> json) {
    final adresse = _asMap(json['adresse_detail']);
    final equip = _asMap(json['equipement_detail']);

    final clientId = json['client'] is num
        ? (json['client'] as num).toInt()
        : 0;

    final phone = _nonEmpty(json['client_telephone']) ?? '';

    // Adresse affichée : « rue, ville » quand la ville est connue.
    final rue = _nonEmpty(adresse['adresse']);
    final ville = _nonEmpty(adresse['ville']);
    final address = rue == null
        ? 'Adresse non renseignée'
        : (ville == null ? rue : '$rue, $ville');

    return ClientInfoModel(
      id: clientId,
      name: _nonEmpty(json['client_nom']) ?? 'Client #$clientId',
      phone: phone,
      whatsappPhone: _nonEmpty(json['client_whatsapp']) ?? _nonEmpty(phone),
      address: address,
      // « libelle » est un nom d'adresse (ex. « Domicile », « Bureau »).
      addressLandmark: _nonEmpty(adresse['libelle']),
      district: _nonEmpty(adresse['quartier']),
      // DRF sérialise les décimaux en chaînes : tryParse gère les deux cas.
      latitude: double.tryParse('${adresse['latitude'] ?? ''}'),
      longitude: double.tryParse('${adresse['longitude'] ?? ''}'),
      equipmentName: _nonEmpty(equip['type']),
      equipmentBrand: _nonEmpty(equip['marque']),
      equipmentModel: _nonEmpty(equip['modele']),
      equipmentSerial: _nonEmpty(equip['numero_serie']),
      equipmentLocation: _nonEmpty(equip['emplacement']),
    );
  }
}
