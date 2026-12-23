import argparse
import io
import logging
import os
import re
import sys
import time
from typing import Any, Callable, List, Literal, Optional, Tuple

from rich.console import Console
from rich.panel import Panel
from rich.terminal_theme import (
    DEFAULT_TERMINAL_THEME,
    DIMMED_MONOKAI,
    MONOKAI,
    NIGHT_OWLISH,
    TerminalTheme,
)
from rich.text import Text
from rich.tree import Tree

from rich_rst import Diagnostic, Heading, RestructuredText
from rich_rst._terminal import resolve_background

log = logging.getLogger(__name__)


#: A resolved terminal background.
_Background = Literal['dark', 'light']


def rgb(r: int, g: int, b: int) -> Tuple[int, int, int]:
    """Represent color in RGB format."""
    return (r, g, b)


_DRACULA_TERMINAL_THEME = TerminalTheme(
    rgb(40, 42, 54),
    rgb(248, 248, 242),
    [
        rgb(40, 42, 54),
        rgb(255, 85, 85),
        rgb(80, 250, 123),
        rgb(241, 250, 140),
        rgb(189, 147, 249),
        rgb(255, 121, 198),
        rgb(139, 233, 253),
        rgb(255, 255, 255),
    ],
    [
        rgb(40, 42, 54),
        rgb(255, 85, 85),
        rgb(80, 250, 123),
        rgb(241, 250, 140),
        rgb(189, 147, 249),
        rgb(255, 121, 198),
        rgb(139, 233, 253),
        rgb(255, 255, 255),
    ],
)

_HTML_THEMES = {
    'dracula': _DRACULA_TERMINAL_THEME,
    'monokai': MONOKAI,
    'night-owl': NIGHT_OWLISH,
    'dimmed-monokai': DIMMED_MONOKAI,
    'default': DEFAULT_TERMINAL_THEME,
}


