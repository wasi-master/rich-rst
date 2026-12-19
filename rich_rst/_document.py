"""The public RestructuredText renderable."""
import io
import threading
from typing import Any, Dict, FrozenSet, Iterable, List, Literal, NamedTuple, Optional, Tuple, Union

# Imports from the rich package for the printing
from rich import box
from rich.console import Console, ConsoleOptions, Group, NewLine, RenderResult
from rich.jupyter import JupyterMixin
from rich.measure import Measurement
from rich.panel import Panel
from rich.segment import Segment
from rich.style import Style
from rich.syntax import SyntaxTheme
from rich.terminal_theme import DEFAULT_TERMINAL_THEME, TerminalTheme
from rich.text import Text

# Imports from rich_rst._vendor.docutils package for the parsing
import rich_rst._vendor.docutils.core
import rich_rst._vendor.docutils.parsers.rst.directives  # noqa: F401
from rich_rst import _diagnostics, _docstring, _terminal
from rich_rst._diagnostics import Diagnostic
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


class Heading(NamedTuple):
    """A section title in a document's outline (see :meth:`RestructuredText.outline`)."""

    #: 0 for the document title, 1 for top-level sections, 2 below those, ...
    level: int
    #: The title as plain text.
    title: str
    #: 1-based source line of the title, when known.
    line: Optional[int]


def _normalise_title(title: str) -> str:
    return " ".join(title.split()).casefold()


