"""Regression tests for rendering bugs found by edge-case testing.

Each test renders real markup and checks the terminal output (text, styles or
hyperlinks per segment) rather than internal renderable structure.
"""

import io
import subprocess
import sys

from rich.cells import cell_len
from rich.console import Console

from rich_rst import RestructuredText


def _console(width=60):
    return Console(width=width, file=io.StringIO(), force_terminal=True, color_system='truecolor')


def _text(markup, width=60, **kwargs):
    # On Windows without a terminal Rich assumes the legacy console and swaps the
    # box and pointer characters for simpler ones.
    console = Console(width=width, file=io.StringIO(), record=True, legacy_windows=False)
    console.print(RestructuredText(markup, **kwargs))
    return console.export_text()


def _segments(markup, width=60, **kwargs):
    console = _console(width)
    return [seg for seg in console.render(RestructuredText(markup, **kwargs)) if seg.text.strip()]


def _style_of(segments, word):
    return next(seg.style for seg in segments if word in seg.text)


# ── style leaks ────────────────────────────────────────────────────────────


def test_leading_link_does_not_hyperlink_rest_of_document():
    segs = _segments('`A <https://a.example>`_ plain after\n\nnext para\n')
    assert _style_of(segs, 'A').link == 'https://a.example'
    assert _style_of(segs, 'plain').link is None
    assert _style_of(segs, 'next').link is None


def test_leading_literal_background_does_not_leak():
    for lead in ('``A``', ':code:`A`', ':kbd:`A`'):
        segs = _segments(f'{lead} plain after\n\nnext para\n')
        for word in ('plain', 'next'):
            bgcolor = _style_of(segs, word).bgcolor
            assert bgcolor is None or bgcolor.is_default, (lead, word, bgcolor)


def test_internal_reference_after_external_link_is_not_external():
    segs = _segments('`A <https://a.example>`_ then internal_\n\n.. _internal:\n\nTarget\n')
    assert _style_of(segs, 'internal').link != 'https://a.example'


# ── registries ─────────────────────────────────────────────────────────────


def test_custom_role_works_with_sphinx_compat():
    markup = (
        '.. role:: custom\n.. role:: py(code)\n   :language: python\n\n:custom:`A1` :py:`x = 1`\n'
    )
    out = _text(markup)
    assert 'A1' in out and ':custom:' not in out
    assert 'x = 1' in out and ':py:' not in out


def test_class_directive_is_not_silenced():
    import rich_rst._vendor.docutils.core  # noqa: F401
    from rich_rst._registry import parse_scope
    from rich_rst._vendor import docutils

    with parse_scope(True):
        doc = docutils.core.publish_doctree('.. class:: special\n\nPara\n')
    assert 'special' in doc.children[0]['classes']


def test_sphinx_compat_false_is_not_affected_by_earlier_compat_render():
    _text(':func:`f`\n', sphinx_compat=True)
    out = _text(':func:`f`\n', sphinx_compat=False)
    assert ':func:' in out


def test_custom_role_does_not_leak_into_next_document():
    assert 'A1' in _text('.. role:: leaky\n\n:leaky:`A1`\n')
    assert ':leaky:' in _text(':leaky:`A1`\n')


# ── output streams and control characters ──────────────────────────────────


def test_render_helpers_do_not_print_to_stdout(capsys):
    rst = RestructuredText('hello STDOUT')
    assert 'hello STDOUT' in rst.render_to_string()
    rst.render_to_html()
    rst.render_to_svg()
    assert capsys.readouterr().out == ''


def test_escape_sequences_are_not_sent_to_terminal():
    console = _console()
    console.print(
        RestructuredText(
            'a \x1b[2J b \x1b]52;c;ZXZpbA==\x07 c \x9b31m d\n\n::\n\n   \x1b[31mcode\n'
        )
    )
    output = console.file.getvalue()
    assert '\x1b[2J' not in output
    assert '\x1b]52' not in output
    assert '\x9b' not in output
    assert '\x1b[31mcode' not in output
    assert '␛' in output  # visible ESC symbol


# ── layout ─────────────────────────────────────────────────────────────────


def test_wrapped_list_item_keeps_hanging_indent():
    out = _text('- a long item that has to wrap onto more lines at this width\n', width=24)
    lines = out.rstrip('\n').splitlines()
    assert lines[0].startswith(' • a long')
    assert all(line.startswith('   ') for line in lines[1:])


