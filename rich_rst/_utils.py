"""Small shared helpers: lexer validation, HTML stripping, LaTeX-to-Unicode."""
import functools
import re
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

# ---------------------------------------------------------------------------
# LaTeX-to-Unicode math conversion
# ---------------------------------------------------------------------------

_LATEX_TO_UNICODE = {
    # Greek lowercase
    r'\alpha': 'α', r'\beta': 'β', r'\gamma': 'γ', r'\delta': 'δ',
    r'\epsilon': 'ε', r'\varepsilon': 'ε', r'\zeta': 'ζ', r'\eta': 'η',
    r'\theta': 'θ', r'\vartheta': 'ϑ', r'\iota': 'ι', r'\kappa': 'κ',
    r'\lambda': 'λ', r'\mu': 'μ', r'\nu': 'ν', r'\xi': 'ξ',
    r'\pi': 'π', r'\varpi': 'ϖ', r'\rho': 'ρ', r'\varrho': 'ϱ',
    r'\sigma': 'σ', r'\varsigma': 'ς', r'\tau': 'τ', r'\upsilon': 'υ',
    r'\phi': 'φ', r'\varphi': 'φ', r'\chi': 'χ', r'\psi': 'ψ',
    r'\omega': 'ω',
    # Greek uppercase
    r'\Gamma': 'Γ', r'\Delta': 'Δ', r'\Theta': 'Θ', r'\Lambda': 'Λ',
    r'\Xi': 'Ξ', r'\Pi': 'Π', r'\Sigma': 'Σ', r'\Upsilon': 'Υ',
    r'\Phi': 'Φ', r'\Psi': 'Ψ', r'\Omega': 'Ω',
    # Operators and punctuation
    r'\times': '×', r'\div': '÷', r'\pm': '±', r'\mp': '∓',
    r'\cdot': '·', r'\ldots': '…', r'\cdots': '⋯',
    r'\vdots': '⋮', r'\ddots': '⋱',
    # Comparison
    r'\leq': '≤', r'\le': '≤', r'\geq': '≥', r'\ge': '≥',
    r'\neq': '≠', r'\ne': '≠', r'\approx': '≈', r'\equiv': '≡',
    r'\sim': '∼', r'\simeq': '≃', r'\cong': '≅', r'\propto': '∝',
    # Set operations
    r'\subset': '⊂', r'\supset': '⊃', r'\subseteq': '⊆', r'\supseteq': '⊇',
    r'\in': '∈', r'\notin': '∉', r'\cup': '∪', r'\cap': '∩',
    r'\emptyset': '∅', r'\varnothing': '∅',
    # Logic
    r'\neg': '¬', r'\wedge': '∧', r'\vee': '∨', r'\oplus': '⊕',
    r'\forall': '∀', r'\exists': '∃', r'\nexists': '∄',
    # Arrows
    r'\to': '→', r'\rightarrow': '→', r'\leftarrow': '←', r'\gets': '←',
    r'\leftrightarrow': '↔', r'\Rightarrow': '⇒', r'\Leftarrow': '⇐',
    r'\Leftrightarrow': '⇔', r'\uparrow': '↑', r'\downarrow': '↓',
    r'\updownarrow': '↕', r'\Uparrow': '⇑', r'\Downarrow': '⇓',
    r'\mapsto': '↦',
    # Miscellaneous
    r'\infty': '∞', r'\partial': '∂', r'\nabla': '∇',
    r'\sum': '∑', r'\prod': '∏', r'\int': '∫', r'\oint': '∮',
    r'\hbar': 'ℏ', r'\ell': 'ℓ', r'\wp': '℘', r'\Re': 'ℜ', r'\Im': 'ℑ',
    r'\aleph': 'ℵ', r'\angle': '∠', r'\perp': '⊥', r'\parallel': '∥',
    r'\prime': '′', r'\dagger': '†', r'\ddagger': '‡',
    r'\langle': '⟨', r'\rangle': '⟩',
    # Whitespace
    r'\quad': '  ', r'\qquad': '    ', r'\ ': ' ',
    # Escaped characters
    r'\&': '&', r'\%': '%', r'\#': '#', r'\$': '$', r'\_': '_',
}

