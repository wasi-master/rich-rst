"""Tests for the RST support gaps: line blocks, linked images, citations, math,
table options, link URLs, target notes, :ref: resolution, function roles,
inline classes and smart quotes."""

import io
import sys

import pytest
from rich.align import Align
from rich.console import Console
from rich.table import Table
from rich.text import Text

from rich_rst import RestructuredText
from rich_rst.__main__ import main
from rich_rst._utils import _convert_math_to_unicode


def _plain(markup, width=80, **kwargs):
    return RestructuredText(markup, **kwargs).render_to_string(width)


def _lines(markup, **kwargs):
    return [line.rstrip() for line in _plain(markup, **kwargs).splitlines() if line.strip()]


def _styled(markup, width=80, **kwargs):
    console = Console(
        width=width, force_terminal=True, color_system='truecolor', record=True, file=io.StringIO()
    )
    console.print(RestructuredText(markup, **kwargs))
    return console


# ── layout bugs ───────────────────────────────────────────────────────────────


def test_line_block_does_not_run_into_next_paragraph():
    lines = _lines('| one\n| two\n\nNext paragraph.\n')
    assert lines == ['one', 'two', 'Next paragraph.']


def test_line_block_keeps_inline_markup_and_nesting():
    styled = _styled('| Line *one*\n|     deeper\n| three\n').export_text(styles=True)
    assert '\x1b[3' in styled  # italic for *one*
    text = _plain('| Line *one*\n|     deeper\n| three\n')
    assert 'Line one' in text
    assert '    deeper' in text


def test_linked_image_is_block_level():
    lines = _lines('.. image:: logo.png\n   :target: https://example.com\n\nAfter the image.\n')
    assert lines == ['🌆 Image', 'After the image.']


def test_linked_image_links_to_its_target_not_to_image():
    console = _styled('.. image:: logo.png\n   :target: https://example.com\n   :alt: Logo\n')
    assert 'https://example.com' in console.export_html()


def test_unlinked_image_links_to_its_uri():
    html = _styled('.. image:: logo.png\n').export_html()
    assert 'href="logo.png"' in html
    assert 'href="Image"' not in html


def test_citation_reference_has_brackets():
    out = _plain('See [CIT2002]_.\n\n.. [CIT2002] A book.\n')
    assert 'See [CIT2002].' in out


# ── math ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ('latex', 'expected'),
    [
        (r'a^2 + b^2', 'a² + b²'),
        (r'x_1', 'x₁'),
        (r'e^{-x}', 'e⁻ˣ'),
        (r'x_{\text{max}}', 'xₘₐₓ'),
        (r'\alpha_i^2', 'αᵢ²'),
        (r'e^{i\pi}', 'e^(iπ)'),  # π has no superscript form
        (r'x^q', 'x^q'),
        (r'\sum_{i=1}^n i', '∑ᵢ₌₁ⁿ i'),
        (r'\frac{a}{b}', '(a/b)'),
        (r'\frac{1}{2}', '½'),
        (r'\frac{a+1}{b^2}', '((a+1)/b²)'),
        (r'\sqrt{x}', '√x'),
        (r'\sqrt{x+1}', '√(x + 1)'),
        (r'\sqrt[3]{x}', '∛x'),
        (r'\hat{x} + \bar{y}', 'x\u0302 + ȳ'),  # NFC composes y + macron
        (r'\vec{v}', 'v⃗'),
        (r'\text{if } x', 'if x'),
        (r'a \quad b', 'a  b'),
        (r'\{x\}', '{x}'),
        (r'\left( x \right)', '(x)'),
        (r'\lim_{x \to 0} \sin x', 'lim_(x→0) sin x'),  # scripts are set tight, as in TeX
        (r'\mathcal{L}, \mathfrak{g}, \mathbb{R}', 'ℒ, 𝔤, ℝ'),
        (r"f'(x)", 'f′(x)'),
        (r'\not\in', '∉'),
        (r'\top \to \bot', '⊤ → ⊥'),
        (r'\binom{n}{k}', 'C(n, k)'),
        (r'\unknown{x}', r'\unknown{x}'),
        (r'50\%', '50%'),
    ],
)
def test_math_conversion(latex, expected):
    assert _convert_math_to_unicode(latex) == expected


def test_math_matrix_keeps_rows_and_columns():
    out = _convert_math_to_unicode(r'\begin{pmatrix}1 & 22 \\ 333 & 4\end{pmatrix}', display=True)
    assert out.splitlines() == ['⎛  1   22 ⎞', '⎝ 333  4  ⎠']


def test_math_bmatrix_draws_tall_brackets():
    out = _convert_math_to_unicode(r'\begin{bmatrix}1&0&0\\0&1&0\\0&0&1\end{bmatrix}', display=True)
    assert out.splitlines() == ['⎡ 1  0  0 ⎤', '⎢ 0  1  0 ⎥', '⎣ 0  0  1 ⎦']


