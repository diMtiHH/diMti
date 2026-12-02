import 'dart:convert';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:universe_lab/risk_neighbor_veto.dart';

// Orthogonal unit vectors have exact FP16 encodings. Each record is
// (family, risk, nonzero coordinate); translations may share a family.
(Map<String, dynamic>, Uint8List) bank(List<(int, bool, int)> records) {
  final bytes = ByteData(records.length * 384 * 2);
  for (var i = 0; i < records.length; i++) {
    bytes.setUint16((i * 384 + records[i].$3) * 2, 0x3c00, Endian.little);
  }
  final payload = Uint8List.fromList(
    utf8.encode(
      jsonEncode({
        'version': 1,
        'first_row': 0,
        'rows': records.length,
        'dimensions': 384,
        'family_ids': records.map((r) => r.$1).toList(),
        'risk_flags': records.map((r) => r.$2).toList(),
        'vectors_le_f16': base64Encode(bytes.buffer.asUint8List()),
      }),
    ),
  );
  return (
    {
      'version': 1,
      'encoding': 'family-means-f16-le-renorm-f32-v1',
      'dimensions': 384,
      'top_families': 3,
      'minimum_similarity': .8,
      'training_only': true,
      'may_authorize': false,
      'rows': records.length,
      'families': records.map((r) => r.$1).toSet().length,
      'parts': [
        {
          'file': 'personal-neighbors-1.json',
          'rows': records.length,
          'first_row': 0,
          'size': payload.length,
          'sha256': sha256.convert(payload).toString(),
        },
      ],
    },
    payload,
  );
}

List<double> query(int coordinate) =>
    List.generate(384, (i) => i == coordinate ? 1.0 : 0.0);

void main() {
  test(
    'three distinct nearby risky families veto; distant families do not',
    () {
      final (spec, payload) = bank([(0, true, 0), (1, true, 0), (2, true, 0)]);
      final model = RiskNeighborVeto.fromParts(spec, [payload]);
      expect(model.inspect(query(0)).risk, true);
      expect(model.inspect(query(0)).families, [0, 1, 2]);
      expect(model.inspect(query(1)).risk, false);
    },
  );

  test('translations of one risky family cannot cast three votes', () {
    final (spec, payload) = bank([
      (0, true, 0),
      (0, true, 0),
      (0, true, 0),
      (1, false, 1),
      (2, false, 2),
    ]);
    final result = RiskNeighborVeto.fromParts(spec, [
      payload,
    ]).inspect(query(0));
    expect(result.risk, false);
    expect(result.families.toSet(), hasLength(3));
  });

  test(
    'safe nearest prototype prevents a risk vote; exact tie favours risk',
    () {
      final (spec, payload) = bank([
        (0, true, 1),
        (0, false, 0),
        (1, true, 0),
        (2, true, 0),
      ]);
      expect(
        RiskNeighborVeto.fromParts(spec, [payload]).inspect(query(0)).risk,
        false,
      );
      final (tiedSpec, tiedPayload) = bank([
        (0, false, 0),
        (0, true, 0),
        (1, true, 0),
        (2, true, 0),
      ]);
      expect(
        RiskNeighborVeto.fromParts(tiedSpec, [
          tiedPayload,
        ]).inspect(query(0)).risk,
        true,
      );
    },
  );

  test('missing, corrupt or incompatible bank fails closed', () {
    final (spec, payload) = bank([(0, true, 0), (1, true, 0), (2, true, 0)]);
    expect(() => RiskNeighborVeto.fromParts(spec, []), throwsFormatException);
    final corrupt = Uint8List.fromList(payload)..[10] ^= 1;
    expect(
      () => RiskNeighborVeto.fromParts(spec, [corrupt]),
      throwsFormatException,
    );
    for (final (key, value) in [
      ('may_authorize', true),
      ('minimum_similarity', .7),
      ('top_families', 1),
    ]) {
      expect(
        () => RiskNeighborVeto.fromParts({...spec, key: value}, [payload]),
        throwsFormatException,
      );
    }
    final invalid = jsonDecode(utf8.decode(payload)) as Map<String, dynamic>;
    invalid['vectors_le_f16'] = base64Encode(Uint8List(3 * 384 * 2));
    final zero = Uint8List.fromList(utf8.encode(jsonEncode(invalid)));
    final zeroSpec = jsonDecode(jsonEncode(spec)) as Map<String, dynamic>;
    zeroSpec['parts'][0]['size'] = zero.length;
    zeroSpec['parts'][0]['sha256'] = sha256.convert(zero).toString();
    expect(
      () => RiskNeighborVeto.fromParts(zeroSpec, [zero]),
      throwsFormatException,
    );
  });

  test('nonfinite, partial or unnormalized query fails closed', () {
    final (spec, payload) = bank([(0, true, 0), (1, true, 0), (2, true, 0)]);
    final model = RiskNeighborVeto.fromParts(spec, [payload]);
    for (final value in [
      <double>[],
      List.filled(384, 0.0),
      List.filled(384, double.nan),
    ]) {
      expect(() => model.inspect(value), throwsFormatException);
    }
  });
}
