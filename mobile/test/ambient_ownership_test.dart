import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:universe_lab/ambient_audio.dart';

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();
  final messenger = binding.defaultBinaryMessenger;
  late List<MethodCall> calls;
  final backends = <IosAmbientBackend>[];
  IosAmbientBackend backend() {
    final value = IosAmbientBackend();
    backends.add(value);
    return value;
  }

  Future<void> sync(AmbientController controller, String environment) =>
      controller.sync(
        enabled: true,
        environment: environment,
        active: true,
        capturingSpeech: false,
      );

  setUp(() {
    calls = [];
    messenger.setMockMethodCallHandler(IosAmbientBackend.channel, (call) async {
      calls.add(call);
      return null;
    });
  });
  tearDown(() async {
    for (final value in backends) value.dispose();
    backends.clear();
    await Future<void>.delayed(Duration.zero);
    messenger.setMockMethodCallHandler(IosAmbientBackend.channel, null);
  });

  test(
    'replacement retires old audio even when its new preference is silent',
    () async {
      final first = backend();
      var interruptions = 0;
      final subscription = first.interruptions.listen((_) => interruptions++);
      await first.play('aurora');
      backend();
      expect(interruptions, 0, reason: 'Never notify UI during construction');
      await Future<void>.delayed(Duration.zero);
      expect(calls.map((call) => call.method), ['play', 'stop']);
      expect(interruptions, 1);
      await expectLater(first.play('stars'), throwsStateError);
      await expectLater(first.cue('touch'), throwsStateError);
      await first.stop();
      expect(calls.map((call) => call.method), ['play', 'stop']);
      await subscription.cancel();
    },
  );

  test(
    'same-turn old disposal cancels its deferred retirement event',
    () async {
      final first = backend();
      var interruptions = 0;
      final subscription = first.interruptions.listen((_) => interruptions++);
      await first.play('aurora');
      final second = backend();
      expect(interruptions, 0);
      first.dispose();
      await Future<void>.delayed(Duration.zero);
      expect(interruptions, 0);
      expect(calls.map((call) => call.method), ['play', 'stop']);
      await second.play('stars');
      expect(calls.map((call) => call.method), ['play', 'stop', 'play']);
      await subscription.cancel();
    },
  );

  test(
    'late old play and disposal cannot stop the replacement controller',
    () async {
      final reply = Completer<void>();
      messenger.setMockMethodCallHandler(IosAmbientBackend.channel, (
        call,
      ) async {
        calls.add(call);
        if (call.method == 'play' &&
            call.arguments['environment'] == 'aurora') {
          await reply.future;
        }
        return null;
      });
      final old = AmbientController(backend: backend());
      final oldStart = sync(old, 'aurora');
      await Future<void>.delayed(Duration.zero);
      final replacementBackend = backend();
      final replacement = AmbientController(backend: replacementBackend);
      await sync(replacement, 'stars');
      expect(replacement.playing, isTrue);
      expect(old.playing, isFalse);
      old.dispose();
      reply.complete();
      await oldStart;
      await Future<void>.delayed(Duration.zero);
      expect(calls.map((call) => call.method), ['play', 'stop', 'play']);
      expect(calls.last.arguments, {'environment': 'stars'});
      expect(replacement.playing, isTrue);
      await replacement.cue('touch');
      expect(calls.last.method, 'cue');
      replacement.dispose();
      await Future<void>.delayed(Duration.zero);
      expect(calls.last.method, 'stop');
    },
  );

  test('old disposal preserves the current interruption handler', () async {
    final first = backend();
    final second = backend();
    var interruptions = 0;
    final subscription = second.interruptions.listen((_) => interruptions++);
    first.dispose();
    await messenger.handlePlatformMessage(
      IosAmbientBackend.channel.name,
      IosAmbientBackend.channel.codec.encodeMethodCall(
        const MethodCall('ambientEvent', {'type': 'interrupted'}),
      ),
      null,
    );
    expect(interruptions, 1);
    await second.play('gravity');
    expect(calls.last.arguments, {'environment': 'gravity'});
    await subscription.cancel();
  });

  test('a disposed backend cannot restart native playback', () async {
    final value = backend();
    value.dispose();
    await expectLater(value.play('aurora'), throwsStateError);
    await expectLater(value.cue('reveal'), throwsStateError);
    await value.stop();
    expect(calls, isEmpty);
  });
}
