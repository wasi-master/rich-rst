"""Tests for docstring rendering: RestructuredText.from_docstring and rich_rst.help."""

import io
import json

import pytest
from rich.console import Console

import rich_rst
from rich_rst import RestructuredText
from rich_rst._docstring import convert_docstring, docstring_to_rst


def render(obj, **kwargs):
    return RestructuredText.from_docstring(obj, **kwargs).render_to_string(width=100)


def google_function(a, *args, b: int = 2, **kwargs):
    """Compute things.

    Args:
        a (str): The first value.
            Continues here.
        *args: Extra values.
        b: The b value.
        **kwargs: Options.

    Returns:
        int: The count of things.

    Raises:
        ValueError: If a is bad.

    Example:
        >>> google_function("x")
        2

    Note:
        Be careful.
    """


def numpy_function(x, y):
    """Add two numbers.

    Parameters
    ----------
    x, y : float
        The inputs.

    Returns
    -------
    float
        The sum.

    Raises
    ------
    TypeError
        If the inputs are not numbers.

    See Also
    --------
    math.fsum : Accurate floating-point sum.
    """


class Widget:
    """A widget.

    Attributes:
        size (int): How big it is.
    """

    def __init__(self, size):
        self.size = size

    def grow(self, by=1):
        """Grow the widget.

        Yields:
            int: Each new size.
        """

    @property
    def area(self):
        """The area."""
        return self.size**2


async def fetch(url):
    """Fetch a URL."""


def undocumented(x):
    pass


# ── Google style ──────────────────────────────────────────────────────────────


def test_google_sections_become_api_sections():
    out = render(google_function)
    assert "[function]" in out
    assert "google_function(a, *args, b: int = 2, **kwargs)" in out
    assert "Parameters" in out
    assert "a: str" in out
    assert "The first value. Continues here." in out
    assert "*args" in out and "**kwargs" in out
    assert "Returns" in out and "int: The count of things." in out
    assert "Raises" in out and "ValueError: If a is bad." in out
    assert "Args:" not in out


def test_google_example_and_note():
    out = render(google_function)
    assert "Example" in out
    assert '>>> google_function("x")' in out
    assert "Note" in out and "Be careful." in out


def test_star_args_are_not_parsed_as_emphasis():
    rst = RestructuredText.from_docstring(google_function)
    assert not [d for d in rst.diagnostics() if d.level >= 2]


# ── NumPy style ───────────────────────────────────────────────────────────────


def test_numpy_sections():
    out = render(numpy_function)
    assert "x: float" in out and "y: float" in out
    assert "The inputs." in out
    assert "float: The sum." in out
    assert "TypeError: If the inputs are not numbers." in out
    assert "See Also" in out and "math.fsum" in out and "Accurate floating-point sum." in out
    assert "----------" not in out


def test_numpy_named_return_value():
    text = """Do it.

    Returns
    -------
    total : int
        The total.
    """
    rst = convert_docstring(__import__("inspect").cleandoc(text))
    assert ":returns: **total** -- The total." in rst
    assert ":rtype: int" in rst


# ── objects ───────────────────────────────────────────────────────────────────


def test_class_signature_and_attributes():
    out = render(Widget)
    assert "[class]" in out
    assert "Widget(size)" in out
    assert "Attributes" in out and "size: int" in out and "How big it is." in out


def test_method_drops_self_and_shows_yields():
    out = render(Widget.grow)
    assert "[method]" in out
    assert "Widget.grow(by=1)" in out
    assert "Yields" in out and "int: Each new size." in out


def test_bound_method():
    out = render(Widget(3).grow)
    assert "[method]" in out
    assert "grow(by=1)" in out


def test_property():
    out = render(Widget.area)
    assert "[property]" in out
    assert "The area." in out


def test_async_function():
    rst = docstring_to_rst(fetch)
    assert ":async:" in rst


def test_module():
    out = render(json)
    assert out.splitlines()[1].strip("║ ") == "json"
    assert "JSON" in out


def test_builtin_function():
    out = render(json.dumps)
    assert "json.dumps(obj" in out
    assert "Serialize" in out


def test_undocumented_object():
    out = render(undocumented)
    assert "undocumented(x)" in out
    assert "No documentation." in out


def test_signature_can_be_turned_off():
    out = render(google_function, signature=False)
    assert "[function]" not in out
    assert "Compute things." in out


def test_without_sphinx_compat_signature_is_a_literal():
    out = render(google_function, sphinx_compat=False)
    assert "google_function(a, *args" in out
    assert "[function]" not in out


def test_docstring_string():
    out = render(
        """Summary line.

        Args:
            x: The x.
        """
    )
    assert "Summary line." in out
    assert "x" in out and "The x." in out
    assert "Args:" not in out


def test_filename_names_the_object():
    rst = RestructuredText.from_docstring(google_function)
    assert rst.filename == f"<docstring of {__name__}.google_function>"


def test_kwargs_reach_the_constructor():
    rst = RestructuredText.from_docstring(google_function, show_errors=True, background="light")
    assert rst.show_errors is True
    assert rst.background == "light"


# ── convert_docstring ─────────────────────────────────────────────────────────


def test_rst_format_leaves_text_alone():
    text = "Args:\n    x: y"
    assert convert_docstring(text, "rst") == text


def test_google_format_ignores_numpy_sections():
    text = "Parameters\n----------\nx : int\n    X."
    assert convert_docstring(text, "google") == text


def test_unknown_format_rejected():
    with pytest.raises(ValueError, match="docstring_format"):
        convert_docstring("x", "javadoc")


def test_header_without_indented_body_is_not_a_section():
    text = "Note:\nthis is just prose."
    assert convert_docstring(text) == text


def test_literal_blocks_are_not_converted():
    text = "Example::\n\n    Args:\n        x: not a section\n\nDone."
    assert convert_docstring(text) == text


def test_return_description_without_type():
    rst = convert_docstring("Returns:\n    The result: something.")
    assert ":returns: The result: something." in rst
    assert ":rtype:" not in rst


# ── rich_rst.help ─────────────────────────────────────────────────────────────


def test_help_prints_to_console():
    console = Console(file=io.StringIO(), width=100)
    rich_rst.help(numpy_function, console=console)
    out = console.file.getvalue()
    assert "numpy_function(x, y)" in out
    assert "Add two numbers." in out


def test_help_not_in_star_exports():
    assert "help" not in rich_rst.__all__
