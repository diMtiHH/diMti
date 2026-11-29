import 'dart:convert';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/app_information.dart';
import 'package:universe_lab/cosmic_theme.dart';
import 'package:universe_lab/information_surface.dart';
import 'package:universe_lab/world_data.dart';

import 'world_data_test.dart' show MemoryWorldStore, TestWorldTransport;

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    for (final entry in {
      'Cormorant Garamond': 'CormorantGaramond-Regular',
      'Manrope': 'Manrope-Regular',
      'Literata': 'Literata-Regular',
    }.entries) {
      final font = FontLoader(entry.key)
        ..addFont(rootBundle.load('assets/fonts/${entry.value}.ttf'));
      await font.load();
    }
  });

  Future<WorldController> model({MemoryWorldStore? store}) async {
    final controller = WorldController(
      store: store ?? MemoryWorldStore(),
      transport: TestWorldTransport()..configured = false,
    );
    await controller.load();
    addTearDown(controller.dispose);
    return controller;
  }

  Future<void> show(
    WidgetTester tester,
    WorldController controller,
    InformationSection section, {
    String language = 'ru',
    double scale = 1,
  }) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      MaterialApp(
        theme: cosmicTheme,
        builder: (context, child) => RepaintBoundary(
          key: const ValueKey('information-capture'),
          child: MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: TextScaler.linear(scale)),
            child: child!,
          ),
        ),
        home: AppInformationPage(
          section: section,
          language: language,
          controller: controller,
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> click(WidgetTester tester, Finder finder) async {
    if (finder.evaluate().isEmpty) {
      await tester.scrollUntilVisible(
        finder,
        250,
        scrollable: find.byType(Scrollable).first,
      );
    }
    await tester.ensureVisible(finder);
    await tester.pumpAndSettle();
    await tester.tap(finder);
    await tester.pumpAndSettle();
  }

  for (final language in ['ru', 'en']) {
    testWidgets(
      'information $language titles wrap at 200 percent and idle stays static',
      (tester) async {
        final controller = await model();
        for (final section in InformationSection.values) {
          await show(tester, controller, section, language: language, scale: 2);
          final title = find.byKey(const ValueKey('information-title'));
          expect(
            find.text(informationTitle(section, language)),
            findsOneWidget,
          );
          final bounds = tester.getRect(title);
          expect(bounds.left, greaterThanOrEqualTo(24));
          expect(bounds.right, lessThanOrEqualTo(366));
          expect(tester.widget<Text>(title).maxLines, isNull);
          expect(tester.takeException(), isNull, reason: section.name);
          expect(tester.binding.hasScheduledFrame, isFalse);
          await tester.pump(const Duration(seconds: 10));
          expect(tester.binding.hasScheduledFrame, isFalse);
          await tester.pumpWidget(const SizedBox());
        }
      },
    );
  }

  testWidgets(
    'constellation toggle preserves quiet mode and private data policy',
    (tester) async {
      final store = MemoryWorldStore();
      final controller = await model(store: store);
      await show(
        tester,
        controller,
        InformationSection.accessibility,
        scale: 2,
      );
      expect(
        find.byKey(const ValueKey('information-statistics')),
        findsNothing,
      );
      await click(tester, find.text('Спокойный экран'));
      expect(controller.reduceMotion, isTrue);
      expect(jsonDecode(store.value!)['reduceMotion'], isTrue);
      expect(controller.consent, isFalse);
      final toggle = tester.widget<InformationToggle>(
        find.byKey(const ValueKey('information-quiet-screen')),
      );
      expect(toggle.value, isTrue);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'existing statistics consent can still be withdrawn without a server',
    (tester) async {
      final controller = await model();
      await controller.setConsent(true);
      await show(tester, controller, InformationSection.accessibility);
      await click(tester, find.text('Добровольная статистика'));
      expect(controller.consent, isFalse);
      expect(
        find.byKey(const ValueKey('information-statistics')),
        findsNothing,
      );
      expect((controller.transport as TestWorldTransport).uploads, isEmpty);
    },
  );

  testWidgets(
    'full-width document links and localized back return to settings',
    (tester) async {
      final controller = await model();
      await show(
        tester,
        controller,
        InformationSection.accessibility,
        scale: 2,
      );
      await click(
        tester,
        find.byKey(const ValueKey('information-link-privacy')),
      );
      expect(find.text('Конфиденциальность'), findsOneWidget);
      expect(find.byTooltip('Назад'), findsOneWidget);
      await click(tester, find.byKey(const ValueKey('information-back')));
      // Returning preserves the menu's scroll position. Its large heading is
      // intentionally outside the fixed toolbar and may be lazily off screen.
      expect(
        tester
            .widget<AppInformationPage>(find.byType(AppInformationPage))
            .section,
        InformationSection.accessibility,
      );
      await tester.scrollUntilVisible(
        find.text('Доступность и данные'),
        -300,
        scrollable: find.byType(Scrollable).first,
      );
      await tester.pumpAndSettle();
      expect(find.text('Доступность и данные'), findsOneWidget);
      expect(controller.consent, isFalse);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('render static information surfaces with bundled typography', (
    tester,
  ) async {
    final controller = await model();
    for (final entry in [
      (InformationSection.accessibility, 'ru', 1.0),
      (InformationSection.terms, 'ru', 1.0),
      (InformationSection.accessibility, 'en', 2.0),
    ]) {
      await show(
        tester,
        controller,
        entry.$1,
        language: entry.$2,
        scale: entry.$3,
      );
      expect(tester.takeException(), isNull);
      final boundary = tester.renderObject<RenderRepaintBoundary>(
        find.byKey(const ValueKey('information-capture')),
      );
      await tester.runAsync(() async {
        final picture = await boundary
            .toImage(pixelRatio: 1)
            .timeout(const Duration(seconds: 15));
        try {
          final data = await picture
              .toByteData(format: ui.ImageByteFormat.png)
              .timeout(const Duration(seconds: 15));
          final file = File(
            'build/visual-120/information-${entry.$1.name}-${entry.$2}-${entry.$3}.png',
          );
          await file.parent.create(recursive: true);
          await file.writeAsBytes(data!.buffer.asUint8List());
        } finally {
          picture.dispose();
        }
      });
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
    }
  });
}