class RestructuredText(JupyterMixin):
    """A reStructuredText renderable for rich.

    Parameters
    ----------
    markup : str
        A string containing reStructuredText markup.
    code_theme : Optional[Union[str, SyntaxTheme]]
        Pygments theme for code blocks. Defaults to "monokai" on a dark
        background and "default" on a light one.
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
        and ``raw`` and ``csv-table`` with ``:file:``). Defaults to False.
        ``:url:`` options are always refused: nothing is fetched over the network.
        Only enable this for trusted markup: it lets the document read files
        with the permissions of the rendering process.
    background : str
        The terminal background the colours are chosen for: ``"dark"``
        (default), ``"light"`` or ``"auto"``, which asks the terminal (see
        :func:`rich_rst.detect_background`) when the object is created and
        falls back to ``"dark"``.  Styles set in the console's theme still win.
    section : Optional[str]
        Render only the section with this title (case and spacing are
        ignored), including its subsections.  Rendering raises
        :class:`ValueError` if there is no such section; :meth:`outline`
        lists the titles.
    tags : Optional[Iterable[str]]
        Tags for Sphinx's ``.. only::`` directive, such as ``{"html"}``.
        With tags, ``.. only:: html and not latex`` shows its content only
        when the expression is true. ``None`` (default) shows every
        ``only`` block.
    show_urls : Optional[str]
        Print link targets for output that cannot hold hyperlinks (a file, a
        pipe, a terminal without link support). ``"inline"`` writes the URL
        after the link text, ``"footnote"`` numbers each URL (``<1>``) and lists
        them in a "Links" panel at the end. ``None`` (default) shows the link
        text only; it is still a clickable hyperlink where the terminal allows.
    smart_quotes : bool
        Turn ASCII quotes, ``--``, ``---`` and ``...`` into typographic quotes,
        dashes and ellipses (docutils' ``smart_quotes`` setting). Defaults
        to False.
    """

    def __init__(
        self,
        markup: str,
        code_theme: Optional[Union[str, SyntaxTheme]] = None,
        show_line_numbers: Optional[bool] = False,
        show_errors: Optional[bool] = False,
        guess_lexer: Optional[bool] = False,
        default_lexer: Optional[str] = "python",
        sphinx_compat: Optional[bool] = True,
        filename: Optional[str] = "<rst-document>",
        admonition_style: Literal["panel", "compact"] = "panel",
        allow_file_access: bool = False,
        background: Literal["dark", "light", "auto"] = "dark",
        section: Optional[str] = None,
        tags: Optional[Iterable[str]] = None,
        show_urls: Optional[Literal["inline", "footnote"]] = None,
        smart_quotes: bool = False,
    ) -> None:
        if admonition_style not in ("panel", "compact"):
            raise ValueError(
                f"admonition_style must be 'panel' or 'compact', got {admonition_style!r}"
            )
        if show_urls not in (None, "inline", "footnote"):
            raise ValueError(
                f"show_urls must be None, 'inline' or 'footnote', got {show_urls!r}"
            )
        self.markup: str = markup
        self.background: Literal["dark", "light"] = _terminal.resolve_background(background)
        if code_theme is None:
            code_theme = _terminal.LIGHT_CODE_THEME if self.background == "light" else _terminal.DARK_CODE_THEME
        self.code_theme: Optional[Union[str, SyntaxTheme]] = code_theme
        self.show_line_numbers: Optional[bool] = show_line_numbers
        self.show_errors: Optional[bool] = show_errors
        self.guess_lexer: Optional[bool] = guess_lexer
        self.default_lexer: Optional[str] = _validate_default_lexer_name(default_lexer)
        self.sphinx_compat: Optional[bool] = sphinx_compat
        self.filename: Optional[str] = filename
        self.admonition_style: Literal["panel", "compact"] = admonition_style
        self.allow_file_access: bool = allow_file_access
        self.section: Optional[str] = section
        self.tags: Optional[FrozenSet[str]] = None if tags is None else frozenset(
            [tags] if isinstance(tags, str) else tags
        )
        self.show_urls: Optional[Literal["inline", "footnote"]] = show_urls
        self.smart_quotes: bool = bool(smart_quotes)
        # (console, options key, renderables) from the last __rich_measure__.
        self._measured: Optional[Tuple[Console, tuple, List[Any]]] = None
        # (parse key, document tree) from the last parse; see _parse.
        self._parsed: Optional[Tuple[tuple, Any]] = None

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
            self.background, self.section, self.tags, self.show_urls, self.smart_quotes,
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

    @classmethod
    def from_docstring(
        cls,
        obj: Any,
        *,
        signature: bool = True,
        docstring_format: Literal["auto", "google", "numpy", "rst"] = "auto",
        **kwargs: Any,
    ) -> "RestructuredText":
        """Render the docstring of a Python object (or a docstring string).

        The docstring is cleaned with :func:`inspect.getdoc` (or
        :func:`inspect.cleandoc` for a string), Google- and NumPy-style
        sections (``Args:``, ``Returns``/``-------``, ``Note:``, ...) are
        converted to reST, and for functions, methods and classes the
        signature is shown as a header.

        Parameters
        ----------
        obj : Any
            A module, class, function, method, property, or the docstring text.
        signature : bool
            Show the signature header for callables. Defaults to True.
        docstring_format : str
            ``"auto"`` (default) recognises both Google and NumPy sections,
            ``"google"`` or ``"numpy"`` only one style, and ``"rst"`` leaves
            the docstring as it is.
        **kwargs
            Passed on to :class:`RestructuredText`.
        """
        sphinx_compat = kwargs.get("sphinx_compat", True)
        markup = _docstring.docstring_to_rst(
            obj, signature=signature, docstring_format=docstring_format, sphinx_compat=bool(sphinx_compat)
        )
        if "filename" not in kwargs and not isinstance(obj, str):
            kwargs["filename"] = f"<docstring of {_docstring._qualified_name(obj)}>"
        return cls(markup, **kwargs)

    def _prepared_markup(self) -> str:
        # A byte-order mark is not content; docutils would keep it in the
        # first title or paragraph, where it shifts the alignment.
        markup = self.markup.lstrip("\ufeff")
        if "|page|" in markup and ".. |page|" not in markup:
            markup += "\n\n.. |page| replace:: 1\n"
        return markup

    def _parse_key(self) -> tuple:
        """Everything the document tree depends on (the rest only affects drawing)."""
        return (self.markup, bool(self.sphinx_compat), self.filename, self.tags)

    def _parse(self) -> Any:
        """Parse the markup into a docutils document tree, reusing the last parse.

        Printing the same object again (a resize, ``Live``, a measure followed by
        a render), or asking for its outline or diagnostics as well, would
        otherwise parse the markup each time.  Rendering only reads the tree, so
        it can be shared.  With file access on, included files may change
        between renders, so that case always parses afresh.
        """
        if self.allow_file_access:
            return self._parse_markup()
        key = self._parse_key()
        parsed = self._parsed
        if parsed is not None and parsed[0] == key:
            return parsed[1]
        document = self._parse_markup()
        self._parsed = (key, document)
        return document

    def _parse_markup(self) -> Any:
        """Parse the markup into a new docutils document tree."""
        # Use the full docutils publish pipeline so that all standard transforms
        # (substitution resolution, hyperlink resolution, footnote numbering,
        # bibliographic-field promotion, …) are applied before we walk the tree.
        settings = _get_docutils_settings(bool(self.allow_file_access))
        # Read by the ``only`` directive.
        settings.rich_rst_only_tags = None if self.tags is None else frozenset(self.tags)
        settings.smart_quotes = self.smart_quotes
        with parse_scope(bool(self.sphinx_compat)):
            return docutils.core.publish_doctree(
                self._prepared_markup(),
                source_path=self.filename,
                settings=settings,
            )

    @staticmethod
    def _headings(document: Any) -> List[Tuple[Heading, Any]]:
        """``(heading, section node or document)`` for every title, in order."""
        found: List[Tuple[Heading, Any]] = []
        for title in document.findall(docutils.nodes.title):
            parent = title.parent
            if not isinstance(parent, (docutils.nodes.section, docutils.nodes.document)):
                continue  # titles of topics, sidebars, admonitions, tables
            level = 0
            ancestor: Any = parent
            while ancestor is not None:
                if isinstance(ancestor, docutils.nodes.section):
                    level += 1
                ancestor = ancestor.parent
            line = title.line
            # docutils records the line after the title (its underline).
            if isinstance(line, int) and line > 1:
                line -= 1
            heading = Heading(level, " ".join(title.astext().split()), line if isinstance(line, int) else None)
            found.append((heading, parent))
        return found

    def outline(self) -> List[Heading]:
        """Return the document's headings, in order.

        Each :class:`Heading` has a ``level`` (0 for a document title that
        docutils promoted from the first section, 1 for top-level sections,
        and so on), the ``title`` text and its source ``line``.
        """
        return [heading for heading, _ in self._headings(self._parse())]

    def diagnostics(self) -> List[Diagnostic]:
        """Return the problems docutils reports for the document, in source order.

        Includes informational messages (level 1); filter on
        :attr:`Diagnostic.level` (``>= 2`` for warnings and errors).
        """
        document = self._parse()
        source_lines = self._prepared_markup().splitlines()
        nodes = list(document.findall(docutils.nodes.system_message))
        seen = {id(node) for node in nodes}
        nodes += [node for node in getattr(document, "transform_messages", []) if id(node) not in seen]
        found = [_diagnostics.from_node(node, document, self.filename, source_lines) for node in nodes]
        found.sort(key=lambda diagnostic: (diagnostic.source != self.filename, diagnostic.line or 0))
        return found

    def _style_defaults(self) -> Dict[str, str]:
        return _terminal.LIGHT_STYLE_DEFAULTS if self.background == "light" else {}

    def _select_section(self, document: Any) -> Any:
        if self.section is None:
            return document
        wanted = _normalise_title(self.section)
        headings = self._headings(document)
        for heading, node in headings:
            if _normalise_title(heading.title) == wanted:
                return node
        titles = ", ".join(repr(heading.title) for heading, _ in headings) or "none"
        raise ValueError(f"no section titled {self.section!r} (sections: {titles})")

    def _make_visitor(self, document: Any, console: Console) -> RSTVisitor:
        return RSTVisitor(
            document,
            console=console,
            code_theme=self.code_theme or "monokai",
            show_line_numbers=self.show_line_numbers,
            guess_lexer=self.guess_lexer,
            default_lexer=self.default_lexer,
            admonition_style=self.admonition_style,
            style_defaults=self._style_defaults(),
            style_value_swaps=_terminal.LIGHT_VALUE_SWAPS if self.background == "light" else None,
            source_name=self.filename,
            source_lines=self._prepared_markup().splitlines(),
            show_urls=self.show_urls,
        )

    def _build(self, console: Console) -> List[Any]:
        """Parse the markup and return the renderables that make up the document."""
        output: List[Any] = []

        document = self._parse()
        root = self._select_section(document)
        style_defaults = self._style_defaults()

        # Render the RST `document` using Rich.
        visitor = self._make_visitor(document, console)
        root.walkabout(visitor)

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

        def get_style(name: str, default: str) -> Any:
            if name not in style_defaults and self.background == "light":
                default = _terminal.light_default(default)
            return console.get_style(name, default=style_defaults.get(name, default))

        citation_style = get_style("restructuredtext.citation", "none")
        citation_border_style = get_style("restructuredtext.citation_border", "grey74")
        if visitor.citations:
            output.append(
                Panel(Group(*visitor.citations), title="citation", box=box.SQUARE, border_style=citation_border_style, style=citation_style)
            )

        footnote_style = get_style("restructuredtext.footnote", "none")
        footnote_border_style = get_style("restructuredtext.footnote_border", "grey74")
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

        if visitor.link_notes:
            link_style = get_style("restructuredtext.reference_url", "dim")
            output.append(
                Panel(
                    Group(*(
                        Text.assemble((f"<{number}> ", link_style), Text(uri, style=Style(link=uri)))
                        for uri, number in visitor.link_notes.items()
                    )),
                    title="Links",
                    box=box.SQUARE,
                    border_style=footnote_border_style,
                    style=footnote_style,
                )
            )

        style = get_style("restructuredtext.footer", "none")
        border_style = get_style("restructuredtext.footer_border", "grey74")
        if visitor.footer:
            output.append(
                Panel(Group(*visitor.footer), title="Footer", box=box.SQUARE, border_style=border_style, style=style)
            )

        return output


