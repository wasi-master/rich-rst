"""Tests for inline(), --watch, the package root, style tables, extension helpers and only tags."""

import io
import re
import sys
import warnings
from pathlib import Path

import pytest
from rich.console import Console
from rich.style import Style
from rich.text import Text

import rich_rst
from rich_rst import (
    DEFAULT_STYLES,
    DEFAULT_THEME,
    LIGHT_STYLES,
    RestructuredText,
    RSTVisitor,
    inline,
)
from rich_rst._directives import _evaluate_only
from rich_rst._vendor import docutils

ROOT = Path(__file__).resolve().parents[1]


# ── inline() ──────────────────────────────────────────────────────────────────


def test_inline_styles_markup_without_trailing_newline():
    text = inline('Use **bold**, ``code`` and :func:`json.dumps`.', console=Console())
    assert isinstance(text, Text)
    assert text.plain == 'Use bold, code and json.dumps().'
    assert text.end == ''
    styled = {text.plain[span.start : span.end]: str(span.style) for span in text.spans}
    assert styled['bold'] == 'bold'
    assert 'grey7' in styled['code']


def test_inline_plain_text_is_unstyled():
    # Plain text must take on the style of wherever the Text is embedded.
    text = inline('Plain **x** plain', console=Console())
    assert [text.plain[s.start : s.end] for s in text.spans] == ['x']


def test_inline_joins_paragraphs_with_newline():
    assert inline('One.\n\nTwo.').plain == 'One.\nTwo.'


def test_inline_skips_comments_targets_and_errors():
    assert inline('.. a comment\n\n.. _target: https://x.org\n\nText.').plain == 'Text.'
    assert inline('bad *unclosed').plain == 'bad *unclosed'
    assert inline('').plain == ''


def test_inline_link_keeps_url():
    text = inline('See `docs <https://example.com>`_.')
    assert text.plain == 'See docs.'
    assert any(
        isinstance(s.style, Style) and s.style.link == 'https://example.com' for s in text.spans
    )


def test_inline_uses_console_theme():
    from rich.theme import Theme

    console = Console(theme=Theme({'restructuredtext.strong': 'red'}))
    text = inline('**x**', console=console)
    assert str(text.spans[0].style) == 'red'


def test_inline_passes_options():
    text = inline(':func:`f`', sphinx_compat=False)
    assert 'f' in text.plain


# ── --watch ───────────────────────────────────────────────────────────────────


def _run_cli(monkeypatch, *argv):
    from rich_rst.__main__ import main

    monkeypatch.setattr(sys, 'argv', ['rich-rst', *argv])
    return main()


def test_watch_renders_again_after_change(monkeypatch, capsys, tmp_path):
    import rich_rst.__main__ as cli

    doc = tmp_path / 'doc.rst'
    doc.write_text('First version.\n', encoding='utf-8')
    edits = iter(['Second version.\n'])
    waits = []

    def fake_sleep(seconds):
        waits.append(seconds)
        if len(waits) == 2:  # the file changes while we wait
            doc.write_text(next(edits), encoding='utf-8')
            stat = doc.stat()
            import os

            os.utime(doc, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))

    original = cli._watch

    def bounded(*args, **kwargs):
        return original(*args, sleep=fake_sleep, max_renders=2, **kwargs)

    monkeypatch.setattr(cli, '_watch', bounded)
    assert _run_cli(monkeypatch, str(doc), '--watch') == 0
    out = capsys.readouterr().out
    assert out.index('First version.') < out.index('Second version.')
    assert out.count('Watching') == 2


def test_watch_survives_missing_file_and_stops_on_ctrl_c(monkeypatch, capsys, tmp_path):
    import rich_rst.__main__ as cli

    doc = tmp_path / 'doc.rst'
    doc.write_text('Text.\n', encoding='utf-8')
    calls = []

    def fake_sleep(seconds):
        calls.append(seconds)
        if len(calls) == 1:
            doc.unlink()  # an editor replacing the file
        elif len(calls) == 3:
            raise KeyboardInterrupt

    original = cli._watch
    monkeypatch.setattr(cli, '_watch', lambda *a, **k: original(*a, sleep=fake_sleep, **k))
    assert _run_cli(monkeypatch, str(doc), '--watch') == 0
    assert capsys.readouterr().out.count('Watching') == 1


