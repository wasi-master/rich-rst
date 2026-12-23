"""The style names rich-rst looks up, with their default values.

Every element is drawn with a style looked up by name on the console, such as
``restructuredtext.inline_codeblock``.  A name missing from the console's
theme falls back to the default listed here.  To restyle rich-rst, define the
names you want to change in a :class:`rich.theme.Theme`::

    from rich.console import Console
    from rich.theme import Theme

    console = Console(theme=Theme({"restructuredtext.inline_codeblock": "bold cyan"}))

Object descriptions also use per-type names built from the domain and object
type, such as ``restructuredtext.py_desc.function`` or
``restructuredtext.cpp_desc.class`` (and ``...signature.type`` and friends for
other domains), and ``.. role::`` classes use ``restructuredtext.inline.<class>``.
"""

from typing import Dict

from rich.theme import Theme

from rich_rst._terminal import LIGHT_STYLE_DEFAULTS, light_default

#: Default style for each style name, as used on a dark background.
DEFAULT_STYLES: Dict[str, str] = {
    'restructuredtext.abbreviation': 'underline',
    'restructuredtext.acronym': 'underline',
    'restructuredtext.admonition': 'bold white',
    'restructuredtext.attention': 'bold black on yellow',
    'restructuredtext.availability': 'bold blue',
    'restructuredtext.blockquote_attribution_marker': 'bright_magenta',
    'restructuredtext.blockquote_attribution_text': 'grey89',
    'restructuredtext.blockquote_text': 'white',
    'restructuredtext.bullet_list_marker': 'bold yellow',
    'restructuredtext.bullet_list_text': 'none',
    'restructuredtext.caption': 'bold',
    'restructuredtext.caution': 'red',
    'restructuredtext.centered': 'bold',
    'restructuredtext.citation': 'none',
    'restructuredtext.citation_border': 'grey74',
    'restructuredtext.citation_reference': 'grey74',
    'restructuredtext.classifier_style': 'cyan',
    'restructuredtext.danger': 'bold white on red',
    'restructuredtext.definitions_style': 'none',
    'restructuredtext.deprecated': 'bold yellow',
    'restructuredtext.deprecated_removed': 'bold red',
    'restructuredtext.docinfo_title': 'bold',
    'restructuredtext.emphasis': 'italic',
    'restructuredtext.enumerated_list_marker': 'bold yellow',
    'restructuredtext.enumerated_text': 'none',
    'restructuredtext.error': 'bold red',
    'restructuredtext.field_name': 'bold',
    'restructuredtext.field_value': 'none',
    'restructuredtext.figure_border': 'blue',
    'restructuredtext.figure_legend': 'dim',
    'restructuredtext.footer': 'none',
    'restructuredtext.footer_border': 'grey74',
    'restructuredtext.footnote': 'none',
    'restructuredtext.footnote_border': 'grey74',
    'restructuredtext.footnote_reference': 'grey74',
    'restructuredtext.glossary': 'bold',
    'restructuredtext.hint': 'yellow',
    'restructuredtext.hr': 'yellow',
    'restructuredtext.impl_detail': 'bold magenta',
    'restructuredtext.important': 'bold blue',
    'restructuredtext.inline_codeblock': 'grey78 on grey7',
    'restructuredtext.js_desc.signature.keyword': 'bright_cyan',
    'restructuredtext.js_desc.signature.name': 'bold',
    'restructuredtext.js_desc.signature.namespace': 'magenta',
    'restructuredtext.js_desc.signature.number': 'green',
    'restructuredtext.js_desc.signature.operator': 'bold yellow',
    'restructuredtext.literal_block_border': 'grey58',
    'restructuredtext.literalinclude': 'grey58',
    'restructuredtext.math': 'italic',
    'restructuredtext.note': 'bold white',
    'restructuredtext.option_argument': 'none',
    'restructuredtext.option_child_text_separator': 'none',
    'restructuredtext.option_description': 'none',
    'restructuredtext.option_string': 'none',
    'restructuredtext.problematic': 'none',
    'restructuredtext.py_desc.meta_name': 'bold',
    'restructuredtext.py_desc.meta_value': 'none',
    'restructuredtext.py_desc.param_name': 'bold',
    'restructuredtext.py_desc.param_type': 'cyan',
    'restructuredtext.py_desc.returns': 'none',
    'restructuredtext.py_desc.section': 'bold',
    'restructuredtext.py_desc.signature.arrow': 'bold yellow',
    'restructuredtext.py_desc.signature.bool': 'magenta',
    'restructuredtext.py_desc.signature.int': 'green',
    'restructuredtext.py_desc.signature.name': 'bold',
    'restructuredtext.py_desc.signature.self_and_cls': 'bright_magenta',
    'restructuredtext.py_desc.signature.type': 'cyan',
    'restructuredtext.py_desc.title_prefix': 'bold',
    'restructuredtext.reference': 'blue underline on default',
    'restructuredtext.reference_url': 'dim',
    'restructuredtext.rubric': 'bold',
    'restructuredtext.seealso': 'bold white',
    'restructuredtext.soft_deprecated': 'bold bright_yellow',
    'restructuredtext.strong': 'bold',
    'restructuredtext.subscript': 'none',
    'restructuredtext.substitution_reference': 'none',
    'restructuredtext.subtitle': 'bold',
    'restructuredtext.superscript': 'none',
    'restructuredtext.table_cell': 'none',
    'restructuredtext.table_header': 'bold',
    'restructuredtext.table_stub': 'bold',
    'restructuredtext.table_title': 'italic',
    'restructuredtext.term_style': 'none',
    'restructuredtext.text': 'default not bold not italic not underline',
    'restructuredtext.tip': 'bold green',
    'restructuredtext.title.level.1': 'bold',
    'restructuredtext.title.level.2': 'bold',
    'restructuredtext.title.level.3': 'bold underline',
    'restructuredtext.title.level.4': 'bold',
    'restructuredtext.title.level.5': 'underline',
    'restructuredtext.title.level.6': 'italic',
    'restructuredtext.title_reference': 'italic',
    'restructuredtext.toctree': 'bold cyan',
    'restructuredtext.topic': 'bold cyan',
    'restructuredtext.versionadded': 'bold green',
    'restructuredtext.versionchanged': 'bold cyan',
    'restructuredtext.versionremoved': 'bold red',
    'restructuredtext.warning': 'bold yellow',
}

#: The same names with the values used for ``background="light"``.
LIGHT_STYLES: Dict[str, str] = {
    name: LIGHT_STYLE_DEFAULTS.get(name, light_default(value))
    for name, value in DEFAULT_STYLES.items()
}

#: :data:`DEFAULT_STYLES` as a :class:`rich.theme.Theme`, a starting point for your own theme.
DEFAULT_THEME = Theme(DEFAULT_STYLES)

#: :data:`LIGHT_STYLES` as a :class:`rich.theme.Theme`.
LIGHT_THEME = Theme(LIGHT_STYLES)
