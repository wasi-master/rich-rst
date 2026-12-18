"""Tests for the rich-rst CLI entrypoint."""

import os
import sys
import tempfile

import pytest

from rich_rst.__main__ import main


@pytest.mark.parametrize(
    'error_type,error_message',
    [
        (FileNotFoundError, 'missing.rst'),
        (PermissionError, 'unreadable.rst'),
    ],
)
def test_cli_reports_file_read_errors(monkeypatch, capsys, error_type, error_message):
    path = error_message

    def fake_open(*args, **kwargs):
        raise error_type(path)

    monkeypatch.setattr(sys, 'argv', ['rich-rst', path])
    monkeypatch.setattr('builtins.open', fake_open)

    exit_code = main()
    captured = capsys.readouterr()

    assert exit_code == 1
    assert 'File Error' in captured.out
    assert f'Path: {path!r}' in captured.out
    assert 'Check that the file exists' in captured.out
    assert 'Traceback' not in captured.out


# ── --list-html-themes ────────────────────────────────────────────────────────


def test_list_html_themes_exits_zero(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['rich-rst', '--list-html-themes'])
    exit_code = main()
    assert exit_code == 0


def test_list_html_themes_prints_theme_names(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['rich-rst', '--list-html-themes'])
    main()
    captured = capsys.readouterr()
    lines = [line.strip() for line in captured.out.splitlines() if line.strip()]
    assert 'dracula' in lines
    assert 'monokai' in lines
    assert 'default' in lines


def test_list_html_themes_does_not_require_path(monkeypatch, capsys):
    """--list-html-themes must not fail even without a PATH argument."""
    monkeypatch.setattr(sys, 'argv', ['rich-rst', '--list-html-themes'])
    exit_code = main()
    assert exit_code == 0


# ── --html-theme ──────────────────────────────────────────────────────────────


def test_html_theme_argument_accepted(monkeypatch, tmp_path):
    """--html-theme monokai must be accepted without error."""
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Hello world.', encoding='utf-8')
    html_out = tmp_path / 'out.html'
    monkeypatch.setattr(
        sys,
        'argv',
        ['rich-rst', str(rst_file), '--html-theme', 'monokai', '--save-html', str(html_out)],
    )
    exit_code = main()
    assert exit_code == 0
    assert html_out.exists()


# ── --output / -o ─────────────────────────────────────────────────────────────


