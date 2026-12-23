"""LaTeX math to Unicode text, for terminals that cannot typeset equations.

:func:`_convert_math_to_unicode` reads the LaTeX math found in
reStructuredText (``:math:`` and ``.. math::``) and writes it in one of two
forms:

* **Linear** (inline math): one line of text.  Symbols become their Unicode
  characters, sub- and superscripts use Unicode script characters where every
  character has one (``x²``, ``aᵢⱼ``) and a ``^``/``_`` marker otherwise,
  fractions are written ``(a/b)`` and matrices ``[1, 2; 3, 4]``.
* **Display** (math blocks): a two-dimensional layout.  Fractions are stacked
  over a bar, ``\\sum`` and ``\\lim`` carry their limits above and below,
  scripts that have no Unicode form are raised or lowered onto their own row,
  roots get a vinculum, integrals, brackets and ``\\left``/``\\right``
  delimiters grow to the height of what they enclose, and matrices, ``cases``,
  ``array`` (with ``|`` rules and ``\\hline``) and ``align`` environments line
  up their columns with cells that may themselves be two-dimensional.

Both forms space the formula the way TeX does, from the class of each atom
(ordinary, operator, binary, relation, opening, closing, punctuation), so
``a+b=c`` reads ``a + b = c`` and ``-x`` stays ``−x``; spaces in the source
are ignored outside ``\\text``.  ``\\newcommand``, ``\\def`` and
``\\DeclareMathOperator`` define macros that later formulas can use when they
share a *macros* dictionary.  Anything unknown is kept as written, so unusual
input degrades to its LaTeX source rather than disappearing.
"""

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from rich.cells import cell_len

# ── atom classes ──────────────────────────────────────────────────────────────

ORD, OP, BIN, REL, OPEN, CLOSE, PUNCT, INNER, SPACE = (
    'ord',
    'op',
    'bin',
    'rel',
    'open',
    'close',
    'punct',
    'inner',
    'space',
)

# ── symbol tables, by class ───────────────────────────────────────────────────

_ORD_SYMBOLS: Dict[str, str] = {
    # Greek lowercase (TeX's \epsilon and \phi are the lunate/loopless forms)
    'alpha': 'α',
    'beta': 'β',
    'gamma': 'γ',
    'delta': 'δ',
    'epsilon': 'ϵ',
    'varepsilon': 'ε',
    'zeta': 'ζ',
    'eta': 'η',
    'theta': 'θ',
    'vartheta': 'ϑ',
    'iota': 'ι',
    'kappa': 'κ',
    'varkappa': 'ϰ',
    'lambda': 'λ',
    'mu': 'μ',
    'nu': 'ν',
    'xi': 'ξ',
    'omicron': 'ο',
    'pi': 'π',
    'varpi': 'ϖ',
    'rho': 'ρ',
    'varrho': 'ϱ',
    'sigma': 'σ',
    'varsigma': 'ς',
    'tau': 'τ',
    'upsilon': 'υ',
    'phi': 'ϕ',
    'varphi': 'φ',
    'chi': 'χ',
    'psi': 'ψ',
    'omega': 'ω',
    'digamma': 'ϝ',
    # Greek uppercase
    'Alpha': 'Α',
    'Beta': 'Β',
    'Gamma': 'Γ',
    'Delta': 'Δ',
    'Epsilon': 'Ε',
    'Zeta': 'Ζ',
    'Eta': 'Η',
    'Theta': 'Θ',
    'Iota': 'Ι',
    'Kappa': 'Κ',
    'Lambda': 'Λ',
    'Mu': 'Μ',
    'Nu': 'Ν',
    'Xi': 'Ξ',
    'Omicron': 'Ο',
    'Pi': 'Π',
    'Rho': 'Ρ',
    'Sigma': 'Σ',
    'Tau': 'Τ',
    'Upsilon': 'Υ',
    'Phi': 'Φ',
    'Chi': 'Χ',
    'Psi': 'Ψ',
    'Omega': 'Ω',
    'varGamma': 'Γ',
    'varDelta': 'Δ',
    'varTheta': 'Θ',
    'varLambda': 'Λ',
    'varXi': 'Ξ',
    'varPi': 'Π',
    'varSigma': 'Σ',
    'varUpsilon': 'Υ',
    'varPhi': 'Φ',
    'varPsi': 'Ψ',
    'varOmega': 'Ω',
    # Hebrew and other letters
    'aleph': 'ℵ',
    'beth': 'ℶ',
    'gimel': 'ℷ',
    'daleth': 'ℸ',
    'imath': 'ı',
    'jmath': 'ȷ',
    'hbar': 'ℏ',
    'hslash': 'ℏ',
    'ell': 'ℓ',
    'wp': '℘',
    'Re': 'ℜ',
    'Im': 'ℑ',
    'mho': '℧',
    'eth': 'ð',
    'Bbbk': '𝕜',
    'Finv': 'Ⅎ',
    'Game': '⅁',
    'N': 'ℕ',
    'Z': 'ℤ',
    'R': 'ℝ',
    'Reals': 'ℝ',
    'reals': 'ℝ',
    'Complex': 'ℂ',
    'natnums': 'ℕ',
    'AA': 'Å',
    'aa': 'å',
    'AE': 'Æ',
    'ae': 'æ',
    'OE': 'Œ',
    'oe': 'œ',
    'O': 'Ø',
    'o': 'ø',
    'ss': 'ß',
    'i': 'ı',
    'j': 'ȷ',
    # Dots
    'ldots': '…',
    'dots': '…',
    'dotsc': '…',
    'dotso': '…',
    'mathellipsis': '…',
    'cdots': '⋯',
    'dotsb': '⋯',
    'dotsm': '⋯',
    'dotsi': '⋯',
    'vdots': '⋮',
    'ddots': '⋱',
    'iddots': '⋰',
    'adots': '⋰',
    # Logic
    'neg': '¬',
    'lnot': '¬',
    'forall': '∀',
    'exists': '∃',
    'nexists': '∄',
    'top': '⊤',
    'bot': '⊥',
    # Miscellaneous
    'infty': '∞',
    'partial': '∂',
    'nabla': '∇',
    'surd': '√',
    'angle': '∠',
    'measuredangle': '∡',
    'sphericalangle': '∢',
    'prime': '′',
    'backprime': '‵',
    'degree': '°',
    'textdegree': '°',
    'triangle': '△',
    'vartriangle': '△',
    'triangledown': '▽',
    'blacktriangle': '▲',
    'blacktriangledown': '▼',
    'blacktriangleleft': '◀',
    'blacktriangleright': '▶',
    'square': '□',
    'Box': '□',
    'blacksquare': '■',
    'lozenge': '◊',
    'blacklozenge': '⧫',
    'Diamond': '◇',
    'bigstar': '★',
    'checkmark': '✓',
    'maltese': '✠',
    'circledS': 'Ⓢ',
    'diagup': '╱',
    'diagdown': '╲',
    'flat': '♭',
    'sharp': '♯',
    'natural': '♮',
    'clubsuit': '♣',
    'diamondsuit': '♢',
    'heartsuit': '♡',
    'spadesuit': '♠',
    'S': '§',
    'P': '¶',
    'copyright': '©',
    'pounds': '£',
    'euro': '€',
    'yen': '¥',
    'dag': '†',
    'ddag': '‡',
    'emptyset': '∅',
    'varnothing': '∅',
    'complement': '∁',
    'vert': '|',
    'Vert': '‖',
    '|': '‖',
    'backslash': '\\',
    'textbackslash': '\\',
    # Escaped characters
    '&': '&',
    '%': '%',
    '#': '#',
    '$': '$',
    '_': '_',
}

_BIN_SYMBOLS: Dict[str, str] = {
    'times': '×',
    'div': '÷',
    'pm': '±',
    'mp': '∓',
    'cdot': '·',
    'centerdot': '·',
    'ast': '∗',
    'star': '⋆',
    'circ': '∘',
    'bullet': '∙',
    'setminus': '∖',
    'smallsetminus': '∖',
    'wr': '≀',
    'oplus': '⊕',
    'ominus': '⊖',
    'otimes': '⊗',
    'oslash': '⊘',
    'odot': '⊙',
    'uplus': '⊎',
    'sqcup': '⊔',
    'sqcap': '⊓',
    'amalg': '⨿',
    'dagger': '†',
    'ddagger': '‡',
    'diamond': '⋄',
    'triangleleft': '◁',
    'triangleright': '▷',
    'bigtriangleup': '△',
    'bigtriangledown': '▽',
    'wedge': '∧',
    'land': '∧',
    'vee': '∨',
    'lor': '∨',
    'cup': '∪',
    'cap': '∩',
    'Cup': '⋓',
    'Cap': '⋒',
    'boxplus': '⊞',
    'boxminus': '⊟',
    'boxtimes': '⊠',
    'boxdot': '⊡',
    'ltimes': '⋉',
    'rtimes': '⋊',
    'leftthreetimes': '⋋',
    'rightthreetimes': '⋌',
    'curlywedge': '⋏',
    'curlyvee': '⋎',
    'intercal': '⊺',
    'barwedge': '⊼',
    'veebar': '⊻',
    'doublebarwedge': '⩞',
    'circledast': '⊛',
    'circledcirc': '⊚',
    'circleddash': '⊝',
    'dotplus': '∔',
    'divideontimes': '⋇',
    'lhd': '⊲',
    'rhd': '⊳',
    'unlhd': '⊴',
    'unrhd': '⊵',
    'bigcirc': '◯',
}

