"""The public RestructuredText renderable."""
import io
import threading
from typing import Any, Dict, Iterable, List, Literal, Optional, Tuple, Union

# Imports from the rich package for the printing
from rich import box
from rich.console import Console, ConsoleOptions, Group, NewLine, RenderResult
from rich.jupyter import JupyterMixin
from rich.measure import Measurement
from rich.panel import Panel
from rich.segment import Segment
from rich.syntax import SyntaxTheme
from rich.terminal_theme import DEFAULT_TERMINAL_THEME, TerminalTheme
from rich.text import Text

# Imports from rich_rst._vendor.docutils package for the parsing
import rich_rst._vendor.docutils.core
import rich_rst._vendor.docutils.parsers.rst.directives  # noqa: F401
from rich_rst._registry import parse_scope
from rich_rst._utils import _validate_default_lexer_name
from rich_rst._vendor import docutils
from rich_rst._visitor import RSTVisitor

# Terminal control characters must never reach the terminal from document
# text: an ESC in the source (or in an included file) could clear the screen,
# move the cursor or write to the clipboard (OSC 52).  C0 controls other than
# tab/newline are shown as their Unicode "control picture"; DEL and C1 controls
# (0x9b is a one-byte CSI) become U+FFFD.
_CONTROL_CHAR_TABLE: Dict[int, str] = {
    **{code: chr(0x2400 + code) for code in range(0x20) if chr(code) not in "\t\n"},
    0x7F: "\u2421",
    **dict.fromkeys(range(0x80, 0xA0), "\ufffd"),
}

# Building docutils' settings parser (optparse setup for every component plus
# reading config files) costs as much as parsing a short document, so build it
# once per distinct set of overrides and only take fresh default values per render.
_settings_parsers: Dict[bool, Any] = {}
_settings_parsers_lock = threading.Lock()


def _get_docutils_settings(allow_file_access: bool) -> Any:
    """Return a fresh docutils settings object for one ``publish_doctree`` call."""
    option_parser = _settings_parsers.get(allow_file_access)
    if option_parser is None:
        with _settings_parsers_lock:
            option_parser = _settings_parsers.get(allow_file_access)
            if option_parser is None:
                publisher = docutils.core.Publisher(reader="standalone", parser="restructuredtext", writer="null")
                option_parser = publisher._setup_settings_parser(
                    report_level=69,
                    halt_level=69,
                    # Gates every directive that reads external files or URLs.
                    file_insertion_enabled=allow_file_access,
                    # publish_doctree's default when it builds settings itself.
                    traceback=True,
                )
                _settings_parsers[allow_file_access] = option_parser
    settings = option_parser.get_default_values()
    # Values copies the defaults shallowly; don't let one render mutate a list another sees.
    for name, value in vars(settings).items():
        if isinstance(value, list):
            setattr(settings, name, list(value))
    return settings