@pytest.mark.parametrize(
    'argv',
    [
        ['-', '--watch'],
        ['--pydoc', 'json', '--watch'],
        ['x.rst', '--watch', '-o', 'out.txt'],
        ['x.rst', '--watch', '--pager'],
    ],
)
def test_watch_rejects_bad_combinations(monkeypatch, argv):
    with pytest.raises(SystemExit):
        _run_cli(monkeypatch, *argv)


# ── package root ──────────────────────────────────────────────────────────────


def test_all_names_exist():
    for name in rich_rst.__all__:
        assert hasattr(rich_rst, name), name
    assert 'rich_rst' not in rich_rst.__all__


def test_dir_lists_only_public_names():
    names = dir(rich_rst)
    assert 'RestructuredText' in names and 'inline' in names and 'help' in names
    assert not [n for n in names if n.startswith('_') and not n.startswith('__')]


def test_moved_internals_still_resolve_with_warning():
    from rich_rst._directives import _FlatTableDirective

    with pytest.warns(DeprecationWarning, match='rich_rst._directives'):
        assert rich_rst._FlatTableDirective is _FlatTableDirective
    with pytest.warns(DeprecationWarning):
        assert rich_rst.strip_tags('<b>x</b>') == 'x'


def test_unknown_attribute_raises():
    with pytest.raises(AttributeError):
        _ = rich_rst.does_not_exist


def test_public_import_emits_no_warning():
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        from rich_rst import RST, Diagnostic, Heading, help, reST  # noqa: F401


# ── style tables ──────────────────────────────────────────────────────────────


def test_default_styles_match_the_source():
    """Every literal ``"restructuredtext.x", default="y"`` pair is in DEFAULT_STYLES."""
    source = ''.join(
        (ROOT / 'rich_rst' / name).read_text(encoding='utf-8')
        for name in ('_visitor.py', '_document.py', '_directives.py')
    )
    pairs = re.findall(
        r'["\'](restructuredtext\.[\w.]+)["\'],\s*(?:default\s*=\s*)?["\']([^"\']*)["\']', source
    )
    pairs += re.findall(
        r'style_name\s*=\s*"(restructuredtext\.[\w.]+)",\s*default_style\s*=\s*"([^"]*)"', source
    )
    assert pairs
    for name, value in pairs:
        assert DEFAULT_STYLES.get(name) == value, name


def test_themes_parse_and_cover_every_name():
    assert set(DEFAULT_THEME.styles) >= set(DEFAULT_STYLES)
    assert set(LIGHT_STYLES) == set(DEFAULT_STYLES)
    for value in LIGHT_STYLES.values():
        Style.parse(value)


def test_default_theme_does_not_change_output():
    text = '.. note:: Hi ``x``\n\n- a\n\n   quote\n'
    plain = Console(file=io.StringIO(), force_terminal=True, color_system='truecolor', width=60)
    themed = Console(
        file=io.StringIO(),
        force_terminal=True,
        color_system='truecolor',
        width=60,
        theme=DEFAULT_THEME,
    )
    plain.print(RestructuredText(text))
    themed.print(RestructuredText(text))
    assert plain.file.getvalue() == themed.file.getvalue()


def test_light_background_swaps_dynamic_style_names():
    # py_desc panels use names built at render time; "bold white" is unreadable on white.
    console = Console(file=io.StringIO(), force_terminal=True, color_system='truecolor', width=60)
    styles = {
        str(seg.style)
        for seg in console.render(RestructuredText('.. note:: Hi', background='light'))
        if seg.style
    }
    assert not [s for s in styles if 'white' in s and ' on ' not in s]


# ── RSTVisitor.renders / registered ───────────────────────────────────────────


