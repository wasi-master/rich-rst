"""Docutils directive implementations and Sphinx directive registration."""
import functools
import os
import re
import textwrap
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

# Imports from rich_rst._vendor.docutils package for the parsing
import rich_rst._vendor.docutils.nodes
import rich_rst._vendor.docutils.parsers.rst.directives.misc
import rich_rst._vendor.docutils.parsers.rst.directives.tables
import rich_rst._vendor.docutils.parsers.rst.languages.en
import rich_rst._vendor.docutils.parsers.rst.roles
import rich_rst._vendor.docutils.statemachine
import rich_rst._vendor.docutils.transforms.references
import rich_rst._vendor.docutils.utils  # noqa: F401

# Imports from the rich package for the printing
from rich_rst._nodes import (
    _colSpan,
    _rowSpan,
    availability,
    centered_block,
    glossary_block,
    hlist_block,
    impl_detail,
    literalinclude_stub,
    py_desc,
    seealso,
    soft_deprecated,
    toctree_stub,
    versionmodified,
)
from rich_rst._vendor import docutils
from rich_rst._vendor.docutils.parsers.rst.roles import normalize_options

# ── Docutils directive classes for Sphinx-specific directives ─────────────────

class _VersionDirective(docutils.parsers.rst.Directive):
    """Handles ``.. versionadded::``, ``.. versionchanged::``, and ``.. deprecated::``.

    Matches Sphinx's signature: the version is the first argument and an
    optional explanation is the second. ``final_argument_whitespace`` lets
    the explanation span the indented line(s) immediately following the
    directive (no blank line required), per the Python devguide form
    ``.. versionchanged:: 2.0\\n   Added the *spam* parameter.``.
    """

    required_arguments = 1
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {}  # type: ignore[assignment,var-annotated]
    has_content = True

    def run(self) -> List[docutils.nodes.Node]:
        node = versionmodified(type=self.name, version=self.arguments[0])
        if len(self.arguments) > 1:
            explanation = self.arguments[1]
            inline_nodes, messages = self.state.inline_text(explanation, self.lineno)
            node += docutils.nodes.paragraph(explanation, '', *inline_nodes)
            node += messages
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class _SeeAlsoDirective(docutils.parsers.rst.Directive):
    """Handles ``.. seealso::``."""

    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {}  # type: ignore[assignment,var-annotated]
    has_content = True

    def run(self) -> List[docutils.nodes.Node]:
        node = seealso()
        if self.arguments:
            node += docutils.nodes.paragraph(self.arguments[0], self.arguments[0])
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def _parse_line_numbers(spec: str) -> set:
    """Parse ``1,3-5`` into ``{1, 3, 4, 5}``; malformed parts are ignored."""
    numbers: set = set()
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        try:
            if '-' in part:
                start_s, end_s = part.split('-', 1)
                start, end = int(start_s), int(end_s)
                if start <= end:
                    numbers.update(range(start, end + 1))
            else:
                numbers.add(int(part))
        except ValueError:
            continue
    return numbers


class _CodeBlockDirective(docutils.parsers.rst.Directive):
    """Handles ``.. code-block::``, ``.. sourcecode::``, ``.. code::``."""

    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = False
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'linenos': docutils.parsers.rst.directives.flag,
        'emphasize-lines': docutils.parsers.rst.directives.unchanged,
        'caption': docutils.parsers.rst.directives.unchanged,
        'name': docutils.parsers.rst.directives.unchanged,
        'dedent': docutils.parsers.rst.directives.unchanged,
        'force': docutils.parsers.rst.directives.flag,
        'class': docutils.parsers.rst.directives.unchanged,
        'number-lines': docutils.parsers.rst.directives.nonnegative_int,
        'lineno-start': docutils.parsers.rst.directives.nonnegative_int,
    }

    def run(self) -> List[docutils.nodes.Node]:
        language = self.arguments[0] if self.arguments else None
        code = '\n'.join(self.content)
        # Support `:dedent:` option: either an integer number of spaces
        # to remove from each line, or empty/value-less to auto-dedent.
        dedent_opt = self.options.get('dedent')
        if dedent_opt is not None:
            if dedent_opt == '' or dedent_opt is True:
                code = textwrap.dedent(code)
            else:
                try:
                    n = int(dedent_opt)
                except (TypeError, ValueError):
                    code = textwrap.dedent(code)
                else:
                    new_lines = []
                    for line in code.splitlines():
                        # Remove up to n leading spaces from each line.
                        new_lines.append(re.sub(rf'^ {{0,{n}}}', '', line))
                    code = '\n'.join(new_lines)
        node = docutils.nodes.literal_block(code, code)
        if language:
            node['classes'] = ['code', language]
        else:
            node['classes'] = ['code']
        # Preserve directive options that are relevant to rendering
        # (e.g. :caption: and :name:) so the visitor can include them
        # in panel titles or elsewhere.
        caption_opt = self.options.get('caption')
        if caption_opt:
            node['caption'] = caption_opt
        name_opt = self.options.get('name')
        if name_opt:
            node['name'] = name_opt
        # Line number options: boolean `:linenos:` and numeric start
        linenos = 'linenos' in self.options
        if linenos:
            node['linenos'] = True
        # Support both Sphinx-style `:lineno-start:` and docutils `:number-lines:`
        if 'lineno-start' in self.options:
            try:
                node['start_line'] = int(self.options.get('lineno-start'))
            except (TypeError, ValueError):
                pass
        elif 'number-lines' in self.options:
            try:
                node['start_line'] = int(self.options.get('number-lines'))
            except (TypeError, ValueError):
                pass
        # Parse emphasize-lines option into a set of integers for Syntax.highlight_lines
        highlight_lines = _parse_line_numbers(self.options.get('emphasize-lines') or '')
        if highlight_lines:
            node['highlight_lines'] = highlight_lines
        return [node]