class RestructuredText(JupyterMixin):
    """A reStructuredText renderable for rich.

    Parameters
    ----------
    markup : str
        A string containing reStructuredText markup.
    code_theme : Optional[Union[str, SyntaxTheme]]
        Pygments theme for code blocks. Defaults to "monokai".
    show_line_numbers : Optional[bool]
        Whether to display line numbers for syntax-highlighted code blocks.
    show_errors : Optional[bool]
        Whether to show system_messages aka errors and warnings.
    guess_lexer : Optional[bool]
        Whether to guess lexers for code blocks without specified language.
    default_lexer : Optional[str]
        Which lexer to use if no lexer is guessed or found. Defaults to "python"
    sphinx_compat : Optional[bool]
        Enable compatibility with Sphinx roles (func, meth, class, etc.) commonly used in
        Python docstrings. When enabled, these roles render as inline code instead of errors.
        Defaults to True for better compatibility with Python documentation.
    filename : Optional[str]
        A file name to use for error messages, useful for debugging purposes. Defaults to "<rst-document>"
    admonition_style : str
        How admonition directives (``note``, ``warning``, ``versionadded``, etc.) render.
        ``"panel"`` (default) emits a bordered Rich :class:`~rich.panel.Panel` per directive.
        ``"compact"`` collapses each directive to a styled inline title prefix, making the
        output suitable for narrow contexts such as CLI ``--help`` panels.
    allow_file_access : bool
        Allow directives that read other files (``include``, ``literalinclude``,
        ``raw`` and ``csv-table`` with ``:file:`` or ``:url:``). Defaults to False.
        Only enable this for trusted markup: it lets the document read files
        with the permissions of the rendering process.
    """

    def __init__(
        self,
        markup: str,
        code_theme: Optional[Union[str, SyntaxTheme]] = "monokai",
        show_line_numbers: Optional[bool] = False,
        show_errors: Optional[bool] = False,
        guess_lexer: Optional[bool] = False,
        default_lexer: Optional[str] = "python",
        sphinx_compat: Optional[bool] = True,
        filename: Optional[str] = "<rst-document>",
        admonition_style: Literal["panel", "compact"] = "panel",
        allow_file_access: bool = False,
    ) -> None:
        if admonition_style not in ("panel", "compact"):
            raise ValueError(
                f"admonition_style must be 'panel' or 'compact', got {admonition_style!r}"
            )
        self.markup: str = markup
        self.code_theme: Optional[Union[str, SyntaxTheme]] = code_theme
        self.show_line_numbers: Optional[bool] = show_line_numbers
        self.show_errors: Optional[bool] = show_errors
        self.guess_lexer: Optional[bool] = guess_lexer
        self.default_lexer: Optional[str] = _validate_default_lexer_name(default_lexer)
        self.sphinx_compat: Optional[bool] = sphinx_compat
        self.filename: Optional[str] = filename
        self.admonition_style: Literal["panel", "compact"] = admonition_style
        self.allow_file_access: bool = allow_file_access
        # (console, options key, renderables) from the last __rich_measure__.
        self._measured: Optional[Tuple[Console, tuple, List[Any]]] = None

    def render_to_string(self, width: Optional[int] = None, *, force_terminal: bool = False) -> str:
        """Render the RST markup to a plain string.

        This is a convenience wrapper around the full rich rendering pipeline.
        All options passed to the constructor (code theme, show_errors, etc.)
        are respected.

        Parameters
        ----------
        width : int, optional
            Output width in columns.  Defaults to 80 when not specified.
        force_terminal : bool, optional
            When ``True`` the console is created with ``force_terminal=True``,
            which enables ANSI styles in the exported text.  Defaults to
            ``False`` so that the plain-text output is style-free by default.

        Returns
        -------
        str
            The rendered markup as a plain string.
        """
        console = Console(
            width=width or 80,
            force_terminal=force_terminal,
            record=True,
            file=io.StringIO(),
        )
        console.print(self)
        return console.export_text()

    def render_to_html(
        self,
        width: Optional[int] = None,
        *,
        theme: Optional[TerminalTheme] = None,
    ) -> str:
        """Render the RST markup to an HTML string.

        Parameters
        ----------
        width : int, optional
            Output width in columns.  Defaults to 80.
        theme : rich.terminal_theme.TerminalTheme, optional
            The colour theme to use for the HTML export.  Defaults to
            ``DEFAULT_TERMINAL_THEME`` from :mod:`rich.terminal_theme`.

        Returns
        -------
        str
            A self-contained HTML document.
        """
        console = Console(width=width or 80, force_terminal=True, record=True, file=io.StringIO())
        console.print(self)
        return console.export_html(theme=theme or DEFAULT_TERMINAL_THEME)

    def render_to_svg(
        self,
        width: Optional[int] = None,
        *,
        title: str = "",
    ) -> str:
        """Render the RST markup to an SVG string.

        Parameters
        ----------
        width : int, optional
            Output width in columns.  Defaults to 80.
        title : str, optional
            Title shown in the SVG image header.  Defaults to an empty string.

        Returns
        -------
        str
            An SVG document as a string.
        """
        console = Console(width=width or 80, force_terminal=True, record=True, file=io.StringIO())
        console.print(self)
        return console.export_svg(title=title)

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        for segment in self._render(console, options):
            if segment.control is None and segment.text:
                text = segment.text.translate(_CONTROL_CHAR_TABLE)
                if text != segment.text:
                    segment = Segment(text, segment.style)
            yield segment

    def __rich_measure__(self, console: Console, options: ConsoleOptions) -> Measurement:
        # Without this Rich assumes the document needs the full width, so a
        # short document in a table cell or in Columns took the whole line.
        renderables = self._build(console)
        # Layouts measure and then render; keep the parse for that render.
        self._measured = (console, self._cache_key(), renderables)
        return Measurement.get(console, options, Group(*renderables))

    def _cache_key(self) -> tuple:
        return (
            self.markup, self.code_theme, self.show_line_numbers, self.show_errors, self.guess_lexer,
            self.default_lexer, self.sphinx_compat, self.filename, self.admonition_style, self.allow_file_access,
        )

    def _render(self, console: Console, options: ConsoleOptions) -> Iterable[Segment]:
        measured = self._measured
        self._measured = None
        if measured is not None and measured[0] is console and measured[1] == self._cache_key():
            renderables = measured[2]
        else:
            renderables = self._build(console)
        for renderable in renderables:
            yield from console.render(renderable, options)

    def _build(self, console: Console) -> List[Any]:
        """Parse the markup and return the renderables that make up the document."""
        output: List[Any] = []

        # Use the full docutils publish pipeline so that all standard transforms
        # (substitution resolution, hyperlink resolution, footnote numbering,
        # bibliographic-field promotion, …) are applied before we walk the tree.
        # A byte-order mark is not content; docutils would keep it in the
        # first title or paragraph, where it shifts the alignment.
        markup = self.markup.lstrip("\ufeff")
        if "|page|" in markup and ".. |page|" not in markup:
            markup += "\n\n.. |page| replace:: 1\n"

        with parse_scope(bool(self.sphinx_compat)):
            document = docutils.core.publish_doctree(
                markup,
                source_path=self.filename,
                settings=_get_docutils_settings(bool(self.allow_file_access)),
            )

        # Render the RST `document` using Rich.
        visitor = RSTVisitor(
            document,
            console=console,
            code_theme=self.code_theme or "monokai",
            show_line_numbers=self.show_line_numbers,
            guess_lexer=self.guess_lexer,
            default_lexer=self.default_lexer,
            admonition_style=self.admonition_style,
        )
        document.walkabout(visitor)

        # Strip all trailing newlines and newline-like rich objects
        while visitor.renderables:
            if isinstance(visitor.renderables[-1], Text):
                visitor.renderables[-1].rstrip()
                visitor.renderables[-1].end = "\n"
                if visitor.renderables[-1]:  # The Text object still contains data.
                    break
                else:
                    visitor.renderables.pop()
            elif isinstance(visitor.renderables[-1], NewLine):
                visitor.renderables.pop()
            else:
                break

        for renderable in visitor.renderables:
            # Move trailing "\n"s from Text content into ``end``. Otherwise a
            # paragraph stored as ``Text("X\n\n", end="")`` renders to three
            # padded lines under ``options.justify == "left"`` — the content
            # plus two phantom blank-padded rows — and the trailing padded
            # blank fuses onto the next renderable's first row, breaking
            # callers like cyclopts' help-cell layout. Visible output is
            # identical when trailing newlines live in ``end`` instead.
            if isinstance(renderable, Text):
                plain = renderable.plain
                if plain.endswith("\n"):
                    stripped = plain.rstrip("\n")
                    trailing = plain[len(stripped):]
                    fixed = renderable.copy()
                    fixed.rstrip()
                    fixed.end = trailing + fixed.end
                    renderable = fixed
            output.append(renderable)
        # A severe error (e.g. a line over docutils' line-length limit) can
        # leave nothing to show; print the errors then, even when they are
        # hidden, rather than rendering a silently empty document.
        nothing_rendered = not any(
            not isinstance(r, NewLine) and not (isinstance(r, Text) and not r.plain.strip())
            for r in visitor.renderables
        )
        if visitor.errors and (self.show_errors or (nothing_rendered and self.markup.strip())):
            output.extend(visitor.errors)

        citation_style = console.get_style("restructuredtext.citation", default="none")
        citation_border_style = console.get_style("restructuredtext.citation_border", default="grey74")
        if visitor.citations:
            output.append(
                Panel(Group(*visitor.citations), title="citation", box=box.SQUARE, border_style=citation_border_style, style=citation_style)
            )

        footnote_style = console.get_style("restructuredtext.footnote", default="none")
        footnote_border_style = console.get_style("restructuredtext.footnote_border", default="grey74")
        if visitor.footnotes:
            output.append(
                Panel(
                    Group(*visitor.footnotes),
                    title="Footnotes",
                    box=box.SQUARE,
                    border_style=footnote_border_style,
                    style=footnote_style,
                )
            )

        style = console.get_style("restructuredtext.footer", default="none")
        border_style = console.get_style("restructuredtext.footer_border", default="grey74")
        if visitor.footer:
            output.append(
                Panel(Group(*visitor.footer), title="Footer", box=box.SQUARE, border_style=border_style, style=style)
            )

        return output


RST = reST = ReStructuredText = reStructuredText = RestructuredText
