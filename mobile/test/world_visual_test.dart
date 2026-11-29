import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/cosmic_theme.dart';
import 'package:universe_lab/world_catalog.dart';
import 'package:universe_lab/world_data.dart';
import 'package:universe_lab/world_page.dart';

import 'world_data_test.dart' show MemoryWorldStore, TestWorldTransport;

class _DelayedTransport extends TestWorldTransport {
  final reply = Completer<WorldSnapshot>();
  @override
  Future<WorldSnapshot> ranking(String period, String language) => reply.future;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    for (final (family, prefix, weights) in [
      ('Manrope', 'Manrope', ['Regular', 'Medium']),
      (
        'Cormorant Garamond',
        'CormorantGaramond',
        ['Light', 'Regular', 'Medium', 'SemiBold'],
      ),
    ]) {
      final loader = FontLoader(family);
      for (final weight in weights) {
        loader.addFont(rootBundle.load('assets/fonts/$prefix-$weight.ttf'));
      }
      await loader.load();
    }
  });

  Future<void> show(
    WidgetTester tester,
    WorldController model, {
    String language = 'ru',
    bool compact = false,
    ValueChanged<WorldTopic>? onSelect,
  }) async {
    tester.view.physicalSize = compact
        ? const Size(320, 568)
        : const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    // A static host isolates the catalog from the shell's separately tested
    // background renderer. Capture is the real catalog, not a design mockup.
    await tester.pumpWidget(
      MaterialApp(
        theme: cosmicTheme,
        home: MediaQuery(
          data: MediaQueryData(
            textScaler: TextScaler.linear(compact ? 2 : 1),
            disableAnimations: true,
          ),
          child: RepaintBoundary(
            key: const ValueKey('world-capture'),
            child: DecoratedBox(
              decoration: const BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    Color(0xff071219),
                    Color(0xff050c13),
                    Color(0xff071410),
                  ],
                ),
              ),
              child: Scaffold(
                backgroundColor: Colors.transparent,
                body: WorldPage(
                  controller: model,
                  language: language,
                  background: 'aurora',
                  active: true,
                  onSelect: onSelect ?? (_) {},
                ),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> reach(WidgetTester tester, Finder target) async {
    if (target.evaluate().isEmpty) {
      await tester.scrollUntilVisible(
        target,
        260,
        scrollable: find.byType(Scrollable).first,
      );
    }
    await tester.ensureVisible(target);
    await tester.pumpAndSettle();
  }

  Future<void> capture(WidgetTester tester, String name) async {
    if (!const bool.fromEnvironment('CAPTURE_VISUALS')) return;
    final boundary = tester.renderObject<RenderRepaintBoundary>(
      find.byKey(const ValueKey('world-capture')),
    );
    await tester.runAsync(() async {
      final image = await boundary
          .toImage(pixelRatio: 2)
          .timeout(const Duration(seconds: 15));
      try {
        final png = await image
            .toByteData(format: ui.ImageByteFormat.png)
            .timeout(const Duration(seconds: 15));
        final output = File('build/visual-120/world-$name.png');
        await output.parent.create(recursive: true);
        await output.writeAsBytes(png!.buffer.asUint8List());
      } finally {
        image.dispose();
      }
    });
  }

  for (final language in ['ru', 'en']) {
    for (final compact in [false, true]) {
      testWidgets(
        'catalog $language compact=$compact stays readable and selects only the requested prompt',
        (tester) async {
          final store = MemoryWorldStore();
          final api = TestWorldTransport()..configured = false;
          final model = WorldController(store: store, transport: api);
          await model.load();
          addTearDown(model.dispose);
          WorldTopic? selected;
          await show(
            tester,
            model,
            language: language,
            compact: compact,
            onSelect: (topic) => selected = topic,
          );
          expect(tester.takeException(), isNull);
          expect(find.textContaining('≈'), findsNothing);
          expect(find.text(language == 'ru' ? 'Сутки' : 'Day'), findsNothing);
          await capture(tester, '$language-${compact ? 'compact' : 'iphone'}');
          final target = find.byKey(
            ValueKey('catalog-${worldCatalog.last.id}'),
          );
          await reach(tester, target);
          final rect = tester.getRect(target);
          expect(rect.left, greaterThanOrEqualTo(0));
          expect(rect.right, lessThanOrEqualTo(tester.view.physicalSize.width));
          expect(rect.height, greaterThanOrEqualTo(44));
          await tester.tap(target);
          await tester.pumpAndSettle();
          expect(selected, same(worldCatalog.last));
          expect(store.writes, isEmpty);
          expect(api.uploads, isEmpty);
          expect(tester.takeException(), isNull);
          expect(
            tester.binding.hasScheduledFrame,
            isFalse,
            reason: 'The catalog itself must not keep a decorative animation alive.',
          );
          await tester.pumpWidget(const SizedBox());
        },
      );
    }
  }

  testWidgets(
    'large saved count fits at 200 percent and stays explicitly approximate',
    (tester) async {
      final store = MemoryWorldStore();
      final api = TestWorldTransport()..configured = false;
      final model = WorldController(
        store: store,
        transport: api,
        personalBuild: false,
      );
      await model.load();
      model.cache['day/en'] = WorldSnapshot('day', 'en', '2026-11-28', false, [
        (worldCatalog.first, 15999999995),
      ]);
      model.offline = true;
      addTearDown(model.dispose);
      WorldTopic? selected;
      await show(
        tester,
        model,
        language: 'en',
        compact: true,
        onSelect: (topic) => selected = topic,
      );
      final target = find.byKey(ValueKey('ranking-${worldCatalog.first.id}'));
      await reach(tester, target);
      expect(find.text('≈ 15999999995'), findsOneWidget);
      expect(tester.takeException(), isNull);
      await capture(tester, 'large-count');
      await tester.tap(target);
      await tester.pumpAndSettle();
      expect(selected, same(worldCatalog.first));
      expect(store.writes, isEmpty);
      expect(api.uploads, isEmpty);
      await tester.pumpWidget(const SizedBox());
    },
  );

  testWidgets(
    'refresh remains visibly busy then shows a truthful empty state',
    (tester) async {
      final model = WorldController(
        store: MemoryWorldStore(),
        transport: _DelayedTransport(),
        personalBuild: false,
      );
      await model.load();
      addTearDown(model.dispose);
      await show(tester, model, language: 'en');
      await reach(tester, find.text('Refresh'));
      await tester.tap(find.text('Refresh'));
      await tester.pump();
      expect(find.text('Updating…'), findsOneWidget);
      expect(
        tester
            .widget<TextButton>(
              find.ancestor(
                of: find.text('Updating…'),
                matching: find.byType(TextButton),
              ),
            )
            .onPressed,
        isNull,
      );
      (model.transport as _DelayedTransport).reply.complete(
        WorldSnapshot('day', 'en', '2026-11-28', false, []),
      );
      await tester.pumpAndSettle();
      await reach(
        tester,
        find.text('There is not enough data to publish yet.'),
      );
      expect(find.textContaining('≈'), findsNothing);
      expect(tester.takeException(), isNull);
      await capture(tester, 'empty-statistics');
      await tester.pumpWidget(const SizedBox());
    },
  );
}
