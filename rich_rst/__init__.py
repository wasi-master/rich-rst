"""Render reStructuredText with Rich.

The public API is :class:`RestructuredText` (and its aliases), the
:func:`inline` and :func:`help` helpers, :class:`RSTVisitor` for extensions,
the :class:`Diagnostic` and :class:`Heading` results, and the style tables in
:data:`DEFAULT_STYLES` / :data:`DEFAULT_THEME`.  Everything else lives in
private modules.
"""
import importlib
import warnings
from typing import Any, List

from rich_rst import _docutils_speedups
from rich_rst._diagnostics import Diagnostic
from rich_rst._document import (
    RST,
    Heading,
    ReStructuredText,
    RestructuredText,
    inline,
    reST,
    reStructuredText,
)

# Explicit re-export: ``help`` stays out of ``__all__`` (below).
from rich_rst._document import help as help
from rich_rst._styles import DEFAULT_STYLES, DEFAULT_THEME, LIGHT_STYLES, LIGHT_THEME
from rich_rst._terminal import detect_background
from rich_rst._visitor import RSTVisitor

_docutils_speedups.install()

# ``help`` is importable as ``rich_rst.help`` but left out of ``__all__`` so a
# star import does not shadow the builtin.
__all__ = (
    "DEFAULT_STYLES",
    "DEFAULT_THEME",
    "LIGHT_STYLES",
    "LIGHT_THEME",
    "RST",
    "Diagnostic",
    "Heading",
    "RSTVisitor",
    "ReStructuredText",
    "RestructuredText",
    "detect_background",
    "inline",
    "reST",
    "reStructuredText",
)
__author__ = "Arian Mollik Wasi (aka. Wasi Master)"
# ``__version__`` is looked up on first access (see ``__getattr__``):
# importing importlib.metadata costs more than the rest of the package's
# own startup work.

# Internals that older versions re-exported from the package root.  They still
# resolve, with a DeprecationWarning, so existing imports keep working.
_MOVED = {
    "_AutodocDirective": "rich_rst._directives",
    "_AvailabilityDirective": "rich_rst._directives",
    "_CenteredDirective": "rich_rst._directives",
    "_CodeBlockDirective": "rich_rst._directives",
    "_CurrentModuleDirective": "rich_rst._directives",
    "_CustomBlockQuote": "rich_rst._directives",
    "_DeprecatedRemovedDirective": "rich_rst._directives",
    "_Epigraph": "rich_rst._directives",
    "_flat_table_cspan": "rich_rst._directives",
    "_flat_table_rspan": "rich_rst._directives",
    "_FlatTableBuilder": "rich_rst._directives",
    "_FlatTableDirective": "rich_rst._directives",
    "_GlossaryDirective": "rich_rst._directives",
    "_HighlightDirective": "rich_rst._directives",
    "_Highlights": "rich_rst._directives",
    "_HlistDirective": "rich_rst._directives",
    "_ImplDetailDirective": "rich_rst._directives",
    "_IncludeDirective": "rich_rst._directives",
    "_LiteralIncludeDirective": "rich_rst._directives",
    "_MathDirective": "rich_rst._directives",
    "_OnlyDirective": "rich_rst._directives",
    "_parse_toctree_numbered": "rich_rst._directives",
    "_ParsedLiteralDirective": "rich_rst._directives",
    "_ProductionListDirective": "rich_rst._directives",
    "_PullQuote": "rich_rst._directives",
    "_PyObjectDirective": "rich_rst._directives",
    "_register_sphinx_directives": "rich_rst._directives",
    "_SeeAlsoDirective": "rich_rst._directives",
    "_SilentDirective": "rich_rst._directives",
    "_SoftDeprecatedDirective": "rich_rst._directives",
    "_sphinx_registration_guard": "rich_rst._directives",
    "_ToctreeDirective": "rich_rst._directives",
    "_VersionDirective": "rich_rst._directives",
    "_colSpan": "rich_rst._nodes",
    "_rowSpan": "rich_rst._nodes",
    "availability": "rich_rst._nodes",
    "centered_block": "rich_rst._nodes",
    "glossary_block": "rich_rst._nodes",
    "hlist_block": "rich_rst._nodes",
    "impl_detail": "rich_rst._nodes",
    "literalinclude_stub": "rich_rst._nodes",
    "py_desc": "rich_rst._nodes",
    "seealso": "rich_rst._nodes",
    "soft_deprecated": "rich_rst._nodes",
    "toctree_stub": "rich_rst._nodes",
    "versionmodified": "rich_rst._nodes",
    "_register_sphinx_roles": "rich_rst._roles",
    "_convert_math_to_unicode": "rich_rst._utils",
    "_validate_default_lexer_name": "rich_rst._utils",
    "MLStripper": "rich_rst._utils",
    "strip_tags": "rich_rst._utils",
}


def __getattr__(name: str) -> Any:
    if name == "__version__":
        from importlib import metadata

        version = metadata.version(__package__ or __name__)
        globals()["__version__"] = version
        return version
    module = _MOVED.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    warnings.warn(
        f"rich_rst.{name} is internal and will be removed from the package root; "
        f"import it from {module} if you depend on it",
        DeprecationWarning,
        stacklevel=2,
    )
    return getattr(importlib.import_module(module), name)


def __dir__() -> List[str]:
    return sorted([*__all__, "help", "__version__", "__author__"])
