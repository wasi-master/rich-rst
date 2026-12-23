"""The LaTeX math renderer: linear (inline) and 2-D (display) output."""

import random

import pytest
from rich.console import Console

from rich_rst import RestructuredText
from rich_rst._math import _convert_math_to_unicode, _DisplayMath, _render


def inline(latex, **kwargs):
    return _convert_math_to_unicode(latex, **kwargs)


def display(latex, **kwargs):
    return _convert_math_to_unicode(latex, display=True, **kwargs).splitlines()


def render(markup, width=60):
    return RestructuredText(markup).render_to_string(width)


# ── spacing by atom class ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ('latex', 'expected'),
    [
        ('a+b=c', 'a + b = c'),  # source spaces are ignored; TeX spaces by class
        ('-x', '−x'),  # a leading minus is unary
        ('a = -b', 'a = −b'),
        (r'-\sin\theta', '−sin θ'),
        (r'2\sin x', '2 sin x'),
        (r'\sin(x)', 'sin(x)'),
        ('f(x,y)', 'f(x, y)'),
        (r'\{1,2,3\}', '{1, 2, 3}'),
        ('x:=y', 'x := y'),  # consecutive relations stay together
        (r'n!', 'n!'),
        (r'a \, b \quad c \qquad d', 'a b  c    d'),
        (r'a\!b', 'ab'),
        (r'\text{if } x', 'if x'),
    ],
)
def test_inline_spacing(latex, expected):
    assert inline(latex) == expected


def test_scripts_are_set_tight():
    assert inline(r'x^{n+1}') == 'xⁿ⁺¹'
    assert inline(r'\lim_{x \to 0} f') == 'lim_(x→0) f'


# ── inline (linear) constructs ────────────────────────────────────────────────


@pytest.mark.parametrize(
    ('latex', 'expected'),
    [
        (r'\frac{3}{16}', '³⁄₁₆'),
        (r'\frac{x^n}{n!}', '(xⁿ/n!)'),
        (r'-\frac{\partial B}{\partial t}', '−(∂B/∂t)'),
        (r'\sqrt{ab}', '√(ab)'),
        (r'\sqrt{2.5}', '√2.5'),
        (r'\sqrt[n]{x}', 'ⁿ√x'),
        (r'90^\circ', '90°'),
        (r'A^\top', 'Aᵀ'),
        (r"f''(x)", 'f″(x)'),
        (r'\mathbf{v} \cdot \boldsymbol{\alpha}', '𝐯 · 𝜶'),
        (r'\mathsf{A}\mathtt{b}', '𝖠𝚋'),
        (r'\mathcal{e}', 'ℯ'),
        (r'\not=', '≠'),
        (r'\not<', '≮'),
        (r'\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}', '(1, 2; 3, 4)'),
        (r'\begin{matrix} a & b \end{matrix}', '[a, b]'),
        (r'\begin{cases} 1 & x > 0 \\ 0 & \text{else} \end{cases}', '{ 1, x > 0; 0, else'),
        (r'\begin{aligned} a &= b \\ c &= d \end{aligned}', 'a = b; c = d'),
        (r'\left\{ x \;\middle|\; x > 0 \right\}', '{x | x > 0}'),
        (r'\exp\left(-x\right)', 'exp(−x)'),
        (r'a \equiv b \pmod{n}', 'a ≡ b (mod n)'),
        (r'a \bmod b', 'a mod b'),
        (r'\operatorname{Tr}(A)', 'Tr(A)'),
        (r'A \xrightarrow{f} B', 'A →ᶠ B'),
        (r'\boxed{x}', '[x]'),
        (r'\cancel{x}', 'x\u0338'),
        (r'a\hphantom{bc}d', 'a  d'),
        (r'\textcolor{red}{x} + \color{blue} y', 'x + y'),
        (r'\text{for $x > 0$}', 'for x > 0'),
        (r'{n \choose k}', 'C(n, k)'),
        (r'{a \over b}', '(a/b)'),
        (r'\tag{2} E = mc^2', 'E = mc²  (2)'),
        (r'$x^2$', 'x²'),
        (r'\[x^2\]', 'x²'),
        (r'x % a comment' + '\n' + r'+ 1', 'x + 1'),
        (r'\overbrace{a+b}^{n}', '(a + b)ⁿ'),
        (r'\kern3mu x', 'x'),
        (r'x\hspace{2em}y', 'x  y'),
    ],
)
def test_inline_constructs(latex, expected):
    assert inline(latex) == expected


def test_inline_output_is_one_line():
    assert '\n' not in inline(r'\begin{align} a &= b \\ c &= d \end{align}')
    assert '\n' not in inline(r'\frac{\frac{a}{b}}{c}')