def test_math_cases_lines_up_conditions():
    out = _convert_math_to_unicode(
        r'f(x) = \begin{cases} 0 & \text{if } x < 0 \\ 1 & \text{otherwise} \end{cases}',
        display=True,
    )
    assert out.splitlines() == ['f(x) = ⎧ 0  if x < 0', '       ⎩ 1  otherwise']


def test_math_align_lines_up_on_the_anchor():
    out = _convert_math_to_unicode(r'\begin{align} a &= b \\ ccc &= d \end{align}', display=True)
    assert out.splitlines() == ['  a = b', 'ccc = d']


def test_math_block_panel_shows_matrix_on_several_lines():
    out = _plain('.. math::\n\n   A = \\begin{bmatrix} 1 & 2 \\\\ 3 & 4 \\end{bmatrix}\n')
    assert 'A = ⎡ 1  2 ⎤' in out
    assert '    ⎣ 3  4 ⎦' in out


# ── tables ────────────────────────────────────────────────────────────────────

LIST_TABLE = """\
.. list-table::
   :header-rows: 1
   :stub-columns: 1

   * - Key
     - Value
   * - row
     - cell
"""


def test_stub_column_cells_are_bold():
    styled = _styled(LIST_TABLE).export_text(styles=True)
    row = next(line for line in styled.splitlines() if 'row' in line)
    assert '\x1b[1;' in row.split('row')[0][-12:] or '\x1b[1m' in row.split('row')[0]
    cell_part = row.split('cell')[0].rsplit('│', 1)[-1]
    assert '\x1b[1' not in cell_part


def test_list_table_widths_set_column_ratio():
    rst = '.. list-table::\n   :widths: 1 3\n   :width: 100%\n\n   * - a\n     - b\n'
    line = next(line for line in _plain(rst, width=42).splitlines() if 'a' in line and 'b' in line)
    first, second = line.strip('│').split('│')
    assert len(first) * 2.5 < len(second)
    assert len(line) == 42


def test_table_width_percentage():
    rst = '.. table::\n   :width: 50%\n\n   ===  ===\n   a    b\n   ===  ===\n'
    top = _plain(rst, width=60).splitlines()[0]
    assert len(top.rstrip()) == 30


@pytest.mark.parametrize('align', ['center', 'right'])
def test_table_align_option(align, make_visitor):
    rst = f'.. table::\n   :align: {align}\n\n   ===  ===\n   a    b\n   ===  ===\n'
    visitor = make_visitor(rst)
    aligned = [r for r in visitor.renderables if isinstance(r, Align)]
    assert aligned and aligned[0].align == align
    assert isinstance(aligned[0].renderable, Table)


def test_right_aligned_table_sits_on_the_right():
    rst = '.. table::\n   :align: right\n\n   ===  ===\n   a    b\n   ===  ===\n'
    lines = _plain(rst, width=40).splitlines()
    assert lines[0].rstrip().endswith('┐')
    assert lines[0].startswith(' ' * 20)


def test_spanning_table_align_option():
    rst = (
        '.. table::\n   :align: center\n\n'
        '   +-----+-----+\n   | span two  |\n   +-----+-----+\n   | x   | y   |\n   +-----+-----+\n'
    )
    first = _plain(rst, width=40).splitlines()[0]
    assert first.startswith(' ' * 10)


def test_long_table_title_is_not_wrapped():
    rst = '.. table:: A title much longer than the table\n\n   ===  ===\n   a    b\n   ===  ===\n'
    lines = _plain(rst).splitlines()
    assert lines[0].strip() == 'A title much longer than the table'


def test_short_table_title_stays_centred_on_the_table(make_visitor):
    rst = '.. table:: T\n\n   =====  =====\n   alpha  beta\n   =====  =====\n'
    tables = [r for r in make_visitor(rst).renderables if isinstance(r, Table)]
    assert tables[0].title == 'T'


# ── link URLs ─────────────────────────────────────────────────────────────────

LINKS = 'See `docs <https://example.com/docs>`_, `again <https://example.com/docs>`_ and https://plain.example.\n'


def test_show_urls_off_by_default():
    assert 'example.com' not in _plain(LINKS).replace('https://plain.example', '')


def test_show_urls_inline():
    out = _plain(LINKS, show_urls='inline')
    assert 'docs <https://example.com/docs>, again <https://example.com/docs>' in out
    # A standalone URL already shows itself.
    assert 'https://plain.example <' not in out


def test_show_urls_inline_strips_mailto():
    out = _plain('Mail `me <mailto:me@example.com>`_.', show_urls='inline')
    assert 'me <me@example.com>.' in out


def test_show_urls_footnote_numbers_each_url_once():
    out = _plain(LINKS + '\n* item `l <https://list.example>`_\n', show_urls='footnote')
    assert 'docs <1>, again <1>' in out
    assert 'l <2>' in out
    assert 'Links' in out
    assert '<1> https://example.com/docs' in out
    assert '<2> https://list.example' in out


