"""Common colors for the terminal reports."""
import os
import sys

PALETTE = {
    "Leading": ((105, 227, 168), (18, 38, 36)),
    "Improving": ((103, 210, 250), (18, 33, 48)),
    "Weakening": ((253, 199, 110), (39, 32, 24)),
    "Lagging": ((253, 145, 153), (40, 26, 34)),
}
INK = (222, 234, 248)


def paint(text, enabled, foreground, background=None, *, bold=False):
    if not enabled:
        return text
    parts = ["1"] if bold else []
    parts.extend(["38", "2", *(str(component) for component in foreground)])
    if background:
        parts.extend(["48", "2", *(str(component) for component in background)])
    return f"\x1b[{';'.join(parts)}m{text}\x1b[0m"


def terminal_color(mode):
    return mode == "always" or (
        mode == "auto" and sys.stdout.isatty()
        and os.environ.get("TERM") != "dumb" and not os.environ.get("NO_COLOR")
    )
