"""Terminal background detection and the light-background palette.

rich-rst's default colours assume a dark terminal: white quote text, a
near-black background behind inline literals, yellow list markers.  On a
light terminal those are hard or impossible to read, so ``background="light"``
swaps in the defaults below.  A style defined in the console's theme still
takes precedence over either palette.
"""

import os
import re
import sys
import time
from typing import Dict, Literal, Optional, Tuple

#: Code theme used for code blocks on a light background.
LIGHT_CODE_THEME = 'default'
#: Code theme used for code blocks on a dark background.
DARK_CODE_THEME = 'monokai'

#: Default values for style names on a light background.
LIGHT_STYLE_DEFAULTS: Dict[str, str] = {
    'restructuredtext.blockquote_text': 'default',
    'restructuredtext.blockquote_attribution_text': 'grey35',
    'restructuredtext.blockquote_attribution_marker': 'magenta',
    'restructuredtext.inline_codeblock': 'grey15 on grey89',
    'restructuredtext.citation_border': 'grey50',
    'restructuredtext.citation_reference': 'grey42',
    'restructuredtext.footnote_border': 'grey50',
    'restructuredtext.footnote_reference': 'grey42',
    'restructuredtext.footer_border': 'grey50',
    'restructuredtext.literal_block_border': 'grey50',
    'restructuredtext.literalinclude': 'grey50',
    'restructuredtext.bullet_list_marker': 'bold dark_orange3',
    'restructuredtext.enumerated_list_marker': 'bold dark_orange3',
    'restructuredtext.hr': 'dark_orange3',
    'restructuredtext.classifier_style': 'dark_cyan',
    'restructuredtext.toctree': 'bold dark_cyan',
    'restructuredtext.topic': 'bold dark_cyan',
    'restructuredtext.py_desc.param_type': 'dark_cyan',
    'restructuredtext.py_desc.signature.type': 'dark_cyan',
    'restructuredtext.py_desc.signature.arrow': 'bold dark_orange3',
    'restructuredtext.py_desc.signature.self_and_cls': 'magenta',
    'restructuredtext.py_desc.signature.int': 'dark_green',
    'restructuredtext.js_desc.signature.keyword': 'dark_cyan',
    'restructuredtext.js_desc.signature.operator': 'bold dark_orange3',
    'restructuredtext.js_desc.signature.number': 'dark_green',
}

#: Dark-background default values and their light-background replacements,
#: for style names not listed in :data:`LIGHT_STYLE_DEFAULTS` (including
#: names built at render time, such as ``restructuredtext.py_desc.function``).
LIGHT_VALUE_SWAPS: Dict[str, str] = {
    'white': 'default',
    'bold white': 'bold',
    'yellow': 'dark_orange3',
    'bold yellow': 'bold dark_orange3',
    'bold bright_yellow': 'bold dark_orange3',
    'cyan': 'dark_cyan',
    'bold cyan': 'bold dark_cyan',
    'bright_cyan': 'dark_cyan',
    'bright_magenta': 'magenta',
    'green': 'dark_green',
    'bold green': 'bold dark_green',
    'grey89': 'grey35',
    'grey78 on grey7': 'grey15 on grey89',
    'grey74': 'grey42',
    'grey58': 'grey50',
}


def light_default(value: str) -> str:
    """The light-background replacement for a dark-background default value."""
    return LIGHT_VALUE_SWAPS.get(value, value)


BACKGROUNDS = ('dark', 'light', 'auto')

_OSC11_REPLY = re.compile(rb'\]11;rgb:([0-9a-fA-F]{1,4})/([0-9a-fA-F]{1,4})/([0-9a-fA-F]{1,4})')
# Primary device attributes reply: every terminal answers this query, so it
# marks the end of the OSC 11 reply (or that there will not be one).
_DA1_REPLY = re.compile(rb'\x1b\[\?[\d;]*c')


def _luminance(rgb: Tuple[float, float, float]) -> float:
    red, green, blue = rgb
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def parse_osc11_reply(reply: bytes) -> Optional[Tuple[float, float, float]]:
    """Parse a terminal's reply to the OSC 11 query into RGB values in 0..1."""
    match = _OSC11_REPLY.search(reply)
    if not match:
        return None
    red, green, blue = (int(part, 16) / (16 ** len(part) - 1) for part in match.groups())
    return red, green, blue


def background_from_colorfgbg(value: Optional[str]) -> Optional[Literal['dark', 'light']]:
    """Read the background from ``$COLORFGBG`` (``"fg;bg"``, set by some terminals)."""
    if not value:
        return None
    try:
        background = int(value.split(';')[-1])
    except ValueError:
        return None
    if background in (7, 15):
        return 'light'
    if 0 <= background <= 15:
        return 'dark'
    return None


def _query_osc11(timeout: float) -> Optional[bytes]:
    """Ask the controlling terminal for its background colour (POSIX only)."""
    if sys.platform == 'win32':
        return None
    try:
        import select
        import termios
    except ImportError:  # pragma: no cover - not POSIX
        return None
    try:
        fd = os.open('/dev/tty', os.O_RDWR | os.O_NOCTTY)
    except OSError:
        return None
    try:
        # Changing terminal modes from a background job stops the process
        # (SIGTTOU), so only query when we own the terminal.
        if os.tcgetpgrp(fd) != os.getpgrp():
            return None
        old = termios.tcgetattr(fd)
        new = termios.tcgetattr(fd)
        new[3] &= ~(termios.ICANON | termios.ECHO)
        new[6][termios.VMIN] = 0
        new[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, new)
        reply = b''
        try:
            os.write(fd, b'\x1b]11;?\x1b\\\x1b[c')
            deadline = time.monotonic() + timeout
            while not _DA1_REPLY.search(reply):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                ready, _, _ = select.select([fd], [], [], remaining)
                if not ready:
                    break
                chunk = os.read(fd, 1024)
                if not chunk:
                    break
                reply += chunk
        finally:
            # TCSAFLUSH also drops any reply bytes we did not read, so they
            # do not end up typed into the shell.
            termios.tcsetattr(fd, termios.TCSAFLUSH, old)
        return reply
    except (OSError, termios.error):
        return None
    finally:
        os.close(fd)


def detect_background(timeout: float = 0.25) -> Optional[Literal['dark', 'light']]:
    """Guess whether the terminal has a ``"dark"`` or ``"light"`` background.

    Asks the terminal with the OSC 11 escape sequence (supported by most
    modern terminals on macOS and Linux) and falls back to ``$COLORFGBG``.
    Returns ``None`` when neither gives an answer, for example when there is
    no terminal or on Windows.
    """
    reply = _query_osc11(timeout)
    rgb = parse_osc11_reply(reply) if reply else None
    if rgb is not None:
        return 'light' if _luminance(rgb) > 0.5 else 'dark'
    return background_from_colorfgbg(os.environ.get('COLORFGBG'))


def resolve_background(background: str) -> Literal['dark', 'light']:
    """Turn ``"auto"`` into ``"dark"`` or ``"light"``; validate the others."""
    if background not in BACKGROUNDS:
        raise ValueError(f"background must be 'dark', 'light' or 'auto', got {background!r}")
    if background == 'auto':
        return detect_background() or 'dark'
    return 'light' if background == 'light' else 'dark'
