"""Turn Python docstrings (reST, Google or NumPy style) into reST markup.

Google and NumPy docstrings group parameters, return values and so on under
section headers (``Args:`` or ``Parameters`` + ``----------``).  rich-rst
renders Sphinx-style field lists (``:param x:``) as API sections, so the
converter rewrites those sections into field lists and the remaining ones
(``Note:``, ``Examples``, ``See Also``, ...) into the matching directives.
Anything that is not a recognised section is passed through untouched.
"""

import inspect
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

#: Section header (lower-cased) -> kind of conversion.
_SECTIONS: Dict[str, str] = {
    'args': 'params',
    'arguments': 'params',
    'parameters': 'params',
    'params': 'params',
    'keyword args': 'params',
    'keyword arguments': 'params',
    'other parameters': 'params',
    'kwargs': 'params',
    'returns': 'returns',
    'return': 'returns',
    'yields': 'yields',
    'yield': 'yields',
    'raises': 'raises',
    'raise': 'raises',
    'exceptions': 'raises',
    'attributes': 'attributes',
    'example': 'rubric',
    'examples': 'rubric',
    'notes': 'rubric',
    'references': 'rubric',
    'methods': 'rubric',
    'warns': 'rubric',
    'receives': 'rubric',
    'note': 'note',
    'warning': 'warning',
    'warnings': 'warning',
    'tip': 'tip',
    'hint': 'hint',
    'important': 'important',
    'caution': 'caution',
    'danger': 'danger',
    'attention': 'attention',
    'see also': 'seealso',
    'todo': 'todo',
}

_FORMATS = ('auto', 'google', 'numpy', 'rst')

_GOOGLE_HEADER = re.compile(r'^(\s*)([A-Za-z][A-Za-z ]*?)\s*:\s*$')
_NUMPY_UNDERLINE = re.compile(r'^\s*-{3,}\s*$')
# ``name (type): description`` / ``name: description``
_GOOGLE_ITEM = re.compile(r'^(\*{0,2}[\w.]+)\s*(?:\((.*?)\))?\s*:(?:\s+(.*)|$)')
# A return "type" before the colon: words, dots, brackets and ``|``/``or``.
_TYPE_LIKE = re.compile(r'^[\w.]+(\s*(\||or|,)\s*[\w.]+)*$')


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip())


def _dedent(lines: List[str]) -> List[str]:
    widths = [_indent_of(line) for line in lines if line.strip()]
    cut = min(widths) if widths else 0
    return [line[cut:] if line.strip() else '' for line in lines]


def _strip_blank_edges(lines: List[str]) -> List[str]:
    start, end = 0, len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return lines[start:end]


def _escape_name(name: str) -> str:
    """Escape ``*args``/``**kwargs`` so they are not read as emphasis."""
    return name.replace('*', r'\*')


def _field(name: str, body: List[str]) -> List[str]:
    """A field-list entry whose body may span several lines."""
    body = _strip_blank_edges(body)
    if not body:
        return [f':{name}:']
    first, rest = body[0], body[1:]
    return [f':{name}: {first}'.rstrip()] + [('   ' + line) if line else '' for line in rest]


def _split_items(lines: List[str]) -> List[Tuple[str, List[str]]]:
    """Split a dedented section body into ``(header line, continuation lines)``."""
    items: List[Tuple[str, List[str]]] = []
    for line in lines:
        if line.strip() and _indent_of(line) == 0:
            items.append((line.strip(), []))
        elif items:
            items[-1][1].append(line)
    return [(head, _dedent(rest)) for head, rest in items]


def _looks_like_type(text: str) -> bool:
    bare = re.sub(r'\[.*\]', '', text).strip()
    return bool(bare) and len(text) <= 60 and bool(_TYPE_LIKE.match(bare))


# --- item parsers: return (names, type, description lines) ------------------