def test_show_urls_rejects_unknown_value():
    with pytest.raises(ValueError, match='show_urls'):
        RestructuredText('x', show_urls='sideways')


def test_show_urls_cli(monkeypatch, capsys, tmp_path):
    source = tmp_path / 'links.rst'
    source.write_text(LINKS, encoding='utf-8')
    monkeypatch.setattr(
        sys, 'argv', ['rich-rst', str(source), '--show-urls', 'inline', '-w', '100']
    )
    assert main() == 0
    assert '<https://example.com/docs>' in capsys.readouterr().out


def test_target_notes_cover_embedded_named_and_anonymous_links():
    rst = (
        'A `named <https://e.example/n>`_, `other`_, anon `x`__, https://plain.example,'
        ' `named <https://e.example/n>`_ again.\n\n'
        '__ https://anon.example\n.. _other: https://other.example\n\n.. target-notes::\n'
    )
    out = _plain(rst, width=100)
    assert 'named [1], other [2], anon x [3], https://plain.example, named [1] again' in out
    assert '1: https://e.example/n' in out
    assert '2: https://other.example' in out
    assert '3: https://anon.example' in out


# ── Sphinx roles ──────────────────────────────────────────────────────────────

REF_DOC = """\
Intro.

.. _my-label:

Heading
-------

See :ref:`my-label`, :ref:`custom <my-label>`, :ref:`missing` and :ref:`fig-x`.

.. _fig-x:

.. figure:: a.png

   The caption.
"""


def test_ref_resolves_to_section_title():
    out = _plain(REF_DOC)
    assert 'See Heading, custom, missing and The caption.' in out


def test_resolved_ref_is_styled_as_a_link_unresolved_as_code():
    # Look at the styles, not the escape codes: Rich remembers a style's codes
    # from the first colour system it was printed with, so those depend on which
    # tests ran before and on TERM.
    console = Console(width=80, file=io.StringIO())
    segments = list(console.render(RestructuredText(REF_DOC)))
    see = next(i for i, segment in enumerate(segments) if 'See' in segment.text)
    heading = next(segment for segment in segments[see:] if 'Heading' in segment.text)
    missing = next(segment for segment in segments[see:] if 'missing' in segment.text)
    assert heading.style.underline
    assert missing.style.bgcolor is not None  # code background


@pytest.mark.parametrize(
    ('markup', 'expected'),
    [
        (':func:`os.path.join`', 'os.path.join()'),
        (':meth:`~a.b.run`', 'run()'),
        (':py:func:`open`', 'open()'),
        (':func:`f()`', 'f()'),
        (':func:`join <os.path.join>`', 'join'),
        (':class:`Path`', 'Path'),
        (':attr:`x`', 'x'),
    ],
)
def test_function_roles_get_parentheses(markup, expected):
    assert _plain(markup).strip() == expected


# ── inline classes, smart quotes ──────────────────────────────────────────────


def test_custom_role_combines_class_styles():
    from rich.theme import Theme

    rst = '.. role:: custom\n   :class: one two\n\n:custom:`word`\n'
    console = Console(
        width=40,
        force_terminal=True,
        record=True,
        file=io.StringIO(),
        theme=Theme(
            {'restructuredtext.inline.one': 'bold', 'restructuredtext.inline.two': 'italic'}
        ),
    )
    console.print(RestructuredText(rst))
    styled = console.export_text(styles=True)
    assert '\x1b[1;3m' in styled or ('\x1b[1m' in styled and '\x1b[3m' in styled)


def test_inline_span_keeps_nested_markup(make_visitor):
    from rich_rst._vendor import docutils

    visitor = make_visitor('placeholder')
    paragraph = docutils.nodes.paragraph()
    paragraph += docutils.nodes.inline(
        '', '', docutils.nodes.Text('a '), docutils.nodes.strong('', 'bold'), classes=['k']
    )
    visitor.renderables = []
    paragraph.walkabout(visitor)
    text = visitor.renderables[0]
    assert isinstance(text, Text)
    assert text.plain.startswith('a bold')
    assert any(
        span.style.bold and text.plain[span.start : span.end] == 'bold' for span in text.spans
    )


def test_smart_quotes_off_by_default():
    assert '"Quoted" -- dash' in _plain('"Quoted" -- dash')


def test_smart_quotes_option():
    out = _plain('"Quoted" -- dash --- and ...', smart_quotes=True)
    assert '“Quoted” – dash — and …' in out


def test_smart_quotes_cli(monkeypatch, capsys, tmp_path):
    source = tmp_path / 'q.rst'
    source.write_text('"Quoted"', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['rich-rst', str(source), '--smart-quotes'])
    assert main() == 0
    assert '“Quoted”' in capsys.readouterr().out
