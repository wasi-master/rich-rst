"""Tests for diagnostics, outline/section selection and the light background."""

import io

import pytest
from rich.console import Console
from rich.theme import Theme

from rich_rst import Diagnostic, Heading, RestructuredText, _terminal

DOC = """\
Project
=======

Intro text.

Installation
------------

Run :unknownrole:`pip`.

Usage
-----

CLI
~~~

See `missing target`_ and *unclosed.

API
~~~

API text.
"""


# ── diagnostics ───────────────────────────────────────────────────────────────


def test_diagnostics_lists_problems_in_order():
    problems = [d for d in RestructuredText(DOC, filename='doc.rst').diagnostics() if d.level >= 2]
    assert [(d.type, d.line) for d in problems] == [('ERROR', 9), ('WARNING', 17), ('ERROR', 17)]
    assert problems[0].message == 'Unknown interpreted text role "unknownrole".'
    assert problems[0].location == 'doc.rst:9'
    assert str(problems[0]) == 'doc.rst:9: (ERROR/3) Unknown interpreted text role "unknownrole".'


def test_diagnostics_include_transform_messages():
    # "Unknown target name" is reported by a transform, not the parser.
    problems = RestructuredText(DOC).diagnostics()
    assert any('Unknown target name' in d.message for d in problems)


def test_diagnostic_context_and_highlight():
    problem = next(
        d for d in RestructuredText(DOC, filename='doc.rst').diagnostics() if d.level == 3
    )
    # Blank lines before the offending line are dropped from the context.
    assert problem.context == ((9, 'Run :unknownrole:`pip`.'),)
    assert problem.highlight == ':unknownrole:`pip`'


def test_clean_document_has_no_diagnostics():
    assert RestructuredText('Title\n=====\n\nFine.\n').diagnostics() == []


def test_diagnostic_renders_snippet_with_carets():
    problem = next(
        d for d in RestructuredText(DOC, filename='doc.rst').diagnostics() if d.level == 3
    )
    console = Console(file=io.StringIO(), width=80)
    console.print(problem)
    out = console.file.getvalue()
    assert 'System Message: ERROR/3' in out
    assert '--> doc.rst:9' in out
    assert '9 │ Run :unknownrole:`pip`.' in out
    lines = out.splitlines()
    source_line = next(line for line in lines if '9 │' in line)
    caret_line = next(line for line in lines if '^' in line)
    assert caret_line.index('^') == source_line.index(':unknownrole:')
    assert caret_line.count('^') == len(':unknownrole:`pip`')


def test_shown_errors_use_the_snippet_format():
    out = RestructuredText(DOC, filename='doc.rst', show_errors=True).render_to_string(width=80)
    assert '--> doc.rst:9' in out
    assert '^^^^' in out


def test_errors_in_included_files_have_no_snippet(tmp_path):
    (tmp_path / 'inc.rst').write_text('Bad :nosuchrole:`x`.\n')
    main = tmp_path / 'main.rst'
    main.write_text('.. include:: inc.rst\n')
    rst = RestructuredText(main.read_text(), filename=str(main), allow_file_access=True)
    problem = next(d for d in rst.diagnostics() if d.level >= 2)
    assert problem.source.endswith('inc.rst')
    assert problem.context == ()


def test_diagnostic_is_a_value():
    one = Diagnostic(3, 'ERROR', 'x', 'a.rst', 1)
    assert one == Diagnostic(3, 'ERROR', 'x', 'a.rst', 1)
    assert Diagnostic(2, 'WARNING', 'x', 'a.rst').location == 'a.rst'


# ── outline and section ───────────────────────────────────────────────────────


def test_outline():
    assert RestructuredText(DOC).outline() == [
        Heading(0, 'Project', 1),
        Heading(1, 'Installation', 6),
        Heading(1, 'Usage', 11),
        Heading(2, 'CLI', 14),
        Heading(2, 'API', 19),
    ]


def test_outline_skips_admonition_and_topic_titles():
    doc = (
        'Sec\n===\n\n.. topic:: Topic Title\n\n   Body.\n\n.. admonition:: Adm Title\n\n   Body.\n'
    )
    assert [h.title for h in RestructuredText(doc).outline()] == ['Sec']


def test_section_renders_only_that_section():
    out = RestructuredText(DOC, section='usage').render_to_string(width=60)
    assert 'Usage' in out and 'CLI' in out and 'API text.' in out
    assert 'Intro text.' not in out
    assert 'Installation' not in out