RST = reST = ReStructuredText = reStructuredText = RestructuredText


def help(obj: Any, *, console: Optional[Console] = None, **kwargs: Any) -> None:
    """Print the documentation of ``obj``, like the builtin :func:`help`.

    ``obj`` is a module, class, function, method or property (or a
    docstring).  Keyword arguments go to
    :meth:`RestructuredText.from_docstring`, for example
    ``docstring_format="numpy"`` or ``background="light"``.
    """
    (console or Console()).print(RestructuredText.from_docstring(obj, **kwargs))


def inline(markup: str, *, console: Optional[Console] = None, **kwargs: Any) -> Text:
    """Render a short piece of reST as a single :class:`~rich.text.Text`.

    Meant for one-line strings such as CLI help text, table cells or log
    messages: inline markup (``**bold**``, ````code````, links, Sphinx roles
    such as ``:func:`x```) is styled, and there are no panels, blank lines or
    trailing newline.  Several paragraphs are joined with a newline; other
    blocks (lists, code blocks, ...) contribute their plain text.

    Parameters
    ----------
    markup : str
        The reST text.
    console : rich.console.Console, optional
        The console whose theme supplies the ``restructuredtext.*`` styles.
        Defaults to a new :class:`~rich.console.Console`.
    **kwargs
        Passed on to :class:`RestructuredText` (``sphinx_compat``,
        ``background``, ...).
    """
    rst = RestructuredText(markup, **kwargs)
    console = console or Console()
    document = rst._parse()
    visitor = rst._make_visitor(document, console)
    parts: List[Text] = []
    for child in document.children:
        if isinstance(child, (docutils.nodes.system_message, docutils.nodes.comment,
                              docutils.nodes.target, docutils.nodes.substitution_definition)):
            continue
        if isinstance(child, docutils.nodes.paragraph):
            # Heading mode leaves plain text unstyled, so the text takes on
            # the style of wherever it is embedded (a dim help panel, say).
            parts.append(visitor._render_inline_children(child, heading=True))
        else:
            text = child.astext().strip()
            if text:
                parts.append(Text(text))
    return Text("\n", end="").join(parts)
