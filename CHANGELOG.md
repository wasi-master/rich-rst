## [Unreleased]

### Features

- `RestructuredText.from_docstring(obj)` and `rich_rst.help(obj)` render the docstring of a module, class, function, method or property with its signature as a header. Google-style (`Args:`, `Returns:`) and NumPy-style (`Parameters` / `----------`) sections are converted to parameter, return, yield, attribute and exception sections; `Note:`, `Warning:`, `See Also`, `Example:` and similar sections become admonitions and rubrics. `docstring_format` picks `"auto"`, `"google"`, `"numpy"` or `"rst"`. The CLI gets `--pydoc NAME` (for example `python -m rich_rst --pydoc json.dumps`).
- Python field lists render `:yields:`/`:ytype:` as a "Yields" section and `:ivar:`/`:var:`/`:cvar:` with `:vartype:` as an "Attributes" section (they were listed under "Other").
- Error panels show the message, a `--> file:line` location and the offending source line with line numbers and carets under the problem, like a compiler error. The location moved out of the panel title, where long paths were cut off.
- `RestructuredText.diagnostics()` returns the document's problems as `Diagnostic` objects (level, type, message, source, line), including those found by docutils' transforms such as unknown link targets. The CLI's `--check` prints the warnings and errors and exits with status 1 if there are any, so it can lint documentation in CI.
- `RestructuredText.outline()` lists the section titles as `Heading(level, title, line)`, and `section="Title"` renders one section with its subsections. The CLI gets `--toc` and `--section TITLE`.
- `--pager`/`-p` shows the CLI output in a pager, with colours.
- `rich_rst.inline(text)` renders a short piece of reST (CLI help, a table cell) as one `Text`: inline markup is styled, plain text is unstyled so it takes the surrounding style, and there are no panels or trailing newline.
- `--watch`/`-W` renders the file again each time it is saved, until Ctrl-C.
- `RSTVisitor.renders(NodeClass, depart=...)` registers a handler as a decorator, and `RSTVisitor.registered(...)` registers handlers for a `with` block and restores the previous ones afterwards.
- `rich_rst.DEFAULT_STYLES` / `DEFAULT_THEME` list every style name with its default value (`LIGHT_STYLES` / `LIGHT_THEME` for light backgrounds).
- `tags=` (CLI: `--tag`) evaluates `.. only::` expressions such as `html and not latex`; without tags every `only` block is still shown.
- `show_urls="inline"` / `"footnote"` (CLI: `--show-urls`) prints link targets for output that cannot hold hyperlinks: after the link text, or numbered into a "Links" panel at the end. `smart_quotes=True` (CLI: `--smart-quotes`) enables docutils' typographic quotes, dashes and ellipses.
- Math converts sub- and superscripts to Unicode script characters (`x^2` → `x²`, `a_{ij}` → `aᵢⱼ`), accents to combining marks (`\hat{x}` → `x̂`), `\mathcal`/`\mathfrak` alphabets, `\sqrt[n]{}`, simple vulgar fractions, function names such as `\sin` and many more symbols. Nested braces work, and unknown commands keep their argument instead of losing their braces.
- Math blocks are laid out in two dimensions and centred in their panel: fractions are stacked, `\sum`/`\prod`/`\lim`/`\max` carry their limits above and below, scripts with no Unicode form are raised or lowered onto their own row, roots get a vinculum, and integrals, brackets and `\left`/`\right` delimiters grow to the height of their content. Matrices, `cases`, `array` (with `|` rules and `\hline`), `align`, `gather`, `multline` and `eqnarray` line up their columns, and their cells can hold fractions. `\binom`, `\overbrace`/`\underbrace` with labels, `\overset`, `\xrightarrow`, `\boxed`, `\substack` and `\tag` are drawn too. A block too wide for the panel falls back to the one-line form. Inline math stays on one line, with matrices written `(1, 2; 3, 4)`.
- Math is spaced the way TeX spaces it, by atom class: `a+b=c` reads `a + b = c`, a leading minus stays unary (`−x`), `\sin x` gets its space and scripts are set tight. The minus sign is U+2212.
- `\newcommand`, `\renewcommand`, `\def` and `\DeclareMathOperator` define macros, and a macro defined in one formula is available to the later formulas in the document. `\mathbf`, `\boldsymbol`, `\mathsf` and `\mathtt` use Unicode's mathematical alphabets. `\over`/`\choose`, `\genfrac`, `\operatorname*`, `\cancel`, `\phantom`, `\pmod`, `\color`/`\textcolor`, `$…$` inside `\text{}`, `%` comments and many more symbols (arrows, relations, negated relations, delimiters) are understood.
- Tables honour `:stub-columns:` (bold, `restructuredtext.table_stub`), `:widths:` as relative column widths, `:width:` given as a percentage and `:align:`. A title wider than its table is shown on its own line rather than wrapped to the table's width.
- `:ref:` to a label in the same document shows the title of the section, figure or table it points at, styled as a link. `:func:` and `:meth:` (and their domain variants) add `()` as Sphinx does, unless the role has an explicit title.
- `.. target-notes::` also lists links with an embedded URI, which docutils skips, and numbers the notes in document order.
- `background="light"` switches to colours readable on a light terminal (inline literals, block quotes, list markers, signature types and borders) and to the `default` Pygments theme unless `code_theme` is given. `background="auto"` asks the terminal for its background colour (OSC 11, falling back to `$COLORFGBG`) via the new `rich_rst.detect_background()`. The CLI's `--background` defaults to `auto` when printing to a terminal. Styles in the console's theme still take precedence. Styles whose names are built while rendering (object descriptions, admonitions) get light colours too.