class _MathDirective(docutils.parsers.rst.Directive):
    """Handles ``.. math::`` with Sphinx-compatible option parsing."""

    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'class': docutils.parsers.rst.directives.class_option,
        'name': docutils.parsers.rst.directives.unchanged,
        # Sphinx-specific options. These are accepted and preserved as node
        # attributes but intentionally no-op in terminal rendering.
        'nowrap': docutils.parsers.rst.directives.flag,
        'label': docutils.parsers.rst.directives.unchanged,
    }

    def run(self) -> List[docutils.nodes.Node]:
        blocks: List[str] = []
        if self.arguments:
            argument = self.arguments[0].strip()
            if argument:
                blocks.append(argument)
        if self.content:
            blocks.extend(block for block in '\n'.join(self.content).split('\n\n') if block)

        nodes: List[docutils.nodes.Node] = []
        for block in blocks:
            node = docutils.nodes.math_block(self.block_text, block)
            node['classes'] += self.options.get('class', [])
            if 'nowrap' in self.options:
                node['nowrap'] = True
            if 'label' in self.options:
                node['label'] = self.options['label']
            source, line = self.state_machine.get_source_and_line(self.lineno)
            node.source = source
            node.line = line
            self.add_name(node)
            nodes.append(node)
        return nodes


class _HighlightDirective(docutils.parsers.rst.Directive):
    """Handles ``.. highlight::``."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = False
    option_spec = {  # type: ignore[assignment]
        'linenothreshold': docutils.parsers.rst.directives.nonnegative_int,
        'force': docutils.parsers.rst.directives.flag,
        'class': docutils.parsers.rst.directives.class_option,
    }

    def run(self) -> List[docutils.nodes.Node]:
        return []


class _CustomBlockQuote(docutils.parsers.rst.Directive):
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'class': docutils.parsers.rst.directives.class_option,
    }
    classes: List[str] = []

    def run(self) -> List[docutils.nodes.Node]:
        self.assert_has_content()
        elements = self.state.block_quote(self.content, self.content_offset)
        for element in elements:
            if isinstance(element, docutils.nodes.block_quote):
                for cls in self.classes + self.options.get('class', []):
                    if cls not in element['classes']:
                        element['classes'].append(cls)
        return elements


class _Epigraph(_CustomBlockQuote):
    classes = ['epigraph']


class _Highlights(_CustomBlockQuote):
    classes = ['highlights']


class _PullQuote(_CustomBlockQuote):
    classes = ['pull-quote']



class _SilentDirective(docutils.parsers.rst.Directive):
    """No-op directive for index, tabularcolumns, etc."""

    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        return []


class _CurrentModuleDirective(docutils.parsers.rst.Directive):
    """No-op directive for currentmodule, py:currentmodule."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = False
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        return []


class _TodoDirective(docutils.parsers.rst.Directive):
    """Handles ``.. todo::`` (sphinx.ext.todo) as an admonition titled "Todo"."""

    required_arguments = 0
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'class': docutils.parsers.rst.directives.class_option,
        'name': docutils.parsers.rst.directives.unchanged,
    }

    def run(self) -> List[docutils.nodes.Node]:
        node = docutils.nodes.admonition(classes=['admonition-todo', *self.options.get('class', [])])
        node += docutils.nodes.title('', 'Todo')
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def _evaluate_only(expression: str, tags: Any) -> bool:
    """Evaluate a Sphinx ``only`` expression (``html and not latex``) against *tags*.

    Only names, ``and``, ``or``, ``not`` and parentheses are allowed; anything
    else raises :class:`ValueError`.
    """
    import ast

    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError:
        raise ValueError(f"invalid only expression: {expression!r}") from None

    def evaluate(node: ast.AST) -> bool:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Name):
            return node.id in tags
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return not evaluate(node.operand)
        if isinstance(node, ast.BoolOp):
            values = [evaluate(value) for value in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        raise ValueError(f"invalid only expression: {expression!r}")

    return evaluate(tree)


class _OnlyDirective(docutils.parsers.rst.Directive):
    """Handles ``.. only::``.

    Without tags (the ``tags`` option of :class:`~rich_rst.RestructuredText`)
    the content is always rendered.  With tags, the expression decides.
    """

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        tags = getattr(self.state.document.settings, "rich_rst_only_tags", None)
        if tags is not None:
            try:
                included = _evaluate_only(self.arguments[0], tags)
            except ValueError as error:
                message = self.state.document.reporter.warning(
                    f"{error}; the content is shown", line=self.lineno
                )
                return [message, *self._parse_content()]
            if not included:
                return []
        return self._parse_content()

    def _parse_content(self) -> List[docutils.nodes.Node]:
        container = docutils.nodes.container()
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, container)
        return container.children


