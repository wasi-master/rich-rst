"""Small shared helpers: lexer validation, HTML stripping, LaTeX-to-Unicode."""
import functools
from html.parser import HTMLParser
from io import StringIO
from typing import Any, Optional

# Imports from the rich package for the printing
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

# Imports from rich_rst._vendor.docutils package for the parsing


@functools.lru_cache(maxsize=64)
def _is_known_lexer_name(name: str) -> bool:
    """Return whether *name* is a Pygments lexer alias (memoized; the lookup scans every lexer)."""
    try:
        get_lexer_by_name(name)
    except ClassNotFound:
        return False
    return True


def _validate_default_lexer_name(default_lexer: Optional[str]) -> Optional[str]:
    """Validate that ``default_lexer`` is a known Pygments lexer alias."""
    if default_lexer is None:
        return default_lexer
    if not _is_known_lexer_name(default_lexer):
        raise ValueError(f"Unknown Pygments lexer name: {default_lexer!r}")
    return default_lexer


@functools.lru_cache(maxsize=128)
def _lexer_instance(name: str, tab_size: int = 4) -> Any:
    """Return a Pygments lexer for *name*, built once per name.

    Rich's ``Syntax`` looks a lexer name up every time it highlights, and
    ``get_lexer_by_name`` scans every lexer each time; passing it a ready lexer
    skips that.  The options match what ``Syntax`` itself would use, and an
    unknown name gets the plain-text lexer, which is ``Syntax``'s own fallback.
    Lexers keep no state between ``get_tokens`` calls, so sharing one is safe.
    """
    options = {"stripnl": False, "ensurenl": True, "tabsize": tab_size}
    try:
        return get_lexer_by_name(name, **options)
    except ClassNotFound:
        return get_lexer_by_name("text", **options)


def syntax_lexer(name: Any) -> Any:
    """The lexer to hand to ``rich.syntax.Syntax`` for *name* (a name or a lexer).

    ``None`` (no language) gets the plain-text lexer: ``Syntax`` would look
    that one up on every highlight too.
    """
    if name is None:
        return _lexer_instance("text")
    return _lexer_instance(name) if isinstance(name, str) else name


class MLStripper(HTMLParser):
    """Utility class to strip out html for raw html source"""
    def __init__(self):
        super().__init__()
        self.reset()
        self.convert_charrefs = True
        self.text = StringIO()
        # Depth inside <script>/<style>: their contents are code, not text.
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, d: str) -> None:
        if not self._skip_depth:
            self.text.write(d)

    def get_data(self) -> str:
        return self.text.getvalue()


def strip_tags(html: str) -> str:
    s = MLStripper()
    try:
        s.feed(html)
        s.close()
    except Exception:
        return html
    return s.get_data()

# LaTeX-to-Unicode math conversion lives in its own module.
from rich_rst._math import _convert_math_to_unicode  # noqa: E402,F401
