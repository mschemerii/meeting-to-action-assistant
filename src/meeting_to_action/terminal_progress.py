"""Count completed work, not estimated token generation."""
import sys
from time import monotonic


class TerminalProgress:
    def __init__(self, label, total, *, stream=None, enabled=True):
        self.label = label
        self.total = total
        self.stream = stream if stream is not None else sys.stderr
        self.enabled = enabled
        self.started = monotonic()
        self.completed = 0
        self.active = False
        self.tty = self.stream.isatty()

    def update(self, completed, detail="", *, stage=None):
        if not self.enabled:
            return
        self.completed = completed
        fraction = completed / self.total if self.total else 1.0
        filled = int(24 * fraction)
        elapsed = int(monotonic() - self.started)
        line = (f"{self.label} [{'#'*filled}{'-'*(24-filled)}] "
                f"{completed}/{self.total} {fraction:6.1%} | {elapsed}s | {detail}")
        if stage:
            name, done, total = stage
            ratio = done / total if total else 1.0
            n = int(12 * ratio)
            line += f" | {name} [{'#'*n}{'-'*(12-n)}] {done}/{total}"
        if self.tty:
            self.stream.write("\r\x1b[2K" + line)
            self.active = True
        else:
            self.stream.write(line + "\n")
        self.stream.flush()

    def clear(self):
        if self.active:
            self.stream.write("\r\x1b[2K")
            self.stream.flush()
            self.active = False

    def close(self):
        if self.active:
            self.stream.write("\n")
            self.stream.flush()
            self.active = False
