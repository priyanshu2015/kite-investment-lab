"""Render the rotation dashboard in color terminals and plain-text logs."""
import re
from itertools import groupby, zip_longest
from string import ascii_uppercase, digits
from textwrap import shorten

from strategies.rotation.strategy import stage

PALETTE = {
    "Leading": ((105, 227, 168), (18, 38, 36)),
    "Improving": ((103, 210, 250), (18, 33, 48)),
    "Weakening": ((253, 199, 110), (39, 32, 24)),
    "Lagging": ((253, 145, 153), (40, 26, 34)),
}
ORDER = ("Leading", "Improving", "Weakening", "Lagging")
MUTED = (140, 157, 181)
INK = (222, 234, 248)
AXIS = (108, 126, 151)
MARKERS = digits[1:] + ascii_uppercase
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def paint(text, enabled, foreground, background=None, *, bold=False):
    if not enabled:
        return text
    parts = ["1"] if bold else []
    parts.extend(["38", "2", *(str(component) for component in foreground)])
    if background:
        parts.extend(["48", "2", *(str(component) for component in background)])
    return f"\x1b[{';'.join(parts)}m{text}\x1b[0m"


def plot_lines(series, long, short, columns, color, trails):
    width, height = columns - 9, 17
    width -= (width + 1) % 2
    cx, cy = width // 2, height // 2
    x_limit = max(.1, max(abs(x) for _, _, _, _, points in series for x, _ in points) * 1.16)
    y_limit = max(.1, max(abs(y) for _, _, _, _, points in series for _, y in points) * 1.16)

    # Keep small nonzero values on their own side of each axis.
    def offset(value, limit, center):
        distance = max(1, round(abs(value) / limit * center))
        return distance if value > 0 else -distance if value < 0 else 0

    grid = []
    for row in range(height):
        cells = []
        for col in range(width):
            background = PALETTE[stage(col - cx, cy - row)][1]
            char = " "
            if row == cy or col == cx:
                char = "┼" if row == cy and col == cx else "─" if row == cy else "│"
                background = (24, 34, 47)
            cells.append((char, AXIS, background, False))
        grid.append(cells)

    endpoints = {}
    for marker, _, current, _, points in series:
        foreground = PALETTE[current][0]
        cells = [(cx + offset(x, x_limit, cx), cy - offset(y, y_limit, cy)) for x, y in points]
        for (x1, y1), (x2, y2) in zip(cells, cells[1:]):
            steps = max(abs(x2 - x1), abs(y2 - y1), 1)
            for step in range(steps + 1):
                x = round(x1 + (x2 - x1) * step / steps)
                y = round(y1 + (y2 - y1) * step / steps)
                grid[y][x] = ("·", foreground, grid[y][x][2], False)
        endpoint = cells[-1]
        endpoints[endpoint] = ("*", INK) if endpoint in endpoints else (marker, foreground)

    for (x, y), (marker, foreground) in endpoints.items():
        grid[y][x] = (marker, foreground, grid[y][x][2], True)

    def labels(left, right):
        return " " * 8 + paint(left.ljust(cx + 1), color, PALETTE[left][0], bold=True) + paint(
            right.rjust(cx), color, PALETTE[right][0], bold=True
        )

    lines = [
        paint("ROTATION MAP", color, INK, bold=True),
        paint(f"Vertical  {short}-session relative return (%)", color, MUTED),
        labels("Improving", "Leading"),
    ]
    ticks = {0: f"{y_limit:+.1f}", cy: "0", height - 1: f"{-y_limit:+.1f}"}
    for y, row in enumerate(grid):
        line = paint(f"{ticks.get(y, ''):>6}  ", color, MUTED)
        for (foreground, background, bold), cells in groupby(row, key=lambda cell: cell[1:]):
            chars = "".join(cell[0] for cell in cells)
            line += paint(chars, color, foreground, background, bold=bold)
        lines.append(line)
    x_labels = f"{-x_limit:+.1f}".ljust(cx) + "0" + f"{x_limit:+.1f}".rjust(cx)
    key = "Labels show latest points. * marks overlap."
    lines.extend([
        labels("Lagging", "Weakening"),
        paint(" " * 8 + x_labels, color, MUTED),
        paint(f"Horizontal  {long}-session relative return (%)", color, MUTED),
        "",
        paint(key, color, MUTED),
    ])
    if trails:
        lines.append(paint("Dots trace the past 20 trading sessions.", color, MUTED))
    if len(series) > len(MARKERS):
        lines.append(paint("* also marks groups beyond the available labels.", color, MUTED))
    return lines


def standings_lines(series, long, short, width, color):
    name_width = min(38, width - 28)
    title = "LATEST SESSION"
    header = f"{'Group':<{name_width + 4}}{f'{long} sessions':>12}{f'{short} sessions':>12}"
    lines = [paint(title, color, INK, bold=True), paint(header, color, MUTED)]
    for quadrant in ORDER:
        members = [item for item in series if item[2] == quadrant]
        if not members:
            continue
        foreground, background = PALETTE[quadrant]
        lines.append("")
        label = f"{quadrant.upper()}  {len(members)}"
        lines.append(paint(label.ljust(name_width + 28), color, foreground, background, bold=True))
        for marker, name, _, _, points in members:
            x, y = points[-1]
            name = shorten(name, width=name_width, placeholder="…")
            lines.append(
                paint(f" {marker}  ", color, foreground, bold=True)
                + f"{name:<{name_width}}"
                + paint(f"{x:+11.2f}%{y:+11.2f}%", color, INK)
            )
    return lines


def terminal_rotation(histories, long, short, *, columns=80, color=False, trails=False):
    """Show current positions, with optional historical trails for a smaller view."""
    series = []
    for index, (name, history) in enumerate(histories.items()):
        selected = history.iloc[-21::5] if trails else history.tail(1)
        points = list(selected[["rs", "mom"]].itertuples(index=False, name=None))
        marker = MARKERS[index] if index < len(MARKERS) else "*"
        previous = stage(*history[["rs", "mom"]].iloc[-2])
        series.append((marker, name, stage(*points[-1]), previous, points))
    if not series:
        return ""

    columns = max(44, columns)
    wide = columns >= 114
    plot_width = 60 if wide else min(columns, 72)
    chart = plot_lines(series, long, short, plot_width, color, trails)
    standings = standings_lines(series, long, short, columns - plot_width - 3 if wide else columns, color)
    if wide:
        lines = []
        for left, right in zip_longest(chart, standings, fillvalue=""):
            padding = plot_width + 3 - len(ANSI.sub("", left))
            lines.append((left + " " * padding + right).rstrip())
    else:
        lines = [*chart, "", *standings]

    changes = [(name, before, now) for _, name, now, before, _ in series if before != now]
    if changes:
        lines.extend(["", paint("CHANGED SINCE THE PRIOR SESSION", color, INK, bold=True)])
        for name, before, now in changes:
            previous = paint(before, color, PALETTE[before][0])
            current = paint(now, color, PALETTE[now][0], bold=True)
            lines.append(f"  {name}  {previous} → {current}")
    return "\n".join(lines)
