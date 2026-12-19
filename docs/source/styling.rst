Styling
=======

rich-rst uses `Rich <https://rich.readthedocs.io/>`_'s powerful styling and theming system to customize the appearance of rendered reStructuredText documents. This page explains how to personalize the visual style of your RST output.

.. contents::
   :local:

Overview
--------

rich-rst renders RST elements (headings, admonitions, lists, etc.) using Rich renderables, each styled with a specific style name from the Rich console's theme. The default styles provide sensible colors and formatting, but you can override them to match your preferences or theme.

All style names used by rich-rst follow the ``restructuredtext.*`` naming convention, making them easy to identify and customize.

How Styling Works
------------------

When rich-rst renders a document, it retrieves styles for each element using the current Rich console's theme. If a style name is not defined in the theme, rich-rst uses a built-in default style, ensuring that output always looks reasonable.

This approach has several advantages:

- **Flexibility**: Styles are defined centrally in the console's theme, not hardcoded.
- **Consistency**: Your custom styles automatically apply to all RST documents rendered with the same console.
- **Fallback defaults**: Every style name has a sensible default, so rendering never fails even with incomplete theme definitions.

Customizing Styles
-------------------

There are several ways to customize rich-rst styles, depending on your use case.

Via Console Theme
~~~~~~~~~~~~~~~~~

The most straightforward way to customize styles is to create a Rich console with a custom theme and pass it to the rendering code. Here's an example:

.. code-block:: python

   from rich.console import Console
   from rich.theme import Theme
   from rich_rst import RestructuredText
   
   # Create a custom theme
   custom_theme = Theme({
       "restructuredtext.title.level.1": "bold magenta",
       "restructuredtext.title.level.2": "bold cyan",
       "restructuredtext.note": "bold green on blue",
       "restructuredtext.warning": "bold yellow on red",
       "restructuredtext.reference": "cyan underline",
   })
   
   # Create a Rich console with your custom theme
   console = Console(theme=custom_theme)
   
   rst_document = """
   Example Document
   ================
   
   This is a **note**:
   
   .. note::
   
      This is styled with your custom theme!
   
   Visit `this site <https://example.com>`_ for more info.
   """
   
   # Render using the console
   console.print(RestructuredText(rst_document))

Modifying Console Theme At Runtime
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If you already have a console instance, you can modify its theme directly:

.. code-block:: python

   from rich.console import Console
   from rich.theme import Theme
   from rich_rst import RestructuredText
   
   console = Console()
   
   # Layer extra styles on top of the console's current theme
   console.push_theme(Theme({
       "restructuredtext.title.level.1": "bold magenta",
       "restructuredtext.note": "bold cyan on dark_blue",
   }))
   
   rst_document = """
   Heading
   =======
   
   .. note::
   
      This note uses the customized style.
   """
   
   console.print(RestructuredText(rst_document))

Using a Theme File
~~~~~~~~~~~~~~~~~~

Rich can load a theme from an INI-style file with a ``[styles]`` section
(``Theme.read``). This is useful for sharing themes or organizing complex style
definitions:

.. code-block:: ini

   [styles]
   restructuredtext.title.level.1 = bold #ff00ff
   restructuredtext.title.level.2 = bold #00ffff
   restructuredtext.title.level.3 = bold underline #ffff00
   restructuredtext.note = bold white on #0066ff
   restructuredtext.warning = bold white on #ff3300
   restructuredtext.error = bold white on #ff0000
   restructuredtext.admonition = bold #00ff00
   restructuredtext.reference = blue underline

Save this as ``my_theme.ini``, then load it in your code:

.. code-block:: python

   from rich.console import Console
   from rich.theme import Theme
   from rich_rst import RestructuredText
   
   # Load the theme from the file
   theme = Theme.read("my_theme.ini")
   console = Console(theme=theme)
   
   rst_document = "Your RST content here..."
   console.print(RestructuredText(rst_document))

Customizable Style Names
------------------------

Below are the style names rich-rst uses, grouped by element. You can
customize any of them by defining it in your console's theme. A few names are
built at render time and are not in the tables; see
`Names built at render time`_.

