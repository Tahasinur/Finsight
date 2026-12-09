// Small dependency-free charts (CustomPaint) for the phone screens:
// grouped bars, a line with an optional target, a scatter plot, horizontal
// bars and a weekday strip.

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../format.dart';

const profileColors = {
  'Heavy Consumer': Color(0xFFF87171),
  'Balanced Consumer': Color(0xFFF59E0B),
  'Light Consumer': Color(0xFF10B981),
};

const chartPalette = [
  Color(0xFF0F766E),
  Color(0xFF2DD4BF),
  Color(0xFFF59E0B),
  Color(0xFFF87171),
  Color(0xFF6366F1),
  Color(0xFF84CC16),
  Color(0xFF115E59),
  Color(0xFF64D2C5),
  Color(0xFFFBBF24),
];

String _compactMoney(double value) {
  final abs = value.abs();
  final sign = value < 0 ? '-' : '';
  if (abs >= 1000000) return '$sign\$${(abs / 1000000).toStringAsFixed(1)}M';
  if (abs >= 1000) return '$sign\$${(abs / 1000).toStringAsFixed(abs >= 10000 ? 0 : 1)}k';
  return '$sign\$${abs.toStringAsFixed(0)}';
}

class Series {
  const Series(this.name, this.values, this.color);

  final String name;
  final List<double> values;
  final Color color;
}

class Legend extends StatelessWidget {
  const Legend({super.key, required this.items});

  final Map<String, Color> items;

  @override
  Widget build(BuildContext context) => Wrap(spacing: 14, runSpacing: 4, children: [
        for (final entry in items.entries)
          Row(mainAxisSize: MainAxisSize.min, children: [
            Container(width: 10, height: 10, decoration: BoxDecoration(color: entry.value, shape: BoxShape.circle)),
            const SizedBox(width: 6),
            Text(entry.key, style: Theme.of(context).textTheme.bodySmall),
          ]),
      ]);
}

TextPainter _label(String text, Color color, {double size = 10, double? maxWidth}) {
  final painter = TextPainter(
    text: TextSpan(text: text, style: TextStyle(color: color, fontSize: size)),
    textDirection: TextDirection.ltr,
    maxLines: 1,
    ellipsis: '…',
  );
  painter.layout(maxWidth: maxWidth ?? double.infinity);
  return painter;
}

// ---------------------------------------------------------------- grouped bars

class BarChartView extends StatelessWidget {
  const BarChartView({super.key, required this.labels, required this.series, this.height = 220, this.valueFormat = _compactMoney});

  final List<String> labels;
  final List<Series> series;
  final double height;
  final String Function(double) valueFormat;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      SizedBox(
        height: height,
        width: double.infinity,
        child: CustomPaint(painter: _BarPainter(labels, series, scheme.onSurfaceVariant, scheme.outlineVariant, valueFormat)),
      ),
      if (series.length > 1) ...[const SizedBox(height: 8), Legend(items: {for (final s in series) s.name: s.color})],
    ]);
  }
}

class _BarPainter extends CustomPainter {
  _BarPainter(this.labels, this.series, this.text, this.grid, this.format);

  final List<String> labels;
  final List<Series> series;
  final Color text;
  final Color grid;
  final String Function(double) format;

  @override
  void paint(Canvas canvas, Size size) {
    if (labels.isEmpty) return;
    const left = 44.0, bottom = 22.0, top = 6.0;
    final chartHeight = size.height - bottom - top;
    final chartWidth = size.width - left;
    final maxValue = series.expand((s) => s.values).fold<double>(0, math.max);
    final ceiling = maxValue <= 0 ? 1.0 : maxValue * 1.1;
    final gridPaint = Paint()
      ..color = grid
      ..strokeWidth = 1;
    for (var i = 0; i <= 3; i++) {
      final y = top + chartHeight * (1 - i / 3);
      canvas.drawLine(Offset(left, y), Offset(size.width, y), gridPaint);
      final tick = _label(format(ceiling * i / 3), text);
      tick.paint(canvas, Offset(left - tick.width - 6, y - tick.height / 2));
    }
    final groupWidth = chartWidth / labels.length;
    final barWidth = math.min(18.0, (groupWidth * 0.7) / series.length);
    for (var i = 0; i < labels.length; i++) {
      final groupStart = left + groupWidth * i + (groupWidth - barWidth * series.length) / 2;
      for (var s = 0; s < series.length; s++) {
        final value = i < series[s].values.length ? math.max(0.0, series[s].values[i]) : 0.0;
        final barHeight = chartHeight * value / ceiling;
        final rect = Rect.fromLTWH(groupStart + barWidth * s, top + chartHeight - barHeight, barWidth - 2, barHeight);
        canvas.drawRRect(RRect.fromRectAndCorners(rect, topLeft: const Radius.circular(3), topRight: const Radius.circular(3)), Paint()..color = series[s].color);
      }
      final label = _label(labels[i], text, maxWidth: groupWidth);
      label.paint(canvas, Offset(left + groupWidth * i + (groupWidth - label.width) / 2, size.height - bottom + 6));
    }
  }