### Deprecations

- The package root no longer imports dozens of internal names (directive classes, node classes, `strip_tags`, `MLStripper`, `_register_sphinx_*` and others). Accessing them through `rich_rst.` still works but emits a `DeprecationWarning` naming the module to import from; they will be removed from the root in a future release. `__all__` no longer lists the undefined name `rich_rst`, and `dir(rich_rst)` shows only the public API.

### Fixes

- Fix the paragraph after a line block being joined onto the block's last line. Line blocks also keep their inline markup now.
- Fix an image with `:target:` running into the next paragraph, and images without a target linking to the text "Image".
- Citation references are shown in brackets (`[CIT2002]`) like footnote references.
- A rubric is a bold line instead of a centred panel that looked like a section title (`restructuredtext.rubric` now defaults to `bold`).
- Custom roles with several classes combine all their `restructuredtext.inline.<class>` styles, and markup nested inside an inline span keeps its own style.

- Fix `python -m rich_rst --output FILE` also printing the rendered document to stdout; the rendering now goes to the file only, as documented.
- Fix `python -m rich_rst --output FILE --save-html FILE.html` writing an HTML file without any content, because the plain-text export cleared the recorded console output before the HTML export ran.
- Fix a link or inline literal at the start of a paragraph styling the rest of that paragraph and every paragraph after it (the whole text became a hyperlink, or took the literal's grey background).
- Fix `.. role::` and `.. class::` doing nothing when `sphinx_compat=True` (the default): they were replaced with no-op directives, so custom roles rendered as raw source.
- Fix `sphinx_compat=False` still recognising Sphinx roles and directives after an earlier render had used `sphinx_compat=True`, and custom roles defined in one document leaking into the next.
- Fix `render_to_string()`, `render_to_html()` and `render_to_svg()` also printing the document to stdout.
- Terminal control characters in the document (such as ESC sequences that clear the screen or write to the clipboard) are now shown as visible symbols instead of being sent to the terminal.
- Fix list items losing their indentation: wrapped lines, later paragraphs, code blocks, tables and admonitions inside an item now line up under the item text, and admonitions in list items are no longer cut off. Enumerated list markers are right-aligned.
- Fix paragraphs in definition lists and option-list descriptions being merged onto one line; definitions and descriptions keep their inline markup and indentation.
- Fix block quotes containing lists or code blocks losing the quote bar on those lines.
- Fix inline targets (`` _`text` ``) disappearing from the output.
- Long lines in literal and code blocks now wrap instead of being cut off.
- Show the `:caption:` of `code-block` directives (as the panel subtitle).
- When errors are hidden, invalid markup is now shown as its own block with its line breaks, instead of being flattened into the next paragraph (which could also push the following panel onto the same line and cut it off).
- If an error leaves nothing to render (such as a line over docutils' length limit), the error is shown instead of an empty document.
- Section titles and subtitles keep their inline markup (bold, literals, links).
- Footnotes now appear in a "Footnotes" panel, separate from the `.. footer::` directive's "Footer" panel; the `.. header::` panel is titled "Header" instead of "caption".
- Fix option lists ending each option group with a stray separator (`-x, --extra, `).
- Support `\mathbb{...}` and font commands such as `\mathrm{...}` and `\text{...}` in math, and stop symbol names matching inside longer commands (`\to` in `\top`).
- Support `.. versionremoved::` and the unprefixed Sphinx object directives (`.. function::`, `.. describe::`, `.. option::`, `.. envvar::` and others).
- Glossary entries with several terms are parsed like Sphinx: each term gets its own line above the shared definition.
- Object descriptions with no body no longer show an empty row.
- Fix the CLI's file-error panel showing raw `[bold red]` markup.
- Docs: the limitations page said the Python API shows errors by default; it hides them, like the CLI.
- `RestructuredText` now reports its real width to Rich, so a short document in a table cell or in `Columns` no longer takes the whole line.
- Fix tables dropping every header row after the first (`:header-rows: 2` and up), and keep inline markup in header cells.
- `:emphasize-lines:` now counts from the first line of the block when `:lineno-start:` is set, as in Sphinx, and `:lineno-start:` turns on line numbers.
- Drop a leading byte-order mark instead of rendering it inside the first title.
- Fix a block-level image running into the following paragraph.
- In compact admonition style, an admonition whose body starts with a list or table puts its label on its own line instead of running into the first item.
- Keep line breaks in the docinfo `:Address:` field.
- Math: drop `\begin{...}`/`\end{...}` and `&` alignment marks, turn `\\` row breaks into new lines, and render escaped characters such as `\%` and `\&`.
- Security: with `allow_file_access=True`, `csv-table` and `raw` read any file the process could open through `:file:` (for example `/etc/passwd`) and fetched `:url:` over the network. `:file:` now follows the same rule as `include` (inside the document's directory, symlinks resolved), and `:url:` is refused.
- Security: with `sphinx_compat=False`, `include` fell back to docutils' unguarded version, which reads paths outside the document's directory. The guarded `include` is now used in every render.
- `include` is now docutils' own directive behind the same checks, so section titles in included files are rendered (they were dropped), and `:literal:`, `:code:`, `:start-after:`, `:end-before:`, `:number-lines:` and `:tab-width:` work. Circular includes are reported instead of recursing. A nested include may reach files elsewhere inside the root document's directory.
- `literalinclude` supports `:pyobject:`, `:start-after:`/`:end-before:`, `:start-at:`/`:end-at:`, `:dedent:`, `:prepend:`/`:append:`, `:emphasize-lines:`, `:lineno-start:`, `:lineno-match:` and `:caption:`, and picks the lexer from the file name when `:language:` is not given.
- Code, literal and raw panels no longer end with a blank row when the content ends with a newline.
- Sphinx cross-reference roles honour `~` (show the last name only), `!` (no link) and a leading `.`.
- `.. toctree:: :hidden:` renders nothing.
- Support `.. todo::` (as a "Todo" admonition) and `.. ifconfig::` (content shown); `sectionauthor`, `moduleauthor`, `codeauthor` and `todolist` are accepted silently.
- `<script>` and `<style>` contents are dropped when raw HTML is stripped.
- A block quote inside a list item, definition or quote gets a blank line before it.
- Panel titles that are too wide for the panel (long Python signatures, admonition or topic titles) are shown in full at the top of the panel body instead of being cut off at the border.
- A document inside a table cell or other layout is parsed once instead of twice (the result of measuring it is reused for rendering).
- CLI: `--width` must be a whole number of at least 1 (0 or a negative width printed nothing and exited successfully). A wrong or unknown `--encoding` is reported in an error panel instead of a traceback. `--html-width` takes a CSS length (a bare number means pixels) and rejects anything else, which was pasted into the page's CSS as-is. The parse, output and export error panels no longer show raw `[bold red]` markup.
- Docs: the styling guide's runtime example used `console.push_style()`, which does not exist in Rich (it now uses `push_theme()`), and its theme-file example was JSON, which `Theme.read()` cannot load (it is now an INI file). Documented the `subtitle`, `docinfo_title`, `citation`, `figure_legend`, `soft_deprecated`, `availability` and `impl_detail` style names.
- CLI: output to a terminal is coloured without `-c`. Leaving out `-c` passed `force_terminal=False` to Rich, which then treated the terminal as a pipe and printed no colour.
- CLI: `-r`/`--wrap` never did anything, since long lines always wrap. It is still accepted, and its help now says it has no effect.
- `requires-python = ">=3.9"` is now declared, and the Python 3.8 classifier is gone. The bundled docutils needs 3.9, so pip no longer installs rich-rst on 3.8, where it failed at import.
- `RSTVisitor` subclasses now see the handlers registered on their parents. Registering on a subclass used to give it an empty registry that hid them, and `Subclass.registered(...)` left that empty registry behind. A subclass's own registration still takes precedence, and unregistering it falls back to the parent's.
- A numbered toctree no longer numbers an entry `0.1.` when its path parent (`guide/` for `guide/api`) is not listed above it, as in a `:reversed:` toctree; such an entry is a top-level item.
- Docs: corrected style defaults (`text`, `abbreviation`, `acronym`), removed the unused `py_desc` name, listed the 18 missing `py_desc.*`/`js_desc.*` names and the names built at render time, and fixed several statements about `hlist`, math, `include`, `literalinclude` and the extension API that no longer matched the code. Links to the Rich and Python docs work again (intersphinx was configured but not enabled). The demo page and HTML snapshots are regenerated from the current renderer.
- `:guilabel:` and `:menuselection:` drop the `&` accelerator marker as Sphinx does (``:guilabel:`&Cancel` `` shows `Cancel`) and show `&&` as `&`. `:guilabel:` also shows its text as written instead of treating `~`, `.`, `!` or `<target>` as cross-reference syntax.

### [0.1.0]

- Initial Release

### [0.2.0]

- Added a command line interface

## [0.2.1], [0.2.2]

- Small documentation fixes

## [0.2.3]

- Fixed a bug with images without alt not being shown


## [0.2.5]

- Add `code_theme` parameter support for code blocks

## [1.0.0]

- Add support for most of the elements possible

## [1.0.1]

- Add support for the rubric element
- Fix a but where the error message wasn't parsed properly and therefore the parser crashed
- Fix system messages showing up twice
- Fix math blocks not having new lines

## [1.1.0]

### New Features

- Add support for acronym
- Add support for attribution
- Add support for citations and citation references
- Add support for decoration
- Add support for footers
- Add support for headers
- Add support for footnotes
- Add support for more elements in definition lists and improve formatting
- Add subscript and superscript support for some letters and symbols
- Add support for pending
- Add support for raw

- Add custom default lexer support
- Add support for guessing the lexer
### CLI

- Add code theme argument
- Add support for html output

### Docs

- Add demos to the demos folder
- Specify that caption is not possible
- Specify that figures are not supported

### Bugs

- Fix a bug where newlines weren't replaced with spaces as they should be
- Also get lexer name from format for literal codeblocks

## [1.1.1]

- Fix default lexer not being used sometimes
- Improve formatting for html with raw tag
- Add hide-error option for the CLI

## [1.1.2]

- Admonitions are now shown inside panels
- Fields are now shown inside tables
- Default value for guess_lexer is now False

## [1.1.3]

### Bugs

- Change caution style from `white on red` to just `red`
- Fix line breaks for enumerated lists and bullet lists

### New Features

- Add a filename parameter to the `RestructuredText` class
- Add another alias `reST`

### CLI

- Add new parameter for setting custom html width for word wrapping
- Add custom html layout for custom selection color, max width and font
- System messages now use the file name instead of `<string>`

## [1.1.4]

- Fix text being truncated (https://github.com/wasi-master/rich-rst/issues/1)
- Doctest blocks now use the `pycon` lexer rather than the default `python` lexer since the `pycon` lexer is especially made for console sessions

## [1.1.5]

- Fix a debug print message showing up
- Fix paragraphs not having adequate separation
- Fix code blocks having too much separation

## [1.1.6]

- Fix a issue where if a document started with bare text (not headers) then it would crash

## [1.1.7]

- Fix entire text being showed as a inline codeblock when only the first text is
- Fix https://github.com/Textualize/rich-cli/issues/31

## [1.2.0]

- Add Hyperlink Support
- Add python 3.11 and 3.12 classifiers
- Add UTF-8 header
- Add rich as a dependency
- Refactor __main__.py
- Fix too many arguments to unpack when visiting block quote

## [1.3.0]

- Fix docutils/optparse deprecation warnings
- No trailing newline by
- Add initial unit testing infrastructure

## [1.3.1]

- Remove trailing empty Text() objects that get displayed as newlines.

## [1.3.2]

- Convert to pyproject.toml, use setuptools_scm to manage version.
- Add support for common sphinx roles.
[maintenance] update expected test vectors
- Update the test expectations for Docutils 0.22

## [2.0.0]

### Highlights

- Vendored `docutils` into `rich_rst` and removed the external dependency.
- Expanded reStructuredText coverage, including better handling of all types of tables, figures, docinfo, code-blocks, lists, block quotes, footnotes, headings, and highlights.
- Added stronger Sphinx compatibility (`sphinx_compat=True`) with broad directive/role support, including better Python domain directive handling.
- Added and improved export/rendering helpers (`render_to_string`, `render_to_html`, `render_to_svg`) and visitor extension APIs (`register_visitor` decorator usage plus unregister/list helpers).
- Improved include/literalinclude behavior with safer include handling and richer `literalinclude` options (`:lines:`, `:language:`, `:linenos:`, `:encoding:`).

### CLI and API

- Replaced `hide_errors` with `show_errors` and added line-number support for code rendering.
- Added `--version`, `-o/--output`, `--html-theme`, and `--list-html-themes` CLI options.
- Fixed HTML export structure and related `--save-html` formatting issues.

### Stability

- Fixed multiple rendering edge cases and regressions in nested lists/quotes, definition-list classifiers, image links, and Sphinx role escaping.
- Improved vendoring reliability and updated tests/documentation to match new behavior.

## [2.0.2]

- Fix a bug with incorrect rendering for bullet lists

## [2.0.3]

- Include custom pytest fixtures in sdist

## [2.1.0]

- New -S short flag - Shorter alias for HTML export (e.g., rich-rst file.rst -S out.html)
- New -d, --debug flag - Enable debug logging for troubleshooting parsing and rendering issues
- Improved error messages — Structured, color-formatted error output with actionable guidance
- Better exception context and recovery hints
- Better help text — Clearer descriptions of all CLI options and defaults

## [2.2.0]

### Security

- Fix arbitrary local file read through `.. literalinclude::`, which accepted absolute and `../` paths ([GHSA-qf6c-j2qx-p22r](https://github.com/wasi-master/rich-rst/security/advisories/GHSA-qf6c-j2qx-p22r)).
- Fix arbitrary local file read through `.. raw::` with `:file:` or `:url:` ([GHSA-qx2q-xxw7-587f](https://github.com/wasi-master/rich-rst/security/advisories/GHSA-qx2q-xxw7-587f)). The same fix covers `.. csv-table::` with `:file:` or `:url:` and the docutils `include` directive used when `sphinx_compat=False`.
- `include` and `literalinclude` now resolve symlinks before checking that a path stays inside the source document's directory.
- Thanks to @oss-security-shopify for reporting both issues.

### Breaking Changes

- Directives that read other files (`include`, `literalinclude`, and `raw`/`csv-table` with `:file:` or `:url:`) are now **disabled by default**. Pass the new `allow_file_access=True` option (CLI: `--allow-file-access`) to enable them for trusted markup.

### New Features

- Add `allow_file_access` option to `RestructuredText` and `--allow-file-access` CLI flag.
- Add support for the `parsed-literal` directive, keeping inline markup inside the literal block.
- Add support for sidebar subtitles (`:subtitle:`).
- Better docinfo rendering: the table has a title, author lists render as lists, and inline markup in field values is preserved.
- Python domain `attribute`/`property`/`data` entries show their `:type:` and `:value:` in the title.
- Details of Python domain objects render as a plain list instead of a table.
- Math blocks with a `:label:` show it in the panel title.

### Fixes

- Fix admonitions with a background color (such as `attention` and `danger`) not filling the panel body.
- Fix admonition content inheriting the panel's style.
- Fix extra blank lines at the end of admonitions and other panels.
- Fix extra blank lines at the end of table-of-contents lists.
- Fix `epigraph`, `highlights`, and `pull-quote` ignoring the `:class:` option.
- Fix headers and footers losing inline markup, and support `|page|` substitutions in them.
- Fix man pages being generated in the wrong section (thanks @r0x0d, #61).