# ── display (2-D) constructs ──────────────────────────────────────────────────


def test_display_fraction_is_stacked_on_the_baseline():
    assert display(r'x = \frac{a + 1}{b}') == [
        '     a + 1',
        'x = ───────',
        '       b',
    ]


def test_display_nested_fraction():
    assert display(r'\frac{1}{1 + \frac{1}{x}}') == [
        '    1',
        '─────────',
        '      1',
        ' 1 + ───',
        '      x',
    ]


def test_display_big_operator_limits_above_and_below():
    assert display(r'\sum_{k=1}^{n} k^2') == [
        ' n',
        ' ∑  k²',
        'k=1',
    ]


def test_display_lim_limits_below():
    assert display(r'\lim_{n \to \infty} a_n = 0') == [
        'lim aₙ = 0',
        'n→∞',
    ]


def test_display_superscript_without_unicode_form_is_raised():
    assert display(r'e^{i\pi} + 1 = 0') == [
        ' iπ',
        'e   + 1 = 0',
    ]


def test_display_subscript_without_unicode_form_is_lowered():
    assert display(r'x_{i,j}') == ['x', ' i,j']


def test_display_root_has_a_vinculum():
    assert display(r'\sqrt{x + 1}') == [' _____', '√x + 1']
    assert display(r'\sqrt{x}') == ['√x']


def test_display_tall_root_draws_a_diagonal():
    assert display(r'\sqrt{\frac{a}{b}}') == [
        '    ____',
        '   ╱  a',
        '  ╱  ───',
        '╲╱    b',
    ]


def test_display_left_right_grow_with_their_content():
    assert display(r'\left( \frac{a}{b} \right)^2') == [
        '⎛ a ⎞2',
        '⎜───⎟',
        '⎝ b ⎠',
    ]


def test_display_plain_brackets_grow_around_tall_content():
    assert display(r'[\frac{a}{b}]') == ['⎡ a ⎤', '⎢───⎥', '⎣ b ⎦']


def test_display_integral_grows_and_takes_limits():
    assert display(r'\int_0^1 \frac{dx}{x}') == [
        '1',
        '⌠  dx',
        '⎮ ────',
        '⌡  x',
        '0',
    ]


def test_display_single_row_integral_keeps_unicode_scripts():
    assert display(r'\int_0^1 x\,dx') == ['∫₀¹ x dx']


def test_display_binomial():
    assert display(r'\binom{n}{k}') == ['⎛n⎞', '⎜ ⎟', '⎝k⎠']


def test_display_matrix_with_fractions_separates_rows():
    assert display(r'\begin{bmatrix} \frac{1}{2} & 0 \\ 0 & 1 \end{bmatrix}') == [
        '⎡  1     ⎤',
        '⎢ ───  0 ⎥',
        '⎢  2     ⎥',
        '⎢        ⎥',
        '⎣  0   1 ⎦',
    ]


def test_display_array_with_rules():
    assert display(r'\begin{array}{c|cc} x & 1 & 2 \\ \hline a & b & c \end{array}') == [
        'x │ 1  2',
        '──┼─────',
        'a │ b  c',
    ]


def test_display_array_with_outer_frame():
    assert display(
        r'\begin{array}{|l|r|} \hline a & 1 \\ \hline bb & 22 \\ \hline \end{array}'
    ) == [
        '┌────┬────┐',
        '│ a  │  1 │',
        '├────┼────┤',
        '│ bb │ 22 │',
        '└────┴────┘',
    ]


def test_display_top_level_rows_align_like_split():
    assert display('a &= b + c \\\\ &= d') == ['a = b + c', '  = d']


def test_display_gather_centres_rows():
    assert display(r'\begin{gather} a = b \\ c + d = e \end{gather}') == ['  a = b', 'c + d = e']


def test_display_eqnarray():
    assert display(r'\begin{eqnarray} x &=& y \\ zz &=& w \end{eqnarray}') == [' x = y', 'zz = w']


def test_display_braces_carry_labels():
    assert display(r'\underbrace{a + b + c}_{n}') == ['a + b + c', '╰───┬───╯', '    n']
    assert display(r'\overbrace{a + b}^{2}') == ['  2', '╭─┴─╮', 'a + b']


def test_display_boxed():
    assert display(r'\boxed{x}') == ['┌───┐', '│ x │', '└───┘']


def test_display_extensible_arrow():
    assert display(r'A \xrightarrow{f} B') == ['   f', 'A ──→ B']


def test_display_overset():
    assert display(r'a \overset{\text{def}}{=} b') == ['  def', 'a  =  b']