def test_nested_list_and_blocks_indent_under_item():
    markup = (
        '- item with code::\n\n    print(1)\n\n'
        '- .. note:: inside\n\n'
        '- first para\n\n  second para\n\n  - nested\n'
    )
    out = _text(markup, width=40)
    lines = out.splitlines()
    code_line = next(line for line in lines if 'print(1)' in line)
    assert code_line.startswith('   │')
    note_top = next(line for line in lines if 'Note' in line)
    assert note_top.rstrip().endswith('╮'), 'admonition border must not be cut off'
    assert any(line.startswith('   second para') for line in lines)
    assert any(line.startswith('    ∘ nested') for line in lines)
    assert all(cell_len(line) <= 40 for line in lines)


def test_enumerated_markers_right_aligned():
    out = _text('9. nine\n10. ten\n')
    assert '  9. nine' in out
    assert ' 10. ten' in out


def test_definition_list_keeps_paragraphs_apart():
    out = _text('term\n    para one\n\n    para two\n')
    assert 'para one  para two' not in out
    assert '    para one\n\n    para two' in out


def test_option_list_has_no_trailing_separator():
    out = _text('-x, --extra   both\n-f FILE, --file=FILE  arg\n')
    assert '-x, --extra\n' in out
    assert '-f FILE, --file=FILE\n' in out


def test_block_quote_bar_covers_lists_and_code():
    out = _text('Intro\n\n    Quote:\n\n    - item\n\n    ::\n\n        code\n', width=40)
    for line in out.splitlines()[2:]:
        if line.strip():
            assert line.startswith('▌'), line


def test_inline_target_text_is_kept():
    out = _text('before _`inline target` after\n')
    assert 'before inline target after' in out


def test_long_literal_lines_wrap():
    out = _text('::\n\n    ' + 'y' * 150 + 'END\n', width=50)
    assert 'END' in out


def test_code_block_caption_is_shown():
    out = _text('.. code-block:: python\n   :caption: My caption\n\n   x = 1\n')
    assert 'My caption' in out


def test_hidden_error_snippet_is_its_own_block():
    out = _text('.. unknown-directive:: X\n\n   body\n\nNext para\n\n.. js:function:: f()\n')
    assert '.. unknown-directive:: X\n' in out
    assert 'Next para\n' in out
    assert '[function] f()' in out


def test_errors_are_shown_when_nothing_else_renders():
    assert 'line-length-limit' in _text('x' * 10001)


def test_heading_keeps_inline_markup():
    segs = _segments(
        'Title with ``code``\n===================\n\nbody\n\nSub *ital*\n----------\n\ntext\n'
    )
    assert _style_of(segs, 'code').bgcolor.name == 'grey7'
    assert _style_of(segs, 'ital').italic


def test_footnotes_have_their_own_panel():
    out = _text('Ref [1]_.\n\n.. [1] note body\n\n.. footer:: foot\n')
    assert 'Footnotes' in out
    assert 'Footer' in out


def test_math_double_struck_and_word_boundaries():
    out = _text(r':math:`x \in \mathbb{R}` and :math:`\top \to y`')
    assert 'x ∈ ℝ' in out
    assert '→ y' in out
    assert '→p' not in out


def test_versionremoved_and_unprefixed_object_directives():
    out = _text(
        '.. versionremoved:: 5.0\n\n   gone\n\n.. function:: f(x)\n\n   body\n\n.. envvar:: HOME\n'
    )
    assert 'Removed in version 5.0' in out
    assert '[function] f(x)' in out
    assert '[envvar] HOME' in out
    assert '.. function::' not in out


def test_glossary_multiple_terms_share_definition():
    out = _text('.. glossary::\n\n   term one\n   term two\n      shared definition\n')
    rows = [line[2:-1].rstrip() for line in out.splitlines()[1:-1]]
    assert rows[:3] == ['term one', 'term two', '    shared definition']


def test_empty_object_description_has_no_blank_row():
    lines = _text('.. py:module:: mod\n').strip().splitlines()
    assert len(lines) == 2


def test_cli_file_error_has_no_raw_markup():
    result = subprocess.run(
        [sys.executable, '-m', 'rich_rst', '/nonexistent/file.rst'],
        capture_output=True,
        text=True,
    )
    assert 'Error reading file' in result.stdout
    assert '[bold red]' not in result.stdout


# ── round 2 ────────────────────────────────────────────────────────────────


def test_document_measures_to_its_content():
    from rich.columns import Columns
    from rich.table import Table

    console = Console(width=60, file=io.StringIO(), record=True)
    console.print(Columns([RestructuredText('aa'), RestructuredText('bb')]))
    assert console.export_text().splitlines()[0].split() == ['aa', 'bb']

    table = Table('a', 'b')
    table.add_row(RestructuredText('hi'), RestructuredText('- x'))
    console.print(table)
    assert max(cell_len(line) for line in console.export_text().splitlines()) < 30