def _positive_int(value: str) -> int:
    """argparse type for widths: a whole number of columns, at least 1."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f'{value!r} is not a whole number') from None
    if number < 1:
        raise argparse.ArgumentTypeError(f'width must be at least 1, got {number}')
    return number


def _css_length(value: str) -> str:
    """argparse type for --html-width: a CSS length; a bare number means pixels."""
    text = value.strip()
    if re.fullmatch(r'\d+(\.\d+)?', text):
        return f'{text}px'
    if re.fullmatch(r'\d+(\.\d+)?(px|em|rem|ch|vw|%)', text):
        return text
    raise argparse.ArgumentTypeError(f'{value!r} is not a CSS length such as 1200px, 80ch or 90%')


class _VersionAction(argparse.Action):
    """``--version``, which looks the version up only when it is asked for.

    argparse's own ``version`` action needs the string when the parser is
    built, and reading package metadata slows every start of the CLI.
    """

    def __init__(
        self, option_strings: List[str], dest: str = argparse.SUPPRESS, **kwargs: Any
    ) -> None:
        kwargs.setdefault('help', "show program's version number and exit")
        super().__init__(option_strings, dest, nargs=0, default=argparse.SUPPRESS, **kwargs)

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: Any,
        values: Any,
        option_string: Any = None,
    ) -> None:
        import rich_rst

        parser._print_message(f'{parser.prog} {rich_rst.__version__}\n', sys.stdout)
        parser.exit()


def parse_arguments() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Render reStructuredText to the console with rich-rst'
    )
    parser.add_argument('--version', action=_VersionAction)
    parser.add_argument(
        'path',
        metavar='PATH',
        nargs='?',
        default=None,
        help='path to file, or - for stdin',
    )
    parser.add_argument(
        '--pydoc',
        metavar='NAME',
        dest='pydoc',
        default=None,
        help='show the docstring of a Python object, such as json.dumps, instead of a file '
        '(imports the module, so only use with trusted names)',
    )
    parser.add_argument(
        '-c',
        '--force-color',
        dest='force_color',
        action='store_true',
        help='force color for non-terminals',
    )
    parser.add_argument(
        '-e',
        '--encoding',
        dest='encoding',
        type=str,
        default='utf-8',
        help='encoding for file (default: utf-8)',
    )
    parser.add_argument(
        '-w',
        '--width',
        type=_positive_int,
        dest='width',
        default=None,
        help='width of output (default will auto-detect)',
    )
    parser.add_argument(
        '-hw',
        '--html-width',
        type=_css_length,
        dest='html_width',
        default='1675px',
        help='width of html output (default: 1675px)',
    )
    parser.add_argument(
        '-t',
        '--code-theme',
        dest='code_theme',
        type=str,
        default=None,
        help='pygments code theme (default: monokai, or "default" on a light background)',
    )
    parser.add_argument(
        '--background',
        dest='background',
        choices=['auto', 'dark', 'light'],
        default=None,
        help='terminal background to pick colours for (default: auto when printing to a '
        'terminal, otherwise dark)',
    )
    parser.add_argument(
        '--show-line-numbers',
        action='store_true',
        dest='show_line_numbers',
        help='show line numbers in code blocks',
    )
    parser.add_argument(
        '-S',
        '--save-html',
        type=str,
        dest='html_filename',
        default=None,
        help='export rendered output to HTML file',
    )
    parser.add_argument(
        '-r',
        '--wrap',
        dest='word_wrap',
        action='store_true',
        help='no effect: long lines always wrap (kept so existing scripts keep working)',
    )
    parser.add_argument(
        '-s',
        '--soft-wrap',
        action='store_true',
        dest='soft_wrap',
        help='enable soft wrapping mode',
    )
    parser.add_argument(
        '-gl',
        '--guess-lexer',
        action='store_true',
        dest='guess_lexer',
        help='guess lexer for code blocks without language',
    )
    parser.add_argument(
        '-dl',
        '--default-lexer',
        type=str,
        dest='default_lexer',
        default='python',
        help='default lexer if no lexer found (default: python)',
    )
    parser.add_argument(
        '-se',
        '--show-errors',
        action='store_true',
        dest='show_errors',
        help='display reStructuredText parsing errors',
    )
    parser.add_argument(
        '--allow-file-access',
        action='store_true',
        dest='allow_file_access',
        help='let directives such as include and literalinclude read other files '
        '(only use with trusted input)',
    )
    parser.add_argument(
        '--admonition-style',
        dest='admonition_style',
        type=str,
        default='panel',
        choices=['panel', 'compact'],
        help='rendering style for admonitions (default: panel)',
    )
    parser.add_argument(
        '--html-theme',
        dest='html_theme',
        type=str,
        default='dracula',
        choices=list(_HTML_THEMES),
        help='color theme for HTML export (default: dracula)',
    )
    parser.add_argument(
        '--list-html-themes',
        action='store_true',
        dest='list_html_themes',
        help='list available HTML export themes and exit',
    )
    parser.add_argument(
        '--check',
        action='store_true',
        dest='check',
        help='report problems in the document instead of rendering it; exit with status 1 '
        'if there are warnings or errors',
    )
    parser.add_argument(
        '--toc',
        action='store_true',
        dest='toc',
        help='print the outline of section titles and exit',
    )
    parser.add_argument(
        '--section',
        metavar='TITLE',
        dest='section',
        default=None,
        help='render only the section with this title (case-insensitive)',
    )
    parser.add_argument(
        '--tag',
        metavar='NAME',
        dest='tags',
        action='append',
        default=None,
        help='tag for ".. only::" blocks (repeatable); with tags, only blocks whose '
        'expression matches are shown',
    )
    parser.add_argument(
        '--show-urls',
        dest='show_urls',
        choices=('inline', 'footnote'),
        default=None,
        help='print link URLs: after the link text (inline) or numbered in a Links panel '
        '(footnote); useful when the output cannot hold hyperlinks',
    )
    parser.add_argument(
        '--smart-quotes',
        action='store_true',
        dest='smart_quotes',
        help='turn ASCII quotes, -- and --- into typographic quotes and dashes',
    )
    parser.add_argument(
        '-W',
        '--watch',
        action='store_true',
        dest='watch',
        help='render again whenever the file changes (Ctrl-C to stop)',
    )
    parser.add_argument(
        '-p',
        '--pager',
        action='store_true',
        dest='pager',
        help='show the output in a pager',
    )
    parser.add_argument(
        '-o',
        '--output',
        dest='output',
        type=str,
        default=None,
        help='write plain-text output to FILE instead of stdout',
    )
    parser.add_argument(
        '-d',
        '--debug',
        action='store_true',
        dest='debug',
        help='enable debug logging',
    )

    args = parser.parse_args()

    if args.pydoc is not None and args.path is not None:
        parser.error('PATH cannot be combined with --pydoc')
    if not args.list_html_themes and args.path is None and args.pydoc is None:
        parser.error('the following arguments are required: PATH')
    if args.check and args.toc:
        parser.error('--check cannot be combined with --toc')
    if args.watch:
        if args.pydoc is not None or args.path == '-':
            parser.error('--watch needs a file PATH')
        if args.output or args.pager:
            parser.error('--watch cannot be combined with --output or --pager')

    return args


def _error_panel(heading: str, body: str, title: str) -> Panel:
    # Text() does not parse console markup, so style the heading explicitly;
    # the body (paths, names) stays literal text.
    return Panel(
        Text.assemble((heading, 'bold red'), '\n\n' + body),
        title=f'[bold]{title}[/bold]',
        style='red',
    )


def _outline_tree(headings: List[Heading], root_label: str) -> Tree:
    """Build a tree of section titles; a promoted document title is the root."""
    if headings and headings[0].level == 0:
        root_label, headings = headings[0].title, headings[1:]
    tree = Tree(Text(root_label, style='bold'), guide_style='dim')
    stack: List[Tuple[int, Tree]] = [(0, tree)]
    for heading in headings:
        while len(stack) > 1 and stack[-1][0] >= heading.level:
            stack.pop()
        node = stack[-1][1].add(Text(heading.title))
        stack.append((heading.level, node))
    return tree


def _check_summary(problems: List[Diagnostic], name: str) -> Text:
    if not problems:
        return Text.assemble(('✓ ', 'bold green'), f'{name}: no problems found')
    counts: List[str] = []
    for type_, label in (('SEVERE', 'severe'), ('ERROR', 'error'), ('WARNING', 'warning')):
        count = sum(1 for problem in problems if problem.type == type_)
        if count:
            counts.append(f'{count} {label}' + ('s' if count != 1 and label != 'severe' else ''))
    total = len(problems)
    return Text.assemble(
        ('✗ ', 'bold red'),
        f'{name}: {total} problem{"s" if total != 1 else ""} ({", ".join(counts)})',
    )


def _locate(name: str) -> Tuple[Optional[Any], Optional[str]]:
    """Import ``name`` (``package.module.attribute``); return ``(object, error)``."""
    import pydoc

    try:
        obj = pydoc.locate(name)
    except pydoc.ErrorDuringImport as e:
        exc_name = e.exc.__name__ if e.exc is not None else 'Error'
        return None, f'Importing it failed: {exc_name}: {e.value}'
    if obj is None:
        return None, 'No module, class or function by that name was found.'
    return obj, None


def main() -> int:
    """Main entry point."""
    args = parse_arguments()

    if args.debug:
        logging.basicConfig(level=logging.DEBUG)
        log.debug('Debug mode enabled')

    if args.list_html_themes:
        for name in sorted(_HTML_THEMES):
            print(name)
        return 0

    html_format = (
        """\
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
{stylesheet}
body {{
    color: {foreground};
    background-color: {background};
    max-width: HTML_WIDTH_PLACEHOLDER
}}
pre {{
    white-space: pre-wrap;
    white-space: -moz-pre-wrap;
    white-space: -pre-wrap;
    white-space: -o-pre-wrap;
    word-wrap: break-word;
}}
::-moz-selection {{
  background: #44475a;
}}
::selection {{
  background: #44475a;
}}
</style>
</head>
<body>
    <pre style="font-family:ui-monospace,'Fira Code',Menlo,'DejaVu Sans Mono',consolas,'Courier New',monospace"><code>{code}</code></pre>
