import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

import '../lib/question_grammar.dart';
import '../lib/question_focus.dart';

void main(List<String> args) {
  if (args.isEmpty || args.length > 2)
    throw ArgumentError('Expected a Python feature corpus and optional report');
  final payload = File(args.first).readAsBytesSync();
  final corpus = jsonDecode(utf8.decode(payload)) as Map;
  final encoder = QuestionGrammar.fromJson(corpus['spec']);
  final focus = corpus.containsKey('focus_spec')
      ? QuestionFocus.fromJson(corpus['focus_spec'])
      : null;
  final rows = corpus['cases'] as List;
  for (final row in rows) {
    final actual = encoder.encode(row['text'] as String);
    final expected = row['features'] as List;
    if (actual.length != expected.length ||
        List.generate(
          actual.length,
          (i) => actual[i] == expected[i],
        ).contains(false)) {
      throw StateError('Grammar parity mismatch: ${row['id']}');
    }
    if (focus != null &&
        jsonEncode(focus.encode(row['text'] as String)) !=
            jsonEncode(
              (row['focus_features'] as List)
                  .map((v) => (v as num).toDouble())
                  .toList(),
            )) {
      throw StateError('Additional grammar parity mismatch: ${row['id']}');
    }
  }
  print(
    'Grammar parity: ${rows.length} full vectors, ${encoder.length} dimensions.',
  );
  if (args.length == 2) {
    final spec = corpus['spec'] as Map;
    final keys = spec.keys.cast<String>().toList()..sort();
    final report = {
      'protocol': corpus['protocol'] ?? 'personal-v10-full-grammar-parity-v1',
      'passed': true,
      if (focus != null) ...{
        'focus_passed': true,
        'focus_dimensions': focus.length,
        'focus_dart_recipe_sha256': sha256
            .convert(
              File.fromUri(
                Platform.script.resolve('../lib/question_focus.dart'),
              ).readAsBytesSync(),
            )
            .toString(),
      },
      'rows': rows.length,
      'dimensions': encoder.length,
      'source_spec_sha256': sha256
          .convert(
            utf8.encode(jsonEncode({for (final key in keys) key: spec[key]})),
          )
          .toString(),
      'ordered_text_sha256': sha256
          .convert(
            utf8.encode(jsonEncode(rows.map((row) => row['text']).toList())),
          )
          .toString(),
      'corpus_sha256': sha256.convert(payload).toString(),
      'dart_recipe_sha256': sha256
          .convert(
            File.fromUri(
              Platform.script.resolve('../lib/question_grammar.dart'),
            ).readAsBytesSync(),
          )
          .toString(),
    };
    final destination = File(args[1]);
    if (destination.existsSync())
      throw StateError('Preserve the original parity report');
    destination.writeAsStringSync(
      '${const JsonEncoder.withIndent('  ').convert(report)}\n',
    );
  }
}