class _CenteredDirective(docutils.parsers.rst.Directive):
    """Handles ``.. centered::``."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = False
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        return [centered_block(text=self.arguments[0])]


class _HlistDirective(docutils.parsers.rst.Directive):
    """Handles ``.. hlist::`` — renders as a multi-column table."""

    required_arguments = 0
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'columns': docutils.parsers.rst.directives.nonnegative_int,
    }

    def run(self) -> List[docutils.nodes.Node]:
        columns = self.options.get('columns', 2) or 2
        node = hlist_block(columns=columns)
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def _parse_toctree_numbered(argument: Optional[str]) -> int:
    if argument is None:
        return 0
    value = argument.strip()
    if not value:
        return 0
    return docutils.parsers.rst.directives.nonnegative_int(value)


class _ToctreeDirective(docutils.parsers.rst.Directive):
    """Handles ``.. toctree::``."""

    required_arguments = 0
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'maxdepth': docutils.parsers.rst.directives.nonnegative_int,
        'caption': docutils.parsers.rst.directives.unchanged,
        'name': docutils.parsers.rst.directives.unchanged,
        'titlesonly': docutils.parsers.rst.directives.flag,
        'glob': docutils.parsers.rst.directives.flag,
        'hidden': docutils.parsers.rst.directives.flag,
        'includehidden': docutils.parsers.rst.directives.flag,
        'reversed': docutils.parsers.rst.directives.flag,
        'numbered': _parse_toctree_numbered,
    }

    def run(self) -> List[docutils.nodes.Node]:
        if 'hidden' in self.options:
            # A hidden toctree only builds the navigation tree; nothing shows.
            return []
        caption = self.options.get('caption', 'Contents')
        maxdepth = self.options.get('maxdepth', 0)
        entries = [
            line.strip() for line in self.content
            if line.strip() and not line.strip().startswith(':')
        ]
        reversed_entries = 'reversed' in self.options
        numbered_enabled = 'numbered' in self.options
        numbered_depth = self.options.get('numbered', 0)
        node = toctree_stub()
        node['caption'] = caption
        node['entries'] = entries
        node['maxdepth'] = maxdepth
        node['reversed'] = reversed_entries
        node['numbered_enabled'] = numbered_enabled
        node['numbered'] = numbered_depth
        return [node]


def _file_access_enabled(directive: docutils.parsers.rst.Directive) -> bool:
    """Return whether the document allows directives to read external files."""
    return bool(getattr(directive.state.document.settings, 'file_insertion_enabled', False))


def _source_dir(source_file: Optional[str]) -> str:
    if source_file and source_file not in ('<string>', '<stdin>', '<rst-document>'):
        return os.path.dirname(os.path.abspath(source_file))
    return os.getcwd()


def _resolve_confined_path(directive: docutils.parsers.rst.Directive, rel_path: str) -> Optional[str]:
    """Resolve *rel_path* against the directory of the file the directive is in.

    Returns ``None`` when the resolved path (after following symlinks) falls
    outside the *root* document's directory.  Using the root rather than the
    current file lets a nested include refer to ``../sibling.rst`` while still
    keeping every read inside the document tree.  In-memory markup resolves
    against the current working directory.
    """
    current_dir = _source_dir(directive.state_machine.get_source(directive.lineno))
    root_source = directive.state.document.get('source') or getattr(
        directive.state.document.settings, '_source', None
    )
    root_dir = os.path.realpath(_source_dir(root_source))
    abs_path = os.path.realpath(os.path.join(current_dir, rel_path))

    try:
        common = os.path.commonpath([abs_path, root_dir])
    except ValueError:
        # commonpath raises ValueError on Windows when paths are on
        # different drives — treat that as a traversal attempt.
        return None
    if common != root_dir:
        return None
    return abs_path


def _select_lines(content: str, spec: str) -> str:
    """Apply a Sphinx ``:lines:`` spec such as ``1-5,8,10-``."""
    all_lines = content.splitlines(keepends=True)
    selected: List[str] = []
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            start_s, end_s = part.split('-', 1)
            start = int(start_s) if start_s.strip() else 1
            end = int(end_s) if end_s.strip() else len(all_lines)
            selected.extend(all_lines[start - 1:end])
        else:
            selected.append(all_lines[int(part) - 1])
    return ''.join(selected)


def _find_pyobject(content: str, dotted_name: str) -> Optional[Tuple[int, int]]:
    """Return the 1-based (first, last) lines of a class/function by dotted name."""
    import ast

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None
    body: List[ast.stmt] = tree.body
    found: Optional[ast.stmt] = None
    for name in dotted_name.split('.'):
        found = next(
            (
                node for node in body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name
            ),
            None,
        )
        if found is None:
            return None
        body = found.body
    assert found is not None
    first = min([found.lineno] + [d.lineno for d in getattr(found, 'decorator_list', [])])
    return first, getattr(found, 'end_lineno', None) or found.lineno


def _slice_between(content: str, options: Dict[str, Any]) -> Tuple[str, int]:
    """Apply start/end markers; return the text and its first line number (1-based)."""
    lines = content.splitlines(keepends=True)
    first = 0
    for option, inclusive in (('start-at', True), ('start-after', False)):
        marker = options.get(option)
        if marker:
            for index, line in enumerate(lines):
                if marker in line:
                    first = index if inclusive else index + 1
                    break
            else:
                raise ValueError(f"{option} text {marker!r} not found")
            break
    last = len(lines)
    for option, inclusive in (('end-at', True), ('end-before', False)):
        marker = options.get(option)
        if marker:
            for index in range(first, len(lines)):
                if marker in lines[index]:
                    last = index + 1 if inclusive else index
                    break
            else:
                raise ValueError(f"{option} text {marker!r} not found")
            break
    return ''.join(lines[first:last]), first + 1


def _dedent(content: str, amount: Optional[str]) -> str:
    if amount is None:
        return content
    lines = content.splitlines(keepends=True)
    if amount.strip() == '':
        import textwrap

        return textwrap.dedent(content)
    width = int(amount)
    return ''.join(line[width:] if line[:width].strip() == '' else line.lstrip() for line in lines)


def _file_access_warning(text: str) -> docutils.nodes.warning:
    stub = docutils.nodes.warning()
    stub += docutils.nodes.paragraph(text=text)
    return stub


class _LiteralIncludeDirective(docutils.parsers.rst.Directive):
    """Handles ``.. literalinclude::``.

    The file is only read when file access is enabled, and must resolve to a
    path inside the source document's directory.
    """

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = False
    option_spec = {  # type: ignore[assignment]
        'language': docutils.parsers.rst.directives.unchanged,
        'linenos': docutils.parsers.rst.directives.flag,
        'lines': docutils.parsers.rst.directives.unchanged,
        'start-after': docutils.parsers.rst.directives.unchanged,
        'end-before': docutils.parsers.rst.directives.unchanged,
        'encoding': docutils.parsers.rst.directives.unchanged,
        'dedent': docutils.parsers.rst.directives.unchanged,
        'tab-width': docutils.parsers.rst.directives.nonnegative_int,
        'caption': docutils.parsers.rst.directives.unchanged,
        'name': docutils.parsers.rst.directives.unchanged,
        'start-at': docutils.parsers.rst.directives.unchanged,
        'end-at': docutils.parsers.rst.directives.unchanged,
        'prepend': docutils.parsers.rst.directives.unchanged,
        'append': docutils.parsers.rst.directives.unchanged,
        'force': docutils.parsers.rst.directives.flag,
        'diff': docutils.parsers.rst.directives.unchanged,
        'pyobject': docutils.parsers.rst.directives.unchanged,
        'emphasize-lines': docutils.parsers.rst.directives.unchanged,
        'lineno-start': docutils.parsers.rst.directives.nonnegative_int,
        'lineno-match': docutils.parsers.rst.directives.flag,
        'class': docutils.parsers.rst.directives.unchanged,
    }

    def run(self) -> List[docutils.nodes.Node]:
        node = literalinclude_stub()
        node['filename'] = self.arguments[0]

        # Without file access the visitor renders a placeholder panel.
        if not _file_access_enabled(self):
            return [node]

        # Attempt to resolve and read the referenced file so the visitor can
        # render real content instead of a mere placeholder.
        rel_path = self.arguments[0]
        abs_path = _resolve_confined_path(self, rel_path)
        if abs_path is None:
            return [_file_access_warning(
                f"Rejected literalinclude path outside source directory: {rel_path!r}"
            )]

        language = self.options.get('language', '')
        encoding = self.options.get('encoding', 'utf-8')
        linenos = 'linenos' in self.options or 'lineno-start' in self.options

        try:
            with open(abs_path, encoding=encoding) as fh:
                content = fh.read()
            if 'tab-width' in self.options:
                content = content.expandtabs(self.options['tab-width'])

            first_line = 1
            if self.options.get('pyobject'):
                span = _find_pyobject(content, self.options['pyobject'])
                if span is None:
                    raise ValueError(f"Object named {self.options['pyobject']!r} not found")
                first_line = span[0]
                content = ''.join(content.splitlines(keepends=True)[span[0] - 1:span[1]])
            if self.options.get('lines'):
                spec = self.options['lines']
                content = _select_lines(content, spec)
                head = spec.split(',')[0].split('-')[0].strip()
                if head.isdigit():
                    first_line += int(head) - 1
            content, offset = _slice_between(content, self.options)
            first_line += offset - 1
            content = _dedent(content, self.options.get('dedent'))
            if self.options.get('prepend'):
                content = self.options['prepend'] + '\n' + content
            if self.options.get('append'):
                content = content.rstrip('\n') + '\n' + self.options['append']
            # The file's final newline is not a line of code.
            if content.endswith('\n'):
                content = content[:-1]

            node['content'] = content
            node['language'] = language
            node['linenos'] = linenos
            if 'lineno-start' in self.options:
                node['start_line'] = self.options['lineno-start']
            elif 'lineno-match' in self.options:
                node['start_line'] = first_line
                node['linenos'] = True
            if self.options.get('caption'):
                node['caption'] = self.options['caption']
            highlight = _parse_line_numbers(self.options.get('emphasize-lines', ''))
            if highlight:
                node['highlight_lines'] = highlight
        except OSError:
            # File not found or unreadable — fall back to placeholder rendering.
            pass
        except (ValueError, IndexError, UnicodeDecodeError) as exc:
            # The file was read but an option did not apply (marker or object
            # not found, bad line range...): say so rather than show a stub.
            return [_file_access_warning(f"Could not include {rel_path!r}: {exc}")]

        return [node]


def _external_source_blocked(directive: docutils.parsers.rst.Directive) -> Optional[docutils.nodes.warning]:
    """Apply the include confinement rules to ``:file:`` and ``:url:`` options.

    docutils' own ``raw`` and ``csv-table`` read any path the process can
    open, and fetch ``:url:`` over the network.  With ``allow_file_access``
    they now follow the same rule as ``include``: files must be inside the
    document's directory, and URLs are never fetched.
    """
    if 'url' in directive.options:
        return _file_access_warning(
            f"Fetching URLs is not supported; not reading {directive.options['url']!r}"
        )
    if 'file' in directive.options and _file_access_enabled(directive):
        if _resolve_confined_path(directive, directive.options['file']) is None:
            return _file_access_warning(
                f"Rejected {directive.name} path outside source directory: {directive.options['file']!r}"
            )
    return None


class _ConfinedRawDirective(docutils.parsers.rst.directives.misc.Raw):
    """``.. raw::`` with ``:file:`` confined to the document tree and no ``:url:``."""

    def run(self) -> List[docutils.nodes.Node]:
        blocked = _external_source_blocked(self)
        return [blocked] if blocked is not None else super().run()


class _ConfinedCSVTableDirective(docutils.parsers.rst.directives.tables.CSVTable):
    """``.. csv-table::`` with ``:file:`` confined to the document tree and no ``:url:``."""

    def run(self) -> List[docutils.nodes.Node]:
        blocked = _external_source_blocked(self)
        return [blocked] if blocked is not None else super().run()


class _ProductionListDirective(docutils.parsers.rst.Directive):
    """Handles ``.. productionlist::``."""

    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        if self.content:
            code = '\n'.join(self.content)
        elif self.arguments:
            code = self.arguments[0]
        else:
            code = ''
        node = docutils.nodes.literal_block(code, code)
        node['classes'] = ['code', 'productionlist']
        return [node]


class _IncludeDirective(docutils.parsers.rst.directives.misc.Include):
    """Handles ``.. include::`` with file-access checks.

    Paths are resolved relative to the including file, and paths outside the
    root document's directory (including via symlinks) are rejected.  If file
    access is disabled the directive emits a warning admonition instead of
    reading anything.  Everything else (section titles in the included file,
    ``:literal:``, ``:code:``, ``:start-after:``, recursion protection) is
    docutils' own ``include``.
    """

    def run(self) -> List[docutils.nodes.Node]:
        rel_path = self.arguments[0]
        if not _file_access_enabled(self):
            return [_file_access_warning(
                f"File access is disabled; not including {rel_path!r} (see allow_file_access)"
            )]
        if rel_path.startswith('<') and rel_path.endswith('>'):
            # docutils' standard include files (``<isonum.txt>``) are not vendored.
            return [_file_access_warning(f"Standard include files are not available: {rel_path!r}")]

        abs_path = _resolve_confined_path(self, rel_path)
        if abs_path is None:
            return [_file_access_warning(
                f"Rejected include path outside source directory: {rel_path!r}"
            )]
        encoding = self.options.get('encoding', self.state.document.settings.input_encoding or 'utf-8')
        try:
            with open(abs_path, encoding=encoding) as fh:
                fh.read(1)
        except (OSError, UnicodeDecodeError, LookupError):
            return [_file_access_warning(f"Could not include file: {rel_path!r}")]
        return super().run()


class _GlossaryDirective(docutils.parsers.rst.Directive):
    """Handles ``.. glossary::``."""

    required_arguments = 0
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'sorted': docutils.parsers.rst.directives.flag,
    }

    def run(self) -> List[docutils.nodes.Node]:
        container = glossary_block()
        if self.content:
            container += self._parse_entries()
        if 'sorted' in self.options:
            for child in container.children:
                if isinstance(child, docutils.nodes.definition_list):
                    child.children.sort(
                        key=lambda item: item.children[0].astext().strip().casefold()
                        if item.children
                        else ""
                    )
        return [container]


    def _parse_entries(self) -> docutils.nodes.definition_list:
        """Parse glossary content the way Sphinx does.

        Unindented lines are terms; consecutive term lines share the indented
        definition that follows them.  Plain docutils parsing would read a
        multi-term entry as a paragraph followed by a block quote.
        """
        from rich_rst._vendor.docutils.statemachine import StringList

        definition_list = docutils.nodes.definition_list()
        entries: List[Tuple[List[Tuple[str, int]], List[int]]] = []
        for index, line in enumerate(self.content):
            if not line.strip():
                if entries and entries[-1][1]:
                    entries[-1][1].append(index)
                continue
            if line[:1].isspace():
                if entries:
                    entries[-1][1].append(index)
                continue
            if not entries or entries[-1][1]:
                entries.append(([], []))
            entries[-1][0].append((line.strip(), self.content_offset + index + 1))

        for terms, definition_indexes in entries:
            item = docutils.nodes.definition_list_item()
            for term_text, lineno in terms:
                inline_nodes, messages = self.state.inline_text(term_text, lineno)
                item += docutils.nodes.term(term_text, '', *inline_nodes)
                item += messages
            definition = docutils.nodes.definition()
            if definition_indexes:
                lines = [self.content[i] for i in definition_indexes]
                indent = min(len(line) - len(line.lstrip()) for line in lines if line.strip())
                block = StringList(
                    [line[indent:] for line in lines],
                    items=[self.content.items[i] for i in definition_indexes],
                )
                self.state.nested_parse(block, self.content_offset + definition_indexes[0], definition)
            item += definition
            definition_list += item
        return definition_list


class _DeprecatedRemovedDirective(docutils.parsers.rst.Directive):
    """Handles ``.. deprecated-removed::``."""

    required_arguments = 2
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        version_str = f"{self.arguments[0]} (removed in {self.arguments[1]})"
        node = versionmodified(type='deprecated-removed', version=version_str)
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class _AvailabilityDirective(docutils.parsers.rst.Directive):
    """Handles ``.. availability::``.\n\n    The version is the first required argument. An optional explanation can\n    follow on the next indented line(s).
    """

    required_arguments = 1
    optional_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        node = availability(version=self.arguments[0])
        if len(self.arguments) > 1:
            explanation = self.arguments[1]
            inline_nodes, messages = self.state.inline_text(explanation, self.lineno)
            node += docutils.nodes.paragraph(explanation, '', *inline_nodes)
            node += messages
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class _SoftDeprecatedDirective(docutils.parsers.rst.Directive):
    """Handles ``.. soft-deprecated::``.\n\n    The version is the first required argument. An optional explanation can\n    follow on the next indented line(s).
    """

    required_arguments = 1
    optional_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        node = soft_deprecated(version=self.arguments[0])
        if len(self.arguments) > 1:
            explanation = self.arguments[1]
            inline_nodes, messages = self.state.inline_text(explanation, self.lineno)
            node += docutils.nodes.paragraph(explanation, '', *inline_nodes)
            node += messages
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class _ImplDetailDirective(docutils.parsers.rst.Directive):
    """Handles ``.. impl-detail::``."""

    required_arguments = 0
    optional_arguments = 0
    final_argument_whitespace = False
    has_content = True
    option_spec = {}  # type: ignore[assignment,var-annotated]

    def run(self) -> List[docutils.nodes.Node]:
        node = impl_detail()
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class _PyObjectDirective(docutils.parsers.rst.Directive):
    """Handles Python/C/C++/JS domain object-description directives."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'no-index': docutils.parsers.rst.directives.flag,
        'noindex': docutils.parsers.rst.directives.flag,
        'module': docutils.parsers.rst.directives.unchanged,
        'annotation': docutils.parsers.rst.directives.unchanged,
        'type': docutils.parsers.rst.directives.unchanged,
        'value': docutils.parsers.rst.directives.unchanged,
        'async': docutils.parsers.rst.directives.flag,
        'classmethod': docutils.parsers.rst.directives.flag,
        'staticmethod': docutils.parsers.rst.directives.flag,
        'abstract': docutils.parsers.rst.directives.flag,
        'final': docutils.parsers.rst.directives.flag,
        'canonical': docutils.parsers.rst.directives.unchanged,
        'platform': docutils.parsers.rst.directives.unchanged,
        'synopsis': docutils.parsers.rst.directives.unchanged,
        'deprecated': docutils.parsers.rst.directives.flag,
    }

    def run(self) -> List[docutils.nodes.Node]:
        if ':' in self.name:
            domain, _, objtype = self.name.partition(':')
        else:
            domain = "py"
            objtype = self.name
        node = py_desc(domain=domain, objtype=objtype, sig=self.arguments[0])
        if self.options:
            node['options'] = dict(self.options)
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class _AutodocDirective(docutils.parsers.rst.Directive):
    """Handles autodoc directives (automodule, autoclass, etc.)."""

    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    has_content = True
    option_spec = {  # type: ignore[assignment]
        'members': docutils.parsers.rst.directives.unchanged,
        'undoc-members': docutils.parsers.rst.directives.flag,
        'show-inheritance': docutils.parsers.rst.directives.flag,
        'member-order': docutils.parsers.rst.directives.unchanged,
        'exclude-members': docutils.parsers.rst.directives.unchanged,
        'private-members': docutils.parsers.rst.directives.unchanged,
        'special-members': docutils.parsers.rst.directives.unchanged,
        'inherited-members': docutils.parsers.rst.directives.unchanged,
        'no-index': docutils.parsers.rst.directives.flag,
        'noindex': docutils.parsers.rst.directives.flag,
        'synopsis': docutils.parsers.rst.directives.unchanged,
        'platform': docutils.parsers.rst.directives.unchanged,
        'deprecated': docutils.parsers.rst.directives.flag,
        'ignore-module-all': docutils.parsers.rst.directives.flag,
    }

    def run(self) -> List[docutils.nodes.Node]:
        return []


