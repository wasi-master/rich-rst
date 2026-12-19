API Reference
=============

Python API
----------

For visitor- and plugin-style customization, see :doc:`Extension API <extension_api>`.

The main class is :class:`~rich_rst.RestructuredText`. Several aliases are
provided for convenience; they are identical:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Name
     - Import path
   * - ``RestructuredText``
     - ``from rich_rst import RestructuredText``
   * - ``ReStructuredText``
     - ``from rich_rst import ReStructuredText``
   * - ``reStructuredText``
     - ``from rich_rst import reStructuredText``
   * - ``RST``
     - ``from rich_rst import RST``
   * - ``reST``
     - ``from rich_rst import reST``

.. autoclass:: rich_rst.RestructuredText
   :members:
   :undoc-members:

Inline text
~~~~~~~~~~~

:func:`rich_rst.inline` renders a short string such as a CLI help line or a
table cell as one :class:`~rich.text.Text`: inline markup is styled, plain
text is left unstyled (so it takes on the surrounding style), and there are no
panels, blank lines or trailing newline.

.. code-block:: python

   from rich_rst import inline

   table.add_row("--fast", inline("Skip the ``slow`` checks; see :func:`run`."))

.. autofunction:: rich_rst.inline

Docstrings
~~~~~~~~~~

:meth:`RestructuredText.from_docstring <rich_rst.RestructuredText.from_docstring>`
renders the docstring of a module, class, function, method or property, with
the signature as a header.  Google-style (``Args:``, ``Returns:``) and
NumPy-style (``Parameters`` underlined with dashes) sections are converted to
the same parameter, return and exception sections that Sphinx field lists
(``:param x:``) produce; ``Note:``, ``Warning:``, ``See Also`` and similar
sections become admonitions.  :func:`rich_rst.help` prints the result, like the
builtin :func:`help`:

.. code-block:: python

   import json
   import rich_rst

   rich_rst.help(json.dumps)
   rich_rst.help(my_function, docstring_format="numpy", background="light")

Pass ``docstring_format="rst"`` to leave the docstring unconverted, or a string
instead of an object to render a docstring you already have.

.. autofunction:: rich_rst.help

Problems in the document
~~~~~~~~~~~~~~~~~~~~~~~~

:meth:`RestructuredText.diagnostics <rich_rst.RestructuredText.diagnostics>`
returns the problems docutils reports as :class:`~rich_rst.Diagnostic`
objects.  Printed with Rich, a diagnostic shows the message, its location and
the offending source line with carets under the problem.  The panels shown
with ``show_errors=True`` use the same format.

.. code-block:: python

   for problem in RestructuredText(text, filename="README.rst").diagnostics():
       if problem.level >= 2:  # warnings and errors
           print(problem)      # README.rst:12: (ERROR/3) Unknown target name: "docs".

.. autoclass:: rich_rst.Diagnostic
   :members: location

Outline and sections
~~~~~~~~~~~~~~~~~~~~

:meth:`RestructuredText.outline <rich_rst.RestructuredText.outline>` lists the
document's section titles as :class:`~rich_rst.Heading` tuples
``(level, title, line)``.  Pass ``section="Installation"`` to the constructor
to render a single section (and its subsections).

.. autoclass:: rich_rst.Heading

Light and dark terminals
~~~~~~~~~~~~~~~~~~~~~~~~

The default colours suit a dark terminal.  ``background="light"`` switches to
colours that are readable on a white background (and to the ``default``
Pygments theme unless ``code_theme`` is given).  ``background="auto"`` asks the
terminal for its background colour with :func:`rich_rst.detect_background`;
the CLI does this by default when it prints to a terminal.  Styles defined in
your console's theme override both palettes.

.. autofunction:: rich_rst.detect_background

Sphinx ``only`` blocks
~~~~~~~~~~~~~~~~~~~~~~

By default every ``.. only::`` block is shown. Pass ``tags`` (for example
``tags={"html"}``) to evaluate the expressions the way Sphinx does: names,
``and``, ``or``, ``not`` and parentheses. An expression that is not valid is
reported as a warning and its content is shown.

Links in plain output
~~~~~~~~~~~~~~~~~~~~~

Links are hyperlinks in terminals that support them, and lose their target
anywhere else. ``show_urls="inline"`` prints each URL after its link text;
``show_urls="footnote"`` numbers the URLs (``docs <1>``) and lists them in a
"Links" panel after the document. Links whose text is already the URL are left
alone. ``smart_quotes=True`` turns straight quotes and ``--``/``---`` into
typographic ones.

Style names
~~~~~~~~~~~

``rich_rst.DEFAULT_STYLES`` maps every style name to its default value, and
``rich_rst.DEFAULT_THEME`` is the same as a :class:`rich.theme.Theme`;
``LIGHT_STYLES``/``LIGHT_THEME`` hold the light-background values. See
:doc:`styling`.

