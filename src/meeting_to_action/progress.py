"""Terminal progress reporting; no inference or benchmark side effects."""
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Event, Lock, Thread
from time import perf_counter
import sys

_sink = ContextVar("benchmark_progress", default=None)


@contextmanager
def progress_scope(callback):
    token = _sink.set(callback)
    try:
        yield
    finally:
        _sink.reset(token)


def notify_progress(stage, current=None, total=None):
    callback = _sink.get()
    if callback is not None:
        callback(stage, current, total)


class TerminalProgress:
    """Show actual completed work and elapsed time, not simulated percentages."""
    def __init__(self, label, total, *, stream=None, clock=perf_counter):
        if total < 0:
            raise ValueError("total must be nonnegative")
        self.label = label
        self.total = total
        self.stream = stream if stream is not None else sys.stderr
        self.clock = clock
        self.started = clock()
        self.completed = 0
        self.errors = 0
        self.stage = "Preparing"
        self.item = ""
        self.tty = self.stream.isatty()
        self.lock = Lock()
        self.stop = Event()
        self.thread = None

    def _render(self):
        width = 20
        filled = self.completed * width // self.total if self.total else width
        percent = 100 * self.completed // self.total if self.total else 100
        elapsed = int(max(0, self.clock() - self.started))
        bar = "#" * filled + "-" * (width - filled)
        return (f"{self.label} [{bar}] {percent:3d}% "
                f"{self.completed}/{self.total} | {elapsed // 60:02d}:{elapsed % 60:02d} "
                f"| errors {self.errors} | {self.item} {self.stage}".rstrip())

    def _display(self, final=False):
        line = self._render()
        if self.tty:
            self.stream.write("\r\033[2K" + line + ("\n" if final else ""))
        else:
            self.stream.write(line + "\n")
        self.stream.flush()

    def _heartbeat(self):
        while not self.stop.wait(1):
            with self.lock:
                self._display()

    def __enter__(self):
        with self.lock:
            self._display()
        if self.tty:
            self.thread = Thread(target=self._heartbeat, daemon=True)
            self.thread.start()
        return self

    def begin(self, item):
        with self.lock:
            self.item = item
            self.stage = "Starting"
            self._display()

    def update(self, stage, current=None, total=None):
        with self.lock:
            self.stage = stage + (f" {current}/{total}" if current is not None and total is not None else "")
            self._display()

    def finish(self, *, error=False):
        with self.lock:
            self.completed = min(self.total, self.completed + 1)
            self.errors += int(error)
            self.stage = "ERROR" if error else "OK"
            self._display()

    def __exit__(self, exc_type, exc, tb):
        self.stop.set()
        if self.thread is not None:
            self.thread.join()
        with self.lock:
            self.item = ""
            self.stage = "Interrupted" if exc_type else ("Complete" if self.completed == self.total else "Stopped")
            self._display(final=True)
        return False