def test_section_ignores_case_and_spacing():
    out = RestructuredText(DOC, section='  INSTALLATION ').render_to_string(width=60)
    assert 'Installation' in out
    assert 'Usage' not in out


def test_document_title_section_renders_everything():
    out = RestructuredText(DOC, section='Project').render_to_string(width=60)
    assert 'Intro text.' in out and 'API text.' in out


def test_missing_section_raises():
    with pytest.raises(ValueError, match=r"no section titled 'Nope'.*'Usage'"):
        RestructuredText(DOC, section='Nope').render_to_string()


# ── background ────────────────────────────────────────────────────────────────


def test_background_defaults_to_dark():
    rst = RestructuredText('x')
    assert rst.background == 'dark'
    assert rst.code_theme == 'monokai'


def test_light_background_picks_light_code_theme():
    assert RestructuredText('x', background='light').code_theme == _terminal.LIGHT_CODE_THEME


def test_explicit_code_theme_wins_over_background():
    assert (
        RestructuredText('x', code_theme='github-dark', background='light').code_theme
        == 'github-dark'
    )


def test_invalid_background():
    with pytest.raises(ValueError, match='background'):
        RestructuredText('x', background='pink')


def test_auto_background_uses_detection(monkeypatch):
    monkeypatch.setattr(_terminal, 'detect_background', lambda: 'light')
    assert RestructuredText('x', background='auto').background == 'light'
    monkeypatch.setattr(_terminal, 'detect_background', lambda: None)
    assert RestructuredText('x', background='auto').background == 'dark'


def _inline_code_style(rst, theme=None):
    console = Console(
        file=io.StringIO(), width=60, force_terminal=True, color_system='truecolor', theme=theme
    )
    for segment in console.render(rst):
        if segment.text == 'code':
            return segment.style
    raise AssertionError('no inline literal segment')


def test_light_background_changes_inline_literal_colours():
    dark = _inline_code_style(RestructuredText('Some ``code`` here.'))
    light = _inline_code_style(RestructuredText('Some ``code`` here.', background='light'))
    assert dark.bgcolor.name == 'grey7'
    assert light.bgcolor.name == 'grey89'


def test_console_theme_beats_light_defaults():
    theme = Theme({'restructuredtext.inline_codeblock': 'red on blue'})
    style = _inline_code_style(
        RestructuredText('Some ``code`` here.', background='light'), theme=theme
    )
    assert style.color.name == 'red'


def test_light_style_defaults_are_valid():
    from rich.style import Style

    for value in _terminal.LIGHT_STYLE_DEFAULTS.values():
        Style.parse(value)


@pytest.mark.parametrize(
    'reply,expected',
    [
        (b'\x1b]11;rgb:ffff/ffff/ffff\x1b\\\x1b[?62;c', (1.0, 1.0, 1.0)),
        (b'\x1b]11;rgb:00/00/00\x07', (0.0, 0.0, 0.0)),
        (b'\x1b[?62;c', None),
        (b'', None),
    ],
)
def test_parse_osc11_reply(reply, expected):
    assert _terminal.parse_osc11_reply(reply) == expected


@pytest.mark.parametrize(
    'value,expected',
    [
        ('0;15', 'light'),
        ('15;7', 'light'),
        ('15;0', 'dark'),
        ('7;default;0', 'dark'),
        ('x', None),
        (None, None),
    ],
)
def test_colorfgbg(value, expected):
    assert _terminal.background_from_colorfgbg(value) == expected


def test_detect_background_uses_osc11_then_env(monkeypatch):
    monkeypatch.setattr(
        _terminal, '_query_osc11', lambda timeout: b'\x1b]11;rgb:fafa/fafa/fafa\x07'
    )
    assert _terminal.detect_background() == 'light'
    monkeypatch.setattr(
        _terminal, '_query_osc11', lambda timeout: b'\x1b]11;rgb:1e1e/1e1e/1e1e\x07'
    )
    assert _terminal.detect_background() == 'dark'
    monkeypatch.setattr(_terminal, '_query_osc11', lambda timeout: None)
    monkeypatch.setenv('COLORFGBG', '0;15')
    assert _terminal.detect_background() == 'light'
    monkeypatch.delenv('COLORFGBG')
    assert _terminal.detect_background() is None


def test_detect_background_without_terminal_returns_none(monkeypatch):
    # Under pytest there is usually no controlling terminal; either way it
    # must not raise or hang.
    monkeypatch.delenv('COLORFGBG', raising=False)
    assert _terminal.detect_background(timeout=0.05) in (None, 'dark', 'light')