# Pre-sort substitutions once so repeated conversions avoid sorting overhead.
_LATEX_TO_UNICODE_SORTED = tuple(
    sorted(_LATEX_TO_UNICODE.items(), key=lambda item: -len(item[0]))
)

# One pass over all commands, longest first.  A command ending in a letter
# must not be followed by another letter, so ``\to`` does not eat the start
# of ``\top`` and ``\in`` does not match inside ``\index``.
_LATEX_COMMAND_RE = re.compile(
    "|".join(
        re.escape(latex) + ("(?![A-Za-z])" if latex[-1].isalpha() else "")
        for latex, _ in _LATEX_TO_UNICODE_SORTED
    )
)

_DOUBLE_STRUCK = {
    "C": "ℂ", "H": "ℍ", "N": "ℕ", "P": "ℙ", "Q": "ℚ", "R": "ℝ", "Z": "ℤ",
    **{chr(c): chr(0x1D538 + c - ord("A")) for c in range(ord("A"), ord("Z") + 1) if chr(c) not in "CHNPQRZ"},
    **{chr(c): chr(0x1D552 + c - ord("a")) for c in range(ord("a"), ord("z") + 1)},
    **{chr(c): chr(0x1D7D8 + c - ord("0")) for c in range(ord("0"), ord("9") + 1)},
}


def _convert_math_to_unicode(text: str) -> str:
    """Convert common LaTeX math notation to Unicode approximations.

    Handles the most common cases (Greek letters, operators, arrows, etc.)
    for improved readability in the terminal.  Unknown commands are left as-is.
    """
    result = text

    # Environments (align, equation, cases...) only structure the layout:
    # drop the markers, turn row breaks into newlines and drop "&" anchors.
    result = re.sub(r'\\(?:begin|end)\s*\{[^{}]*\}', '', result)
    result = re.sub(r'\s*\\\\\s*', '\n', result).strip()
    result = re.sub(r'(?<!\\)&', '', result)

    # Strip \\left / \\right size modifiers (no terminal equivalent)
    result = re.sub(r'\\left\s*', '', result)
    result = re.sub(r'\\right\s*', '', result)

    # \\frac{a}{b} → (a/b)
    result = re.sub(r'\\frac\{([^{}]*)\}\{([^{}]*)\}', r'(\1/\2)', result)

    # \\sqrt{x} → √(x)
    result = re.sub(r'\\sqrt\{([^{}]*)\}', r'√(\1)', result)

    # ^{...} → keep exponent inline
    result = re.sub(r'\^\{([^{}]*)\}', r'^\1', result)

    # _{...} → keep subscript inline
    result = re.sub(r'_\{([^{}]*)\}', r'_\1', result)

    # \\mathbb{R} → ℝ (double-struck letters)
    result = re.sub(
        r'\\mathbb\s*\{([^{}]*)\}',
        lambda m: ''.join(_DOUBLE_STRUCK.get(ch, ch) for ch in m.group(1)),
        result,
    )
    result = re.sub(r'\\mathbb\s*([A-Za-z0-9])', lambda m: _DOUBLE_STRUCK.get(m.group(1), m.group(1)), result)

    # Font and text commands only change the typeface: keep their argument.
    result = re.sub(
        r'\\(?:mathrm|mathbf|mathit|mathsf|mathtt|mathcal|mathfrak|text|textrm|textbf|textit|operatorname)\s*\{([^{}]*)\}',
        r'\1',
        result,
    )

    # Remove remaining braces
    result = result.replace('{', '').replace('}', '')

    # Apply symbol substitutions (longest first to avoid partial replacements)
    result = _LATEX_COMMAND_RE.sub(lambda m: _LATEX_TO_UNICODE[m.group(0)], result)

    return result


