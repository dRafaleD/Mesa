"""Language selection and message formatting for the Mesa interface."""

from contextlib import contextmanager
from contextvars import ContextVar
import os


_language = ContextVar("mesa_language", default=None)


def language() -> str:
    return _language.get() or ("tr" if os.environ.get("MESA_LANG", "").strip().lower() == "tr" else "en")


@contextmanager
def using_language(value: str):
    token = _language.set(value)
    try:
        yield
    finally:
        _language.reset(token)


def message(english: str, turkish: str, **values) -> str:
    template = turkish if language() == "tr" else english
    return template.format(**values) if values else template