def _google_item(head: str, rest: List[str]) -> Tuple[List[str], str, List[str]]:
    match = _GOOGLE_ITEM.match(head)
    if not match:
        return [head], '', rest
    name, type_, desc = match.group(1), match.group(2) or '', match.group(3) or ''
    return [name], type_.strip(), ([desc] if desc else []) + rest


def _numpy_item(head: str, rest: List[str]) -> Tuple[List[str], str, List[str]]:
    name, sep, type_ = head.partition(' : ')
    if not sep and head.endswith(' :'):
        name, sep = head[:-2], ' :'
    if not sep and ':' in head and ' ' not in head.split(':', 1)[0]:
        name, _, type_ = head.partition(':')
    names = [n.strip() for n in name.split(',') if n.strip()]
    return names or [head], type_.strip(), rest


# --- section converters --------------------------------------------------------


def _convert_params(items: List[Tuple[str, List[str]]], numpy: bool) -> List[str]:
    out: List[str] = []
    for head, rest in items:
        names, type_, desc = (_numpy_item if numpy else _google_item)(head, rest)
        for name in names:
            escaped = _escape_name(name)
            out += _field(f'param {escaped}', desc)
            if type_:
                out.append(f':type {escaped}: {type_}')
    return out


def _convert_attributes(items: List[Tuple[str, List[str]]], numpy: bool) -> List[str]:
    out: List[str] = []
    for head, rest in items:
        names, type_, desc = (_numpy_item if numpy else _google_item)(head, rest)
        for name in names:
            escaped = _escape_name(name)
            out += _field(f'ivar {escaped}', desc)
            if type_:
                out.append(f':vartype {escaped}: {type_}')
    return out


def _convert_returns(
    body: List[str], items: List[Tuple[str, List[str]]], numpy: bool, field: str, type_field: str
) -> List[str]:
    if numpy:
        parsed = []
        for head, rest in items:
            if ' : ' in head or head.endswith(' :'):
                names, type_, desc = _numpy_item(head, rest)
                parsed.append((', '.join(names), type_, desc))
            else:
                parsed.append(('', head, rest))
        if len(parsed) == 1:
            name, type_, desc = parsed[0]
            if name:
                desc = [f'**{name}**' + (f' -- {desc[0]}' if desc else ''), *desc[1:]]
            out = _field(field, desc) if desc else []
            if type_:
                out.append(f':{type_field}: {type_}')
            return out
        # Several values: list them in one description.
        lines = []
        for name, type_, desc in parsed:
            label = (
                f'**{name}** ({type_})' if name and type_ else (f'**{name}**' if name else type_)
            )
            text = ' '.join(line.strip() for line in desc if line.strip())
            lines.append(f'{label} -- {text}' if text else label)
        return _field(field, ['; '.join(lines)])

    body = _strip_blank_edges(body)
    if not body:
        return []
    first = body[0]
    before, sep, after = first.partition(':')
    if sep and _looks_like_type(before.strip()):
        desc = ([after.strip()] if after.strip() else []) + body[1:]
        out = _field(field, desc) if desc else []
        return [*out, f':{type_field}: {before.strip()}']
    return _field(field, body)


def _convert_raises(items: List[Tuple[str, List[str]]], numpy: bool) -> List[str]:
    out: List[str] = []
    for head, rest in items:
        if numpy:
            name, sep, desc = head.partition(' : ')
            if not sep:
                name, _, desc = head.partition(':')
            desc_lines = ([desc.strip()] if desc.strip() else []) + rest
        else:
            name, _, desc = head.partition(':')
            desc_lines = ([desc.strip()] if desc.strip() else []) + rest
        for exc in [n.strip() for n in name.split(',') if n.strip()] or [name.strip()]:
            out += _field(f'raises {exc}', desc_lines)
    return out


