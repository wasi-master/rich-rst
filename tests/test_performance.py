"""The speed-ups: shared lexers, parse reuse, lazy imports and cached docutils transitions."""

import io
import subprocess
import sys

from rich.console import Console
from rich.syntax import Syntax

from rich_rst import RestructuredText, _docutils_speedups
from rich_rst._utils import syntax_lexer
from rich_rst._vendor.docutils import statemachine

SAMPLE = """\
Title
=====

Some *emphasis*, ``code`` and a link_.

.. _link: https://example.com

:param x: the value.
:returns: nothing.

.. note:: Be careful.

- one
- two

.. code-block:: python

   print("hi")

>>> 1 + 1
2

+---+---+
| a | b |
+---+---+
"""


def _render(rst, width=80):
    console = Console(file=io.StringIO(), width=width, force_terminal=True, color_system=None)
    console.print(rst)
    return console.file.getvalue()


def test_syntax_lexer_is_shared_per_name():
    lexer = syntax_lexer('python')
    assert lexer is syntax_lexer('python')
    assert 'python' in lexer.aliases
    # The options Rich's Syntax would use when given a name.
    assert lexer.stripnl is False and lexer.ensurenl is True and lexer.tabsize == 4


def test_syntax_lexer_unknown_name_falls_back_to_text():
    assert 'text' in syntax_lexer('no-such-language-xyz').aliases


def test_syntax_lexer_passes_lexers_through():
    lexer = syntax_lexer('bash')
    assert syntax_lexer(lexer) is lexer


def test_syntax_lexer_no_language_is_plain_text():
    # What Syntax falls back to when it has no lexer, without the per-highlight lookup.
    assert syntax_lexer(None) is syntax_lexer('text')


def test_code_blocks_get_a_lexer_instance():
    rst = RestructuredText('.. code-block:: python\n\n   x = 1\n')
    console = Console(file=io.StringIO(), width=80)
    syntaxes = []

    def find(renderable):
        if isinstance(renderable, Syntax):
            syntaxes.append(renderable)
        for child in getattr(renderable, 'renderables', None) or []:
            find(child)
        inner = getattr(renderable, 'renderable', None)
        if inner is not None:
            find(inner)

    for renderable in rst._build(console):
        find(renderable)
    assert syntaxes
    assert syntaxes[0]._lexer is syntax_lexer('python')


def test_parse_is_reused_while_inputs_are_unchanged():
    rst = RestructuredText(SAMPLE)
    first = rst._parse()
    assert rst._parse() is first
    rst.outline()
    rst.diagnostics()
    assert rst._parse() is first


def test_parse_is_redone_when_markup_or_options_change():
    rst = RestructuredText(SAMPLE)
    first = rst._parse()
    rst.markup = SAMPLE + '\nMore text.\n'
    second = rst._parse()
    assert second is not first
    assert 'More text.' in second.astext()
    rst.sphinx_compat = not rst.sphinx_compat
    assert rst._parse() is not second


def test_parse_is_not_reused_with_file_access(tmp_path):
    included = tmp_path / 'part.rst'
    included.write_text('First version.\n')
    rst = RestructuredText(
        '.. include:: part.rst\n', allow_file_access=True, filename=str(tmp_path / 'main.rst')
    )
    assert 'First version.' in _render(rst)
    included.write_text('Second version.\n')
    assert 'Second version.' in _render(rst)


def test_reprinting_gives_the_same_output():
    rst = RestructuredText(SAMPLE)
    assert _render(rst) == _render(rst) == _render(RestructuredText(SAMPLE))


def test_transition_cache_gives_the_same_tree():
    assert statemachine.State.make_transitions is _docutils_speedups._cached_make_transitions
    cached = RestructuredText(SAMPLE)._parse_markup().pformat()
    statemachine.State.make_transitions = _docutils_speedups._original_make_transitions
    try:
        uncached = RestructuredText(SAMPLE)._parse_markup().pformat()
    finally:
        _docutils_speedups.install()
    assert cached == uncached


def test_transition_cache_binds_methods_to_each_state():
    class Dummy(statemachine.State):
        patterns = {'word': r'\w+'}
        initial_transitions = ['word']

        def word(self, match, context, next_state):
            return context, next_state, []

    first = Dummy(statemachine.StateMachine([Dummy], 'Dummy'))
    second = Dummy(statemachine.StateMachine([Dummy], 'Dummy'))
    assert first.transitions['word'][1].__self__ is first
    assert second.transitions['word'][1].__self__ is second
    assert first.transitions['word'][0] is second.transitions['word'][0]


def test_import_skips_metadata_and_urllib_request():
    # Pygments before 2.21 imports importlib.metadata itself, so only count what
    # rich_rst adds on top of the parts of Rich it needs.
    code = (
        'import sys, rich.console, rich.syntax; '
        "before = 'importlib.metadata' in sys.modules; "
        'import rich_rst; '
        "print(('importlib.metadata' in sys.modules) and not before, 'urllib.request' in sys.modules); "
        'print(rich_rst.__version__)'
    )
    out = subprocess.run(
        [sys.executable, '-c', code], capture_output=True, text=True, check=True
    ).stdout.split()
    assert out[:2] == ['False', 'False']
    assert out[2][0].isdigit()


def test_cli_version_flag():
    result = subprocess.run(
        [sys.executable, '-m', 'rich_rst', '--version'], capture_output=True, text=True, check=True
    )
    import rich_rst

    assert result.stdout.strip().endswith(rich_rst.__version__)