def test_all_header_rows_are_rendered():
    markup = (
        '.. list-table::\n   :header-rows: 2\n\n'
        '   * - h1\n     - h2\n   * - sub1\n     - sub2\n   * - b1\n     - b2\n'
    )
    out = _text(markup)
    assert 'sub1' in out and 'b1' in out


def test_header_cells_keep_inline_markup():
    segs = _segments('=====  =====\n``A``  B\n=====  =====\n1      2\n=====  =====\n')
    assert _style_of(segs, 'A').bgcolor.name == 'grey7'


def test_emphasize_lines_are_relative_to_block():
    out = _text(
        '.. code-block:: python\n   :lineno-start: 98\n   :emphasize-lines: 1,3\n\n   a\n   b\n   c\n'
    )
    lines = [line for line in out.splitlines() if '│' in line]
    assert '❱  98 a' in lines[0]
    assert '❱' not in lines[1]
    assert '❱ 100 c' in lines[2]


def test_lineno_start_shows_line_numbers():
    assert '5 x' in _text('.. code-block:: python\n   :lineno-start: 5\n\n   x\n')


def test_byte_order_mark_is_dropped():
    out = _text('\ufeffTitle\n=====\n\nbody\n')
    assert '\ufeff' not in out


def test_block_image_does_not_run_into_next_paragraph():
    out = _text('.. image:: c.png\n\nafter\n')
    assert 'Imageafter' not in out
    assert 'after' in out


def test_compact_admonition_with_list_puts_prefix_on_own_line():
    out = _text('.. tip::\n\n   - one\n   - two\n', admonition_style='compact')
    assert out.splitlines()[:3] == ['Tip:', ' • one', ' • two']


def test_docinfo_address_keeps_line_breaks():
    out = _text('Title\n=====\n\n:Address: 123 Main St\n          City\n')
    assert '123 Main St City' not in out
    assert any(line.strip('│ ') == 'City' for line in out.splitlines())


def test_math_environments_and_escapes():
    out = _text('.. math::\n\n   \\begin{align} a &= b \\\\ c &= d \\end{align}\n\n:math:`50\\%`\n')
    assert 'a = b' in out and 'c = d' in out
    assert 'begin' not in out and '&' not in out
    assert '50%' in out


# ── round 3 ────────────────────────────────────────────────────────────────


def _file_doc(tmp_path, markup, **kwargs):
    doc = tmp_path / 'docs' / 'index.rst'
    return _text(markup, width=80, allow_file_access=True, filename=str(doc), **kwargs)


def _docs_tree(tmp_path):
    docs = tmp_path / 'docs'
    (docs / 'sub').mkdir(parents=True)
    (docs / 'inc.rst').write_text('Inc para.\n\nInc Title\n---------\n\nafter title\n')
    (docs / 'sub' / 'nested.rst').write_text('.. include:: ../inc.rst\n')
    (docs / 'code.py').write_text(
        'def foo():\n    return 1\n\n\nclass Bar:\n    def m(self):\n        return "M"\n\n# START\nx = 1\n# END\n'
    )
    (docs / 't.csv').write_text('a,b\n1,2\n')
    (tmp_path / 'secret.txt').write_text('CANARY-SECRET\n')
    return docs


def test_csv_and_raw_file_are_confined(tmp_path):
    _docs_tree(tmp_path)
    secret = tmp_path / 'secret.txt'
    markup = f'.. csv-table::\n   :file: {secret}\n\n.. raw:: text\n   :file: ../secret.txt\n'
    out = _file_doc(tmp_path, markup)
    assert 'CANARY' not in out
    assert 'Rejected csv-table path' in out
    assert 'Rejected raw path' in out
    assert '1' in _file_doc(tmp_path, '.. csv-table::\n   :file: t.csv\n')


def test_url_options_are_refused(tmp_path):
    _docs_tree(tmp_path)
    out = _file_doc(tmp_path, '.. raw:: html\n   :url: http://127.0.0.1:9/x\n')
    assert 'Fetching URLs is not supported' in out


def test_include_guarded_without_sphinx_compat(tmp_path):
    _docs_tree(tmp_path)
    out = _file_doc(tmp_path, '.. include:: ../secret.txt\n', sphinx_compat=False)
    assert 'CANARY' not in out