def _convert_seealso(body: List[str], items: List[Tuple[str, List[str]]], numpy: bool) -> List[str]:
    if numpy:
        lines = []
        for head, rest in items:
            target, sep, desc = head.partition(':')
            names = [n.strip() for n in target.split(',') if n.strip()]
            refs = ', '.join(f':obj:`{n}`' for n in names) or head
            text = ' '.join([desc.strip()] + [r.strip() for r in rest if r.strip()]).strip()
            lines.append(f'- {refs}' + (f' -- {text}' if sep and text else ''))
        body = lines
    return ['.. seealso::', ''] + [('   ' + line) if line else '' for line in body]


def _convert_section(kind: str, title: str, body: List[str], numpy: bool) -> List[str]:
    body = _strip_blank_edges(_dedent(body))
    items = _split_items(body)
    if kind == 'params':
        lines = _convert_params(items, numpy)
    elif kind == 'attributes':
        lines = _convert_attributes(items, numpy)
    elif kind == 'returns':
        lines = _convert_returns(body, items, numpy, 'returns', 'rtype')
    elif kind == 'yields':
        lines = _convert_returns(body, items, numpy, 'yields', 'ytype')
    elif kind == 'raises':
        lines = _convert_raises(items, numpy)
    elif kind == 'seealso':
        lines = _convert_seealso(body, items, numpy)
    elif kind == 'rubric':
        lines = [f'.. rubric:: {title}', '', *body]
    else:  # an admonition directive
        lines = [f'.. {kind}::', ''] + [('   ' + line) if line else '' for line in body]
    return lines


def _section_header(lines: List[str], index: int, fmt: str) -> Optional[Tuple[str, str, bool, int]]:
    """If a section starts at ``lines[index]`` return ``(kind, title, numpy, body_start)``."""
    line = lines[index]
    stripped = line.strip()
    if not stripped:
        return None
    if (
        fmt in ('auto', 'numpy')
        and index + 1 < len(lines)
        and _NUMPY_UNDERLINE.match(lines[index + 1])
    ):
        underline = lines[index + 1].strip()
        kind = _SECTIONS.get(stripped.lower())
        if (
            kind
            and len(underline) >= len(stripped) - 1
            and _indent_of(lines[index + 1]) == _indent_of(line)
        ):
            return kind, stripped, True, index + 2
    if fmt in ('auto', 'google'):
        match = _GOOGLE_HEADER.match(line)
        if match and match.group(2).lower() in _SECTIONS:
            # The body must be indented below the header.
            header_indent = len(match.group(1))
            for following in lines[index + 1 :]:
                if following.strip():
                    if _indent_of(following) > header_indent:
                        return (
                            _SECTIONS[match.group(2).lower()],
                            match.group(2).strip(),
                            False,
                            index + 1,
                        )
                    break
    return None


def convert_docstring(text: str, docstring_format: str = 'auto') -> str:
    """Rewrite Google/NumPy sections of a docstring as reST.

    ``docstring_format`` is ``"auto"`` (recognise both styles), ``"google"``,
    ``"numpy"`` or ``"rst"`` (no conversion).
    """
    if docstring_format not in _FORMATS:
        raise ValueError(
            f'docstring_format must be one of {", ".join(map(repr, _FORMATS))}, got {docstring_format!r}'
        )
    if docstring_format == 'rst':
        return text
    lines = text.splitlines()
    out: List[str] = []
    index = 0
    in_literal = False
    literal_indent = 0
    while index < len(lines):
        line = lines[index]
        # Leave literal blocks (after ``::``) alone: they may contain lines
        # that look like section headers.
        if in_literal:
            if line.strip() and _indent_of(line) <= literal_indent:
                in_literal = False
            else:
                out.append(line)
                index += 1
                continue
        header = _section_header(lines, index, docstring_format)
        if header is None:
            out.append(line)
            if line.rstrip().endswith('::'):
                in_literal = True
                literal_indent = _indent_of(line)
            index += 1
            continue
        kind, title, numpy, start = header
        header_indent = _indent_of(line)
        end = start
        while end < len(lines):
            candidate = lines[end]
            if candidate.strip():
                if (
                    _section_header(lines, end, docstring_format) is not None
                    and _indent_of(candidate) <= header_indent
                ):
                    break
                if not numpy and _indent_of(candidate) <= header_indent:
                    break
            end += 1
        if out and out[-1].strip():
            out.append('')
        out += [
            (' ' * header_indent + converted) if converted else ''
            for converted in _convert_section(kind, title, lines[start:end], numpy)
        ]
        out.append('')
        index = end
    while out and not out[-1].strip():
        out.pop()
    return '\n'.join(out)