  @override
  bool shouldRepaint(covariant _BarPainter old) => old.labels != labels || old.series != series || old.text != text;
}

// ---------------------------------------------------------------- line

class LineChartView extends StatelessWidget {
  const LineChartView({super.key, required this.labels, required this.values, this.target, this.height = 220, this.valueFormat = _compactMoney, this.color});

  final List<String> labels;
  final List<double?> values;
  final double? target;
  final double height;
  final String Function(double) valueFormat;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return SizedBox(
      height: height,
      width: double.infinity,
      child: CustomPaint(painter: _LinePainter(labels, values, target, color ?? scheme.primary, scheme.onSurfaceVariant, scheme.outlineVariant, valueFormat)),
    );
  }
}

class _LinePainter extends CustomPainter {
  _LinePainter(this.labels, this.values, this.target, this.color, this.text, this.grid, this.format);

  final List<String> labels;
  final List<double?> values;
  final double? target;
  final Color color;
  final Color text;
  final Color grid;
  final String Function(double) format;

  @override
  void paint(Canvas canvas, Size size) {
    final present = values.whereType<double>().toList();
    if (present.isEmpty) return;
    const left = 48.0, bottom = 22.0, top = 10.0, right = 8.0;
    final chartHeight = size.height - bottom - top;
    final chartWidth = size.width - left - right;
    var low = [...present, ?target].reduce(math.min);
    var high = [...present, ?target].reduce(math.max);
    if (high == low) {
      high += 1;
      low -= 1;
    }
    final pad = (high - low) * 0.1;
    low -= pad;
    high += pad;
    double yOf(double v) => top + chartHeight * (1 - (v - low) / (high - low));
    double xOf(int i) => left + (values.length == 1 ? chartWidth / 2 : chartWidth * i / (values.length - 1));

    final gridPaint = Paint()..color = grid;
    for (var i = 0; i <= 3; i++) {
      final v = low + (high - low) * i / 3;
      final y = yOf(v);
      canvas.drawLine(Offset(left, y), Offset(size.width - right, y), gridPaint);
      final tick = _label(format(v), text);
      tick.paint(canvas, Offset(left - tick.width - 6, y - tick.height / 2));
    }
    if (target != null) {
      final y = yOf(target!);
      final dash = Paint()
        ..color = const Color(0xFFF59E0B)
        ..strokeWidth = 1.5;
      for (var x = left; x < size.width - right; x += 10) {
        canvas.drawLine(Offset(x, y), Offset(math.min(x + 6, size.width - right), y), dash);
      }
      _label('Target', const Color(0xFFB45309)).paint(canvas, Offset(size.width - right - 36, y - 14));
    }
    final path = Path();
    var started = false;
    for (var i = 0; i < values.length; i++) {
      final v = values[i];
      if (v == null) continue;
      final point = Offset(xOf(i), yOf(v));
      started ? path.lineTo(point.dx, point.dy) : path.moveTo(point.dx, point.dy);
      started = true;
    }
    canvas.drawPath(
        path,
        Paint()
          ..color = color
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.5);
    for (var i = 0; i < values.length; i++) {
      final v = values[i];
      if (v != null) canvas.drawCircle(Offset(xOf(i), yOf(v)), 3.5, Paint()..color = color);
    }
    // Label at most ~6 x positions to avoid overlap.
    final step = math.max(1, (labels.length / 6).ceil());
    for (var i = 0; i < labels.length; i += step) {
      final label = _label(labels[i], text);
      label.paint(canvas, Offset((xOf(i) - label.width / 2).clamp(0, size.width - label.width), size.height - bottom + 6));
    }
  }

  @override
  bool shouldRepaint(covariant _LinePainter old) => old.values != values || old.target != target || old.color != color;
}

// ---------------------------------------------------------------- scatter

class ScatterPoint {
  const ScatterPoint(this.x, this.y, this.color, {this.highlight = false});

  final double x;
  final double y;
  final Color color;
  final bool highlight;
}

class ScatterChartView extends StatelessWidget {
  const ScatterChartView({super.key, required this.points, required this.xLabel, required this.yLabel, this.legend, this.height = 260});

  final List<ScatterPoint> points;
  final String xLabel;
  final String yLabel;
  final Map<String, Color>? legend;
  final double height;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('↑ $yLabel', style: Theme.of(context).textTheme.bodySmall),
      SizedBox(
        height: height,
        width: double.infinity,
        child: CustomPaint(painter: _ScatterPainter(points, scheme.onSurfaceVariant, scheme.outlineVariant, scheme.onSurface)),
      ),
      Align(alignment: Alignment.centerRight, child: Text('$xLabel →', style: Theme.of(context).textTheme.bodySmall)),
      if (legend != null) ...[const SizedBox(height: 6), Legend(items: legend!)],
    ]);
  }
}