def test_output_flag_writes_to_file(monkeypatch, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Hello **world**.', encoding='utf-8')
    out_file = tmp_path / 'rendered.txt'
    monkeypatch.setattr(
        sys,
        'argv',
        ['rich-rst', str(rst_file), '-o', str(out_file)],
    )
    exit_code = main()
    assert exit_code == 0
    assert out_file.exists()
    content = out_file.read_text(encoding='utf-8')
    assert 'Hello' in content
    assert 'world' in content


def test_output_flag_does_not_print_to_stdout(monkeypatch, capsys, tmp_path):
    """--output writes the rendering to the file *instead of* stdout."""
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Hello **world**.', encoding='utf-8')
    out_file = tmp_path / 'rendered.txt'
    monkeypatch.setattr(
        sys,
        'argv',
        ['rich-rst', str(rst_file), '-o', str(out_file)],
    )
    exit_code = main()
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.out == ''
    content = out_file.read_text(encoding='utf-8')
    assert 'Hello' in content


def test_output_with_save_html_keeps_html_content(monkeypatch, tmp_path):
    """--output together with --save-html must not empty the HTML export."""
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Hello **world**.', encoding='utf-8')
    out_file = tmp_path / 'rendered.txt'
    html_file = tmp_path / 'rendered.html'
    monkeypatch.setattr(
        sys,
        'argv',
        ['rich-rst', str(rst_file), '-o', str(out_file), '-S', str(html_file)],
    )
    exit_code = main()
    assert exit_code == 0
    html = html_file.read_text(encoding='utf-8')
    assert 'Hello' in html
    assert 'world' in html


def test_output_short_flag(monkeypatch, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Short text.', encoding='utf-8')
    out_file = tmp_path / 'out.txt'
    monkeypatch.setattr(
        sys,
        'argv',
        ['rich-rst', str(rst_file), '-o', str(out_file)],
    )
    exit_code = main()
    assert exit_code == 0
    content = out_file.read_text(encoding='utf-8')
    assert 'Short text.' in content


def test_output_flag_error_on_bad_path(monkeypatch, capsys):
    import builtins

    real_open = builtins.open

    def selective_open(path, *args, **kwargs):
        # fail only for the output file write (mode 'w')
        mode = args[0] if args else kwargs.get('mode', 'r')
        if mode == 'w':
            raise OSError('no space left')
        return real_open(path, *args, **kwargs)

    with tempfile.TemporaryDirectory() as tmpdir:
        rst_path = os.path.join(tmpdir, 'test.rst')
        with open(rst_path, 'w') as f:
            f.write('Hello world.')

        monkeypatch.setattr(sys, 'argv', ['rich-rst', rst_path, '-o', '/bad/path/out.txt'])
        monkeypatch.setattr('builtins.open', selective_open)

        exit_code = main()
        assert exit_code == 1


# ── New CLI coverage tests ───────────────────────────────────────────────────


def test_cli_missing_path_raises_system_exit(monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['rich-rst'])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 2


def test_cli_debug_mode_enables_logging(monkeypatch, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Hello world.', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['rich-rst', str(rst_file), '--debug'])

    # We can also mock basicConfig or logging to ensure no actual global side effects,
    # but running it verifies the logging block executes.
    import logging

    original_basic_config = logging.basicConfig
    called = []

    def mock_basic_config(*args, **kwargs):
        called.append(kwargs)
        original_basic_config(*args, **kwargs)

    monkeypatch.setattr(logging, 'basicConfig', mock_basic_config)
    exit_code = main()
    assert exit_code == 0
    assert any(c.get('level') == logging.DEBUG for c in called)


def test_cli_stdin_reading(monkeypatch, capsys):
    import io

    fake_stdin = io.StringIO('Stdin *content*.')
    monkeypatch.setattr(sys, 'stdin', fake_stdin)
    monkeypatch.setattr(sys, 'argv', ['rich-rst', '-'])

    exit_code = main()
    assert exit_code == 0
    captured = capsys.readouterr()
    assert 'Stdin' in captured.out
    assert 'content' in captured.out


def test_cli_parse_error_handling(monkeypatch, capsys, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Some RST.', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['rich-rst', str(rst_file), '--debug'])

    def mock_init(self, *args, **kwargs):
        raise ValueError('Fake parse failure')

    monkeypatch.setattr('rich_rst.RestructuredText.__init__', mock_init)

    exit_code = main()
    assert exit_code == 1
    captured = capsys.readouterr()
    assert 'Error parsing reStructuredText' in captured.out
    assert 'Fake parse failure' in captured.out


def test_cli_parse_error_handling_no_debug(monkeypatch, capsys, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Some RST.', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['rich-rst', str(rst_file)])

    def mock_init(self, *args, **kwargs):
        raise ValueError('Fake parse failure')

    monkeypatch.setattr('rich_rst.RestructuredText.__init__', mock_init)

    exit_code = main()
    assert exit_code == 1
    captured = capsys.readouterr()
    assert 'Error parsing reStructuredText' in captured.out
    assert 'Fake parse failure' in captured.out


def test_cli_export_exception_handling(monkeypatch, capsys, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Some RST.', encoding='utf-8')
    html_out = tmp_path / 'out.html'
    monkeypatch.setattr(
        sys, 'argv', ['rich-rst', str(rst_file), '--save-html', str(html_out), '--debug']
    )

    from rich.console import Console

    def mock_save_html(*args, **kwargs):
        raise RuntimeError('Fake export failure')

    monkeypatch.setattr(Console, 'save_html', mock_save_html)

    exit_code = main()
    assert exit_code == 1
    captured = capsys.readouterr()
    assert 'Error during export' in captured.out
    assert 'Fake export failure' in captured.out


def test_cli_export_exception_handling_no_debug(monkeypatch, capsys, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Some RST.', encoding='utf-8')
    html_out = tmp_path / 'out.html'
    monkeypatch.setattr(sys, 'argv', ['rich-rst', str(rst_file), '--save-html', str(html_out)])

    from rich.console import Console

    def mock_save_html(*args, **kwargs):
        raise RuntimeError('Fake export failure')

    monkeypatch.setattr(Console, 'save_html', mock_save_html)

    exit_code = main()
    assert exit_code == 1
    captured = capsys.readouterr()
    assert 'Error during export' in captured.out
    assert 'Fake export failure' in captured.out


def test_cli_file_read_error_with_debug(monkeypatch, capsys):
    path = 'missing_debug.rst'

    def fake_open(*args, **kwargs):
        raise FileNotFoundError(path)

    monkeypatch.setattr(sys, 'argv', ['rich-rst', path, '--debug'])
    monkeypatch.setattr('builtins.open', fake_open)

    exit_code = main()
    assert exit_code == 1
    captured = capsys.readouterr()
    assert 'File Error' in captured.out


def test_cli_output_write_error_with_debug(monkeypatch, capsys, tmp_path):
    rst_file = tmp_path / 'test.rst'
    rst_file.write_text('Some RST.', encoding='utf-8')
    out_file = tmp_path / 'out.txt'
    monkeypatch.setattr(sys, 'argv', ['rich-rst', str(rst_file), '-o', str(out_file), '--debug'])

    import builtins

    real_open = builtins.open

    def selective_open(path, *args, **kwargs):
        if str(path) == str(out_file):
            raise OSError('no space left')
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr('builtins.open', selective_open)
    exit_code = main()
    assert exit_code == 1
    captured = capsys.readouterr()
    assert 'Error writing output' in captured.out


def test_run_main_as_module(monkeypatch):
    import runpy

    monkeypatch.setattr(sys, 'argv', ['rich-rst', '--list-html-themes'])
    try:
        runpy.run_module('rich_rst.__main__', run_name='__main__')
    except SystemExit as e:
        assert e.code == 0


# ── --check / --toc / --section / --pager / --pydoc / --background ───────────

_CLI_DOC = """\
Project
=======

Intro text.

Installation
------------

Run :unknownrole:`pip`.

Usage
-----

Usage text.
"""


def _run(monkeypatch, capsys, *argv):
    monkeypatch.setattr(sys, 'argv', ['rich-rst', *argv])
    code = main()
    return code, capsys.readouterr().out


@pytest.fixture
def cli_doc(tmp_path):
    path = tmp_path / 'doc.rst'
    path.write_text(_CLI_DOC, encoding='utf-8')
    return str(path)


def test_check_reports_problems_and_fails(monkeypatch, capsys, cli_doc):
    code, out = _run(monkeypatch, capsys, cli_doc, '--check', '-w', '200')
    assert code == 1
    assert 'Unknown interpreted text role "unknownrole".' in out
    assert '9 │ Run :unknownrole:`pip`.' in out
    assert '1 problem (1 error)' in out
    # The document itself is not rendered.
    assert 'Intro text.' not in out


def test_check_passes_clean_document(monkeypatch, capsys, tmp_path):
    path = tmp_path / 'ok.rst'
    path.write_text('Title\n=====\n\nFine.\n', encoding='utf-8')
    code, out = _run(monkeypatch, capsys, str(path), '--check', '-w', '200')
    assert code == 0
    assert 'no problems found' in out


def test_check_ignores_info_messages(monkeypatch, capsys, tmp_path):
    path = tmp_path / 'info.rst'
    # A duplicate implicit target is only an INFO message.
    path.write_text('A\n=\n\nx\n\nA\n=\n\ny\n', encoding='utf-8')
    code, _ = _run(monkeypatch, capsys, str(path), '--check')
    assert code == 0


def test_toc_prints_outline(monkeypatch, capsys, cli_doc):
    code, out = _run(monkeypatch, capsys, cli_doc, '--toc')
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == 'Project'
    assert 'Installation' in lines[1] and 'Usage' in lines[2]
    assert 'Intro text.' not in out


def test_toc_without_titles(monkeypatch, capsys, tmp_path):
    path = tmp_path / 'plain.rst'
    path.write_text('Just text.\n', encoding='utf-8')
    code, out = _run(monkeypatch, capsys, str(path), '--toc')
    assert code == 0
    assert 'no section titles' in out


def test_check_and_toc_conflict(monkeypatch, cli_doc):
    monkeypatch.setattr(sys, 'argv', ['rich-rst', cli_doc, '--check', '--toc'])
    with pytest.raises(SystemExit):
        main()


def test_section_renders_one_section(monkeypatch, capsys, cli_doc):
    code, out = _run(monkeypatch, capsys, cli_doc, '--section', 'usage')
    assert code == 0
    assert 'Usage text.' in out
    assert 'Intro text.' not in out


def test_unknown_section_lists_sections(monkeypatch, capsys, cli_doc):
    code, out = _run(monkeypatch, capsys, cli_doc, '--section', 'Nope', '-w', '200')
    assert code == 1
    assert "No section titled 'Nope'" in out
    assert 'Installation' in out and 'Usage' in out


def test_pager_shows_document(monkeypatch, capsys, cli_doc):
    shown = []
    monkeypatch.setattr('pydoc.pager', shown.append)
    code, out = _run(monkeypatch, capsys, cli_doc, '--pager')
    assert code == 0
    assert len(shown) == 1 and 'Intro text.' in shown[0]
    assert 'Intro text.' not in out


def test_pager_with_save_html_keeps_content(monkeypatch, capsys, cli_doc, tmp_path):
    monkeypatch.setattr('pydoc.pager', lambda text: None)
    html = tmp_path / 'out.html'
    code, _ = _run(monkeypatch, capsys, cli_doc, '--pager', '-S', str(html))
    assert code == 0
    assert 'Intro' in html.read_text(encoding='utf-8')


def test_pydoc_renders_docstring(monkeypatch, capsys):
    code, out = _run(monkeypatch, capsys, '--pydoc', 'json.dumps', '-w', '120')
    assert code == 0
    assert 'json.dumps(obj' in out
    assert 'Serialize' in out


def test_pydoc_unknown_name(monkeypatch, capsys):
    code, out = _run(monkeypatch, capsys, '--pydoc', 'no_such_module_xyz.thing')
    assert code == 1
    assert 'Lookup Error' in out


def test_pydoc_import_error(monkeypatch, capsys, tmp_path):
    (tmp_path / 'broken_mod_for_rich_rst.py').write_text('raise RuntimeError("boom")\n')
    monkeypatch.syspath_prepend(str(tmp_path))
    code, out = _run(monkeypatch, capsys, '--pydoc', 'broken_mod_for_rich_rst')
    assert code == 1
    assert 'RuntimeError' in out and 'boom' in out


def test_pydoc_and_path_conflict(monkeypatch, cli_doc):
    monkeypatch.setattr(sys, 'argv', ['rich-rst', cli_doc, '--pydoc', 'json'])
    with pytest.raises(SystemExit):
        main()


def test_background_flag_reaches_renderer(monkeypatch, capsys, cli_doc):
    seen = {}
    import rich_rst.__main__ as cli

    original = cli.RestructuredText

    class Spy(original):
        def __init__(self, *args, **kwargs):
            seen['background'] = kwargs.get('background')
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(cli, 'RestructuredText', Spy)
    _run(monkeypatch, capsys, cli_doc, '--background', 'light')
    assert seen['background'] == 'light'
    # Not a terminal (captured output): auto falls back to dark.
    _run(monkeypatch, capsys, cli_doc)
    assert seen['background'] == 'dark'


# ── colour and wrapping flags ─────────────────────────────────────────────────


def _console_force_terminal(monkeypatch, capsys, cli_doc, *flags):
    import rich_rst.__main__ as cli

    seen = []
    real_console = cli.Console

    def spy(*args, **kwargs):
        seen.append(kwargs.get('force_terminal'))
        return real_console(*args, **kwargs)

    monkeypatch.setattr(cli, 'Console', spy)
    code, _ = _run(monkeypatch, capsys, cli_doc, *flags)
    assert code in (0, None)
    return seen[0]


def test_no_force_color_lets_rich_detect_the_terminal(monkeypatch, capsys, cli_doc):
    # force_terminal=False would make Rich treat a real terminal as a pipe and
    # drop colour; without -c the CLI must leave detection to Rich.
    assert _console_force_terminal(monkeypatch, capsys, cli_doc) is None


def test_force_color_forces_terminal(monkeypatch, capsys, cli_doc):
    assert _console_force_terminal(monkeypatch, capsys, cli_doc, '-c') is True


def test_wrap_flag_is_accepted_and_changes_nothing(monkeypatch, capsys, cli_doc):
    _, plain = _run(monkeypatch, capsys, cli_doc, '-w', '40')
    _, wrapped = _run(monkeypatch, capsys, cli_doc, '-w', '40', '-r')
    assert wrapped == plain
