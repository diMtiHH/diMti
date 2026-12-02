import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:universe_lab/question_focus.dart';
import 'package:universe_lab/question_grammar.dart';

void main() {
  final artifact = jsonDecode(
    File('assets/stage2/personal-filter.json').readAsStringSync(),
  ) as Map;
  final focus = QuestionFocus.fromJson(artifact['focus_features']);
  final grammar = QuestionGrammar.fromJson(artifact['grammar_features']);

  test('additional structure recognizes a short question after context', () {
    for (final (full, last) in [
      (
        'У меня есть время для отдыха. Послушать аудиокнигу?',
        'Послушать аудиокнигу?',
      ),
      ('I have finished my chores! Should I read?', 'Should I read?'),
      ('Привет...\nПойти мне спать?', 'Пойти мне спать?'),
      ('Контекст.\u0085Послушать музыку?', 'Послушать музыку?'),
    ]) {
      expect(focus.encode(full), grammar.encode(last));
    }
    expect(
      focus.encode('Should I read a novel?'),
      grammar.encode('Should I read a novel?'),
    );
    expect(focus.encode(''), grammar.encode(''));
  });

  test(
    'dropping full text or authorizing from a focused phrase is incompatible',
    () {
      final spec = (artifact['focus_features'] as Map).cast<String, dynamic>();
      for (final (key, value) in [
        ('original_text_retained', false),
        ('may_authorize', true),
        ('selection', 'safe-fragment'),
        ('version', 1.0),
      ]) {
        expect(
          () => QuestionFocus.fromJson({...spec, key: value}),
          throwsFormatException,
        );
      }
    },
  );
}