class _Shout(docutils.nodes.Element):
    pass


def _make_shout_directive():
    class Shout(docutils.parsers.rst.Directive):
        required_arguments = 1
        final_argument_whitespace = True

        def run(self):
            return [_Shout(text=self.arguments[0])]

    return Shout


@pytest.fixture
def shout_directive():
    import rich_rst._vendor.docutils.parsers.rst.directives as directives

    directives.register_directive('shout', _make_shout_directive())
    yield
    directives._directives.pop('shout', None)


def test_renders_decorator(shout_directive):
    departed = []

    @RSTVisitor.renders(_Shout, depart=lambda visitor, node: departed.append(node))
    def render_shout(visitor, node):
        visitor.renderables.append(Text(node['text'].upper()))

    try:
        assert render_shout.__name__ == 'render_shout'
        out = RestructuredText('.. shout:: hello').render_to_string()
        assert 'HELLO' in out
        assert len(departed) == 1
    finally:
        RSTVisitor.unregister_visitor(_Shout)


def test_registered_context_manager_restores_previous(shout_directive):
    def first(visitor, node):
        visitor.renderables.append(Text('first'))

    def second(visitor, node):
        visitor.renderables.append(Text('second'))

    RSTVisitor.register_visitor(_Shout, visit_fn=first)
    try:
        with RSTVisitor.registered(_Shout, second):
            assert 'second' in RestructuredText('.. shout:: x').render_to_string()
        assert 'first' in RestructuredText('.. shout:: x').render_to_string()
    finally:
        RSTVisitor.unregister_visitor(_Shout)
    with RSTVisitor.registered(_Shout, second):
        pass
    assert _Shout not in RSTVisitor.list_registered_visitors()


# ── .. only:: tags ────────────────────────────────────────────────────────────

ONLY_DOC = """\
.. only:: html

   HTML only.

.. only:: latex

   LaTeX only.

.. only:: html and not (latex or epub)

   Combined.
"""


def test_only_without_tags_shows_everything():
    out = RestructuredText(ONLY_DOC).render_to_string()
    assert 'HTML only.' in out and 'LaTeX only.' in out and 'Combined.' in out


def test_only_with_tags_evaluates_expressions():
    out = RestructuredText(ONLY_DOC, tags={'html'}).render_to_string()
    assert 'HTML only.' in out and 'Combined.' in out
    assert 'LaTeX only.' not in out


def test_only_with_empty_tags_hides_everything():
    out = RestructuredText(ONLY_DOC, tags=()).render_to_string()
    assert out.strip() == ''


def test_only_tags_accepts_a_single_string():
    assert RestructuredText('x', tags='html').tags == frozenset({'html'})


def test_only_invalid_expression_shows_content_and_warns():
    rst = RestructuredText('.. only:: html + 1\n\n   Body.\n', tags={'html'})
    assert 'Body.' in rst.render_to_string()
    assert any('invalid only expression' in d.message for d in rst.diagnostics())


@pytest.mark.parametrize(
    'expression,tags,expected',
    [
        ('html', {'html'}, True),
        ('not html', {'html'}, False),
        ('html or latex', {'latex'}, True),
        ('html and latex', {'latex'}, False),
        ('(a or b) and not c', {'b'}, True),
    ],
)
def test_evaluate_only(expression, tags, expected):
    assert _evaluate_only(expression, tags) is expected


@pytest.mark.parametrize('expression', ["__import__('os')", 'a.b', 'a == b', 'a +', '1'])
def test_evaluate_only_rejects_other_python(expression):
    with pytest.raises(ValueError):
        _evaluate_only(expression, set())


def test_cli_tag_flag(monkeypatch, capsys, tmp_path):
    doc = tmp_path / 'only.rst'
    doc.write_text(ONLY_DOC, encoding='utf-8')
    assert _run_cli(monkeypatch, str(doc), '--tag', 'latex') == 0
    out = capsys.readouterr().out
    assert 'LaTeX only.' in out and 'HTML only.' not in out