_REL_SYMBOLS: Dict[str, str] = {
    # Comparison
    'leq': '≤',
    'le': '≤',
    'geq': '≥',
    'ge': '≥',
    'leqslant': '⩽',
    'geqslant': '⩾',
    'leqq': '≦',
    'geqq': '≧',
    'll': '≪',
    'gg': '≫',
    'lll': '⋘',
    'llless': '⋘',
    'ggg': '⋙',
    'gggtr': '⋙',
    'lesssim': '≲',
    'gtrsim': '≳',
    'lessapprox': '⪅',
    'gtrapprox': '⪆',
    'lessdot': '⋖',
    'gtrdot': '⋗',
    'lessgtr': '≶',
    'gtrless': '≷',
    'lesseqgtr': '⋚',
    'gtreqless': '⋛',
    'eqslantless': '⪕',
    'eqslantgtr': '⪖',
    'neq': '≠',
    'ne': '≠',
    'approx': '≈',
    'approxeq': '≊',
    'equiv': '≡',
    'sim': '∼',
    'simeq': '≃',
    'cong': '≅',
    'propto': '∝',
    'varpropto': '∝',
    'asymp': '≍',
    'doteq': '≐',
    'doteqdot': '≑',
    'Doteq': '≑',
    'triangleq': '≜',
    'coloneqq': '≔',
    'coloneq': '≔',
    'eqqcolon': '≕',
    'Coloneqq': '⩴',
    'eqsim': '≂',
    'backsim': '∽',
    'backsimeq': '⋍',
    'thicksim': '∼',
    'thickapprox': '≈',
    'bumpeq': '≏',
    'Bumpeq': '≎',
    'circeq': '≗',
    'eqcirc': '≖',
    'risingdotseq': '≓',
    'fallingdotseq': '≒',
    'between': '≬',
    'pitchfork': '⋔',
    'prec': '≺',
    'succ': '≻',
    'preceq': '⪯',
    'succeq': '⪰',
    'precsim': '≾',
    'succsim': '≿',
    'precapprox': '⪷',
    'succapprox': '⪸',
    'preccurlyeq': '≼',
    'succcurlyeq': '≽',
    'curlyeqprec': '⋞',
    'curlyeqsucc': '⋟',
    'mid': '∣',
    'nmid': '∤',
    'shortmid': '∣',
    'nshortmid': '∤',
    'parallel': '∥',
    'nparallel': '∦',
    'shortparallel': '∥',
    'nshortparallel': '∦',
    'perp': '⊥',
    'models': '⊨',
    'vdash': '⊢',
    'dashv': '⊣',
    'vDash': '⊨',
    'Vdash': '⊩',
    'Vvdash': '⊪',
    'VDash': '⊫',
    'nvdash': '⊬',
    'nvDash': '⊭',
    'nVdash': '⊮',
    'nVDash': '⊯',
    'smile': '⌣',
    'frown': '⌢',
    'bowtie': '⋈',
    'Join': '⨝',
    'nless': '≮',
    'ngtr': '≯',
    'nleq': '≰',
    'ngeq': '≱',
    'nsim': '≁',
    'ncong': '≇',
    'lneq': '⪇',
    'gneq': '⪈',
    'lneqq': '≨',
    'gneqq': '≩',
    'lnsim': '⋦',
    'gnsim': '⋧',
    'lnapprox': '⪉',
    'gnapprox': '⪊',
    'nprec': '⊀',
    'nsucc': '⊁',
    'npreceq': '⋠',
    'nsucceq': '⋡',
    'precneqq': '⪵',
    'succneqq': '⪶',
    'therefore': '∴',
    'because': '∵',
    'vartriangleleft': '⊲',
    'vartriangleright': '⊳',
    'trianglelefteq': '⊴',
    'trianglerighteq': '⊵',
    'ntriangleleft': '⋪',
    'ntriangleright': '⋫',
    'ntrianglelefteq': '⋬',
    'ntrianglerighteq': '⋭',
    # Sets
    'subset': '⊂',
    'supset': '⊃',
    'subseteq': '⊆',
    'supseteq': '⊇',
    'subsetneq': '⊊',
    'supsetneq': '⊋',
    'varsubsetneq': '⊊',
    'varsupsetneq': '⊋',
    'subseteqq': '⫅',
    'supseteqq': '⫆',
    'subsetneqq': '⫋',
    'supsetneqq': '⫌',
    'nsubseteq': '⊈',
    'nsupseteq': '⊉',
    'sqsubset': '⊏',
    'sqsupset': '⊐',
    'sqsubseteq': '⊑',
    'sqsupseteq': '⊒',
    'Subset': '⋐',
    'Supset': '⋑',
    'in': '∈',
    'notin': '∉',
    'ni': '∋',
    'owns': '∋',
    'notni': '∌',
    # Arrows
    'to': '→',
    'rightarrow': '→',
    'leftarrow': '←',
    'gets': '←',
    'leftrightarrow': '↔',
    'Rightarrow': '⇒',
    'Leftarrow': '⇐',
    'Leftrightarrow': '⇔',
    'uparrow': '↑',
    'downarrow': '↓',
    'updownarrow': '↕',
    'Uparrow': '⇑',
    'Downarrow': '⇓',
    'Updownarrow': '⇕',
    'longrightarrow': '⟶',
    'longleftarrow': '⟵',
    'longleftrightarrow': '⟷',
    'Longrightarrow': '⟹',
    'Longleftarrow': '⟸',
    'Longleftrightarrow': '⟺',
    'implies': '⟹',
    'impliedby': '⟸',
    'iff': '⟺',
    'mapsto': '↦',
    'longmapsto': '⟼',
    'mapsfrom': '↤',
    'hookrightarrow': '↪',
    'hookleftarrow': '↩',
    'nearrow': '↗',
    'searrow': '↘',
    'swarrow': '↙',
    'nwarrow': '↖',
    'rightleftharpoons': '⇌',
    'leftrightharpoons': '⇋',
    'leadsto': '⇝',
    'rightharpoonup': '⇀',
    'rightharpoondown': '⇁',
    'leftharpoonup': '↼',
    'leftharpoondown': '↽',
    'upharpoonleft': '↿',
    'upharpoonright': '↾',
    'restriction': '↾',
    'downharpoonleft': '⇃',
    'downharpoonright': '⇂',
    'twoheadrightarrow': '↠',
    'twoheadleftarrow': '↞',
    'rightarrowtail': '↣',
    'leftarrowtail': '↢',
    'circlearrowleft': '↺',
    'circlearrowright': '↻',
    'curvearrowleft': '↶',
    'curvearrowright': '↷',
    'Lleftarrow': '⇚',
    'Rrightarrow': '⇛',
    'leftleftarrows': '⇇',
    'rightrightarrows': '⇉',
    'upuparrows': '⇈',
    'downdownarrows': '⇊',
    'leftrightarrows': '⇆',
    'rightleftarrows': '⇄',
    'Lsh': '↰',
    'Rsh': '↱',
    'looparrowleft': '↫',
    'looparrowright': '↬',
    'leftrightsquigarrow': '↭',
    'rightsquigarrow': '⇝',
    'multimap': '⊸',
    'nleftarrow': '↚',
    'nrightarrow': '↛',
    'nleftrightarrow': '↮',
    'nLeftarrow': '⇍',
    'nRightarrow': '⇏',
    'nLeftrightarrow': '⇎',
    'dashrightarrow': '⇢',
    'dashleftarrow': '⇠',
}

_OPEN_SYMBOLS: Dict[str, str] = {
    '{': '{',
    'lbrace': '{',
    'lbrack': '[',
    'langle': '⟨',
    'lfloor': '⌊',
    'lceil': '⌈',
    'lvert': '|',
    'lVert': '‖',
    'llbracket': '⟦',
    'lgroup': '⟮',
    'lmoustache': '⎰',
    'lAngle': '⟪',
    'ulcorner': '⌜',
    'llcorner': '⌞',
}

_CLOSE_SYMBOLS: Dict[str, str] = {
    '}': '}',
    'rbrace': '}',
    'rbrack': ']',
    'rangle': '⟩',
    'rfloor': '⌋',
    'rceil': '⌉',
    'rvert': '|',
    'rVert': '‖',
    'rrbracket': '⟧',
    'rgroup': '⟯',
    'rmoustache': '⎱',
    'rAngle': '⟫',
    'urcorner': '⌝',
    'lrcorner': '⌟',
}

_PUNCT_SYMBOLS: Dict[str, str] = {'colon': ':', 'ldotp': '.', 'cdotp': '·'}

# Big operators: (character, limits above/below in display, integral signs).
_BIG_OPERATORS: Dict[str, Tuple[str, bool, int]] = {
    'sum': ('∑', True, 0),
    'prod': ('∏', True, 0),
    'coprod': ('∐', True, 0),
    'bigcup': ('⋃', True, 0),
    'bigcap': ('⋂', True, 0),
    'bigoplus': ('⨁', True, 0),
    'bigotimes': ('⨂', True, 0),
    'bigodot': ('⨀', True, 0),
    'bigsqcup': ('⨆', True, 0),
    'bigvee': ('⋁', True, 0),
    'bigwedge': ('⋀', True, 0),
    'biguplus': ('⨄', True, 0),
    'int': ('∫', False, 1),
    'intop': ('∫', False, 1),
    'iint': ('∬', False, 2),
    'iiint': ('∭', False, 3),
    'iiiint': ('⨌', False, 4),
    'idotsint': ('∫⋯∫', False, 0),
    'smallint': ('∫', False, 0),
    'oint': ('∮', False, 0),
    'oiint': ('∯', False, 0),
    'oiiint': ('∰', False, 0),
}

# Function names printed upright; the value is how they print.
_FUNCTION_NAMES: Dict[str, str] = {
    name: name
    for name in (
        'arccos',
        'arcsin',
        'arctan',
        'arccot',
        'arcsec',
        'arccsc',
        'arg',
        'cos',
        'cosh',
        'cot',
        'coth',
        'csc',
        'csch',
        'deg',
        'det',
        'dim',
        'exp',
        'gcd',
        'hom',
        'inf',
        'ker',
        'lg',
        'lim',
        'ln',
        'log',
        'max',
        'min',
        'Pr',
        'sec',
        'sech',
        'sin',
        'sinh',
        'sup',
        'tan',
        'tanh',
        'sgn',
        'tg',
        'ctg',
        'cth',
        'th',
        'sh',
        'ch',
        'cotg',
        'arctg',
        'arcctg',
        'plim',
    )
}
_FUNCTION_NAMES.update(
    {
        'liminf': 'lim inf',
        'limsup': 'lim sup',
        'varliminf': 'lim inf',
        'varlimsup': 'lim sup',
        'injlim': 'inj lim',
        'projlim': 'proj lim',
        'varinjlim': 'lim',
        'varprojlim': 'lim',
        'argmax': 'arg max',
        'argmin': 'arg min',
    }
)
# Of those, the ones that take limits above/below in display math.
_LIMIT_FUNCTIONS = frozenset(
    {
        'lim',
        'liminf',
        'limsup',
        'varliminf',
        'varlimsup',
        'injlim',
        'projlim',
        'varinjlim',
        'varprojlim',
        'max',
        'min',
        'sup',
        'inf',
        'det',
        'gcd',
        'Pr',
        'argmax',
        'argmin',
        'plim',
    }
)

# Every named symbol, with its class.
_SYMBOLS: Dict[str, Tuple[str, str]] = {}
for _table, _kind in (
    (_ORD_SYMBOLS, ORD),
    (_BIN_SYMBOLS, BIN),
    (_REL_SYMBOLS, REL),
    (_OPEN_SYMBOLS, OPEN),
    (_CLOSE_SYMBOLS, CLOSE),
    (_PUNCT_SYMBOLS, PUNCT),
):
    for _name, _char in _table.items():
        _SYMBOLS[_name] = (_char, _kind)

# Class of a character typed directly (ASCII or Unicode).
_CHAR_KIND: Dict[str, str] = {}
for _table, _kind in (
    (_BIN_SYMBOLS, BIN),
    (_REL_SYMBOLS, REL),
    (_OPEN_SYMBOLS, OPEN),
    (_CLOSE_SYMBOLS, CLOSE),
):
    for _char in _table.values():
        _CHAR_KIND.setdefault(_char, _kind)
for _char, _big in _BIG_OPERATORS.items():
    _CHAR_KIND.setdefault(_big[0], OP)
_CHAR_KIND.update(
    {
        '+': BIN,
        '-': BIN,
        '−': BIN,
        '*': BIN,
        '=': REL,
        '<': REL,
        '>': REL,
        ':': REL,
        ',': PUNCT,
        ';': PUNCT,
        '(': OPEN,
        '[': OPEN,
        ')': CLOSE,
        ']': CLOSE,
        '!': CLOSE,
        '?': CLOSE,
        '|': ORD,
        '‖': ORD,
        '/': ORD,
        '.': ORD,
    }
)
_DELIMITER_CHARS = frozenset('()[]{}⟨⟩⌊⌋⌈⌉⟦⟧⟮⟯⟪⟫|‖⎰⎱')

# Every command that prints a single character (kept for callers that used it).
_LATEX_TO_UNICODE: Dict[str, str] = {'\\' + name: char for name, (char, _) in _SYMBOLS.items()}
_LATEX_TO_UNICODE.update({'\\' + name: big[0] for name, big in _BIG_OPERATORS.items()})

# Explicit spacing commands, in terminal cells (negative removes space).
_SPACING: Dict[str, int] = {
    ',': 1,
    ':': 1,
    '>': 1,
    ';': 1,
    ' ': 1,
    '!': -1,
    'quad': 2,
    'qquad': 4,
    'enspace': 1,
    'enskip': 1,
    'thinspace': 1,
    'medspace': 1,
    'thickspace': 1,
    'negthinspace': -1,
    'negmedspace': -1,
    'negthickspace': -1,
    'space': 1,
    'nobreakspace': 1,
}