Every fixed name and its default value is available in code as
``rich_rst.DEFAULT_STYLES`` (a dict) and ``rich_rst.DEFAULT_THEME`` (a
:class:`rich.theme.Theme`), with ``LIGHT_STYLES`` / ``LIGHT_THEME`` holding the
values used for ``background="light"``. Start a theme of your own from them:

.. code-block:: python

   from rich.theme import Theme
   from rich_rst import DEFAULT_STYLES

   print(sorted(DEFAULT_STYLES))  # every name
   theme = Theme({**DEFAULT_STYLES, "restructuredtext.inline_codeblock": "bold cyan"})

Headings
~~~~~~~~

Headings are organized by level, and rich-rst supports up to 6 levels:

.. code-block:: text

   restructuredtext.title.level.1  (default: "bold" with double-line box)
   restructuredtext.title.level.2  (default: "bold" with rounded box)
   restructuredtext.title.level.3  (default: "bold underline")
   restructuredtext.title.level.4  (default: "bold")
   restructuredtext.title.level.5  (default: "underline")
   restructuredtext.title.level.6  (default: "italic")
   restructuredtext.subtitle       (default: "bold")
   restructuredtext.docinfo_title  (default: "bold")

Admonitions
~~~~~~~~~~~

Admonition boxes (``.. note::``, ``.. warning::``, etc.):

.. code-block:: text

   restructuredtext.note       (default: "bold white")
   restructuredtext.warning    (default: "bold yellow")
   restructuredtext.error      (default: "bold red")
   restructuredtext.danger     (default: "bold white on red")
   restructuredtext.tip        (default: "bold green")
   restructuredtext.hint       (default: "yellow")
   restructuredtext.important  (default: "bold blue")
   restructuredtext.caution    (default: "red")
   restructuredtext.attention  (default: "bold black on yellow")
   restructuredtext.admonition (default: "bold white")

Inline text
~~~~~~~~~~~

Styles applied to inline elements:

.. code-block:: text

   restructuredtext.text                 (default: "default not bold not italic not underline")
   restructuredtext.emphasis             (default: "italic")
   restructuredtext.strong               (default: "bold")
   restructuredtext.title_reference      (default: "italic")
   restructuredtext.inline_codeblock     (default: "grey78 on grey7")
   restructuredtext.subscript            (default: "none")
   restructuredtext.superscript          (default: "none")
   restructuredtext.abbreviation         (default: "underline")
   restructuredtext.acronym              (default: "underline")
   restructuredtext.math                 (default: "italic")

References
~~~~~~~~~~

Hyperlinks, citations, footnotes, and substitution references:

.. code-block:: text

   restructuredtext.reference            (default: "blue underline on default")
   restructuredtext.reference_url        (default: "dim")   URL shown by show_urls
   restructuredtext.citation             (default: "none")
   restructuredtext.citation_border      (default: "grey74")
   restructuredtext.citation_reference   (default: "grey74")
   restructuredtext.footnote_reference   (default: "grey74")
   restructuredtext.substitution_reference (default: "none")

Block elements
~~~~~~~~~~~~~~

Block quotes, code blocks, figures, and horizontal rules:

.. code-block:: text

   restructuredtext.blockquote_text               (default: "white")
   restructuredtext.blockquote_attribution_marker (default: "bright_magenta")
   restructuredtext.blockquote_attribution_text   (default: "grey89")
   restructuredtext.literal_block_border          (default: "grey58")
   restructuredtext.figure_border                 (default: "blue")
   restructuredtext.figure_legend                 (default: "dim")
   restructuredtext.hr                            (default: "yellow")
   restructuredtext.caption                       (default: "bold")

Lists
~~~~~

Bullet lists and enumerated lists:

.. code-block:: text

   restructuredtext.bullet_list_marker   (default: "bold yellow")
   restructuredtext.bullet_list_text     (default: "none")
   restructuredtext.enumerated_list_marker (default: "bold yellow")
   restructuredtext.enumerated_text      (default: "none")

Tables
~~~~~~

Table headers, cell text, stub columns (``:stub-columns:``) and titles:

