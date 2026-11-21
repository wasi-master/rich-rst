"""Per-parse isolation of docutils' global directive and role registries.

docutils keeps directives and roles in module-level dicts. rich-rst adds its
Sphinx-compatibility entries to those dicts, and documents add their own
(``.. role::`` stores the new role in a module-level cache). Without care, that
state leaks between documents: a ``sphinx_compat=False`` render would still see
Sphinx roles registered by an earlier render, and a role defined in one
document would be usable in the next.

:func:`parse_scope` serialises parsing, hides the Sphinx entries when
``sphinx_compat`` is off, and restores every registry afterwards, so each
document starts from the same state. Registrations made by user code outside a
parse (for example ``register_directive("my-callout", ...)``) are kept.
"""

import contextlib
import threading
from typing import Any, Dict, Iterator, List, Tuple

import rich_rst._vendor.docutils.parsers.rst.directives as _directives_mod
import rich_rst._vendor.docutils.parsers.rst.languages.en as _en
import rich_rst._vendor.docutils.parsers.rst.roles as _roles_mod

_MISSING = object()
_lock = threading.RLock()


def _registries() -> List[Dict[str, Any]]:
    registries = [_directives_mod._directives, _roles_mod._role_registry, _roles_mod._roles]
    for attr in ('directives', 'roles'):
        mapping = getattr(_en, attr, None)
        if isinstance(mapping, dict):
            registries.append(mapping)
    return registries


# The always-on directives are part of the baseline, so a
# ``sphinx_compat=False`` render keeps them (they carry the file-access guard).
from rich_rst._directives import _register_core_directives  # noqa: E402

_register_core_directives()

# Registry contents before the Sphinx-compatibility registration.
_pristine: List[Dict[str, Any]] = [dict(registry) for registry in _registries()]
# For each registry, the keys rich-rst's Sphinx registration added or changed,
# mapped to the value they had before (or _MISSING).
_compat_changes: List[Dict[str, Any]] = []


def _ensure_sphinx_registered() -> None:
    from rich_rst import _directives, _roles

    if _compat_changes:
        return
    already = _directives._sphinx_directives_registered or _roles._sphinx_roles_registered
    # Diff against the current state when we are the ones registering, so
    # user registrations made since import are not mistaken for ours.
    baseline = _pristine if already else [dict(registry) for registry in _registries()]
    _roles._register_sphinx_roles()
    _directives._register_sphinx_directives()
    for before, registry in zip(baseline, _registries()):
        changes = {}
        for key, value in registry.items():
            old = before.get(key, _MISSING)
            if old is not value:
                changes[key] = old
        _compat_changes.append(changes)


def _hide_compat_entries() -> None:
    from rich_rst import _directives, _roles

    if not (_directives._sphinx_directives_registered or _roles._sphinx_roles_registered):
        return
    if not _compat_changes:
        # Registered by a direct call to the _register_* helpers rather than
        # through parse_scope: fall back to the import-time snapshot.
        _ensure_sphinx_registered()
    for changes, registry in zip(_compat_changes, _registries()):
        for key, old in changes.items():
            if old is _MISSING:
                registry.pop(key, None)
            else:
                registry[key] = old


@contextlib.contextmanager
def parse_scope(sphinx_compat: bool) -> Iterator[None]:
    """Run a docutils parse with isolated directive/role registries."""
    with _lock:
        if sphinx_compat:
            _ensure_sphinx_registered()
        snapshots: List[Tuple[Dict[str, Any], Dict[str, Any]]] = [
            (registry, dict(registry)) for registry in _registries()
        ]
        try:
            if not sphinx_compat:
                _hide_compat_entries()
            yield
        finally:
            for registry, snapshot in snapshots:
                registry.clear()
                registry.update(snapshot)