# Commands with no visible output of their own.
_IGNORED = frozenset(
    {
        'nonumber',
        'notag',
        'nobreak',
        'allowbreak',
        'relax',
        'centering',
        'mathstrut',
        'strut',
        'hline',
        'hdashline',
        'cr',
        'crcr',
        'protect',
        'displaylimits',
        'tiny',
        'scriptsize',
        'footnotesize',
        'small',
        'normalsize',
        'large',
        'Large',
        'LARGE',
        'huge',
        'Huge',
        'scriptstyle',
        'scriptscriptstyle',
        'newline',
        'nolinebreak',
        'linebreak',
    }
)

# Commands whose (one) argument is dropped.
_DROP_ARGUMENT = frozenset({'label', 'vspace', 'color'})

# Size modifiers that wrap a delimiter, with the class the result has.
_DELIMITER_SIZES: Dict[str, str] = {
    'big': ORD,
    'Big': ORD,
    'bigg': ORD,
    'Bigg': ORD,
    'bigl': OPEN,
    'Bigl': OPEN,
    'biggl': OPEN,
    'Biggl': OPEN,
    'bigr': CLOSE,
    'Bigr': CLOSE,
    'biggr': CLOSE,
    'Biggr': CLOSE,
    'bigm': REL,
    'Bigm': REL,
    'biggm': REL,
    'Biggm': REL,
}

# \mathbin{...} and friends set the class of their argument.
_CLASS_COMMANDS: Dict[str, str] = {
    'mathord': ORD,
    'mathbin': BIN,
    'mathrel': REL,
    'mathopen': OPEN,
    'mathclose': CLOSE,
    'mathpunct': PUNCT,
    'mathinner': INNER,
}

# Text commands: the argument is prose, spaces and all.
_TEXT_COMMANDS = frozenset(
    {
        'text',
        'textrm',
        'textbf',
        'textit',
        'textsf',
        'texttt',
        'textup',
        'textnormal',
        'textmd',
        'textsl',
        'textsc',
        'emph',
        'mbox',
        'hbox',
    }
)

# Commands whose argument is shown unchanged.
_TRANSPARENT = frozenset(
    {
        'smash',
        'llap',
        'rlap',
        'clap',
        'mathllap',
        'mathrlap',
        'mathclap',
        'ensuremath',
    }
)

# Accents become a combining mark after each character of their argument.
_ACCENTS: Dict[str, str] = {
    'hat': '\u0302',
    'widehat': '\u0302',
    'check': '\u030c',
    'widecheck': '\u030c',
    'tilde': '\u0303',
    'widetilde': '\u0303',
    'acute': '\u0301',
    'grave': '\u0300',
    'dot': '\u0307',
    'ddot': '\u0308',
    'dddot': '\u20db',
    'ddddot': '\u20dc',
    'breve': '\u0306',
    'bar': '\u0304',
    'overline': '\u0305',
    'underline': '\u0332',
    'vec': '\u20d7',
    'overrightarrow': '\u20d7',
    'overleftarrow': '\u20d6',
    'overleftrightarrow': '\u20e1',
    'mathring': '\u030a',
    'cancel': '\u0338',
    'bcancel': '\u20e5',
    'xcancel': '\u0336',
    'sout': '\u0336',
    'utilde': '\u0330',
    'underbar': '\u0332',
}
# Accents that, over several characters in display math, become a row of their own.
_WIDE_ACCENT_ROWS = {
    'overline': lambda w: '_' * w,
    'overrightarrow': lambda w: '─' * (w - 1) + '→',
    'overleftarrow': lambda w: '←' + '─' * (w - 1),
    'overleftrightarrow': lambda w: '←' + '─' * (w - 2) + '→',
    'widehat': lambda w: '╱' + '‾' * (w - 2) + '╲' if w > 2 else '^' * w,
    'widetilde': lambda w: '~' * w,
}

# \xrightarrow and friends: (arrow drawn at a width, arrow written inline).
_EXTENSIBLE_ARROWS = {
    'xrightarrow': (lambda w: '─' * (w - 1) + '→', '→'),
    'xleftarrow': (lambda w: '←' + '─' * (w - 1), '←'),
    'xleftrightarrow': (lambda w: '←' + '─' * (w - 2) + '→', '↔'),
    'xRightarrow': (lambda w: '═' * (w - 1) + '⇒', '⇒'),
    'xLeftarrow': (lambda w: '⇐' + '═' * (w - 1), '⇐'),
    'xLeftrightarrow': (lambda w: '⇐' + '═' * (w - 2) + '⇒', '⇔'),
    'xmapsto': (lambda w: '├' + '─' * (w - 2) + '→', '↦'),
    'xhookrightarrow': (lambda w: '↪' if w < 2 else '⊂' + '─' * (w - 2) + '→', '↪'),
    'xlongequal': (lambda w: '═' * w, '='),
    'xtwoheadrightarrow': (lambda w: '─' * (w - 1) + '↠', '↠'),
    'xrightharpoonup': (lambda w: '─' * (w - 1) + '⇀', '⇀'),
    'xrightleftharpoons': (lambda w: '─' * (w - 1) + '⇌', '⇌'),
}

_SUPERSCRIPT = dict(
    zip(
        '0123456789+-−=()abcdefghijklmnoprstuvwxyzABDEGHIJKLMNOPRTUVWαβγδεθιφχ′″‴⊤',
        '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂᵅᵝᵞᵟᵋᶿᶥᵠᵡ′″‴ᵀ',
    )
)

_SUBSCRIPT = dict(
    zip(
        '0123456789+-−=()aehijklmnoprstuvxβγρφχ',
        '₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓᵦᵧᵨᵩᵪ',
    )
)

_VULGAR_FRACTIONS = {
    ('1', '2'): '½',
    ('1', '3'): '⅓',
    ('2', '3'): '⅔',
    ('1', '4'): '¼',
    ('3', '4'): '¾',
    ('1', '5'): '⅕',
    ('2', '5'): '⅖',
    ('3', '5'): '⅗',
    ('4', '5'): '⅘',
    ('1', '6'): '⅙',
    ('5', '6'): '⅚',
    ('1', '7'): '⅐',
    ('1', '8'): '⅛',
    ('3', '8'): '⅜',
    ('5', '8'): '⅝',
    ('7', '8'): '⅞',
    ('1', '9'): '⅑',
    ('1', '10'): '⅒',
}


def _alphabet(
    upper: int,
    lower: Optional[int],
    digits: Optional[int] = None,
    exceptions: Optional[Dict[str, str]] = None,
    greek: Optional[Tuple[int, int]] = None,
) -> Dict[str, str]:
    table: Dict[str, str] = {}
    for index in range(26):
        table[chr(ord('A') + index)] = chr(upper + index)
        if lower is not None:
            table[chr(ord('a') + index)] = chr(lower + index)
    if digits is not None:
        for index in range(10):
            table[chr(ord('0') + index)] = chr(digits + index)
    if greek is not None:
        capital, small = greek
        for code in range(0x391, 0x3AA):
            if code != 0x3A2:
                table[chr(code)] = chr(capital + code - 0x391)
        for code in range(0x3B1, 0x3CA):
            table[chr(code)] = chr(small + code - 0x3B1)
    table.update(exceptions or {})
    return table


_DOUBLE_STRUCK = _alphabet(
    0x1D538,
    0x1D552,
    0x1D7D8,
    {
        'C': 'ℂ',
        'H': 'ℍ',
        'N': 'ℕ',
        'P': 'ℙ',
        'Q': 'ℚ',
        'R': 'ℝ',
        'Z': 'ℤ',
    },
)
_SCRIPT = _alphabet(
    0x1D49C,
    0x1D4B6,
    None,
    {
        'B': 'ℬ',
        'E': 'ℰ',
        'F': 'ℱ',
        'H': 'ℋ',
        'I': 'ℐ',
        'L': 'ℒ',
        'M': 'ℳ',
        'R': 'ℛ',
        'e': 'ℯ',
        'g': 'ℊ',
        'o': 'ℴ',
    },
)
_FRAKTUR = _alphabet(
    0x1D504,
    0x1D51E,
    None,
    {
        'C': 'ℭ',
        'H': 'ℌ',
        'I': 'ℑ',
        'R': 'ℜ',
        'Z': 'ℨ',
    },
)
_BOLD = _alphabet(0x1D400, 0x1D41A, 0x1D7CE, greek=(0x1D6A8, 0x1D6C2))
_BOLD_ITALIC = _alphabet(0x1D468, 0x1D482, 0x1D7CE, greek=(0x1D71C, 0x1D736))
_SANS = _alphabet(0x1D5A0, 0x1D5BA, 0x1D7E2)
_SANS_BOLD = _alphabet(0x1D5D4, 0x1D5EE, 0x1D7EC, greek=(0x1D756, 0x1D770))
_MONO = _alphabet(0x1D670, 0x1D68A, 0x1D7F6)

# Font commands with an argument; None means upright/plain (no change).
_FONTS: Dict[str, Optional[Dict[str, str]]] = {
    'mathbb': _DOUBLE_STRUCK,
    'Bbb': _DOUBLE_STRUCK,
    'mathbbm': _DOUBLE_STRUCK,
    'mathcal': _SCRIPT,
    'mathscr': _SCRIPT,
    'mathfrak': _FRAKTUR,
    'mathbf': _BOLD,
    'mathbfup': _BOLD,
    'mathbfit': _BOLD_ITALIC,
    'boldsymbol': _BOLD_ITALIC,
    'bm': _BOLD_ITALIC,
    'pmb': _BOLD_ITALIC,
    'mathsf': _SANS,
    'mathsfup': _SANS,
    'mathsfit': _SANS,
    'mathbfsf': _SANS_BOLD,
    'mathsfbf': _SANS_BOLD,
    'mathtt': _MONO,
    'mathrm': None,
    'mathit': None,
    'mathnormal': None,
    'mathup': None,
}
# Old-style switches that change the font for the rest of the group.
_FONT_SWITCHES: Dict[str, Optional[Dict[str, str]]] = {
    'bf': _BOLD,
    'cal': _SCRIPT,
    'frak': _FRAKTUR,
    'sf': _SANS,
    'tt': _MONO,
    'rm': None,
    'it': None,
    'mit': None,
    'normalfont': None,
    'mathbffamily': _BOLD,
}

# Opening/closing delimiters drawn around a multi-row block:
# (top, extender, middle, bottom).
_TALL_DELIMITERS = {
    '(': ('⎛', '⎜', '⎜', '⎝'),
    ')': ('⎞', '⎟', '⎟', '⎠'),
    '[': ('⎡', '⎢', '⎢', '⎣'),
    ']': ('⎤', '⎥', '⎥', '⎦'),
    '{': ('⎧', '⎪', '⎨', '⎩'),
    '}': ('⎫', '⎪', '⎬', '⎭'),
    '⌊': ('⎢', '⎢', '⎢', '⎣'),
    '⌋': ('⎥', '⎥', '⎥', '⎦'),
    '⌈': ('⎡', '⎢', '⎢', '⎢'),
    '⌉': ('⎤', '⎥', '⎥', '⎥'),
    '|': ('│', '│', '│', '│'),
    '‖': ('║', '║', '║', '║'),
    '⟦': ('╓', '║', '║', '╙'),
    '⟧': ('╖', '║', '║', '╜'),
    '⎰': ('⎧', '⎪', '⎪', '⎭'),
    '⎱': ('⎫', '⎪', '⎪', '⎩'),
    '⟮': ('⎛', '⎜', '⎜', '⎝'),
    '⟯': ('⎞', '⎟', '⎟', '⎠'),
}