Internal names
~~~~~~~~~~~~~~

Older versions re-exported many internal helpers (directive classes,
``strip_tags``, node classes, ...) from ``rich_rst``. They still resolve but
emit a :class:`DeprecationWarning`, and will be removed from the package root
in a future release. The warning names the module to import them from.

Command-line interface
----------------------

rich-rst ships with a CLI module that renders RST files (or ``stdin``)
directly to the terminal.

Usage
~~~~~

.. code-block:: text

   python -m rich_rst PATH [options]
   python -m rich_rst - [options]          # read from stdin
   python -m rich_rst --pydoc NAME [options]

``PATH`` is required unless you use ``--pydoc`` or ``--list-html-themes``.

Use ``--check`` as a linter, for example in CI or a pre-commit hook: it prints
each warning or error with the offending source line and exits with status 1
if there are any.

.. code-block:: text

   python -m rich_rst README.rst --check
   python -m rich_rst README.rst --toc
   python -m rich_rst README.rst --section Installation --pager
   python -m rich_rst README.rst --watch
   python -m rich_rst --pydoc json.dumps

Options
-------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Flag
     - Description
   * - ``-c``, ``--force-color``
     - Force ANSI colour output even on non-terminal streams.
   * - ``-d``, ``--debug``
     - Enable debug logging to help troubleshoot issues.
   * - ``--version``
     - Show the installed package version and exit.
   * - ``-e``, ``--encoding``
     - File encoding (default: ``utf-8``).
   * - ``-w``, ``--width``
     - Output width in columns (auto-detected by default).
   * - ``-hw``, ``--html-width``
     - ``max-width`` applied when saving HTML output (default: ``1675px``).
   * - ``-t``, ``--code-theme``
     - Pygments theme used for syntax-highlighted code blocks (default:
       ``monokai``, or ``default`` on a light background).
   * - ``--background``
     - Terminal background to choose colours for: ``auto``, ``dark`` or
       ``light``. Defaults to ``auto`` (ask the terminal) when printing to a
       terminal, and ``dark`` otherwise.
   * - ``--pydoc NAME``
     - Show the docstring of a Python object, such as ``json.dumps`` or
       ``pathlib.Path``, instead of a file. This imports the module.
   * - ``--check``
     - Report warnings and errors instead of rendering; exit with status 1 if
       there are any.
   * - ``--toc``
     - Print the outline of section titles and exit.
   * - ``--section TITLE``
     - Render only the section with this title (case-insensitive).
   * - ``-W``, ``--watch``
     - Render again whenever the file changes, until Ctrl-C. Needs a file
       ``PATH``; cannot be combined with ``--output`` or ``--pager``.
   * - ``--tag NAME``
     - Tag for ``.. only::`` blocks; repeat for several. With tags, only
       blocks whose expression matches are shown.
   * - ``--show-urls {inline,footnote}``
     - Print link URLs, after the link text (``inline``) or numbered into a
       Links panel at the end (``footnote``). Useful with ``--output`` or a
       pipe, where hyperlinks are lost.
   * - ``--smart-quotes``
     - Turn ASCII quotes, ``--``, ``---`` and ``...`` into typographic
       quotes, dashes and ellipses.
   * - ``-p``, ``--pager``
     - Show the output in Python's pager (``$MANPAGER`` or ``$PAGER`` if
       set, otherwise ``less`` or similar).
   * - ``--show-line-numbers``
     - Show line numbers in syntax-highlighted code blocks.
   * - ``-S``, ``--save-html``
     - Path to save the rendered output as an HTML file.
   * - ``-r``, ``--wrap``
     - No effect: long lines always wrap. Accepted so existing scripts keep
       working.
   * - ``-s``, ``--soft-wrap``
     - Enable soft-wrap mode (lines are wrapped by the terminal).
   * - ``-gl``, ``--guess-lexer``
     - Guess the syntax-highlighting language for code blocks that do not
       specify one.
   * - ``-dl``, ``--default-lexer``
     - Fallback language for code blocks when none is detected (default:
       ``python``).
   * - ``-se``, ``--show-errors``
     - Show RST parse errors and warnings.
   * - ``--allow-file-access``
     - Let directives such as ``include`` and ``literalinclude`` read other
       files. Only use with trusted input.
   * - ``--admonition-style``
     - How to render admonitions (``panel`` or ``compact``, default: ``panel``).
   * - ``--html-theme``
     - Theme for ``--save-html`` output. Available values:
       ``dracula``, ``monokai``, ``night-owl``, ``dimmed-monokai``, ``default``.
   * - ``--list-html-themes``
     - Print available HTML themes and exit.
   * - ``-o``, ``--output``
     - Write rendered plain-text output to a file instead of stdout.