def test_include_keeps_sections_and_supports_options(tmp_path):
    _docs_tree(tmp_path)
    out = _file_doc(
        tmp_path,
        '.. include:: inc.rst\n\n'
        '.. include:: code.py\n   :code: python\n   :start-after: # START\n   :end-before: # END\n\n'
        '.. include:: code.py\n   :literal:\n\n'
        '.. include:: sub/nested.rst\n',
    )
    assert 'Inc Title' in out
    assert 'x = 1' in out and '# START' in out  # code slice and literal include
    assert out.count('Inc para.') == 2  # nested include may reach a sibling inside the tree
    assert 'Rejected' not in out


def test_literalinclude_options(tmp_path):
    _docs_tree(tmp_path)
    out = _file_doc(
        tmp_path,
        '.. literalinclude:: code.py\n   :pyobject: Bar.m\n\n'
        '.. literalinclude:: code.py\n   :start-after: # START\n   :end-before: # END\n'
        '   :emphasize-lines: 1\n   :caption: The cap\n',
    )
    assert 'return "M"' in out and 'def foo' not in out
    assert '❱ 1 x = 1' in out
    assert 'The cap' in out


def test_code_panels_have_no_trailing_blank_row(tmp_path):
    _docs_tree(tmp_path)
    out = _file_doc(tmp_path, '.. literalinclude:: code.py\n   :lines: 1-2\n')
    rows = [line for line in out.splitlines() if line.startswith('│')]
    assert rows[-1].strip('│ ') == 'return 1'


def test_sphinx_role_prefixes():
    out = _text(':func:`~pkg.mod.name` :func:`!plain` :meth:`~.short` :meth:`.rel`')
    assert out.split() == ['name()', 'plain()', 'short()', 'rel()']


def test_hidden_toctree_renders_nothing():
    assert _text('.. toctree::\n   :hidden:\n\n   page\n\nafter\n').strip() == 'after'


def test_todo_and_ifconfig():
    out = _text('.. todo:: fix me\n\n.. ifconfig:: x\n\n   shown\n')
    assert 'Todo' in out and 'fix me' in out
    assert 'shown' in out and '.. ifconfig' not in out


def test_raw_html_script_contents_are_dropped():
    out = _text('.. raw:: html\n\n   <script>alert(1)</script><p>kept</p>\n')
    assert 'alert' not in out and 'kept' in out


def test_block_quote_in_list_item_is_separated():
    out = _text('- item\n\n    quote\n')
    assert 'item\n\n   ▌ quote' in out


# ── round 4 ────────────────────────────────────────────────────────────────


def test_long_panel_title_moves_into_body():
    sig = 'connect(host: str, port: int = 5432, *, timeout: float = 30.0) -> Connection'
    out = _text(f'.. py:function:: {sig}\n\n   Body.\n\n.. py:data:: X\n', width=50)
    assert '-> Connection' in out
    assert 'Body.' in out
    assert '[data] X' in out  # short titles stay in the border


def test_cached_measure_is_reused_for_render(monkeypatch):
    from rich.table import Table

    from rich_rst import _document

    calls = []
    original = _document.RestructuredText._build

    def counting(self, console):
        calls.append(1)
        return original(self, console)

    monkeypatch.setattr(_document.RestructuredText, '_build', counting)
    table = Table('a')
    table.add_row(RestructuredText('cell'))
    Console(width=40, file=io.StringIO()).print(table)
    assert len(calls) == 1


def _cli(*args, input_text=None):
    return subprocess.run(
        [sys.executable, '-m', 'rich_rst', *args],
        capture_output=True,
        text=True,
        input=input_text,
    )


def test_cli_rejects_non_positive_width():
    for value in ('0', '-5', 'x'):
        result = _cli('-', '-w', value, input_text='hi\n')
        assert result.returncode == 2, value
        assert '--width' in result.stderr


def test_cli_bad_encoding_is_reported_not_traceback(tmp_path):
    path = tmp_path / 'a.rst'
    path.write_bytes(b'caf\xe9\n')
    for encoding in ('bogus-enc', 'utf-8'):
        result = _cli(str(path), '-e', encoding)
        assert result.returncode == 1
        assert 'Error decoding file' in result.stdout
        assert 'Traceback' not in result.stdout + result.stderr


def test_cli_html_width_accepts_number_and_rejects_css_injection(tmp_path):
    src = tmp_path / 'a.rst'
    src.write_text('hi\n')
    html = tmp_path / 'a.html'
    assert _cli(str(src), '-hw', '900', '-S', str(html)).returncode == 0
    assert 'max-width: 900px' in html.read_text()
    result = _cli(str(src), '-hw', '1px;}body{color:red', '-S', str(html))
    assert result.returncode == 2