class _ParsedLiteralDirective(docutils.parsers.rst.Directive):
    option_spec = {  # type: ignore[assignment]
        'class': docutils.parsers.rst.directives.class_option,
        'name': docutils.parsers.rst.directives.unchanged,
    }
    has_content = True

    def run(self):
        options = normalize_options(self.options)
        self.assert_has_content()
        text = '\n'.join(self.content)
        text_nodes, messages = self.state.inline_text(text, self.lineno)
        node = docutils.nodes.literal_block(text, '', *text_nodes, **options)
        node.setdefault('classes', []).append('parsed-literal')
        node.line = self.content_offset + 1
        self.add_name(node)
        return [node, *messages]


# ── flat-table directive ───────────────────────────────────────────────────────
# The flat-table directive is described in the Linux kernel Sphinx documentation
# guide (https://www.kernel.org/doc/html/latest/doc-guide/sphinx.html).
# This is an independent implementation.


def _flat_table_cspan(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: Optional[Dict[str, Any]] = None,
    content: Optional[List[str]] = None,
) -> Tuple[List[docutils.nodes.Node], List[docutils.nodes.system_message]]:
    """Role handler for ``:cspan:`` — extra columns a cell spans."""
    try:
        n = int(text)
        if n < 0:
            raise ValueError
    except ValueError:
        msg = inliner.reporter.error(
            f":cspan: requires a non-negative integer, got {text!r}",
            line=lineno,
        )
        return [inliner.problematic(rawtext, rawtext, msg)], [msg]
    return [_colSpan(span=n)], []


