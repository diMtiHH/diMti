import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'aura_renderer.dart';
import 'aura_ui.dart';
import 'world_catalog.dart';
import 'world_data.dart';

class WorldPage extends StatefulWidget {
  final WorldController controller;
  final String language, background;
  final bool active;
  final ValueChanged<WorldTopic> onSelect;
  const WorldPage({
    super.key,
    required this.controller,
    required this.language,
    required this.background,
    required this.active,
    required this.onSelect,
  });
  @override
  State<WorldPage> createState() => _WorldPageState();
}

class _WorldPageState extends State<WorldPage> {
  String _period = 'day';
  bool _ownLanguage = true, _busy = false;
  String t(String ru, String en) => widget.language == 'ru' ? ru : en;
  String get _filter => _ownLanguage ? widget.language : 'all';
  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_changed);
  }

  void _changed() {
    if (mounted) setState(() {});
  }

  @override
  void didUpdateWidget(WorldPage old) {
    super.didUpdateWidget(old);
    if (widget.active && (!old.active || old.language != widget.language)) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && widget.active) unawaited(_refresh());
      });
    }
  }

  Future<void> _refresh() async {
    if (_busy || !widget.controller.loaded) return;
    setState(() => _busy = true);
    await widget.controller.refresh(_period, _filter);
    if (mounted) setState(() => _busy = false);
  }

  Widget _choice(String label, bool selected, VoidCallback action) => Semantics(
    selected: selected,
    child: TextButton(
      onPressed: _busy ? null : action,
      style: TextButton.styleFrom(
        foregroundColor: selected
            ? const Color(0xffeef3f5)
            : const Color(0xffa4b5c0),
        minimumSize: const Size(48, 44),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
        backgroundColor: selected
            ? auraAccent(widget.background).withValues(alpha: .08)
            : Colors.transparent,
        side: BorderSide(
          color: selected
              ? auraAccent(widget.background).withValues(alpha: .35)
              : const Color(0xffa4b5c0).withValues(alpha: .15),
          width: .6,
        ),
        shape: const StadiumBorder(),
        splashFactory: NoSplash.splashFactory,
      ),
      child: Text(label, textAlign: TextAlign.center),
    ),
  );
  Widget _topic(WorldTopic topic, {int? count}) => DecoratedBox(
    decoration: BoxDecoration(
      border: Border(
        bottom: BorderSide(
          color: auraAccent(widget.background).withValues(alpha: .16),
          width: .6,
        ),
      ),
    ),
    child: TextButton(
      key: ValueKey('${count == null ? 'catalog' : 'ranking'}-${topic.id}'),
      onPressed: () => widget.onSelect(topic),
      style: TextButton.styleFrom(
        padding: const EdgeInsets.symmetric(vertical: 22, horizontal: 2),
        alignment: Alignment.centerLeft,
        shape: const RoundedRectangleBorder(),
        splashFactory: NoSplash.splashFactory,
        overlayColor: auraAccent(widget.background).withValues(alpha: .08),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                ExcludeSemantics(
                  child: Text(
                    '${(worldCatalog.indexOf(topic) + 1).toString().padLeft(2, '0')}  /  ${t('ВОПРОС', 'QUESTION')}',
                    style: TextStyle(
                      fontFamily: 'Manrope',
                      fontSize: 10,
                      letterSpacing: 1.6,
                      color: auraAccent(widget.background)
                          .withValues(alpha: .8),
                    ),
                  ),
                ),
                const SizedBox(height: 9),
                Text(
                  topic.text(widget.language),
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(
                    fontFamily: 'Cormorant Garamond',
                    fontSize: 25,
                    fontWeight: FontWeight.w400,
                    height: 1.25,
                    color: const Color(0xffeef3f5),
                  ),
                ),
                if (count != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    '≈ $count',
                    semanticsLabel: t(
                      'Около $count вопросов',
                      'About $count questions',
                    ),
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      fontFamily: 'Manrope',
                      color: const Color(0xffa4b5c0),
                    ),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(width: 18),
          AuraIcon(
            kind: AuraIconKind.arrowRight,
            color: auraAccent(widget.background).withValues(alpha: .8),
            size: 20,
          ),
        ],
      ),
    ),
  );

  Widget _notice(String message, {String? title}) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 18),
    child: DecoratedBox(
      decoration: BoxDecoration(
        border: Border(
          left: BorderSide(
            color: auraAccent(widget.background).withValues(alpha: .45),
            width: 1,
          ),
        ),
      ),
      child: Padding(
        padding: const EdgeInsets.only(left: 18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (title != null) ...[
              Text(title, style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: 8),
            ],
            Text(
              message,
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                fontFamily: 'Manrope',
                height: 1.6,
                color: const Color(0xffa4b5c0),
              ),
            ),
          ],
        ),
      ),
    ),
  );
  @override
  Widget build(BuildContext context) {
    final base = Theme.of(context);
    final text = base.textTheme;
    return Theme(
      data: base.copyWith(
        textTheme: text
            .apply(fontFamily: 'Manrope')
            .copyWith(
              headlineLarge: text.headlineLarge,
              headlineSmall: text.headlineSmall,
              titleLarge: text.titleLarge,
            ),
      ),
      child: Builder(builder: _content),
    );
  }

  Widget _content(BuildContext context) {
    final model = widget.controller;
    final snapshot = model.cache['$_period/$_filter'];
    final showStatistics = model.transport.configured || model.cache.isNotEmpty;
    final text = Theme.of(context).textTheme;
    return Align(
      alignment: Alignment.topCenter,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 680),
        child: ListView(
          key: const ValueKey('world-page'),
          padding: const EdgeInsets.fromLTRB(28, 14, 28, 32),
          children: [
            Text(
              t('СОЗВЕЗДИЕ ВОПРОСОВ', 'A CONSTELLATION OF QUESTIONS'),
              style: text.labelSmall?.copyWith(
                fontFamily: 'Manrope',
                fontSize: 10,
                letterSpacing: 1.6,
                height: 1.5,
                color: auraAccent(widget.background),
              ),
            ),
            const SizedBox(height: 14),
            Semantics(
              header: true,
              child: Text(
                t('Что волнует мир', 'What moves the world'),
                style: text.headlineLarge?.copyWith(fontSize: 34, height: 1.12),
              ),
            ),
            const SizedBox(height: 10),
            Text(
              t(
                'Общие темы. Личные решения.',
                'Shared themes. Personal choices.',
              ),
              style: text.bodySmall,
            ),
            SizedBox(
              height: 108,
              child: ExcludeSemantics(
                child: RepaintBoundary(
                  child: CustomPaint(
                    key: const ValueKey('world-constellation'),
                    painter: _WorldConstellation(auraAccent(widget.background)),
                  ),
                ),
              ),
            ),
            if (!model.loaded)
              _notice(
                t(
                  'Загружаем сохранённые настройки. Примеры уже доступны.',
                  'Loading saved preferences. The examples are already available.',
                ),
              ),
            if (showStatistics) ...[
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final entry in [
                    ('day', t('Сутки', 'Day')),
                    ('week', t('Неделя', 'Week')),
                    ('month', t('Месяц', 'Month')),
                  ])
                    _choice(entry.$2, _period == entry.$1, () {
                      setState(() => _period = entry.$1);
                      unawaited(_refresh());
                    }),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  _choice(t('На моём языке', 'My language'), _ownLanguage, () {
                    setState(() => _ownLanguage = true);
                    unawaited(_refresh());
                  }),
                  _choice(t('Весь мир', 'Worldwide'), !_ownLanguage, () {
                    setState(() => _ownLanguage = false);
                    unawaited(_refresh());
                  }),
                ],
              ),
              const SizedBox(height: 18),
              if (snapshot != null) ...[
                if (snapshot.testing)
                  _notice(
                    t(
                      'Тестовые данные сервера — не статистика людей',
                      'Server test data — not community statistics',
                    ),
                  ),
                Text(
                  '${t('По данным за полные дни до', 'Complete days through')} ${snapshot.through}',
                  style: text.bodySmall,
                ),
                if (model.offline)
                  _notice(
                    t(
                      'Сеть недоступна. Показана сохранённая статистика.',
                      'Offline. Showing saved statistics.',
                    ),
                  ),
                const SizedBox(height: 18),
                for (final item in snapshot.items)
                  _topic(item.$1, count: item.$2),
                if (snapshot.items.isEmpty)
                  _notice(
                    t(
                      'Пока недостаточно данных для публикации.',
                      'There is not enough data to publish yet.',
                    ),
                    title: t('Ещё немного тишины', 'A little more quiet'),
                  ),
              ] else
                _notice(
                  model.transport.configured
                      ? t(
                          'Статистика пока недоступна. Каталог работает без сети.',
                          'Statistics are unavailable. The catalog works offline.',
                        )
                      : t(
                          'Сервис статистики ещё не подключён. Здесь нет вымышленных счётчиков.',
                          'The statistics service is not connected yet. No invented counts are shown.',
                        ),
                ),
              if (model.transport.configured)
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton(
                    onPressed: _busy ? null : _refresh,
                    child: Text(
                      _busy
                          ? t('Обновляем…', 'Updating…')
                          : t('Обновить', 'Refresh'),
                    ),
                  ),
                ),
              const SizedBox(height: 12),
              Text(
                t(
                  'Считаются вопросы, не люди. Публикация от 10 вопросов за завершённые дни; числа округлены вниз до 5.',
                  'Counts refer to questions, not people. Publication starts at 10 questions across completed days; counts round down to 5.',
                ),
                style: text.bodySmall,
              ),
            ],
            const SizedBox(height: 30),
            Row(
              children: [
                Container(
                  width: 26,
                  height: 1,
                  color: auraAccent(widget.background).withValues(alpha: .6),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    t('ДОСТУПНО БЕЗ СЕТИ', 'AVAILABLE OFFLINE'),
                    style: text.labelSmall?.copyWith(
                      fontFamily: 'Manrope',
                      fontSize: 10,
                      height: 1.5,
                      letterSpacing: 1.2,
                      color: const Color(0xffa4b5c0),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            Semantics(
              header: true,
              child: Text(
                t('Каталог для вдохновения', 'A little inspiration'),
                style: text.headlineSmall,
              ),
            ),
            const SizedBox(height: 10),
            Text(
              t(
                'Выбери близкий пример или напиши свой вопрос. Касание откроет редактор; ответ появится после подтверждения и проверки. Все примеры доступны без сети.',
                'Choose a starting point or write your own question. Tap to open the editor; an answer follows confirmation and a safety check. Every example is available offline.',
              ),
              style: text.bodySmall,
            ),
            const SizedBox(height: 10),
            for (final topic in worldCatalog) _topic(topic),
            if (model.failed)
              _notice(
                t(
                  'Кеш или настройки данных недоступны. Сбор остановлен.',
                  'Cache or data settings are unavailable. Collection is stopped.',
                ),
              ),
            const SizedBox(height: 24),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    widget.controller.removeListener(_changed);
    super.dispose();
  }
}

/// A quiet map of the eight catalog prompts, rendered as native vector lines.
/// It is decorative, contains no popularity data, and schedules no frames.
class _WorldConstellation extends CustomPainter {
  final Color accent;
  const _WorldConstellation(this.accent);
  @override
  void paint(Canvas canvas, Size size) {
    final points =
        <Offset>[
              const Offset(.02, .67),
              const Offset(.17, .36),
              const Offset(.32, .59),
              const Offset(.46, .21),
              const Offset(.59, .48),
              const Offset(.73, .31),
              const Offset(.85, .62),
              const Offset(.98, .43),
            ]
            .map(
              (point) => Offset(point.dx * size.width, point.dy * size.height),
            )
            .toList();
    final path = Path()..moveTo(points.first.dx, points.first.dy);
    for (final point in points.skip(1)) path.lineTo(point.dx, point.dy);
    canvas.drawPath(
      path,
      Paint()
        ..color = accent.withValues(alpha: .23)
        ..style = PaintingStyle.stroke
        ..strokeWidth = .65,
    );
    for (var i = 0; i < points.length; i++) {
      canvas.drawCircle(
        points[i],
        i == 3 ? 2.5 : 1.35,
        Paint()..color = accent.withValues(alpha: i == 3 ? .9 : .55),
      );
    }
    canvas.drawCircle(
      points[3],
      7,
      Paint()
        ..color = accent.withValues(alpha: .2)
        ..style = PaintingStyle.stroke
        ..strokeWidth = .6,
    );
  }

  @override
  bool shouldRepaint(_WorldConstellation oldDelegate) =>
      oldDelegate.accent != accent;
}
