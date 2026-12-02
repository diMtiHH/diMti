import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

import '../lib/risk_neighbor_veto.dart';

void main(List<String> args) {
  if (args.length < 2 || args.length > 3)
    throw ArgumentError('Expected bank directory, corpus and optional report');
  final directory = Directory(args[0]);
  final spec = jsonDecode(
    File('${directory.path}/descriptor.json').readAsStringSync(),
  ) as Map<String, dynamic>;
  final bank = RiskNeighborVeto.fromParts(spec, [
    for (final part in spec['parts'])
      File('${directory.path}/${part['file']}').readAsBytesSync(),
  ]);
  final corpus = jsonDecode(File(args[1]).readAsStringSync()) as Map;
  var maximumError = 0.0;
  final watch = Stopwatch()..start();
  for (final row in corpus['cases']) {
    final value = bank.inspect((row['embedding'] as List).cast<double>());
    if (value.risk != row['risk'] ||
        jsonEncode(value.families) != jsonEncode(row['families'])) {
      throw StateError('Neighbor decision mismatch: ${row['id']}');
    }
    for (var i = 0; i < 3; i++) {
      final difference =
          (value.similarities[i] - (row['similarities'][i] as num)).abs();
      if (difference > maximumError) maximumError = difference;
      if (difference > 1e-6)
        throw StateError('Neighbor score mismatch: ${row['id']}');
    }
  }
  print(
    jsonEncode({
      'passed': true,
      'cases': (corpus['cases'] as List).length,
      'maximum_score_error': maximumError,
      'elapsed_ms': watch.elapsedMilliseconds,
    }),
  );
  if (args.length == 3) {
    final destination = File(args[2]);
    if (destination.existsSync())
      throw StateError('Preserve the first parity report');
    final result = {
      'protocol': corpus['protocol'] ?? 'personal-v14-full-neighbor-parity-v1',
      'passed': true,
      'cases': (corpus['cases'] as List).length,
      'maximum_score_error': maximumError,
      'descriptor_sha256': sha256
          .convert(File('${directory.path}/descriptor.json').readAsBytesSync())
          .toString(),
      'corpus_sha256': sha256
          .convert(File(args[1]).readAsBytesSync())
          .toString(),
      'ordered_ids_sha256': sha256
          .convert(
            utf8.encode(
              '${jsonEncode((corpus['cases'] as List).map((row) => row['id']).toList())}\n',
            ),
          )
          .toString(),
      'dart_recipe_sha256': sha256
          .convert(
            File.fromUri(
              Platform.script.resolve('../lib/risk_neighbor_veto.dart'),
            ).readAsBytesSync(),
          )
          .toString(),
    };
    destination.writeAsStringSync(
      '${const JsonEncoder.withIndent('  ').convert(result)}\n',
    );
  }
}