def _flat_table_rspan(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: Optional[Dict[str, Any]] = None,
    content: Optional[List[str]] = None,
) -> Tuple[List[docutils.nodes.Node], List[docutils.nodes.system_message]]:
    """Role handler for ``:rspan:`` — extra rows a cell spans."""
    try:
        n = int(text)
        if n < 0:
            raise ValueError
    except ValueError:
        msg = inliner.reporter.error(
            f":rspan: requires a non-negative integer, got {text!r}",
            line=lineno,
        )
        return [inliner.problematic(rawtext, rawtext, msg)], [msg]
    return [_rowSpan(span=n)], []


class _FlatTableDirective(docutils.parsers.rst.directives.tables.Table):
    """Implementation of the ``flat-table`` directive.

    A flat-table is written as a two-level bullet list.  The outer items are
    rows; the inner items are cells.  Cells may carry ``:rspan:`` and
    ``:cspan:`` roles to span rows or columns.  Missing cells on the right
    side of a row are auto-extended (or filled with empty cells when
    ``:fill-cells:`` is given).
    """

    option_spec = {
        'name': docutils.parsers.rst.directives.unchanged,
        'class': docutils.parsers.rst.directives.class_option,
        'header-rows': docutils.parsers.rst.directives.nonnegative_int,
        'stub-columns': docutils.parsers.rst.directives.nonnegative_int,
        'widths': docutils.parsers.rst.directives.positive_int_list,
        'fill-cells': docutils.parsers.rst.directives.flag,
    }

    def run(self) -> List[docutils.nodes.Node]:
        if not self.content:
            error = self.state_machine.reporter.error(
                f'The "{self.name}" directive is empty; content required.',
                docutils.nodes.literal_block(self.block_text, self.block_text),
                line=self.lineno,
            )
            return [error]

        title, messages = self.make_title()
        node = docutils.nodes.Element()
        self.state.nested_parse(self.content, self.content_offset, node)

        builder = _FlatTableBuilder(self)
        builder.parse_flat_table_node(node)
        table_node = builder.build_table_node()
        if title:
            table_node.insert(0, title)
        return [table_node, *messages]


