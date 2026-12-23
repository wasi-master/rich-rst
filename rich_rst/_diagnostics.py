"""Problems found while parsing a document, and how they are shown.

Each docutils ``system_message`` becomes a :class:`Diagnostic`.  Rendered, a
diagnostic looks like a compiler error: the message, then the offending
source lines with line numbers and carets under the problem::

    ╭─ System Message: ERROR/3 ─────────────────────────────────╮
    │ Unknown interpreted text role "unknownrole".               │
    │ --> doc.rst:4                                              │
    │                                                            │
    │    3 │                                                     │
    │    4 │ Para with :unknownrole:`x` here.                    │
    │      │           ^^^^^^^^^^^^^^^^                          │
    ╰────────────────────────────────────────────────────────────╯
"""

from dataclasses import dataclass
from typing import Any, List, Optional, Sequence, Tuple

from rich.console import Console, ConsoleOptions, Group, RenderResult
from rich.panel import Panel
from rich.text import Text

from rich_rst._vendor import docutils

LEVEL_STYLES = {
    'DEBUG': 'bold white',
    'INFO': 'bold cyan',
    'WARNING': 'bold yellow',
    'ERROR': 'bold red',
    'SEVERE': 'bold magenta',
}

#: Lines of source shown before the offending line.
_CONTEXT_LINES = 1


@dataclass(frozen=True)
class Diagnostic:
    """A problem docutils reported while parsing a document.

    Attributes
    ----------
    level : int
        1 (INFO), 2 (WARNING), 3 (ERROR) or 4 (SEVERE).
    type : str
        The level's name: ``"INFO"``, ``"WARNING"``, ``"ERROR"`` or ``"SEVERE"``.
    message : str
        What went wrong.
    source : str
        The file (or ``filename``) the problem is in.
    line : int or None
        1-based line number, when docutils knows it.
    context : tuple of (int, str)
        Source lines around ``line`` as ``(line number, text)``, ending with
        the offending line.  Empty when the source is not available.
    highlight : str or None
        The offending text within the last context line, if known.
    """

    level: int
    type: str
    message: str
    source: str
    line: Optional[int] = None
    context: Tuple[Tuple[int, str], ...] = ()
    highlight: Optional[str] = None

    @property
    def location(self) -> str:
        """``source:line`` (or just the source when the line is unknown)."""
        return f'{self.source}:{self.line}' if self.line else self.source

    def __str__(self) -> str:
        return f'{self.location}: ({self.type}/{self.level}) {self.message}'

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        yield render_diagnostic(self)


def _snippet(diagnostic: Diagnostic, style: str) -> Optional[Text]:
    if not diagnostic.context:
        return None
    width = len(str(diagnostic.context[-1][0]))
    snippet = Text()
    for number, line in diagnostic.context:
        snippet.append(f' {number:>{width}} │ ', style='dim')
        snippet.append(line.expandtabs(8))
        snippet.append('\n')
    last = diagnostic.context[-1][1].expandtabs(8)
    start, length = -1, 0
    if diagnostic.highlight:
        start = last.find(diagnostic.highlight)
        length = len(diagnostic.highlight)
    if start < 0:
        # Unknown position: underline the whole line.
        start = len(last) - len(last.lstrip())
        length = len(last.strip())
    if length:
        snippet.append(f' {"":>{width}} │ ', style='dim')
        snippet.append(' ' * start + '^' * length, style=style)
    else:
        snippet.rstrip()
    return snippet


def render_diagnostic(diagnostic: Diagnostic, literal: Optional[str] = None) -> Panel:
    """Render a diagnostic as a panel.

    ``literal`` is the offending block docutils attached to the message,
    shown when the source lines are not available.
    """
    style = LEVEL_STYLES.get(diagnostic.type, 'bold red')
    # The location goes in the body, where a long path wraps instead of
    # being cut off at the panel border.
    parts: List[Any] = [Text(diagnostic.message), Text(f'--> {diagnostic.location}', style='dim')]
    snippet = _snippet(diagnostic, style)
    if snippet is not None:
        parts += [Text(''), snippet]
    elif literal:
        parts += [Text(''), Text(literal, style='dim')]
    return Panel(
        Group(*parts),
        title=f'System Message: {diagnostic.type}/{diagnostic.level}',
        title_align='left',
        border_style=style,
    )


def message_text(node: Any) -> str:
    """The message of a ``system_message`` node, without the attached source block."""
    paragraphs = [
        child.astext()
        for child in node.children
        if not isinstance(child, docutils.nodes.literal_block)
    ]
    return '\n'.join(paragraphs) if paragraphs else node.astext()


def literal_text(node: Any) -> Optional[str]:
    for child in node.children:
        if isinstance(child, docutils.nodes.literal_block):
            text = child.astext().strip('\n')
            return text or None
    return None


def from_node(
    node: Any,
    document: Any = None,
    source_name: Optional[str] = None,
    source_lines: Optional[Sequence[str]] = None,
) -> Diagnostic:
    """Build a :class:`Diagnostic` from a docutils ``system_message`` node.

    Source lines are attached when the message is about ``source_name``
    (the document itself, not an included file) and ``source_lines`` is given.
    """
    attributes = node.attributes
    line = attributes.get('line')
    source = attributes.get('source') or source_name or '<rst-document>'
    context: Tuple[Tuple[int, str], ...] = ()
    if (
        source_lines is not None
        and isinstance(line, int)
        and source == source_name
        and 1 <= line <= len(source_lines)
    ):
        first = max(1, line - _CONTEXT_LINES)
        context = tuple((number, source_lines[number - 1]) for number in range(first, line + 1))
        # Drop leading blank context lines.
        while len(context) > 1 and not context[0][1].strip():
            context = context[1:]
    highlight = None
    if document is not None:
        for refid in attributes.get('backrefs', []):
            target = document.ids.get(refid)
            if target is not None:
                highlight = target.get('rawsource') or target.astext()
                if highlight and context and highlight not in context[-1][1]:
                    highlight = target.astext()
                break
    return Diagnostic(
        level=int(attributes.get('level', 3)),
        type=str(attributes.get('type', 'ERROR')),
        message=message_text(node),
        source=str(source),
        line=line if isinstance(line, int) else None,
        context=context,
        highlight=highlight or None,
    )
