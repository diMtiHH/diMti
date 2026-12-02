import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:universe_lab/question_grammar.dart';

void main() {
  final source = File('test/fixtures/question_grammar_reference.json')
      .readAsStringSync();
  Map fixture() => jsonDecode(source) as Map;

  test(
    'all grammar indicator values match Python, including Cyrillic boundaries',
    () {
      final data = fixture();
      final grammar = QuestionGrammar.fromJson(data['spec']);
      final covered = <String>{};
      for (final row in data['cases'] as List) {
        final result = grammar.encode(row['text'] as String);
        expect(result, row['features'], reason: row['id']);
        for (var i = 0; i < result.length; ++i) {
          covered.add('$i:${result[i]}');
        }
      }
      expect(covered.length, data['covered_feature_values']);
      expect(covered.length, 90);
    },
  );

  test(
    'incompatible grammar dimensions, normalization and regexes fail closed',
    () {
      for (final change in <void Function(Map)>[
        (s) => s['version'] = 1.0,
        (s) => s['version'] = 2,
        (s) => s['encoding'] = 'count',
        (s) => s['normalization'] = 'none',
        (s) => s['patterns'] = [],
        (s) => s['patterns'][0] = s['patterns'][1],
        (s) => s['patterns'][0] = r'\bя\b',
        (s) => s['patterns'][0] = r'\s+',
        (s) => s['patterns'][0] = r'\S+',
        (s) => s['patterns'][0] = '[',
        (s) => s['patterns'][0] = '',
        (s) => s['patterns'][0] = true,
      ]) {
        final spec = fixture()['spec'] as Map;
        change(spec);
        expect(() => QuestionGrammar.fromJson(spec), throwsFormatException);
      }
    },
  );
}
