"""Thread-local progress reporting so providers can report without API plumbing."""

from threading import local

_state = local()
# Audiveris logs one "StepMonitoring | <STEP>" line when each step starts.
AUDIVERIS_STEPS = (
    "LOAD", "BINARY", "SCALE", "GRID", "HEADERS", "STEM_SEEDS", "BEAMS", "LEDGERS", "HEADS", "STEMS",
    "REDUCTION", "CUE_BEAMS", "TEXTS", "MEASURES", "CHORDS", "CURVES", "SYMBOLS", "LINKS", "RHYTHMS", "PAGE",
)


def set_reporter(callback) -> None:
    _state.callback = callback


def report(percent: int, label: str, index: int | None = None) -> None:
    callback = getattr(_state, "callback", None)
    if callback:
        callback(percent, label, index)


def active() -> bool:
    return getattr(_state, "callback", None) is not None
