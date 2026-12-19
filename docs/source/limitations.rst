Limitations and Behavior Notes
==============================

This page documents terminal-specific limitations and behavior differences so
output is predictable when rendering reStructuredText with rich-rst.

Terminal rendering constraints
------------------------------

rich-rst targets terminal output, so some docutils features cannot map 1:1 to
full HTML/Sphinx rendering.

- Math is drawn with Unicode text, not typeset. Inline ``:math:`` stays on
  one line: ``\alpha`` becomes ``α``, ``x^2`` becomes ``x²``, ``a_{ij}``
  becomes ``aᵢⱼ``, ``\frac{a}{b}`` becomes ``(a/b)``, ``\sqrt{x}`` becomes
  ``√x`` and a matrix becomes ``(1, 2; 3, 4)``. Unicode has no script form for
  every character, so an inline script that cannot be converted keeps a
  marker (``e^{i\pi}`` becomes ``e^(iπ)``).

  A ``.. math::`` block is laid out in two dimensions, centred in a panel
  titled ``math``: fractions are stacked over a bar, ``\sum``, ``\prod``,
  ``\lim`` and ``\max`` carry their limits above and below, a script with no
  Unicode form moves to the row above or below, roots get a bar over their
  argument, and integrals, brackets and ``\left``/``\right`` delimiters grow
  to the height of what they enclose. Matrices, ``cases``, ``array`` (with
  ``|`` rules and ``\hline``), ``align``, ``gather`` and ``eqnarray`` line up
  their columns. Lines separated by ``\\`` are aligned at ``&`` as Sphinx's
  ``split`` does. When the panel is too narrow for the layout, the block falls
  back to the one-line form and wraps.

  Formulas are spaced the way TeX spaces them, by the class of each symbol,
  so ``a+b=c`` reads ``a + b = c`` whatever spaces the source has; text
  inside ``\text{...}`` keeps its spaces. ``\newcommand``, ``\def`` and
  ``\DeclareMathOperator`` work, and a macro defined in one formula can be
  used by the formulas after it in the same document. ``\mathbb``,
  ``\mathcal``, ``\mathfrak``, ``\mathbf``, ``\boldsymbol``, ``\mathsf`` and
  ``\mathtt`` use Unicode's mathematical alphabets, which some terminal fonts
  lack. Commands rich-rst does not know are kept as written.
- Visual decorations that depend on page layout are simplified for terminals.
- Some Sphinx directives are intentionally no-op to avoid parse errors.

Sphinx compatibility behavior
-----------------------------

When ``sphinx_compat=True`` (default), rich-rst registers many Sphinx
roles/directives to improve docstring and Sphinx-source compatibility.

Important caveats:

- ``.. literalinclude::`` only reads files when ``allow_file_access=True``;
  otherwise it renders a stub panel showing the referenced file name.  Paths
  outside the root document's directory are always rejected; a nested include
  may still reach a sibling with ``../``. Markup rendered from a string, with
  no ``filename``, is confined to the current working directory.
- ``.. only::`` renders its content unless you pass ``tags`` (CLI:
  ``--tag``). With tags, expressions such as ``html and not latex`` are
  evaluated against them.
- ``.. hlist::`` honours ``:columns:`` and lays the items out in a
  borderless table, filling each row left to right.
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
- Links are rendered for terminal click/open support where possible. Where
  the output cannot hold hyperlinks (a file, a pipe, some terminals) only the
  link text is shown; pass ``show_urls="inline"`` or ``"footnote"`` (CLI:
  ``--show-urls``) to print the URLs too.
- ``.. target-notes::`` lists every external link whose text is not its own
  URL, including links with an embedded URI (```text <https://...>`_``),
  which docutils itself leaves out.
- ``:ref:`` to a label in the same document shows the section, figure or
  table title it points at, as Sphinx does; a label from another document
  is shown as written. ``:func:`` and ``:meth:`` add ``()`` unless the role
  has an explicit title, like Sphinx's ``add_function_parentheses``.
- Table ``:widths:`` are relative column widths, and ``:width:`` is honoured
  when it is a percentage of the terminal width. ``:align:`` places the
  table, and a title wider than the table goes on its own line.
- Smart quotes are off by default, so quotes and dashes print as typed.
  Pass ``smart_quotes=True`` (CLI: ``--smart-quotes``) for typographic
  quotes, dashes and ellipses.
- Source-level Sphinx metadata directives may be consumed with no visual output
  when their purpose is non-terminal metadata.

Reference pages
---------------

- See :doc:`demo` for practical RST and Sphinx examples.
- See :doc:`documentation` for complete API and CLI option details.