def test_display_wide_accent_becomes_a_row():
    assert display(r'\overline{AB}') == ['__', 'AB']
    assert display(r'\overrightarrow{AB}') == ['─→', 'AB']


def test_display_tag_goes_last():
    assert display(r'\tag{3} a = b') == ['a = b    (3)']


# ── macros ────────────────────────────────────────────────────────────────────


def test_newcommand_with_arguments_and_default():
    source = r'\newcommand{\pair}[2][0]{(#1, #2)} \pair{x} + \pair[y]{z}'
    assert inline(source) == '(0, x) + (y, z)'


def test_def_and_declaremathoperator():
    assert inline(r'\def\sq#1{#1^2} \sq{x}') == 'x²'
    assert inline(r'\DeclareMathOperator*{\argmax}{arg\,max} \argmax_x f') == 'arg maxₓ f'


def test_macros_carry_over_between_formulas():
    macros = {}
    inline(r'\newcommand{\R}{\mathbb{R}}', macros=macros)
    assert inline(r'x \in \R^n', macros=macros) == 'x ∈ ℝⁿ'


def test_preset_macro_strings_are_accepted():
    assert inline(r'\abs{x}', macros={'abs': r'\left|#1\right|'}) == '|x|'


def test_recursive_macro_stops():
    assert inline(r'\newcommand{\a}{\a\a} \a')  # terminates, output unimportant


# ── robustness ────────────────────────────────────────────────────────────────


def test_unknown_input_is_kept():
    assert inline(r'\unknown{x}') == r'\unknown{x}'
    assert inline(r'\begin{mystery} a & b \end{mystery}') == 'ab'


def test_deep_nesting_falls_back_to_the_source():
    source = '{' * 3000 + 'x' + '}' * 3000
    assert inline(source) == source


@pytest.mark.parametrize('seed', range(3))
def test_random_input_never_raises(seed):
    pieces = [
        '{',
        '}',
        '^',
        '_',
        '&',
        '\\\\',
        'x',
        '1',
        '+',
        '-',
        '=',
        '(',
        ')',
        '[',
        ']',
        '|',
        ' ',
        "'",
        '$',
        '%',
        '~',
        ',',
        r'\frac',
        r'\sqrt',
        r'\left',
        r'\right',
        r'\middle',
        r'\sum',
        r'\int',
        r'\lim',
        r'\text',
        r'\begin{pmatrix}',
        r'\end{pmatrix}',
        r'\begin{array}{c|c}',
        r'\end{array}',
        r'\hline',
        r'\over',
        r'\choose',
        r'\not',
        r'\overbrace',
        r'\underbrace',
        r'\newcommand',
        r'\def',
        r'\mathbb',
        r'\operatorname*',
        r'\xrightarrow',
        r'\tag',
        r'\\',
        r'\substack',
        r'\sideset',
        r'\genfrac',
        r'\boxed',
        r'\hat',
        r'\overline',
        r'\limits',
    ]
    rng = random.Random(seed)
    for _ in range(2000):
        source = ''.join(rng.choice(pieces) for _ in range(rng.randint(1, 20)))
        for mode in (False, True):
            try:
                _render(source, mode)
            except RecursionError:
                pass


# ── rendering in a document ───────────────────────────────────────────────────


def test_math_block_is_centred_and_two_dimensional():
    lines = render('.. math::\n\n   \\frac{a}{b}\n').splitlines()
    body = [line[1:-1] for line in lines[1:-1]]
    assert [line.strip() for line in body] == ['a', '───', 'b']
    assert body[1].index('─') > 20  # centred in the panel


def test_math_block_falls_back_to_one_line_when_too_wide():
    wide = r'\sum_{k=1}^{n} \frac{1}{k^2} + \int_0^1 \frac{dx}{1+x^2} = \frac{\pi^2}{6} + \frac{\pi}{4}'
    narrow = render('.. math::\n\n   ' + wide + '\n', width=30)
    assert '∑ₖ₌₁ⁿ' in narrow
    assert all(len(line) <= 30 for line in narrow.splitlines())


def test_display_math_measures_its_width():
    console = Console(width=100)
    measurement = console.measure(_DisplayMath(r'\frac{a + b}{c}'))
    assert measurement.maximum == 7


def test_newcommand_in_one_block_applies_to_later_math():
    out = render('.. math::\n\n   \\newcommand{\\R}{\\mathbb{R}}\n\nLater :math:`x \\in \\R`.\n')
    assert 'x ∈ ℝ' in out


def test_inline_math_in_a_paragraph():
    assert 'Area πr².' in render('Area :math:`\\pi r^2`.\n')
