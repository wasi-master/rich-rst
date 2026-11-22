Limitations and Behavior Notes
==============================

This page documents terminal-specific limitations and behavior differences so
output is predictable when rendering reStructuredText with rich-rst.

Terminal rendering constraints
------------------------------

rich-rst targets terminal output, so some docutils features cannot map 1:1 to
full HTML/Sphinx rendering.

- ``math`` (inline math) is not fully supported as a formatted equation object.
- ``math_block`` is rendered as plain math text in a labeled panel.
- Visual decorations that depend on page layout are simplified for terminals.
- Some Sphinx directives are intentionally no-op to avoid parse errors.

Sphinx compatibility behavior
-----------------------------

When ``sphinx_compat=True`` (default), rich-rst registers many Sphinx
roles/directives to improve docstring and Sphinx-source compatibility.

Important caveats:

- ``.. literalinclude::`` only reads files when ``allow_file_access=True``;
  otherwise it renders a stub panel showing the referenced file name.  Paths
  outside the source document's directory are always rejected.
- ``.. only::`` renders its content unless you pass ``tags`` (CLI:
  ``--tag``). With tags, expressions such as ``html and not latex`` are
  evaluated against them.
- ``.. hlist::`` accepts ``:columns:``, but terminal output is rendered as a
  regular bullet list.
- ``.. highlight::`` is accepted silently and has no direct visual output.
- Some context directives are accepted silently (for example ``index`` and
  ``currentmodule`` variants) to prevent noisy system messages.

API vs CLI defaults
-------------------

The defaults are intentionally close, but one common difference is easy to miss:

- Both the Python API (``RestructuredText(..., show_errors=False)``) and the
  CLI (``python -m rich_rst ...``) hide parse/system messages by default. Pass
  ``show_errors=True`` or ``--show-errors`` to list them after the document.
- When an error leaves nothing to render (for example a line longer than
  docutils' 10,000-character limit), the messages are shown anyway so the
  output is never silently empty.

What is intentionally simplified
--------------------------------

- Layout-specific HTML behavior is approximated with Rich panels, tables, and
  styled text.
- Links are rendered for terminal click/open support where possible.
- Source-level Sphinx metadata directives may be consumed with no visual output
  when their purpose is non-terminal metadata.

Reference pages
---------------

- See :doc:`demo` for practical RST and Sphinx examples.
- See :doc:`documentation` for complete API and CLI option details.
