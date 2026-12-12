"""Count completed work, not estimated token generation."""
import sys
import os
import shutil
from time import monotonic
from threading import Event, Lock, Thread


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
        self._lock = Lock()
        self._stop = Event()
        self._thread = None
        self._detail = ""
        self._stage = None

    def update(self, completed, detail="", *, stage=None):
        if not self.enabled:
            return
        with self._lock:
            self.completed = max(0, min(self.total, completed))
            self._detail, self._stage = detail, stage
            self._draw()
            if self.tty and self._thread is None:
                self._thread = Thread(target=self._heartbeat, daemon=True)
                self._thread.start()

    def _heartbeat(self):
        while not self._stop.wait(1):
            with self._lock:
                if self.active:
                    self._draw()

    def _draw(self):
        completed, detail, stage = self.completed, self._detail, self._stage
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
            try:
                columns = os.get_terminal_size(self.stream.fileno()).columns
            except (OSError, ValueError, AttributeError):
                columns = shutil.get_terminal_size((80, 24)).columns
            # Reserve the final column to prevent automatic terminal wrapping.
            limit = max(1, columns - 1)
            if len(line) > limit:
                prefix = f"{self.label} {completed}/{self.total} {fraction:.1%} | {elapsed}s"
                suffix = f" | {name} {done}/{total}" if stage else ""
                middle = f" | {detail}"
                available = limit - len(prefix) - len(suffix)
                line = prefix + (middle[:max(0, available-1)] + "~" if len(middle)>available and available>1 else middle if len(middle)<=available else "") + suffix
                line = line[:limit]
            self.stream.write("\r\x1b[2K" + line)
            self.active = True
        else:
            self.stream.write(line + "\n")
        self.stream.flush()

    def clear(self):
        with self._lock:
            if self.active:
                self.stream.write("\r\x1b[2K")
                self.stream.flush()
                self.active = False

    def close(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        with self._lock:
            if self.active:
                self.stream.write("\n")
                self.stream.flush()
                self.active = False
