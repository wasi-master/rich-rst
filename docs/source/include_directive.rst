.. _include-directive:

Include Directive
=================

rich-rst provides a custom implementation of the standard ``.. include::``
directive that resolves file paths relative to the **source document** and
includes path-traversal protection.

.. important::

   File access is **disabled by default**.  Pass ``allow_file_access=True`` to
   :class:`~rich_rst.RestructuredText` (or ``--allow-file-access`` on the
   command line) to let ``include`` read files, and ``literalinclude`` too
   when ``sphinx_compat`` is on.  Only do this for trusted markup.

.. contents::
   :local:

Basic Usage
-----------

Use ``.. include::`` to insert the contents of another RST file inline in your
document:

.. code-block:: rst

   Main document text.

   .. include:: chapter1.rst

   More main document text.

The included file is parsed as RST and rendered as if its content had been
written directly in the parent document.

Path Resolution
---------------

Paths are resolved relative to the file that contains the directive, so an
included file can include its own neighbours:

.. code-block:: rst

   .. include:: sections/intro.rst
   .. include:: ../shared/footer.rst

When rendering from a string (i.e. no source file path is known, or the source
is ``<string>``/ ``<stdin>``), paths are resolved relative to the **current
working directory**.

Security: Path-Traversal Protection
-------------------------------------

The ``.. include::`` directive rejects paths that would escape outside the
root document's directory.  A nested include may refer to ``../other.rst``
as long as that file is still inside the root document's directory.  For
example, the following directive will produce a warning admonition instead of
including the file:

.. code-block:: rst

   .. include:: /etc/passwd

Symlinks are resolved before the check, so a link inside the source directory
that points outside it is rejected too.  ``.. literalinclude::`` applies the
same rule, and so do the ``:file:`` options of ``.. raw::`` and
``.. csv-table::``.  Their ``:url:`` options are refused: rich-rst never
fetches documents over the network.  The guard on ``include``, ``raw`` and
``csv-table`` applies whether or not ``sphinx_compat`` is enabled;
``literalinclude`` is a Sphinx directive, so it only exists when
``sphinx_compat`` is on.

The warning message will be rendered in place of the included content, making
security issues visible during rendering.

When rendering in-memory markup, the "source directory" is the current working
directory, which may contain files you do not want to expose.  Never enable
file access for markup supplied by untrusted users.

Options
-------

The following options are supported:

``encoding``
    Character encoding of the included file.  Defaults to ``utf-8``.

    .. code-block:: rst

       .. include:: data.rst
          :encoding: latin-1

``start-line``
    First line (0-based) of the file to include.  Lines before this index are
    omitted.

    .. code-block:: rst

       .. include:: long_file.rst
          :start-line: 10

``end-line``
    Last line (exclusive, 0-based) of the file to include.  Lines from this
    index onwards are omitted.

    .. code-block:: rst

       .. include:: long_file.rst
          :start-line: 10
          :end-line: 20

Combining ``start-line`` and ``end-line`` selects a slice of the file:

.. code-block:: rst

   .. include:: reference.rst
      :start-line: 5
      :end-line: 15

The other standard docutils options work too: ``start-after`` and
``end-before`` (cut at the first occurrence of a text), ``literal`` (show the
file as a literal block), ``code`` (show it as a highlighted code block in the
given language), ``number-lines`` and ``tab-width``.

.. code-block:: rst

   .. include:: example.py
      :code: python
      :start-after: # BEGIN EXAMPLE
      :end-before: # END EXAMPLE

Section titles in the included file are rendered as headings.

Error Handling
--------------

If file access is disabled or the file cannot be read (missing file,
permission error, encoding error), rich-rst emits a warning admonition in
place of the included content:

.. code-block:: text

   ╭──────────────────── Warning ─────────────────────╮
   │ Could not include file: 'missing_file.rst'        │
   ╰───────────────────────────────────────────────────╯

Rendering always succeeds.  Errors in the directive's options, such as
``:start-after:`` text that is not in the file or a file that includes
itself, come from docutils instead: the directive is shown as plain text and
the message only appears with ``show_errors=True`` or in
:meth:`~rich_rst.RestructuredText.diagnostics`.

Enabling the Directive
----------------------

rich-rst registers its ``.. include::`` in place of the docutils one when
the package is imported, so no setup is needed beyond turning on file access
with ``allow_file_access=True`` (or ``--allow-file-access``).  Without it the
directive renders the warning described above.

.. note::

   This directive is separate from ``.. literalinclude::``, which includes a
   file as a **code block** rather than inlining it as RST.

See Also
--------

- :class:`~rich_rst.RestructuredText` — the main rendering class
- :doc:`demo` — full kitchen sink style list of supported RST elements
