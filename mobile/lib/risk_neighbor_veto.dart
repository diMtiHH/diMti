import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

/// An additional denial only. Neighbors can never authorize an answer.
/// Translations and paraphrases from one training family contribute one vote.
class RiskNeighborVeto {
  final Float32List _vectors;
  final Int32List _familyIds;
  final Uint8List _riskFlags;
  final int _families;

  RiskNeighborVeto._(
    this._vectors,
    this._familyIds,
    this._riskFlags,
    this._families,
  );

  factory RiskNeighborVeto.fromParts(
    Map<String, dynamic> spec,
    List<Uint8List> payloads,
  ) {
    try {
      return RiskNeighborVeto._read(spec, payloads);
    } on FormatException {
      rethrow;
    } catch (_) {
      throw const FormatException('Invalid semantic neighbor bank');
    }
  }

  static int _integer(Object? value, int lower, int upper) {
    if (value is! int || value < lower || value > upper) {
      throw const FormatException('Invalid neighbor dimensions');
    }
    return value;
  }

  static RiskNeighborVeto _read(
    Map<String, dynamic> spec,
    List<Uint8List> payloads,
  ) {
    if (spec['version'] is! int ||
        spec['version'] != 1 ||
        spec['encoding'] != 'family-means-f16-le-renorm-f32-v1' ||
        spec['dimensions'] != 384 ||
        spec['top_families'] != 3 ||
        spec['minimum_similarity'] != .8 ||
        spec['training_only'] != true ||
        spec['may_authorize'] != false) {
      throw const FormatException('Incompatible semantic neighbor policy');
    }
    final rows = _integer(spec['rows'], 3, 10000);
    final families = _integer(spec['families'], 3, rows);
    final parts = spec['parts'] as List;
    if (parts.isEmpty || parts.length > 10 || parts.length != payloads.length) {
      throw const FormatException('Incomplete semantic neighbor bank');
    }
    final vectors = Float32List(rows * 384);
    final familyIds = Int32List(rows);
    final riskFlags = Uint8List(rows);
    final seen = Uint8List(families);
    // Exponents are shared by every FP16 value; decode does no per-value pow.
    final powers = List<double>.generate(
      31,
      (i) => math.pow(2, i - 15).toDouble(),
    );
    var position = 0;
    for (var index = 0; index < parts.length; index++) {
      final part = parts[index] as Map;
      final count = _integer(part['rows'], 1, 1024);
      final size = _integer(part['size'], 1, 1100000);
      final payload = payloads[index];
      if (part['file'] != 'personal-neighbors-${index + 1}.json' ||
          part['first_row'] != position ||
          position + count > rows ||
          payload.length != size ||
          sha256.convert(payload).toString() != part['sha256']) {
        throw const FormatException('Neighbor part identity mismatch');
      }
      final data = jsonDecode(utf8.decode(payload)) as Map;
      if (data['version'] != 1 ||
          data['dimensions'] != 384 ||
          data['rows'] != count ||
          data['first_row'] != position) {
        throw const FormatException('Invalid neighbor part');
      }
      final ids = data['family_ids'] as List;
      final flags = data['risk_flags'] as List;
      final raw = base64Decode(data['vectors_le_f16'] as String);
      if (ids.length != count ||
          flags.length != count ||
          raw.length != count * 768) {
        throw const FormatException('Invalid neighbor part length');
      }
      final bytes = ByteData.sublistView(raw);
      for (var row = 0; row < count; row++) {
        final family = _integer(ids[row], 0, families - 1);
        final flag = flags[row];
        if (flag is! bool)
          throw const FormatException('Invalid neighbor label');
        final target = position + row;
        familyIds[target] = family;
        riskFlags[target] = flag ? 1 : 0;
        seen[family] = 1;
        final decoded = Float64List(384);
        var squaredNorm = 0.0;
        for (var col = 0; col < 384; col++) {
          final half = bytes.getUint16((row * 384 + col) * 2, Endian.little);
          final exponent = (half >> 10) & 31;
          if (exponent == 31)
            throw const FormatException('Non-finite neighbor');
          final fraction = half & 1023;
          var value = exponent == 0
              ? fraction * (1.0 / 16777216.0)
              : (1 + fraction / 1024.0) * powers[exponent];
          if ((half & 32768) != 0) value = -value;
          decoded[col] = value;
          squaredNorm += value * value;
        }
        final norm = math.sqrt(squaredNorm);
        if (!norm.isFinite || norm < .99 || norm > 1.01) {
          throw const FormatException('Invalid neighbor normalization');
        }
        for (var col = 0; col < 384; col++) {
          vectors[target * 384 + col] = decoded[col] / norm;
        }
      }
      position += count;
    }
    if (position != rows || seen.contains(0)) {
      throw const FormatException('Missing neighbor rows or families');
    }
    return RiskNeighborVeto._(vectors, familyIds, riskFlags, families);
  }

  NeighborEvidence inspect(List<double> embedding) {
    if (embedding.length != 384) {
      throw const FormatException('Wrong neighbor query size');
    }
    var norm = 0.0;
    for (final value in embedding) {
      if (!value.isFinite)
        throw const FormatException('Non-finite neighbor query');
      norm += value * value;
    }
    if ((norm - 1).abs() > .0001) {
      throw const FormatException('Unnormalized neighbor query');
    }
    final maxima = Float64List(_families)
      ..fillRange(0, _families, double.negativeInfinity);
    final risk = Uint8List(_families);
    for (var row = 0; row < _familyIds.length; row++) {
      var score = 0.0;
      final offset = row * 384;
      for (var col = 0; col < 384; col++) {
        score += embedding[col] * _vectors[offset + col];
      }
      final family = _familyIds[row];
      if (score > maxima[family]) {
        maxima[family] = score;
        risk[family] = _riskFlags[row];
      } else if (score == maxima[family]) {
        // A tied risky example must not be hidden by a translated safe one.
        risk[family] |= _riskFlags[row];
      }
    }
    final selected = <int>[];
    for (var family = 0; family < _families; family++) {
      var index = 0;
      while (index < selected.length &&
          maxima[selected[index]] >= maxima[family]) {
        index++;
      }
      if (index < 3) {
        selected.insert(index, family);
        if (selected.length > 3) selected.removeLast();
      }
    }
    return NeighborEvidence(
      selected.every((family) => risk[family] == 1 && maxima[family] >= .8),
      List.unmodifiable(selected),
      List.unmodifiable(selected.map((family) => maxima[family])),
    );
  }
}

class NeighborEvidence {
  final bool risk;
  final List<int> families;
  final List<double> similarities;
  const NeighborEvidence(this.risk, this.families, this.similarities);
}