_MATRIX_DELIMITERS = {
    'matrix': ('', ''),
    'smallmatrix': ('', ''),
    'array': ('', ''),
    'subarray': ('', ''),
    'darray': ('', ''),
    'pmatrix': ('(', ')'),
    'bmatrix': ('[', ']'),
    'Bmatrix': ('{', '}'),
    'vmatrix': ('|', '|'),
    'Vmatrix': ('‖', '‖'),
    'cases': ('{', ''),
    'dcases': ('{', ''),
    'rcases': ('', '}'),
    'drcases': ('', '}'),
}
_CASES = frozenset({'cases', 'dcases', 'rcases', 'drcases'})
_ARRAYS = frozenset({'array', 'subarray', 'darray'})
_GATHER = frozenset({'gather', 'gathered', 'multline', 'equation', 'math', 'displaymath'})

# Delimiters accepted after \left, \right, \big… that are written as letters.
_DELIMITER_ALIASES = {'<': '⟨', '>': '⟩', '/': '/', '.': ''}


# ── boxes ─────────────────────────────────────────────────────────────────────


class _Box:
    """Rows of text laid out as one unit; ``baseline`` is the row that lines up with neighbours."""

    __slots__ = ('baseline', 'lines', 'width')

    def __init__(self, lines: List[str], baseline: int = 0) -> None:
        self.lines = lines
        self.baseline = baseline
        self.width = max((cell_len(line) for line in lines), default=0)

    @property
    def height(self) -> int:
        return len(self.lines)

    @property
    def above(self) -> int:
        return self.baseline

    @property
    def below(self) -> int:
        return len(self.lines) - self.baseline - 1

    def flat(self) -> str:
        """The box on one line (for places that cannot hold several, such as a superscript)."""
        if len(self.lines) == 1:
            return self.lines[0]
        return ', '.join(line.strip() for line in self.lines if line.strip())


def _text_box(text: str) -> _Box:
    return _Box([text])


def _align(line: str, width: int, how: str = 'l') -> str:
    gap = width - cell_len(line)
    if gap <= 0:
        return line
    if how == 'r':
        return ' ' * gap + line
    if how == 'c':
        left = gap // 2
        return ' ' * left + line + ' ' * (gap - left)
    return line + ' ' * gap


def _place(box: _Box, width: int, how: str = 'c') -> List[str]:
    """The box's rows, each padded to its own width and then aligned within *width*."""
    return [_align(_align(line, box.width), width, how) for line in box.lines]


def _hjoin(boxes: List[_Box]) -> _Box:
    """Place *boxes* side by side, lined up on their baselines."""
    if all(len(box.lines) == 1 for box in boxes):
        return _Box([''.join(box.lines[0] for box in boxes)])
    above = max(box.above for box in boxes)
    below = max(box.below for box in boxes)
    rows = [''] * (above + below + 1)
    for box in boxes:
        top = above - box.baseline
        for row in range(len(rows)):
            index = row - top
            line = box.lines[index] if 0 <= index < len(box.lines) else ''
            rows[row] += _align(line, box.width)
    return _Box(rows, above)


def _vstack(boxes: List[_Box], baseline_box: int, how: str = 'c') -> _Box:
    """Stack *boxes* top to bottom; the result's baseline is that of ``boxes[baseline_box]``."""
    width = max(box.width for box in boxes)
    lines: List[str] = []
    baseline = 0
    for index, box in enumerate(boxes):
        if index == baseline_box:
            baseline = len(lines) + box.baseline
        lines.extend(_place(box, width, how))
    return _Box(lines, baseline)