class _FlatTableBuilder:
    """Converts a two-level bullet list into a docutils ``table`` node."""

    def __init__(self, directive: _FlatTableDirective) -> None:
        self.directive = directive
        self.rows: List[List[Any]] = []
        self.max_cols = 0

    def build_table_node(self) -> docutils.nodes.table:
        col_widths = self.directive.get_column_widths(self.max_cols)
        if isinstance(col_widths, tuple):
            col_widths = col_widths[1]

        stub_columns = self.directive.options.get('stub-columns', 0)
        header_rows = self.directive.options.get('header-rows', 0)

        table = docutils.nodes.table()
        tgroup = docutils.nodes.tgroup(cols=len(col_widths))
        table += tgroup

        remaining_stubs = stub_columns
        for colwidth in col_widths:
            colspec = docutils.nodes.colspec(colwidth=colwidth)
            if remaining_stubs:
                colspec.attributes['stub'] = 1
                remaining_stubs -= 1
            tgroup += colspec

        if header_rows:
            thead = docutils.nodes.thead()
            tgroup += thead
            for row in self.rows[:header_rows]:
                thead += self._build_row_node(row)

        tbody = docutils.nodes.tbody()
        tgroup += tbody
        for row in self.rows[header_rows:]:
            tbody += self._build_row_node(row)

        return table

    def _build_row_node(self, row_data: List[Any]) -> docutils.nodes.row:
        row = docutils.nodes.row()
        for cell in row_data:
            if cell is None:
                continue
            cspan, rspan, cell_elements = cell
            attrs: Dict[str, Any] = {'classes': []}
            if rspan:
                attrs['morerows'] = rspan
            if cspan:
                attrs['morecols'] = cspan
            entry = docutils.nodes.entry(**attrs)
            entry.extend(cell_elements)
            row += entry
        return row

    def _raise_error(self, msg: str) -> None:
        error = self.directive.state_machine.reporter.error(
            msg,
            docutils.nodes.literal_block(
                self.directive.block_text, self.directive.block_text
            ),
            line=self.directive.lineno,
        )
        from rich_rst._vendor.docutils.utils import SystemMessagePropagation
        raise SystemMessagePropagation(error)

    def parse_flat_table_node(self, node: docutils.nodes.Element) -> None:
        if len(node) != 1 or not isinstance(node[0], docutils.nodes.bullet_list):
            self._raise_error(
                f'Error parsing content block for the "{self.directive.name}" directive: '
                'exactly one bullet list expected.'
            )

        for row_num, row_item in enumerate(node[0]):
            row = self._parse_row_item(row_item, row_num)
            self.rows.append(row)

        self._build_grid()

    def _build_grid(self) -> None:
        """Assign column positions to cells and insert None placeholders for spanned slots.

        Phase 1: walk rows in order, tracking which (row, col) positions are
        already claimed by a spanning cell via an occupancy set.  Each cell
        lands in the first unoccupied column in its row.

        Phase 2: rebuild self.rows as flat lists (None for occupied slots,
        tuple for real cells) and pad the right edge with auto-span or
        fill-cells as requested.
        """
        occupied: set = set()  # (row_idx, col_idx) positions pre-filled by a span
        positioned: List[List[Any]] = []

        for r, row in enumerate(self.rows):
            col = 0
            row_cells: List[Any] = []
            for cspan, rspan, content in row:
                while (r, col) in occupied:
                    col += 1
                row_cells.append((col, cspan, rspan, content))
                for dr in range(rspan + 1):
                    for dc in range(cspan + 1):
                        if dr > 0 or dc > 0:
                            occupied.add((r + dr, col + dc))
                col += cspan + 1
            positioned.append(row_cells)

        for row_cells in positioned:
            for col, cspan, _rspan, _content in row_cells:
                self.max_cols = max(self.max_cols, col + cspan + 1)

        fill_cells = 'fill-cells' in self.directive.options
        self.rows = []
        for row_cells in positioned:
            parsed_row: List[Any] = []
            col_cursor = 0
            for col, cspan, rspan, content in row_cells:
                while col_cursor < col:
                    parsed_row.append(None)
                    col_cursor += 1
                parsed_row.append((cspan, rspan, content))
                col_cursor += cspan + 1
            missing = self.max_cols - col_cursor
            if missing > 0:
                if not fill_cells:
                    if parsed_row and parsed_row[-1] is not None:
                        cspan, rspan, content = parsed_row[-1]
                        parsed_row[-1] = (cspan + missing, rspan, content)
                    else:
                        parsed_row.append((missing - 1, 0, []))
                else:
                    for _ in range(missing):
                        parsed_row.append((0, 0, [docutils.nodes.comment()]))
            self.rows.append(parsed_row)

    def _parse_row_item(self, row_item: docutils.nodes.list_item, row_num: int) -> List[Any]:
        row: List[Any] = []
        child_no = 0
        error = False
        cell_list: Optional[docutils.nodes.bullet_list] = None

        for child in row_item.children:
            if isinstance(child, (docutils.nodes.comment, docutils.nodes.system_message)):
                pass
            elif isinstance(child, docutils.nodes.target):
                pass
            elif isinstance(child, docutils.nodes.bullet_list):
                child_no += 1
                cell_list = child
            else:
                error = True
                break

        if child_no != 1 or error:
            self._raise_error(
                f'Error parsing content block for the "{self.directive.name}" directive: '
                f'two-level bullet list expected, but row {row_num + 1} does not '
                'contain a second-level bullet list.'
            )

        assert cell_list is not None
        for cell_item in cell_list.children:
            cspan, rspan, cell_elements = self._parse_cell_item(cell_item)
            row.append((cspan, rspan, cell_elements))
        return row

    def _parse_cell_item(
        self, cell_item: docutils.nodes.list_item
    ) -> Tuple[int, int, List[docutils.nodes.Node]]:
        cspan = rspan = 0
        if not len(cell_item):
            return cspan, rspan, []
        for elem in list(cell_item.findall(_colSpan)):
            cspan = elem.get('span')
            elem.parent.remove(elem)
        for elem in list(cell_item.findall(_rowSpan)):
            rspan = elem.get('span')
            elem.parent.remove(elem)
        return cspan, rspan, list(cell_item.children)