</body>
</html>
"""
    ).replace('HTML_WIDTH_PLACEHOLDER', args.html_width)

    # Pick colours for the terminal only when the document is shown on one.
    requested = args.background
    if requested is None:
        to_terminal = sys.stdout.isatty() and not args.output and not args.html_filename
        requested = 'auto' if to_terminal else 'dark'
    # Ask the terminal once, not on every --watch reload.
    background = resolve_background(requested)

    record = bool(args.html_filename) or bool(args.output)
    # ``console`` reports diagnostics (error panels) and, unless ``--output``
    # is given, the rendered document itself.
    # ``force_terminal=False`` would make Rich treat a real terminal as a
    # pipe and drop colour, so only pass it when -c asks for colour.
    force_terminal = True if args.force_color else None
    console = Console(force_terminal=force_terminal, width=args.width, record=record)
    # ``document_console`` renders the document.  With ``--output`` the
    # document goes to a file instead of stdout, so it is rendered into a
    # throwaway buffer; the recorded segments are what the text and HTML
    # exports are built from.
    document_console = console
    if args.output:
        document_console = Console(
            force_terminal=force_terminal,
            width=args.width,
            record=True,
            file=io.StringIO(),
        )
    elif args.pager:
        # Render into a buffer (keeping the terminal's colours and width) and
        # hand that to the pager.  Rich's own pager mode skips recording, so
        # a simultaneous --save-html would export an empty page.
        document_console = Console(
            force_terminal=console.is_terminal,
            color_system=console.color_system,  # type: ignore[arg-type]
            width=console.width,
            record=record,
            file=io.StringIO(),
        )

    if args.pydoc is not None:
        obj, problem = _locate(args.pydoc)
        if problem is not None:
            console.print(_error_panel(f'Cannot document {args.pydoc!r}', problem, 'Lookup Error'))
            return 1
        try:
            rst = RestructuredText.from_docstring(
                obj,
                code_theme=args.code_theme,
                show_line_numbers=args.show_line_numbers,
                guess_lexer=args.guess_lexer,
                default_lexer=args.default_lexer,
                show_errors=args.show_errors,
                admonition_style=args.admonition_style,
                background=background,
                section=args.section,
                tags=args.tags,
            )
        except Exception as e:
            console.print(
                _error_panel(
                    'Error building the documentation', f'{type(e).__name__}: {e}', 'Parse Error'
                )
            )
            if args.debug:
                log.exception('Parse error')
            return 1
        return _show(args, rst, console, document_console, html_format, args.pydoc)

    name = args.path if args.path != '-' else '<stdin>'
    if args.watch:
        return _watch(args, console, document_console, html_format, background)
    document = _load_file(args, console, background)
    if document is None:
        return 1
    return _show(args, document, console, document_console, html_format, name)


def _load_file(
    args: argparse.Namespace, console: Console, background: _Background
) -> Optional[RestructuredText]:
    """Read ``args.path`` and build the document; print an error panel and return None on failure."""
    try:
        if args.path == '-':
            log.debug('Reading from stdin')
            code = sys.stdin.read()
        else:
            log.debug(f'Reading file: {args.path}')
            with open(args.path, encoding=args.encoding) as file_handle:
                code = file_handle.read()
    except OSError as e:
        console.print(
            Panel(
                Text.assemble(
                    # Text() does not parse console markup, so style the
                    # heading explicitly; the path stays literal text.
                    ('Error reading file', 'bold red'),
                    f'\n\nPath: {args.path!r}\n'
                    f'Reason: {e.strerror}\n\n'
                    'Check that the file exists and you have read permission.',
                ),
                title='[bold]File Error[/bold]',
                style='red',
            )
        )
        if args.debug:
            log.exception('File read error')
        return None
    except (UnicodeDecodeError, LookupError) as e:
        # A wrong or unknown --encoding: report it instead of a traceback.
        console.print(
            Panel(
                Text.assemble(
                    ('Error decoding file', 'bold red'),
                    f'\n\nPath: {args.path!r}\n'
                    f'Encoding: {args.encoding!r}\n'
                    f'Reason: {e}\n\n'
                    'Pass the right encoding with --encoding.',
                ),
                title='[bold]File Error[/bold]',
                style='red',
            )
        )
        if args.debug:
            log.exception('File decode error')
        return None

    try:
        log.debug('Parsing reStructuredText')
        rst = RestructuredText(
            code,
            code_theme=args.code_theme,
            show_line_numbers=args.show_line_numbers,
            guess_lexer=args.guess_lexer,
            default_lexer=args.default_lexer,
            show_errors=args.show_errors,
            filename=args.path if args.path != '-' else '<stdin>',
            admonition_style=args.admonition_style,
            allow_file_access=args.allow_file_access,
            background=background,
            section=args.section,
            tags=args.tags,
            show_urls=args.show_urls,
            smart_quotes=args.smart_quotes,
        )
    except Exception as e:
        console.print(
            Panel(
                Text.assemble(
                    ('Error parsing reStructuredText', 'bold red'),
                    '\n\n',
                    (type(e).__name__, 'yellow'),
                    f': {e}',
                ),
                title='[bold]Parse Error[/bold]',
                style='red',
            )
        )
        if args.debug:
            log.exception('Parse error')
        return None

    return rst


def _file_state(path: str) -> Optional[Tuple[int, int]]:
    try:
        stat = os.stat(path)
    except OSError:
        return None  # Editors that save by replacing the file briefly remove it.
    return stat.st_mtime_ns, stat.st_size


def _watch(
    args: argparse.Namespace,
    console: Console,
    document_console: Console,
    html_format: str,
    background: _Background,
    *,
    interval: float = 0.3,
    sleep: Callable[[float], None] = time.sleep,
    max_renders: Optional[int] = None,
) -> int:
    """Render ``args.path``, then render it again each time it changes, until Ctrl-C."""
    renders = 0
    try:
        while True:
            state = _file_state(args.path)
            if console.is_terminal:
                console.clear()
            rst = _load_file(args, console, background)
            if rst is not None:
                _show(args, rst, console, document_console, html_format, args.path)
            renders += 1
            console.print(
                Text(f'\nWatching {args.path} for changes; press Ctrl-C to stop.', style='dim'),
            )
            if max_renders is not None and renders >= max_renders:
                return 0
            # Wait for a change, ignoring the moment the file is missing.
            while True:
                sleep(interval)
                current = _file_state(args.path)
                if current is not None and current != state:
                    break
    except KeyboardInterrupt:
        return 0


def _show(
    args: argparse.Namespace,
    rst: RestructuredText,
    console: Console,
    document_console: Console,
    html_format: str,
    name: str,
) -> int:
    """Check, outline or render ``rst`` as the arguments ask; return the exit status."""
    try:
        if args.check:
            problems = [problem for problem in rst.diagnostics() if problem.level >= 2]
            for problem in problems:
                console.print(problem)
            console.print(_check_summary(problems, name))
            return 1 if problems else 0
        if args.toc or args.section is not None:
            headings = rst.outline()
    except Exception as e:
        console.print(
            _error_panel(
                'Error parsing reStructuredText', f'{type(e).__name__}: {e}', 'Parse Error'
            )
        )
        if args.debug:
            log.exception('Parse error')
        return 1

    if args.toc:
        if not headings:
            console.print(Text(f'{name}: no section titles', style='dim'), soft_wrap=True)
        else:
            console.print(_outline_tree(headings, name))
        return 0

    if args.section is not None:
        wanted = ' '.join(args.section.split()).casefold()
        if not any(' '.join(h.title.split()).casefold() == wanted for h in headings):
            titles = (
                '\n'.join(f'  {"  " * max(h.level - 1, 0)}{h.title}' for h in headings)
                or '  (none)'
            )
            console.print(
                _error_panel(
                    f'No section titled {args.section!r}',
                    f'Sections in {name}:\n{titles}',
                    'Section Error',
                )
            )
            return 1

    try:
        if args.output:
            log.debug(f'Writing output to: {args.output}')
            document_console.print(rst, soft_wrap=args.soft_wrap)
            # ``clear=False`` keeps the recorded segments around so that a
            # simultaneous ``--save-html`` export still has the content.
            text_output = document_console.export_text(clear=False)
            with open(args.output, 'w', encoding='utf-8') as out_fh:
                out_fh.write(text_output)
        elif args.pager:
            document_console.print(rst, soft_wrap=args.soft_wrap)
            # Let less show the colours instead of the raw escape codes.
            os.environ.setdefault('LESS', '-R')
            import pydoc

            pydoc.pager(document_console.file.getvalue())  # type: ignore[attr-defined]
        else:
            document_console.print(rst, soft_wrap=args.soft_wrap)

        if args.html_filename:
            log.debug(f'Exporting HTML to: {args.html_filename}')
            html_theme = _HTML_THEMES.get(args.html_theme, _DRACULA_TERMINAL_THEME)
            document_console.save_html(
                args.html_filename, theme=html_theme, code_format=html_format
            )
    except OSError as e:
        console.print(
            Panel(
                Text.assemble(
                    ('Error writing output', 'bold red'),
                    f'\n\nPath: {args.output or args.html_filename!r}\nReason: {e.strerror}',
                ),
                title='[bold]Output Error[/bold]',
                style='red',
            )
        )
        if args.debug:
            log.exception('Output write error')
        return 1
    except Exception as e:
        console.print(
            Panel(
                Text.assemble(
                    ('Error during export', 'bold red'),
                    '\n\n',
                    (type(e).__name__, 'yellow'),
                    f': {e}',
                ),
                title='[bold]Export Error[/bold]',
                style='red',
            )
        )
        if args.debug:
            log.exception('Export error')
        return 1

    return 0


if __name__ == '__main__':
    from rich.traceback import install

    install()
    sys.exit(main())