.. code-block:: text

   restructuredtext.table_header  (default: "bold")
   restructuredtext.table_cell    (default: "none")
   restructuredtext.table_stub    (default: "bold")
   restructuredtext.table_title   (default: "italic")

Definition lists and field lists
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: text

   restructuredtext.term_style          (default: "none")
   restructuredtext.classifier_style   (default: "cyan")
   restructuredtext.definitions_style  (default: "none")
   restructuredtext.field_name         (default: "bold")
   restructuredtext.field_value        (default: "none")

Option lists
~~~~~~~~~~~~

Command-line option descriptions:

.. code-block:: text

   restructuredtext.option_string               (default: "none")
   restructuredtext.option_argument             (default: "none")
   restructuredtext.option_child_text_separator (default: "none")
   restructuredtext.option_description          (default: "none")

Sphinx-specific elements
~~~~~~~~~~~~~~~~~~~~~~~~

Styles used when ``sphinx_compat=True`` is set:

.. code-block:: text

   restructuredtext.seealso          (default: "bold white")
   restructuredtext.centered         (default: "bold")
   restructuredtext.toctree          (default: "bold cyan")
   restructuredtext.literalinclude   (default: "grey58")
   restructuredtext.versionadded    (default: "bold green")
   restructuredtext.versionchanged  (default: "bold cyan")
   restructuredtext.deprecated      (default: "bold yellow")
   restructuredtext.deprecated_removed (default: "bold red")
   restructuredtext.versionremoved  (default: "bold red")
   restructuredtext.soft_deprecated (default: "bold bright_yellow")
   restructuredtext.availability    (default: "bold blue")
   restructuredtext.impl_detail     (default: "bold magenta")
   restructuredtext.glossary        (default: "bold")

Other elements
~~~~~~~~~~~~~~

.. code-block:: text

   restructuredtext.rubric           (default: "bold")
   restructuredtext.problematic      (default: "none")
   restructuredtext.topic            (default: "bold cyan")
   restructuredtext.footer           (default: "none")
   restructuredtext.footer_border    (default: "grey74")
   restructuredtext.footnote         (default: "none")
   restructuredtext.footnote_border  (default: "grey74")

API descriptions
~~~~~~~~~~~~~~~~

Parts of object descriptions such as ``.. py:function::`` and
``.. js:function::``, including signatures and their field lists:

.. code-block:: text

   restructuredtext.py_desc.title_prefix            (default: "bold")
   restructuredtext.py_desc.section                 (default: "bold")
   restructuredtext.py_desc.param_name              (default: "bold")
   restructuredtext.py_desc.param_type              (default: "cyan")
   restructuredtext.py_desc.returns                 (default: "none")
   restructuredtext.py_desc.meta_name               (default: "bold")
   restructuredtext.py_desc.meta_value              (default: "none")
   restructuredtext.py_desc.signature.name          (default: "bold")
   restructuredtext.py_desc.signature.type          (default: "cyan")
   restructuredtext.py_desc.signature.arrow         (default: "bold yellow")
   restructuredtext.py_desc.signature.bool          (default: "magenta")
   restructuredtext.py_desc.signature.int           (default: "green")
   restructuredtext.py_desc.signature.self_and_cls  (default: "bright_magenta")
   restructuredtext.js_desc.signature.keyword       (default: "bright_cyan")
   restructuredtext.js_desc.signature.name          (default: "bold")
   restructuredtext.js_desc.signature.namespace     (default: "magenta")
   restructuredtext.js_desc.signature.number        (default: "green")
   restructuredtext.js_desc.signature.operator      (default: "bold yellow")

Names built at render time
~~~~~~~~~~~~~~~~~~~~~~~~~~

These names depend on the document, so they are not in ``DEFAULT_STYLES``.
Define them in your theme to override the built-in default.

``restructuredtext.<domain>_desc.<objtype>``
   The panel around an object description, where ``<domain>`` is ``py``,
   ``c``, ``cpp`` or ``js`` and ``<objtype>`` is the directive's object type,
   for example ``restructuredtext.py_desc.class``. The default depends on the
   type. In the Python domain: classes and exceptions are ``bold green``,
   methods ``bold cyan``, functions and decorators ``bold magenta``,
   attributes, properties and data ``bold yellow``, modules and types
   ``bold blue``, and anything else ``bold white``. The other domains follow
   the same idea.