def _tall_delimiter(delimiter: str, above: int, below: int) -> _Box:
    """*delimiter* drawn ``above + below + 1`` rows tall, centred on row *above*."""
    height = above + below + 1
    if height == 1 or not delimiter:
        return _Box([delimiter] * height, above)
    if delimiter in ('⟨', '⟩'):
        half = height // 2
        first, second = ('╱', '╲') if delimiter == '⟨' else ('╲', '╱')
        lines = [first] * half + ([delimiter] if height % 2 else []) + [second] * half
        return _Box(lines, above)
    shapes = _TALL_DELIMITERS.get(delimiter)
    if shapes is None:
        lines = [' ' * cell_len(delimiter)] * height
        lines[above] = delimiter
        return _Box(lines, above)
    top, extender, middle, bottom = shapes
    lines = [extender] * height
    lines[0], lines[-1] = top, bottom
    if delimiter in '{}' and height > 2:
        lines[above if 0 < above < height - 1 else height // 2] = middle
    return _Box(lines, above)


def _surround(box: _Box, opening: str, closing: str, padding: str = '') -> _Box:
    """*box* between delimiters as tall as it is."""
    parts = []
    if opening:
        parts += [_tall_delimiter(opening, box.above, box.below), _text_box(padding)]
    parts.append(box)
    if closing:
        parts += [_text_box(padding), _tall_delimiter(closing, box.above, box.below)]
    return _hjoin(parts)


# ── scripts ───────────────────────────────────────────────────────────────────


def _to_script(text: str, table: Dict[str, str]) -> Optional[str]:
    """*text* in Unicode script characters, or None if one of them has no script form."""
    if table is _SUPERSCRIPT and text == '∘':
        return '°'
    out = []
    for ch in text:
        mapped = table.get(ch)
        if mapped is None:
            return None
        out.append(mapped)
    return ''.join(out)


def _linear_script(text: str, table: Dict[str, str], marker: str) -> str:
    if not text:
        return ''
    converted = _to_script(text, table)
    if converted is not None:
        return converted
    if cell_len(text) == 1:
        return marker + text
    return f'{marker}({text})'


def _is_atomic(text: str) -> bool:
    """True when *text* needs no parentheses as a numerator or denominator.

    That is, it has no space, ``/``, binary operator, relation or punctuation
    (a leading minus sign is allowed): ``n!``, ``∂B`` and ``f(x)`` are atomic,
    ``x−a`` and ``f(x, y)`` are not.
    """
    body = text[1:] if text.startswith('−') else text
    if not body:
        return False
    for ch in body:
        if ch.isspace() or ch == '/' or _CHAR_KIND.get(ch) in (BIN, REL, PUNCT):
            return False
    return True


def _is_simple_radicand(text: str) -> bool:
    """True when a root can be written without parentheses: ``√x``, ``√2``, ``√10.5``."""
    return cell_len(text) == 1 or bool(re.fullmatch(r'[\d.]+', text))


def _primes(text: str) -> str:
    return text.replace('′′′', '‴').replace('′′', '″')


# ── atoms ─────────────────────────────────────────────────────────────────────


class _Atom:
    __slots__ = (
        'box',
        'delim',
        'done',
        'integral',
        'kind',
        'leading_open',
        'limits',
        'paren_base',
        'space',
        'sub',
        'sup',
        'unary',
    )

    def __init__(
        self,
        kind: str,
        box: _Box,
        *,
        limits: bool = False,
        integral: int = 0,
        space: int = 0,
        delim: Optional[str] = None,
    ) -> None:
        self.kind = kind
        self.box = box
        self.sup: Optional[_Box] = None
        self.sub: Optional[_Box] = None
        self.limits = limits
        self.integral = integral
        self.space = space
        self.delim = delim
        self.done = False
        self.paren_base = False
        # A one-row \left( … \right) is spaced like the "(" it starts with.
        self.leading_open = False
        # A sign with nothing before it (``−x``, ``−sin x``) binds to what follows.
        self.unary = False


def _finish_atom(atom: _Atom, mode: str) -> None:
    """Attach the atom's sub- and superscript to its box."""
    atom.done = True
    sup, sub = atom.sup, atom.sub
    if sup is None and sub is None:
        return
    base = atom.box
    sup_text = _primes(sup.flat()) if sup is not None else ''
    sub_text = sub.flat() if sub is not None else ''
    if mode != 'display':
        text = base.flat()
        if atom.paren_base and not _is_atomic(text):
            text = f'({text})'
        atom.box = _text_box(
            text
            + _linear_script(sub_text, _SUBSCRIPT, '_')
            + _linear_script(sup_text, _SUPERSCRIPT, '^')
        )
        return
    if atom.limits:
        boxes = []
        if sup is not None:
            boxes.append(sup)
        boxes.append(base)
        if sub is not None:
            boxes.append(sub)
        atom.box = _vstack(boxes, 1 if sup is not None else 0)
        return
    if base.height > 1:
        # Beside a tall base, scripts sit level with its top and bottom rows.
        lines = [_align(line, base.width) for line in base.lines]
        if sup_text:
            lines[0] += sup_text
        if sub_text:
            lines[-1] += sub_text
        atom.box = _Box(lines, base.baseline)
        return
    sup_short = _to_script(sup_text, _SUPERSCRIPT) if sup_text else ''
    sub_short = _to_script(sub_text, _SUBSCRIPT) if sub_text else ''
    row = base.lines[0] + (sub_short or '') + (sup_short or '')
    column = ' ' * base.width
    lines = [row]
    baseline = 0
    if sup_short is None:
        lines.insert(0, column + sup_text)
        baseline = 1
    if sub_short is None:
        lines.append(column + sub_text)
    atom.box = _Box(lines, baseline)


def _extent(atoms: List[_Atom]) -> Tuple[int, int]:
    above = below = 0
    for atom in atoms:
        if atom.kind != SPACE:
            above = max(above, atom.box.above)
            below = max(below, atom.box.below)
    return above, below


def _tall_integral(count: int, above: int, below: int) -> _Box:
    height = above + below + 1
    column = ['⎮'] * height
    column[0], column[-1] = '⌠', '⌡'
    return _Box([sign * count for sign in column], above)


def _gap(left: _Atom, right: _Atom, script: bool) -> int:
    """TeX's inter-atom spacing, in terminal cells."""
    if left.unary:
        return 0
    lk, rk = left.kind, right.kind
    if right.leading_open and right.box.height == 1:
        rk = OPEN
    if lk == OP and rk in (ORD, OP, INNER):
        return 1
    if rk == OP and lk in (ORD, OP, CLOSE, INNER):
        return 1
    if lk == OP and rk == OPEN and left.box.height > 1:
        return 1
    if script:
        return 0
    if lk == BIN or rk == BIN:
        return 1
    if lk == REL:
        return 0 if rk in (REL, CLOSE, PUNCT) else 1
    if rk == REL:
        return 0 if lk == OPEN else 1
    if lk == PUNCT:
        return 1
    if lk == INNER:
        return 0 if rk == CLOSE else 1
    if rk == INNER:
        return 0 if lk == OPEN else 1
    return 0


def _layout(atoms: List[_Atom], mode: str) -> _Box:
    """Lay out a list of atoms: attach scripts, size delimiters, then space and join."""
    display = mode == 'display'
    for atom in atoms:
        if atom.kind == SPACE or (display and (atom.integral or atom.delim is not None)):
            continue
        _finish_atom(atom, mode)
    if display:
        for index, atom in enumerate(atoms):
            if atom.integral and not atom.done:
                above, below = _extent(atoms[index + 1 :])
                if above or below:
                    atom.box = _tall_integral(atom.integral, above, below)
                    atom.limits = True
                _finish_atom(atom, mode)
        stack: List[int] = []
        for index, atom in enumerate(atoms):
            if atom.delim is None or atom.done:
                continue
            if atom.kind == OPEN:
                stack.append(index)
            elif atom.kind == CLOSE and stack:
                start = stack.pop()
                above, below = _extent(atoms[start + 1 : index])
                if above or below:
                    for position in (start, index):
                        atoms[position].box = _tall_delimiter(
                            atoms[position].delim or '', above, below
                        )
                _finish_atom(atoms[start], mode)
                _finish_atom(atom, mode)
        for atom in atoms:
            if not atom.done and atom.kind != SPACE:
                _finish_atom(atom, mode)

    # A binary operator with nothing to combine on one side is an ordinary atom.
    previous: Optional[_Atom] = None
    for atom in atoms:
        if atom.kind == SPACE:
            continue
        if atom.kind == BIN and (previous is None or previous.kind in (BIN, OP, REL, OPEN, PUNCT)):
            atom.kind = ORD
            atom.unary = True
        elif atom.kind in (REL, CLOSE, PUNCT) and previous is not None and previous.kind == BIN:
            previous.kind = ORD
        previous = atom
    if previous is not None and previous.kind == BIN:
        previous.kind = ORD

    script = mode == 'script'
    boxes: List[_Box] = []
    previous = None
    explicit: Optional[int] = None
    for atom in atoms:
        if atom.kind == SPACE:
            explicit = (explicit or 0) + atom.space
            continue
        gap = _gap(previous, atom, script) if previous is not None else 0
        if explicit is not None:
            gap = max(gap, explicit) if explicit > 0 else max(0, gap + explicit)
            explicit = None
        if gap:
            boxes.append(_text_box(' ' * gap))
        boxes.append(atom.box)
        previous = atom
    if explicit and explicit > 0:
        boxes.append(_text_box(' ' * explicit))
    if not boxes:
        return _text_box('')
    return _hjoin(boxes)


# ── reading source ────────────────────────────────────────────────────────────

_COMMAND = re.compile(r'\\([A-Za-z]+|.?)', re.DOTALL)
_ENVIRONMENT_EDGE = re.compile(r'\\(begin|end)\s*\{([^{}]*)\}')
_DIMENSION = re.compile(r'\s*(-?[\d.]+)\s*(em|ex|mu|pt|px|bp|cm|mm|in|pc|sp)?')
_UNIT_CELLS = {
    'em': 1.0,
    'ex': 0.5,
    'mu': 1 / 18,
    'pt': 0.1,
    'px': 0.1,
    'bp': 0.1,
    'cm': 2.8,
    'mm': 0.28,
    'in': 7.0,
    'pc': 1.2,
    'sp': 0.0,
}


def _read_group(source: str, pos: int) -> Tuple[Optional[str], int]:
    """Read the ``{...}`` group at *pos* (after spaces): its source and the position after it."""
    while pos < len(source) and source[pos].isspace():
        pos += 1
    if pos >= len(source) or source[pos] != '{':
        return None, pos
    depth = 0
    start = pos + 1
    while pos < len(source):
        ch = source[pos]
        if ch == '\\':
            pos += 2
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return source[start:pos], pos + 1
        pos += 1
    return source[start:], len(source)


def _read_optional(source: str, pos: int) -> Tuple[Optional[str], int]:
    """Read the ``[...]`` argument at *pos* (after spaces), allowing braces inside."""
    scan = pos
    while scan < len(source) and source[scan].isspace():
        scan += 1
    if scan >= len(source) or source[scan] != '[':
        return None, pos
    depth = 0
    index = scan + 1
    while index < len(source):
        ch = source[index]
        if ch == '\\':
            index += 2
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        elif ch == ']' and depth == 0:
            return source[scan + 1 : index], index + 1
        index += 1
    return None, pos


def _split_top_level(source: str, separator: str) -> List[str]:
    """Split *source* on *separator* (``\\\\`` or ``&``) outside groups and environments."""
    parts: List[str] = []
    depth = 0
    env_depth = 0
    start = 0
    index = 0
    while index < len(source):
        ch = source[index]
        if ch == '\\':
            edge = _ENVIRONMENT_EDGE.match(source, index)
            if edge:
                env_depth += 1 if edge.group(1) == 'begin' else -1
                index = edge.end()
                continue
            if (
                separator == '\\\\'
                and source.startswith('\\\\', index)
                and depth == 0
                and env_depth == 0
            ):
                parts.append(source[start:index])
                index += 2
                _, after = _read_optional(source, index)  # spacing such as ``\\[2pt]``
                index = start = after
                continue
            if (
                separator == '\\\\'
                and source.startswith('\\cr', index)
                and depth == 0
                and env_depth == 0
                and not source[index + 3 : index + 4].isalpha()
            ):
                parts.append(source[start:index])
                index = start = index + 3
                continue
            index += 2
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        elif ch == separator and depth == 0 and env_depth == 0:
            parts.append(source[start:index])
            start = index + 1
        index += 1
    parts.append(source[start:])
    return parts


def _strip_comments(source: str) -> str:
    if '%' not in source:
        return source
    out = []
    index = 0
    while index < len(source):
        ch = source[index]
        if ch == '\\':
            out.append(source[index : index + 2])
            index += 2
            continue
        if ch == '%':
            end = source.find('\n', index)
            index = len(source) if end < 0 else end
            continue
        out.append(ch)
        index += 1
    return ''.join(out)


def _strip_math_delimiters(source: str) -> str:
    """Remove ``$$…$$``, ``\\[…\\]``, ``\\(…\\)`` or ``$…$`` wrapped around a whole formula."""
    for opening, closing in (('$$', '$$'), ('\\[', '\\]'), ('\\(', '\\)'), ('$', '$')):
        if (
            len(source) > len(opening) + len(closing)
            and source.startswith(opening)
            and source.endswith(closing)
        ):
            return source[len(opening) : -len(closing)].strip()
    return source


# ── text mode ─────────────────────────────────────────────────────────────────

_TEXT_ESCAPES = {
    '&': '&',
    '%': '%',
    '#': '#',
    '$': '$',
    '_': '_',
    '{': '{',
    '}': '}',
    ' ': ' ',
    '\\': ' ',
    ',': ' ',
    ';': ' ',
    ':': ' ',
    '!': '',
    '~': '~',
    '^': '^',
    '-': '',
    '/': '',
    '@': '',
}
_TEXT_WORDS = {
    'LaTeX': 'LaTeX',
    'TeX': 'TeX',
    'ldots': '…',
    'dots': '…',
    'textendash': '–',
    'textemdash': '—',
    'textbullet': '•',
    'quad': '  ',
    'qquad': '    ',
    'ss': 'ß',
    'textasciitilde': '~',
    'textunderscore': '_',
    'textbar': '|',
    'textless': '<',
    'textgreater': '>',
    'slash': '/',
    'enspace': ' ',
    'thinspace': ' ',
}
_TEXT_QUOTES = (('---', '—'), ('--', '–'), ('``', '“'), ("''", '”'))


def _text_mode(raw: str, parser: '_Parser') -> str:
    """Render the argument of ``\\text`` and friends: prose with inline ``$math$``."""
    out: List[str] = []
    index = 0
    length = len(raw)
    while index < length:
        ch = raw[index]
        if ch == '\\':
            match = _COMMAND.match(raw, index)
            name = match.group(1) if match else ''
            index = match.end() if match else index + 1
            if name in _TEXT_ESCAPES:
                out.append(_TEXT_ESCAPES[name])
                continue
            if name.isalpha():
                while index < length and raw[index] == ' ':  # TeX eats spaces after a control word
                    index += 1
            if name in _TEXT_COMMANDS or name in ('textcolor', 'colorbox', 'href', 'fbox', 'boxed'):
                if name in ('textcolor', 'colorbox', 'href'):
                    _, index = _read_group(raw, index)
                group, index = _read_group(raw, index)
                out.append(_text_mode(group or '', parser))
            elif name in _TEXT_WORDS:
                out.append(_TEXT_WORDS[name])
            elif name in _ACCENTS:
                group, index = _read_group(raw, index)
                if group is None and index < length:
                    group, index = raw[index], index + 1
                mark = _ACCENTS[name]
                out.append(
                    ''.join(
                        c + mark if not c.isspace() else c for c in _text_mode(group or '', parser)
                    )
                )
            elif name in _SYMBOLS:
                out.append(_SYMBOLS[name][0])
            else:
                out.append('\\' + name)
        elif ch == '$':
            double = raw.startswith('$$', index)
            start = index + (2 if double else 1)
            end = raw.find('$$' if double else '$', start)
            if end < 0:
                end = length
            out.append(parser.box(raw[start:end], 'text').flat())
            index = end + (2 if double else 1)
        elif ch in '{}':
            index += 1
        elif ch == '~':
            out.append('\u00a0')
            index += 1
        else:
            for typed, printed in _TEXT_QUOTES:
                if raw.startswith(typed, index):
                    out.append(printed)
                    index += len(typed)
                    break
            else:
                out.append(ch)
                index += 1
    return re.sub(r'\s+', ' ', ''.join(out)).replace('\u00a0', ' ')


# ── the parser ────────────────────────────────────────────────────────────────

_MAX_EXPANSIONS = 2000
_MAX_SOURCE = 200_000


class _Parser:
    """Reads one row of LaTeX math (no top-level ``\\\\``) into atoms and lays them out.

    *mode* is ``display`` (2-D), ``text`` (inline, one line) or ``script``
    (one line, no spacing around binary operators and relations).
    """

    def __init__(
        self,
        source: str,
        mode: str,
        macros: Dict[str, Any],
        budget: List[int],
        can_display: bool,
        font: Optional[Dict[str, str]] = None,
    ) -> None:
        self.source = source
        self.pos = 0
        self.mode = mode
        self.macros = macros
        self.budget = budget
        self.can_display = can_display
        self.font = font
        self.atoms: List[_Atom] = []
        self.infix: Optional[Tuple[str, List[_Atom], str]] = None
        self.tag: Optional[str] = None

    # -- helpers ----------------------------------------------------------------

    @property
    def display(self) -> bool:
        return self.mode == 'display'

    def sub(self, source: str, mode: Optional[str] = None, font: Any = False) -> '_Parser':
        return _Parser(
            source,
            mode or self.mode,
            self.macros,
            self.budget,
            self.can_display,
            self.font if font is False else font,
        )

    def box(self, source: str, mode: Optional[str] = None, font: Any = False) -> _Box:
        return self.sub(source, mode, font).run()

    def _peek(self) -> str:
        return self.source[self.pos] if self.pos < len(self.source) else ''

    def _skip_spaces(self) -> None:
        while self.pos < len(self.source) and self.source[self.pos].isspace():
            self.pos += 1

    def _read_command_name(self) -> str:
        match = _COMMAND.match(self.source, self.pos - 1)
        if not match:
            return ''
        self.pos = match.end()
        return match.group(1)

    def _group(self) -> Optional[str]:
        group, self.pos = _read_group(self.source, self.pos)
        return group

    def _optional(self) -> Optional[str]:
        value, self.pos = _read_optional(self.source, self.pos)
        return value

    def _star(self) -> bool:
        if self._peek() == '*':
            self.pos += 1
            return True
        return False

    def _raw_atom(self) -> str:
        """Read one argument: a group, a command or a single character, as source."""
        self._skip_spaces()
        group = self._group()
        if group is not None:
            return group
        if self._peek() == '\\':
            match = _COMMAND.match(self.source, self.pos)
            self.pos = match.end() if match else self.pos + 1
            return match.group(0) if match else '\\'
        ch = self._peek()
        self.pos += 1 if ch else 0
        return ch

    def _argument(self, mode: Optional[str] = None) -> _Box:
        return self.box(self._raw_atom(), mode)

    def _script_text(self) -> str:
        return self._argument('script').flat()

    def _push(self, atom: _Atom) -> None:
        self.atoms.append(atom)

    def _push_text(self, text: str, kind: str = ORD) -> None:
        self._push(_Atom(kind, _text_box(text)))

    def _push_box(self, box: _Box, kind: str = ORD) -> _Atom:
        atom = _Atom(kind, box)
        self._push(atom)
        return atom

    def _push_char(self, ch: str, kind: Optional[str] = None) -> None:
        if kind is None:
            kind = _CHAR_KIND.get(ch, ORD)
        if ch == '-':
            ch = '−'
        elif ch == '*':
            ch = '∗'
        if kind == ORD and self.font is not None:
            ch = self.font.get(ch, ch)
        delim = ch if kind in (OPEN, CLOSE) and ch in _DELIMITER_CHARS else None
        self._push(_Atom(kind, _text_box(ch), delim=delim))

    def _space(self, cells: int) -> None:
        self._push(_Atom(SPACE, _text_box(''), space=cells))

    def _last(self) -> _Atom:
        if not self.atoms or self.atoms[-1].kind == SPACE:
            self._push_text('')
        return self.atoms[-1]

    # -- parsing ---------------------------------------------------------------

    def run(self) -> _Box:
        atoms = self.parse()
        if self.tag is not None:
            # An equation number goes after the formula, wherever \tag was written.
            atoms.append(_Atom(SPACE, _text_box(''), space=4 if self.display else 2))
            atoms.append(_Atom(ORD, _text_box(self.tag)))
        if self.infix is None:
            return _layout(atoms, self.mode)
        kind, numerator, closing = self.infix
        part_mode = 'display' if self.display else 'script'
        top = _layout(numerator, part_mode)
        bottom = _layout(atoms, part_mode)
        if kind == 'over':
            return self._fraction_box(top, bottom)
        return self._binom_box(top, bottom, closing)

    def parse(self) -> List[_Atom]:
        while self.pos < len(self.source):
            ch = self.source[self.pos]
            if ch.isspace():
                self.pos += 1
            elif ch == '\\':
                self.pos += 1
                self._command(self._read_command_name())
            elif ch == '{':
                group = self._group() or ''
                self._push_box(self.box(group))
            elif ch in '^_':
                self.pos += 1
                self._attach_script(ch, self._argument('script'))
            elif ch == "'":
                count = 0
                while self._peek() == "'":
                    self.pos += 1
                    count += 1
                self._attach_script('^', _text_box('′' * count), prefix=True)
            elif ch in '&}$':
                self.pos += 1  # stray alignment point, brace or dollar
            elif ch == '~':
                self.pos += 1
                self._space(1)
            elif ch == '%':
                end = self.source.find('\n', self.pos)
                self.pos = len(self.source) if end < 0 else end
            else:
                self.pos += 1
                self._push_char(ch)
        return self.atoms

    def _attach_script(self, which: str, box: _Box, prefix: bool = False) -> None:
        atom = self._last()
        current = atom.sup if which == '^' else atom.sub
        if current is not None:
            first, second = (box, current) if prefix else (current, box)
            if first.height == 1 and second.height == 1:
                box = _text_box(first.lines[0] + second.lines[0])
            else:
                box = second
        if which == '^':
            atom.sup = box
        else:
            atom.sub = box

    # -- commands --------------------------------------------------------------

    def _command(self, name: str) -> None:
        if not name:
            self._push_text('\\')
            return
        if name in self.macros and self._expand(name):
            return
        symbol = _SYMBOLS.get(name)
        if symbol is not None:
            char, kind = symbol
            if kind == ORD and self.font is not None:
                char = self.font.get(char, char)
            delim = char if kind in (OPEN, CLOSE) and char in _DELIMITER_CHARS else None
            self._push(_Atom(kind, _text_box(char), delim=delim))
            return
        big = _BIG_OPERATORS.get(name)
        if big is not None:
            char, limits, integral = big
            self._push(_Atom(OP, _text_box(char), limits=limits, integral=integral))
            return
        if name in _FUNCTION_NAMES:
            self._push(_Atom(OP, _text_box(_FUNCTION_NAMES[name]), limits=name in _LIMIT_FUNCTIONS))
            return
        if name in _SPACING:
            self._space(_SPACING[name])
            return
        handler = _HANDLERS.get(name)
        if handler is not None:
            handler(self, name)
            return
        if name in _IGNORED:
            return
        if name in _DROP_ARGUMENT:
            self._raw_atom()
            return
        if name in _DELIMITER_SIZES:
            delimiter = self._read_delimiter()
            kind = _DELIMITER_SIZES[name]
            if kind == ORD:
                kind = _CHAR_KIND.get(delimiter, ORD)
            self._push(
                _Atom(
                    kind,
                    _text_box(delimiter),
                    delim=delimiter if kind in (OPEN, CLOSE) and delimiter else None,
                )
            )
            return
        if name in _FONTS:
            self._push_box(self.box(self._raw_atom(), font=_FONTS[name]))
            return
        if name in _FONT_SWITCHES:
            self.font = _FONT_SWITCHES[name]
            return
        if name in _TEXT_COMMANDS:
            self._push_text(_text_mode(self._raw_atom(), self))
            return
        if name in _ACCENTS:
            self._accent(name)
            return
        if name in _CLASS_COMMANDS:
            self._push_box(self._argument(), _CLASS_COMMANDS[name])
            return
        if name in _EXTENSIBLE_ARROWS:
            self._extensible_arrow(name)
            return
        if name in _TRANSPARENT:
            self._push_box(self._argument())
            return
        # Unknown command: keep the source, so nothing is silently lost.
        group = self._group() if self._peek() == '{' else None
        if group is None:
            self._push_text('\\' + name)
        else:
            self._push_text('\\' + name + '{' + self.box(group, 'text').flat() + '}')

    # -- macros ----------------------------------------------------------------

    def _expand(self, name: str) -> bool:
        definition = self.macros[name]
        if isinstance(definition, str):
            numbers = [int(n) for n in re.findall(r'#([1-9])', definition)]
            definition = (max(numbers, default=0), None, definition)
        count, default, body = definition
        self.budget[0] += 1
        if self.budget[0] > _MAX_EXPANSIONS or len(self.source) > _MAX_SOURCE:
            return False
        arguments: List[str] = []
        if default is not None and count:
            optional = self._optional()
            arguments.append(default if optional is None else optional)
        while len(arguments) < count:
            arguments.append(self._raw_atom())
        expansion = re.sub(
            r'#([1-9])',
            lambda m: (
                '{' + arguments[int(m.group(1)) - 1] + '}'
                if int(m.group(1)) <= len(arguments)
                else ''
            ),
            body,
        )
        self.source = self.source[: self.pos] + ' ' + expansion + ' ' + self.source[self.pos :]
        return True

    def _macro_name(self) -> str:
        self._skip_spaces()
        group = self._group()
        target = group.strip() if group is not None else self._raw_atom()
        return target.lstrip('\\').strip()

    def _define(self, name: str) -> None:
        self._star()
        target = self._macro_name()
        count = self._optional()
        default = self._optional() if count is not None else None
        body = self._group()
        if body is None:
            body = self._raw_atom()
        if not target or (name == 'providecommand' and target in self.macros):
            return
        try:
            number = int((count or '0').strip())
        except ValueError:
            number = 0
        self.macros[target] = (max(0, min(number, 9)), default, body)

    def _def(self, name: str) -> None:
        self._skip_spaces()
        target = self._raw_atom().lstrip('\\')
        start = self.pos
        while self.pos < len(self.source) and self.source[self.pos] != '{':
            self.pos += 1
        parameters = self.source[start : self.pos]
        body = self._group() or ''
        if target:
            self.macros[target] = (len(re.findall(r'#[1-9]', parameters)), None, body)

    def _declare_operator(self, name: str) -> None:
        limits = self._star()
        target = self._macro_name()
        text = self._group() or ''
        if target:
            self.macros[target] = (
                0,
                None,
                '\\operatorname' + ('*' if limits else '') + '{' + text + '}',
            )

    # -- constructs ----------------------------------------------------------

    def _fraction_box(self, numerator: _Box, denominator: _Box) -> _Box:
        if self.display:
            width = max(numerator.width, denominator.width) + 2
            lines = [*_place(numerator, width), '─' * width, *_place(denominator, width)]
            return _Box(lines, numerator.height)
        top, bottom = numerator.flat().strip(), denominator.flat().strip()
        vulgar = _VULGAR_FRACTIONS.get((top, bottom))
        if vulgar:
            return _text_box(vulgar)
        if top.isdigit() and bottom.isdigit():
            return _text_box(f'{_to_script(top, _SUPERSCRIPT)}⁄{_to_script(bottom, _SUBSCRIPT)}')
        if not _is_atomic(top):
            top = f'({top})'
        if not _is_atomic(bottom):
            bottom = f'({bottom})'
        return _text_box(f'({top}/{bottom})')

    def _binom_box(self, top: _Box, bottom: _Box, closing: str = ')') -> _Box:
        opening = {')': '(', ']': '[', '}': '{', '': ''}[closing]
        if self.display:
            stacked = _vstack([top, _text_box(''), bottom], 1)
            return _surround(stacked, opening, closing)
        if closing == ')':
            return _text_box(f'C({top.flat()}, {bottom.flat()})')
        return _text_box(f'{opening}{top.flat()} {bottom.flat()}{closing}')

    def _frac(self, name: str) -> None:
        if name == 'cfrac':
            self._optional()
        display = self.display and name != 'tfrac'
        part_mode = 'display' if display else 'script'
        numerator = self._argument(part_mode)
        denominator = self._argument(part_mode)
        mode, self.mode = self.mode, ('display' if display else 'text')
        box = self._fraction_box(numerator, denominator)
        self.mode = mode
        self._push_box(box, INNER if box.height > 1 else ORD)

    def _binom(self, name: str) -> None:
        display = self.display and name != 'tbinom'
        part_mode = 'display' if display else 'script'
        top = self._argument(part_mode)
        bottom = self._argument(part_mode)
        mode, self.mode = self.mode, ('display' if display else 'text')
        box = self._binom_box(top, bottom)
        self.mode = mode
        self._push_box(box, INNER if box.height > 1 else ORD)

    def _genfrac(self, name: str) -> None:
        opening = (self._group() or '').strip().lstrip('\\')
        closing = (self._group() or '').strip().lstrip('\\')
        thickness = (self._group() or '').strip()
        self._group()  # style
        top, bottom = self._argument(), self._argument()
        if thickness and thickness.rstrip('ptemx ').strip('.0') == '':
            box = self._binom_box(top, bottom, _SYMBOLS.get(closing, (closing, ORD))[0] or '')
        else:
            box = self._fraction_box(top, bottom)
            if opening or closing:
                box = _surround(
                    box,
                    _SYMBOLS.get(opening, (opening, ORD))[0],
                    _SYMBOLS.get(closing, (closing, ORD))[0],
                )
        self._push_box(box, INNER if box.height > 1 else ORD)

    def _infix(self, name: str) -> None:
        kind = 'over' if name == 'over' else 'atop'
        closing = {'choose': ')', 'brack': ']', 'brace': '}', 'atop': ''}.get(name, '')
        self.infix = (kind, self.atoms, closing)
        self.atoms = []

    def _sqrt(self, name: str) -> None:
        degree_source = self._optional()
        radicand = self._argument()
        degree = self.box(degree_source, 'script').flat().strip() if degree_source else ''
        if degree == '2':
            degree = ''
        sign = {'': '√', '3': '∛', '4': '∜'}.get(degree)
        if sign is None:
            sign = (_to_script(degree, _SUPERSCRIPT) or degree) + '√'
        if not self.display or (radicand.height == 1 and _is_simple_radicand(radicand.lines[0])):
            text = radicand.flat()
            self._push_text(sign + (text if _is_simple_radicand(text) else f'({text})'))
            return
        if radicand.height == 1:
            top = ' ' * cell_len(sign) + '_' * radicand.width
            self._push_box(_Box([top, sign + radicand.lines[0]], 1))
            return
        height = radicand.height
        prefix = height + 1
        lines = [' ' * prefix + '_' * (radicand.width + 1)]
        if degree and cell_len(degree) <= prefix - 1:
            lines[0] = _align(degree, prefix) + lines[0][prefix:]
        for row, line in enumerate(_place(radicand, radicand.width, 'l')):
            if row == height - 1:
                stroke = _align('╲╱', prefix)
            else:
                column = height - row
                stroke = ' ' * column + '╱' + ' ' * (prefix - column - 1)
            lines.append(stroke + ' ' + line)
        self._push_box(_Box(lines, radicand.baseline + 1), ORD)

    def _accent(self, name: str) -> None:
        argument = self._argument()
        if (
            self.display
            and name in _WIDE_ACCENT_ROWS
            and (argument.width > 1 or argument.height > 1)
        ):
            row = _WIDE_ACCENT_ROWS[name](argument.width)
            self._push_box(_vstack([_text_box(row), argument], 1, 'l'))
            return
        mark = _ACCENTS[name]
        lines = [
            ''.join(c + mark if not c.isspace() else c for c in line) for line in argument.lines
        ]
        self._push_box(_Box(lines, argument.baseline))

    def _not(self, name: str) -> None:
        following = self._raw_atom()
        box = self.box(following)
        text = box.flat()
        if not text:
            self._push_text('/')
            return
        composed = unicodedata.normalize('NFC', text[0] + '\u0338') + text[1:]
        self._push_text(composed, _CHAR_KIND.get(text[0], REL))

    def _overset(self, name: str) -> None:
        over = self._argument('script')
        base_source = self._raw_atom()
        base_parser = self.sub(base_source)
        base_atoms = base_parser.parse()
        kind = base_atoms[0].kind if len(base_atoms) == 1 else ORD
        base = _layout(base_atoms, self.mode)
        if self.display:
            if name == 'underset':
                box = _vstack([base, over], 0)
            else:
                box = _vstack([over, base], 1)
            self._push_box(box, kind)
            return
        atom = self._push_box(base, kind)
        if name == 'underset':
            atom.sub = over
        else:
            atom.sup = over

    def _brace(self, name: str) -> None:
        content = self._argument()
        if not self.display:
            atom = self._push_box(content)
            atom.paren_base = True
            return
        width = content.width
        over = name in ('overbrace', 'overbracket')
        if name.endswith('bracket'):
            row = ('┌' + '─' * (width - 2) + '┐') if over else ('└' + '─' * (width - 2) + '┘')
        elif width < 3:
            row = ('⏞' if over else '⏟') * width
        else:
            left, right, tip = ('╭', '╮', '┴') if over else ('╰', '╯', '┬')
            middle = (width - 2) // 2
            row = left + '─' * middle + tip + '─' * (width - 3 - middle) + right
        if width < 2 and name.endswith('bracket'):
            row = '─' * width
        box = (
            _vstack([_text_box(row), content], 1, 'l')
            if over
            else _vstack([content, _text_box(row)], 0, 'l')
        )
        atom = self._push_box(box)
        atom.limits = True

    def _boxed(self, name: str) -> None:
        content = (
            _text_box(_text_mode(self._raw_atom(), self)) if name == 'fbox' else self._argument()
        )
        if not self.display:
            self._push_text(f'[{content.flat()}]')
            return
        width = content.width + 2
        lines = ['┌' + '─' * width + '┐']
        lines += ['│ ' + line + ' │' for line in _place(content, content.width, 'l')]
        lines.append('└' + '─' * width + '┘')
        self._push_box(_Box(lines, content.baseline + 1))

    def _phantom(self, name: str) -> None:
        content = self._argument()
        if name == 'vphantom':
            self._push_box(_Box([''] * content.height, content.baseline))
        elif name == 'hphantom':
            self._push_text(' ' * content.width)
        else:
            self._push_box(_Box([' ' * content.width] * content.height, content.baseline))

    def _operatorname(self, name: str) -> None:
        limits = self._star() or name == 'mathop'
        text = self.box(self._raw_atom(), 'script', font=None).flat()
        self._push(_Atom(OP, _text_box(text), limits=limits))

    def _limits(self, name: str) -> None:
        if self.atoms and self.atoms[-1].kind == OP:
            self.atoms[-1].limits = name == 'limits'

    def _style(self, name: str) -> None:
        if name == 'textstyle' and self.mode == 'display':
            self.mode = 'text'
        elif name == 'displaystyle' and self.mode == 'text' and self.can_display:
            self.mode = 'display'

    def _extensible_arrow(self, name: str) -> None:
        below_source = self._optional()
        above = self._argument('script')
        below = self.box(below_source, 'script') if below_source else None
        draw, inline = _EXTENSIBLE_ARROWS[name]
        if not self.display:
            atom = self._push_box(_text_box(inline), REL)
            if above.flat():
                atom.sup = above
            if below is not None and below.flat():
                atom.sub = below
            return
        width = max(above.width, below.width if below else 0) + 2
        boxes = [above, _text_box(draw(max(width, 2)))]
        if below is not None:
            boxes.append(below)
        self._push_box(_vstack(boxes, 1), REL)

    def _modulo(self, name: str) -> None:
        if name == 'bmod':
            self._push_text('mod', BIN)
            return
        argument = self._argument().flat()
        self._space(2 if self.display else 1)
        if name == 'pmod':
            self._push_text(f'(mod {argument})')
        elif name == 'pod':
            self._push_text(f'({argument})')
        else:
            self._push_text(f'mod {argument}')

    def _tag(self, name: str) -> None:
        starred = self._star()
        text = _text_mode(self._raw_atom(), self)
        self.tag = text if starred else f'({text})'

    def _substack(self, name: str) -> None:
        body = self._group() or ''
        rows = [row for row in _split_top_level(body, '\\\\') if row.strip()]
        boxes = [self.box(row) for row in rows] or [_text_box('')]
        if self.display or self.mode == 'script':
            self._push_box(_vstack(boxes, 0))
        else:
            self._push_text(', '.join(box.flat() for box in boxes))

    def _color(self, name: str) -> None:
        if name in (
            'textcolor',
            'href',
            'class',
            'cssId',
            'htmlClass',
            'htmlId',
            'htmlStyle',
            'htmlData',
        ):
            self._raw_atom()
            self._push_box(self._argument())
        elif name in ('colorbox', 'fcolorbox'):
            self._raw_atom()
            if name == 'fcolorbox':
                self._raw_atom()
            self._push_text(_text_mode(self._raw_atom(), self))
        elif name == 'url':
            self._push_text(self._group() or '')

    def _dimension_space(self, name: str) -> None:
        if name in ('hspace', 'hspace*'):
            self._star()
            amount = self._group() or ''
        else:
            match = _DIMENSION.match(self.source, self.pos)
            amount = match.group(0) if match else ''
            self.pos = match.end() if match else self.pos
        match = _DIMENSION.match(amount)
        if not match:
            return
        try:
            value = float(match.group(1))
        except ValueError:
            return
        unit = match.group(2) or ('mu' if name in ('mkern', 'mskip') else 'pt')
        cells = round(value * _UNIT_CELLS.get(unit, 0.1))
        if cells:
            self._space(max(-4, min(cells, 20)))

    def _read_delimiter(self) -> str:
        self._skip_spaces()
        if self._peek() == '\\':
            match = _COMMAND.match(self.source, self.pos)
            if match is None:
                self.pos += 1
                return ''
            self.pos = match.end()
            name = match.group(1)
            if name in _SYMBOLS:
                return _SYMBOLS[name][0]
            return '\\' + name
        if self._peek() == '{':
            return self.box(self._group() or '').flat()
        ch = self._peek()
        self.pos += 1 if ch else 0
        return _DELIMITER_ALIASES.get(ch, ch)

    def _left(self, name: str) -> None:
        opening = self._read_delimiter()
        source = self.source
        index = self.pos
        depth = 0
        braces = 0
        segments: List[str] = []
        middles: List[str] = []
        segment_start = index
        closing = ''
        while index < len(source):
            ch = source[index]
            if ch == '\\':
                match = _COMMAND.match(source, index)
                command = match.group(1) if match else ''
                end = match.end() if match else index + 1
                if braces == 0 and command in ('left', 'right', 'middle'):
                    if command == 'left':
                        depth += 1
                    elif command == 'right' and depth > 0:
                        depth -= 1
                    elif depth == 0:
                        segments.append(source[segment_start:index])
                        self.pos = end
                        delimiter = self._read_delimiter()
                        if command == 'right':
                            closing = delimiter
                            break
                        middles.append(delimiter)
                        index = segment_start = self.pos
                        continue
                index = end
                continue
            if ch == '{':
                braces += 1
            elif ch == '}':
                braces -= 1
            index += 1
        else:
            segments.append(source[segment_start:])
            self.pos = len(source)
        boxes = [self.box(segment) for segment in segments]
        above = max(box.above for box in boxes)
        below = max(box.below for box in boxes)
        parts: List[_Box] = []
        if opening:
            parts.append(_tall_delimiter(opening, above, below))
        for position, box in enumerate(boxes):
            if position:
                middle = middles[position - 1]
                parts.append(_tall_delimiter(middle, above, below))
            parts.append(box)
        if closing:
            parts.append(_tall_delimiter(closing, above, below))
        result = _hjoin(parts) if parts else _text_box('')
        atom = self._push_box(result, INNER if result.height > 1 else ORD)
        atom.leading_open = bool(opening)

    def _stray_right(self, name: str) -> None:
        delimiter = self._read_delimiter()
        if delimiter and name == 'middle':
            self._push_text(delimiter, REL)
        elif delimiter:
            self._push(_Atom(CLOSE, _text_box(delimiter)))

    def _environment(self, name: str) -> None:
        env = (self._group() or '').strip()
        body_start = self.pos
        depth = 1
        body_end = len(self.source)
        for match in _ENVIRONMENT_EDGE.finditer(self.source, self.pos):
            depth += 1 if match.group(1) == 'begin' else -1
            if depth == 0:
                body_end = match.start()
                self.pos = match.end()
                break
        else:
            self.pos = len(self.source)
        box = _layout_environment(env, self.source[body_start:body_end], self)
        self._push_box(box)

    def _end(self, name: str) -> None:
        self._group()  # an unmatched \end: drop it

    def _row_break(self, name: str) -> None:
        self._optional()
        self._space(1)

    def _sideset(self, name: str) -> None:
        # \sideset{_a^b}{_c^d}\sum: scripts on an empty atom, then on the operator.
        before = self._group() or ''
        after = self._group() or ''
        operator = self._raw_atom()
        self.source = (
            self.source[: self.pos]
            + ' {}'
            + before
            + ' '
            + operator
            + after
            + ' '
            + self.source[self.pos :]
        )


_HANDLERS = {
    'newcommand': _Parser._define,
    'renewcommand': _Parser._define,
    'providecommand': _Parser._define,
    'def': _Parser._def,
    'gdef': _Parser._def,
    'DeclareMathOperator': _Parser._declare_operator,
    'frac': _Parser._frac,
    'dfrac': _Parser._frac,
    'tfrac': _Parser._frac,
    'cfrac': _Parser._frac,
    'binom': _Parser._binom,
    'dbinom': _Parser._binom,
    'tbinom': _Parser._binom,
    'genfrac': _Parser._genfrac,
    'over': _Parser._infix,
    'choose': _Parser._infix,
    'atop': _Parser._infix,
    'brack': _Parser._infix,
    'brace': _Parser._infix,
    'sqrt': _Parser._sqrt,
    'not': _Parser._not,
    'overset': _Parser._overset,
    'stackrel': _Parser._overset,
    'underset': _Parser._overset,
    'overbrace': _Parser._brace,
    'underbrace': _Parser._brace,
    'overbracket': _Parser._brace,
    'underbracket': _Parser._brace,
    'boxed': _Parser._boxed,
    'fbox': _Parser._boxed,
    'framebox': _Parser._boxed,
    'phantom': _Parser._phantom,
    'hphantom': _Parser._phantom,
    'vphantom': _Parser._phantom,
    'operatorname': _Parser._operatorname,
    'mathop': _Parser._operatorname,
    'limits': _Parser._limits,
    'nolimits': _Parser._limits,
    'displaystyle': _Parser._style,
    'textstyle': _Parser._style,
    'pmod': _Parser._modulo,
    'bmod': _Parser._modulo,
    'mod': _Parser._modulo,
    'pod': _Parser._modulo,
    'tag': _Parser._tag,
    'substack': _Parser._substack,
    'textcolor': _Parser._color,
    'colorbox': _Parser._color,
    'fcolorbox': _Parser._color,
    'href': _Parser._color,
    'url': _Parser._color,
    'class': _Parser._color,
    'cssId': _Parser._color,
    'htmlClass': _Parser._color,
    'htmlId': _Parser._color,
    'htmlStyle': _Parser._color,
    'htmlData': _Parser._color,
    'hspace': _Parser._dimension_space,
    'hskip': _Parser._dimension_space,
    'kern': _Parser._dimension_space,
    'mkern': _Parser._dimension_space,
    'mskip': _Parser._dimension_space,
    'left': _Parser._left,
    'right': _Parser._stray_right,
    'middle': _Parser._stray_right,
    'begin': _Parser._environment,
    'end': _Parser._end,
    '\\': _Parser._row_break,
    'sideset': _Parser._sideset,
}


# ── environments ──────────────────────────────────────────────────────────────


def _column_spec(spec: str) -> Tuple[List[str], List[int]]:
    """Alignments (``l``/``c``/``r``) and the number of ``|`` rules before each column."""
    expanded = spec
    for _ in range(10):  # *{3}{c} repeats
        match = re.search(r'\*\s*\{(\d+)\}\s*\{([^{}]*)\}', expanded)
        if not match:
            break
        expanded = (
            expanded[: match.start()]
            + match.group(2) * min(int(match.group(1)), 50)
            + expanded[match.end() :]
        )
    aligns: List[str] = []
    bars = [0]
    index = 0
    while index < len(expanded):
        ch = expanded[index]
        if ch in 'lcr':
            aligns.append(ch)
            bars.append(0)
        elif ch in 'pmbX':
            aligns.append('l')
            bars.append(0)
            _, index = _read_group(expanded, index + 1)
            continue
        elif ch in '|:':
            bars[-1] += 1
        elif ch in '@!><':
            _, index = _read_group(expanded, index + 1)
            continue
        index += 1
    return aligns, bars


def _take_leading(body: str, optional: bool = False) -> Tuple[Optional[str], str]:
    if optional:
        value, pos = _read_optional(body, 0)
    else:
        value, pos = _read_group(body, 0)
    return value, body[pos:]


_HLINE = re.compile(r'\s*\\(hline|hdashline|cline\s*\{[^{}]*\}|toprule|midrule|bottomrule)')


def _layout_environment(name: str, body: str, parser: _Parser, row_separator: str = '; ') -> _Box:
    """Lay out a matrix-like or alignment environment."""
    base = name.rstrip('*')
    aligns: Optional[List[str]] = None
    bars: Optional[List[int]] = None
    if base in _ARRAYS:
        spec, body = _take_leading(body)
        aligns, bars = _column_spec(spec or '')
    elif base in ('alignat', 'alignedat', 'xalignat', 'xxalignat'):
        _, body = _take_leading(body)
    elif name.endswith('*') and base in _MATRIX_DELIMITERS:
        option, body = _take_leading(body, optional=True)
        if option and option.strip() in ('l', 'c', 'r'):
            aligns = [option.strip()] * 64
    elif base in ('CD',):
        body = re.sub(r'@(>|<|V|A|=|\|)(\{[^{}]*\})?(\{[^{}]*\})?', ' & ', body)

    rows: List[List[str]] = []
    rules: Dict[int, int] = {}  # row index -> number of rules above it
    for source in _split_top_level(body, '\\\\'):
        count = 0
        while True:
            match = _HLINE.match(source)
            if not match:
                break
            count += 1
            source = source[match.end() :]
        if count:
            rules[len(rows)] = rules.get(len(rows), 0) + count
        if source.strip() or not count:
            rows.append(_split_top_level(source, '&'))
    while rows and len(rows[-1]) == 1 and not rows[-1][0].strip() and len(rows) - 1 not in rules:
        rows.pop()
    if not rows:
        return _text_box('')

    aligned = base not in _MATRIX_DELIMITERS and base not in _GATHER and base != 'eqnarray'
    eqnarray = base == 'eqnarray'

    def cell_source(column: int, source: str) -> str:
        # amsmath starts each right-hand column with an empty atom so that a
        # leading relation (``&= b``) is spaced as a relation.
        if aligned and column % 2 == 1:
            return '{}' + source
        return source

    if not parser.display:
        rendered = []
        for row in rows:
            cells = [parser.box(cell_source(c, s), parser.mode).flat() for c, s in enumerate(row)]
            if aligned or eqnarray:
                rendered.append((' ' if eqnarray else '').join(cells).strip())
            else:
                rendered.append(
                    (' ' if base in _GATHER else ', ').join(cell.strip() for cell in cells)
                )
        text = row_separator.join(line for line in rendered if line)
        opening, closing = _MATRIX_DELIMITERS.get(base, ('', ''))
        if base in ('matrix', 'smallmatrix') or (
            base in _ARRAYS and (len(rows) > 1 or len(rows[0]) > 1)
        ):
            opening, closing = '[', ']'
        if base in _CASES:
            return _text_box(
                (opening + ' ' if opening else '') + text + (' ' + closing if closing else '')
            )
        if row_separator != '; ':
            return _Box(text.split(row_separator))
        return _text_box(opening + text + closing)

    boxes = [[parser.box(cell_source(c, s), 'display') for c, s in enumerate(row)] for row in rows]
    columns = max(len(row) for row in boxes)
    widths = [
        max((row[c].width for row in boxes if c < len(row)), default=0) for c in range(columns)
    ]

    def column_align(column: int, row_index: int) -> str:
        if aligns is not None:
            return aligns[column] if column < len(aligns) else 'c'
        if base in _CASES:
            return 'l'
        if aligned:
            return 'r' if column % 2 == 0 else 'l'
        if eqnarray:
            return ('r', 'c', 'l')[column] if column < 3 else 'l'
        if base == 'multline' and len(boxes) > 1:
            if row_index == 0:
                return 'l'
            if row_index == len(boxes) - 1:
                return 'r'
        return 'c'

    def separator(column: int) -> str:
        if bars is not None:
            count = bars[column + 1] if column + 1 < len(bars) else 0
            return ' ' + '│' * count + ' ' if count else '  '
        if aligned:
            return '' if column % 2 == 0 else '   '
        if eqnarray:
            return ' '
        return '  '

    outer_left = '│' * bars[0] + ' ' if bars and bars[0] else ''
    outer_right = (
        ' ' + '│' * bars[columns] if bars and len(bars) > columns and bars[columns] else ''
    )

    def skeleton() -> str:
        parts = [outer_left]
        for column in range(columns):
            parts.append(' ' * widths[column])
            if column < columns - 1:
                parts.append(separator(column))
        parts.append(outer_right)
        return ''.join(parts)

    def rule(position: str) -> str:
        template = skeleton()
        junctions = {'top': '┌┬┐', 'mid': '├┼┤', 'bot': '└┴┘'}[position]
        chars = []
        for index, ch in enumerate(template):
            if ch == '│':
                chars.append(
                    junctions[0]
                    if index == 0
                    else junctions[2]
                    if index == len(template) - 1
                    else junctions[1]
                )
            else:
                chars.append('─')
        return ''.join(chars)

    spaced = any(cell.height > 1 for box_row in boxes for cell in box_row)
    lines: List[str] = []
    for row_index, box_row in enumerate(boxes):
        if row_index in rules:
            lines.append(rule('top' if row_index == 0 else 'mid'))
        elif spaced and row_index:
            lines.append(' ' * cell_len(skeleton()) if bars else '')
        above = max(cell.above for cell in box_row)
        below = max(cell.below for cell in box_row)
        for offset in range(-above, below + 1):
            parts = [outer_left]
            for column in range(columns):
                cell = box_row[column] if column < len(box_row) else _text_box('')
                index = cell.baseline + offset
                line = cell.lines[index] if 0 <= index < cell.height else ''
                line = _align(line, cell.width)
                parts.append(_align(line, widths[column], column_align(column, row_index)))
                if column < columns - 1:
                    parts.append(separator(column))
            parts.append(outer_right)
            lines.append(''.join(parts))
    if len(boxes) in rules:
        lines.append(rule('bot'))
    box = _Box(lines, (len(lines) - 1) // 2)
    opening, closing = _MATRIX_DELIMITERS.get(base, ('', ''))
    if opening or closing:
        box = _surround(box, opening, closing, ' ')
    return box


# ── entry points ──────────────────────────────────────────────────────────────


def _render(
    text: str, display: bool, macros: Optional[Dict[str, Any]] = None, rows_on_lines: bool = False
) -> str:
    """Convert without the safety net: errors propagate (used by tests)."""
    source = _strip_math_delimiters(_strip_comments(text).strip())
    macros = {} if macros is None else macros
    budget = [0]
    root = _Parser(source, 'display' if display else 'text', macros, budget, can_display=display)
    rows = _split_top_level(source, '\\\\')
    while rows and not rows[-1].strip():
        rows.pop()
    several = len(rows) > 1 or any(len(_split_top_level(row, '&')) > 1 for row in rows)
    if several:
        box = _layout_environment('split', source, root, '\n' if rows_on_lines else '; ')
    else:
        box = root.run()
    lines = [unicodedata.normalize('NFC', line).rstrip() for line in box.lines]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not display:
        lines = [line.strip() for line in lines]
        return ('\n' if rows_on_lines else ' ').join(lines)
    indent = min((len(line) - len(line.lstrip(' ')) for line in lines if line.strip()), default=0)
    return '\n'.join(line[indent:] for line in lines)


def _convert_math_to_unicode(
    text: str,
    display: bool = False,
    macros: Optional[Dict[str, Any]] = None,
    rows_on_lines: bool = False,
) -> str:
    """Convert LaTeX math to a Unicode plain-text approximation.

    With *display* false the result is one line (inline math).  With
    *display* true it may span several lines: fractions are stacked, limits
    sit above and below big operators, and environments keep their rows and
    columns.  *rows_on_lines* puts each ``\\\\`` row of a linear result on its
    own line.  *macros* maps command names to definitions; ``\\newcommand``
    and ``\\def`` add to it, so sharing one dictionary carries definitions from
    one formula to the next.  Input that cannot be converted is returned as
    written.
    """
    try:
        return _render(text, display, macros, rows_on_lines)
    except (RecursionError, ValueError, IndexError, KeyError, TypeError, AttributeError):
        return text.strip()


class _DisplayMath:
    """A math block: the 2-D layout when it fits the width, the linear form when not."""

    def __init__(self, source: str, macros: Optional[Dict[str, Any]] = None) -> None:
        self.display = _convert_math_to_unicode(source, display=True, macros=macros)
        self.linear = _convert_math_to_unicode(
            source, display=False, macros=macros, rows_on_lines=True
        )
        self.lines = self.display.split('\n')
        self.width = max((cell_len(line) for line in self.lines), default=0)

    def __str__(self) -> str:
        return self.display

    def __rich_console__(self, console: Any, options: Any) -> Any:
        from rich.text import Text

        width = options.max_width
        if self.width <= width:
            pad = ' ' * ((width - self.width) // 2)
            yield Text(
                '\n'.join(pad + line for line in self.lines), no_wrap=True, overflow='ignore'
            )
        else:
            yield Text(self.linear)

    def __rich_measure__(self, console: Any, options: Any) -> Any:
        from rich.measure import Measurement

        words = [cell_len(word) for word in self.linear.split()] or [0]
        return Measurement(min(self.width, max(words)), self.width)