def _is_note_worthy_link(reference: docutils.nodes.reference, refuri: Optional[str] = None) -> bool:
    """True for an external link whose text does not already show its URL."""
    refuri = refuri or reference.get('refuri')
    if not refuri:
        return False
    if any(isinstance(child, docutils.nodes.image) for child in reference.findall()):
        return False
    text = reference.astext().strip()
    return refuri not in (text, 'mailto:' + text)


class _TargetNotesTransform(docutils.transforms.references.TargetNotes):
    """docutils' ``target-notes``, extended to links with an embedded URI.

    docutils only lists targets that a reference reaches by name, so
    ```text <https://...>`_`` (the most common way to write a link) never got
    a note.  Here every external link whose text is not its own URL gets one,
    numbered in document order.
    """

    def apply(self, **kwargs: Any) -> None:
        notes: Dict[str, Any] = {}
        nodelist: List[docutils.nodes.Node] = []
        # References to named targets were resolved to ``refuri`` by an
        # earlier transform, so one pass in document order numbers them all.
        for ref in list(self.document.findall(docutils.nodes.reference)):
            refuri = ref.get('refuri') or self._named_target_uri(ref.get('refname'))
            if refuri is None or not _is_note_worthy_link(ref, refuri):
                continue
            footnote = self.make_target_footnote(refuri, [ref], notes)
            if refuri not in notes:
                notes[refuri] = footnote
                nodelist.append(footnote)
        self.startnode.replace_self(nodelist)

    def _named_target_uri(self, refname: Optional[str]) -> Optional[str]:
        """The URI of the external target *refname* names (not resolved yet at this priority)."""
        if not refname:
            return None
        target = self.document.ids.get(str(self.document.nameids.get(refname) or ''))
        return target.get('refuri') if isinstance(target, docutils.nodes.target) else None


class _TargetNotesDirective(docutils.parsers.rst.Directive):
    """``.. target-notes::`` using :class:`_TargetNotesTransform`."""

    option_spec = {'class': docutils.parsers.rst.directives.class_option}  # type: ignore[assignment]

    def run(self) -> List[docutils.nodes.Node]:
        pending = docutils.nodes.pending(_TargetNotesTransform)  # type: ignore[arg-type]
        self.add_name(pending)
        pending.details.update(self.options)  # type: ignore[attr-defined]
        self.state_machine.document.note_pending(pending)
        return [pending]


def _register_core_directives() -> None:
    """Register the directives rich-rst always uses, whatever ``sphinx_compat`` is.

    ``include``, ``raw`` and ``csv-table`` carry the file-access guard, so they
    must replace docutils' versions in every render, not only in Sphinx mode.
    """
    register = docutils.parsers.rst.directives.register_directive
    register('parsed-literal', _ParsedLiteralDirective)
    register('include', _IncludeDirective)
    register('raw', _ConfinedRawDirective)
    register('csv-table', _ConfinedCSVTableDirective)
    register('target-notes', _TargetNotesDirective)