``restructuredtext.inline.<class>``
   Text in a custom role made with ``.. role::``, where ``<class>`` is one of
   the role's classes. With several classes their styles are combined, later
   classes winning. Default ``"none"``. An inline span with no class uses
   ``restructuredtext.inline``, also ``"none"`` by default. Markup nested in
   the span (bold, literals, links) keeps its own style on top.

Full Customization Example
---------------------------

Here's a complete example that customizes multiple aspects of rich-rst styling:

.. code-block:: python

   from rich.console import Console
   from rich.theme import Theme
   from rich_rst import RestructuredText
   
   # Create a comprehensive custom theme
   dark_theme = Theme({
       # Headings - professional blue/purple gradient
       "restructuredtext.title.level.1": "bold bright_blue",
       "restructuredtext.title.level.2": "bold bright_cyan",
       "restructuredtext.title.level.3": "bold cyan",
       "restructuredtext.title.level.4": "cyan",
       "restructuredtext.title.level.5": "dim cyan",
       "restructuredtext.title.level.6": "italic dim cyan",
       
       # Admonitions - semantic colors
       "restructuredtext.note": "bold white on dark_blue",
       "restructuredtext.warning": "bold bright_yellow on dark_goldenrod",
       "restructuredtext.error": "bold bright_white on dark_red",
       "restructuredtext.tip": "bold bright_green on dark_green",
       "restructuredtext.important": "bold bright_magenta",
       "restructuredtext.danger": "bold bright_white on dark_red",
       
       # Links and references
       "restructuredtext.reference": "bright_cyan underline",
       "restructuredtext.toctree": "bright_cyan",
       
       # Lists
       "restructuredtext.bullet_list_marker": "bright_yellow",
       
       # Code and literals
       "restructuredtext.literalinclude": "grey66",
   })
   
   # Create console and render
   console = Console(theme=dark_theme)
   
   rst_content = """
   API Documentation
   =================
   
   Overview
   --------
   
   This is an important API.
   
   .. warning::
   
      Do not use this in production without testing!
   
   .. note::
   
      See the `official docs <https://example.com>`_ for more information.
   
   Features
   --------
   
   - Feature one
   - Feature two
   - Feature three
   
   .. tip::
   
      You can combine multiple features for powerful workflows.
   """
   
   console.print(RestructuredText(rst_content))

Tips for Effective Styling
---------------------------

1. **Use semantic colors**: Map admonitions to meaningful colors (red for danger, yellow for warnings, green for tips).

2. **Ensure contrast**: Make sure your chosen colors have sufficient contrast against your terminal background for easy reading.

3. **Be consistent**: Use a limited palette of related colors for visual coherence.

4. **Test in your environment**: Terminal color rendering varies across platforms and configurations, so test your theme in your actual terminal.

5. **Standard Rich color names**: Rich supports a wide variety of color names:
   
   - Basic: ``black``, ``red``, ``green``, ``yellow``, ``blue``, ``magenta``, ``cyan``, ``white``
   - Bright: ``bright_red``, ``bright_green``, ``bright_blue``, etc.
   - Grayscale: ``grey0``, ``grey3``, ``grey7`` and so on up to ``grey100`` (not every step exists)
   - Named colors: ``dark_red``, ``navy_blue``, ``gold1``, etc.
   - Hex colors: ``#ff0000``, ``#00ff00``, etc.

6. **Text attributes**: You can combine colors with attributes:
   
   - ``bold`` - bold/bright text
   - ``dim`` - dimmed/faint text
   - ``italic`` - italic text
   - ``underline`` - underlined text
   - ``blink`` - blinking text
   - ``reverse`` - reversed/inverted colors
   - ``conceal`` - hidden text
   - ``strike`` - strike-through text

See Also
--------

- `Rich documentation on styling <https://rich.readthedocs.io/en/latest/style.html>`__
- `Rich documentation on themes <https://rich.readthedocs.io/en/latest/themes.html>`__
- `reStructuredText reference <https://docutils.sourceforge.io/rst.html>`__