class _ScatterPainter extends CustomPainter {
  _ScatterPainter(this.points, this.text, this.grid, this.highlight);

  final List<ScatterPoint> points;
  final Color text;
  final Color grid;
  final Color highlight;

  @override
  void paint(Canvas canvas, Size size) {
    if (points.isEmpty) return;
    const left = 46.0, bottom = 20.0, top = 8.0, right = 10.0;
    final chartHeight = size.height - bottom - top;
    final chartWidth = size.width - left - right;
    (double, double) range(Iterable<double> values) {
      var low = values.reduce(math.min), high = values.reduce(math.max);
      final pad = math.max((high - low) * 0.15, 0.005);
      return (low - pad, high + pad);
    }

    final (xLow, xHigh) = range(points.map((p) => p.x));
    final (yLow, yHigh) = range(points.map((p) => p.y));
    double xOf(double v) => left + chartWidth * (v - xLow) / (xHigh - xLow);
    double yOf(double v) => top + chartHeight * (1 - (v - yLow) / (yHigh - yLow));

    final gridPaint = Paint()..color = grid;
    for (var i = 0; i <= 3; i++) {
      final y = top + chartHeight * i / 3;
      final x = left + chartWidth * i / 3;
      canvas.drawLine(Offset(left, y), Offset(size.width - right, y), gridPaint);
      canvas.drawLine(Offset(x, top), Offset(x, top + chartHeight), gridPaint);
      final yTick = _label(percent(yHigh - (yHigh - yLow) * i / 3), text);
      yTick.paint(canvas, Offset(left - yTick.width - 4, y - yTick.height / 2));
      final xTick = _label(percent(xLow + (xHigh - xLow) * i / 3, digits: 0), text);
      xTick.paint(canvas, Offset((x - xTick.width / 2).clamp(0, size.width - xTick.width), size.height - bottom + 4));
    }
    for (final point in points) {
      final center = Offset(xOf(point.x), yOf(point.y));
      canvas.drawCircle(center, point.highlight ? 8 : 6, Paint()..color = point.color.withValues(alpha: 0.85));
      if (point.highlight) {
        canvas.drawCircle(
            center,
            10,
            Paint()
              ..color = highlight
              ..style = PaintingStyle.stroke
              ..strokeWidth = 2);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _ScatterPainter old) => old.points != points;
}

// ---------------------------------------------------------------- horizontal bars

class HorizontalBars extends StatelessWidget {
  const HorizontalBars({super.key, required this.rows, this.format = moneyWhole, this.limit = 8});

  final List<(String, double)> rows;
  final String Function(double?) format;
  final int limit;

  @override
  Widget build(BuildContext context) {
    final sorted = [...rows]..sort((a, b) => b.$2.compareTo(a.$2));
    final shown = sorted.take(limit).toList();
    final largest = shown.isEmpty || shown.first.$2 <= 0 ? 1.0 : shown.first.$2;
    final scheme = Theme.of(context).colorScheme;
    return Column(children: [
      for (var i = 0; i < shown.length; i++)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 5),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(shown[i].$1, overflow: TextOverflow.ellipsis)),
              Text(format(shown[i].$2), style: const TextStyle(fontWeight: FontWeight.w600)),
            ]),
            const SizedBox(height: 4),
            ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: LinearProgressIndicator(
                value: (shown[i].$2 / largest).clamp(0.0, 1.0),
                minHeight: 8,
                color: chartPalette[i % chartPalette.length],
                backgroundColor: scheme.surfaceContainerHighest,
              ),
            ),
          ]),
        ),
    ]);
  }
}

// ---------------------------------------------------------------- weekday strip

/// Seven columns of dots whose count scales with each day's value.
class WeekdayDots extends StatelessWidget {
  const WeekdayDots({super.key, required this.days, required this.values, required this.color});

  final List<String> days;
  final List<double> values;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final peak = values.fold<double>(0, math.max);
    final peakIndex = peak <= 0 ? -1 : values.indexOf(peak);
    final scheme = Theme.of(context).colorScheme;
    return Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, crossAxisAlignment: CrossAxisAlignment.end, children: [
      for (var i = 0; i < days.length; i++)
        Column(children: [
          for (var dot = 5; dot >= 1; dot--)
            Container(
              width: 10,
              height: 10,
              margin: const EdgeInsets.all(2),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: peak > 0 && values[i] / peak * 5 >= dot - 0.5
                    ? (i == peakIndex ? color : color.withValues(alpha: 0.5))
                    : scheme.surfaceContainerHighest,
              ),
            ),
          const SizedBox(height: 4),
          Text(days[i], style: TextStyle(fontSize: 11, fontWeight: i == peakIndex ? FontWeight.w700 : FontWeight.w400)),
        ]),
    ]);
  }
}