# --- objects ---------------------------------------------------------------------


def _qualified_name(obj: Any) -> str:
    name = (
        getattr(obj, '__qualname__', None) or getattr(obj, '__name__', None) or type(obj).__name__
    )
    module = getattr(obj, '__module__', None)
    if module and module not in ('builtins', '__main__') and not inspect.ismodule(obj):
        return f'{module}.{name}'
    return name


def _signature_text(obj: Any, drop_first: bool = False) -> str:
    try:
        signature = inspect.signature(obj)
    except (TypeError, ValueError):
        return '' if inspect.isclass(obj) else '(...)'
    parameters = list(signature.parameters.values())
    if drop_first and parameters and parameters[0].name in ('self', 'cls'):
        signature = signature.replace(parameters=parameters[1:])
    return str(signature).replace('\n', ' ')


def _object_header(obj: Any) -> Tuple[str, str, List[str]]:
    """Return ``(directive, signature, options)`` describing ``obj``."""
    if isinstance(obj, property):
        fget = obj.fget
        name = _qualified_name(fget) if fget is not None else 'property'
        return 'py:property', name, []
    if inspect.isclass(obj):
        kind = 'py:exception' if issubclass(obj, BaseException) else 'py:class'
        return kind, _qualified_name(obj) + _signature_text(obj), []
    target = inspect.unwrap(obj) if callable(obj) else obj
    options = [':async:'] if inspect.iscoroutinefunction(target) else []
    qualname = getattr(obj, '__qualname__', '') or ''
    is_method = (
        inspect.ismethod(obj)
        or inspect.ismethoddescriptor(obj)
        or ('.' in qualname and '<locals>' not in qualname.rsplit('.', 1)[0])
    )
    kind = 'py:method' if is_method else 'py:function'
    # A function looked up on its class still lists ``self``; Sphinx omits it.
    unbound = is_method and inspect.isfunction(obj)
    return kind, _qualified_name(obj) + _signature_text(obj, drop_first=unbound), options


def docstring_to_rst(
    obj: Any,
    *,
    signature: bool = True,
    docstring_format: str = 'auto',
    sphinx_compat: bool = True,
    getdoc: Callable[[Any], Optional[str]] = inspect.getdoc,
) -> str:
    """Build a reST document for ``obj``'s docstring.

    ``obj`` may be the docstring itself (a ``str``); it is then cleaned with
    :func:`inspect.cleandoc` and converted, without a signature header.
    """
    if isinstance(obj, str):
        return convert_docstring(inspect.cleandoc(obj), docstring_format)

    doc = getdoc(obj) or ''
    body = convert_docstring(doc, docstring_format) if doc else '*No documentation.*'

    if inspect.ismodule(obj):
        title = obj.__name__
        return f'{title}\n{"=" * len(title)}\n\n{body}'
    if not signature or not (callable(obj) or isinstance(obj, property)):
        return body

    directive, sig, options = _object_header(obj)
    if not sphinx_compat:
        literal = sig.replace('`', '\\`')
        return f'``{literal}``\n\n{body}'
    indented = '\n'.join(('   ' + line) if line.strip() else '' for line in body.splitlines())
    option_lines = ''.join(f'   {option}\n' for option in options)
    return f'.. {directive}:: {sig}\n{option_lines}\n{indented}\n'