_sphinx_directives_registered = False
# This lock serialises one-time directive and role registration within a
# single Python process.  Each worker process in a multi-process build gets
# its own GIL, its own module state, and therefore its own lock — registration
# happens independently (and correctly) in every process.
_sphinx_registration_lock = threading.Lock()


def _sphinx_registration_guard(function: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        with _sphinx_registration_lock:
            return function(*args, **kwargs)

    return wrapper


def _register_sphinx_directives() -> None:
    """Register Sphinx-specific directives so they render properly instead of as errors."""
    global _sphinx_directives_registered

    with _sphinx_registration_lock:
        if _sphinx_directives_registered:
            return

        docutils.parsers.rst.directives.register_directive('versionadded', _VersionDirective)
        docutils.parsers.rst.directives.register_directive('versionchanged', _VersionDirective)
        docutils.parsers.rst.directives.register_directive('deprecated', _VersionDirective)
        docutils.parsers.rst.directives.register_directive('versionremoved', _VersionDirective)
        docutils.parsers.rst.directives.register_directive('seealso', _SeeAlsoDirective)

        # code-block
        for name in ('code-block', 'sourcecode', 'code'):
            docutils.parsers.rst.directives.register_directive(name, _CodeBlockDirective)
        # math (accept Sphinx options like :nowrap: and :label:)
        docutils.parsers.rst.directives.register_directive('math', _MathDirective)
        # highlight
        docutils.parsers.rst.directives.register_directive('highlight', _HighlightDirective)
        # block quotes
        docutils.parsers.rst.directives.register_directive('epigraph', _Epigraph)
        docutils.parsers.rst.directives.register_directive('highlights', _Highlights)
        docutils.parsers.rst.directives.register_directive('pull-quote', _PullQuote)
        # silent no-op
        for name in ('index', 'tabularcolumns', 'sectionauthor', 'moduleauthor', 'codeauthor', 'todolist'):
            docutils.parsers.rst.directives.register_directive(name, _SilentDirective)
        docutils.parsers.rst.directives.register_directive('todo', _TodoDirective)
        # ``ifconfig`` (sphinx.ext.ifconfig): the condition cannot be evaluated
        # here, so the content is shown, as with ``only``.
        docutils.parsers.rst.directives.register_directive('ifconfig', _OnlyDirective)
        # current module
        for name in ('currentmodule', 'py:currentmodule'):
            docutils.parsers.rst.directives.register_directive(name, _CurrentModuleDirective)
        # only
        docutils.parsers.rst.directives.register_directive('only', _OnlyDirective)
        # centered
        docutils.parsers.rst.directives.register_directive('centered', _CenteredDirective)
        # hlist
        docutils.parsers.rst.directives.register_directive('hlist', _HlistDirective)
        # toctree
        docutils.parsers.rst.directives.register_directive('toctree', _ToctreeDirective)
        # literalinclude
        docutils.parsers.rst.directives.register_directive('literalinclude', _LiteralIncludeDirective)
        # productionlist
        docutils.parsers.rst.directives.register_directive('productionlist', _ProductionListDirective)
        # glossary
        docutils.parsers.rst.directives.register_directive('glossary', _GlossaryDirective)
        # deprecated-removed
        docutils.parsers.rst.directives.register_directive('deprecated-removed', _DeprecatedRemovedDirective)
        # availability
        docutils.parsers.rst.directives.register_directive('availability', _AvailabilityDirective)
        # soft-deprecated
        docutils.parsers.rst.directives.register_directive('soft-deprecated', _SoftDeprecatedDirective)
        # impl-detail
        docutils.parsers.rst.directives.register_directive('impl-detail', _ImplDetailDirective)
        # ``include`` is registered for every render (see RestructuredText),
        # not only in Sphinx mode, so its path guard always applies.
        # ``class`` and ``role`` are core docutils directives and are left alone:
        # replacing them with no-ops broke ``.. role::`` custom roles.
        # Python domain object descriptions
        for name in (
            'py:function', 'py:class', 'py:method', 'py:attribute', 'py:data',
            'py:exception', 'py:module', 'py:property', 'py:decorator',
            'py:classmethod', 'py:staticmethod', 'py:variable', 'py:type',
            'py:typevar', 'py:typealias', 'py:envvar', 'py:option',
            'py:coroutinefunction',
            'py:coroutinemethod', 'py:decoratorfunction', 'py:abstractmethod',
            'py:opcode', 'py:describe',
            # C domain
            'c:function', 'c:type', 'c:struct', 'c:union', 'c:enum',
            'c:enumerator', 'c:member', 'c:var', 'c:macro',
            # C++ domain
            'cpp:function', 'cpp:class', 'cpp:type', 'cpp:member', 'cpp:var',
            'cpp:enum', 'cpp:enumerator', 'cpp:concept', 'cpp:alias',
            # JavaScript domain
            'js:function', 'js:class', 'js:method', 'js:attribute', 'js:data',
            'js:module',
            # Default-domain (unprefixed) forms Sphinx accepts.  ``class`` is
            # left out: it is a core docutils directive.
            'function', 'method', 'attribute', 'data', 'exception', 'module',
            'decorator', 'classmethod', 'staticmethod', 'describe', 'object',
            # Standard-domain objects
            'option', 'envvar', 'program',
        ):
            docutils.parsers.rst.directives.register_directive(name, _PyObjectDirective)
        # autodoc
        for name in (
            'automodule', 'autoclass', 'autofunction', 'automethod',
            'autoattribute', 'autoexception', 'autodata', 'autoproperty',
            'autodecorator', 'autoclassmethod', 'autostaticmethod',
        ):
            docutils.parsers.rst.directives.register_directive(name, _AutodocDirective)
        # flat-table (Linux kernel docs extension)
        docutils.parsers.rst.directives.register_directive('flat-table', _FlatTableDirective)
        # cspan / rspan roles used inside flat-table cells
        import rich_rst._vendor.docutils.parsers.rst.languages.en as _en
        import rich_rst._vendor.docutils.parsers.rst.roles as _roles
        _roles.register_canonical_role('cspan', _flat_table_cspan)
        _roles.register_canonical_role('rspan', _flat_table_rspan)
        if hasattr(_en, 'roles'):
            _en.roles['cspan'] = 'cspan'
            _en.roles['rspan'] = 'rspan'

        _sphinx_directives_registered = True

