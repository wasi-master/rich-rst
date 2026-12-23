"""Speed-ups for the vendored docutils that leave its behaviour unchanged.

They live here rather than in ``_vendor`` so that re-vendoring docutils keeps
them.
"""

import threading
from typing import Any, Dict, List, Sequence, Tuple

from rich_rst._vendor.docutils import statemachine

# Each parse starts a state machine that builds every state, and each state
# turns its transition list into (pattern, bound method, next state) tuples,
# looking every pattern and method up by name again.  The answer only depends
# on the state class and its (class-level) transition list, so the first build
# for a class is remembered as (name, pattern, function, next state), and later
# states of that class only bind the functions to themselves.  That takes about
# a tenth off the time a short document takes to parse.
#
# The lists are class attributes, so they are keyed by identity (hashing their
# contents on every call cost about what the cache saved).  Each entry keeps the
# list itself, so its id cannot be reused by another list, and a list that was
# changed in place since is noticed and rebuilt.
_TransitionSpec = Tuple[Sequence[Any], Tuple[Any, ...], List[str], List[Tuple[str, Any, Any, str]]]
_transition_specs: Dict[Tuple[type, int], _TransitionSpec] = {}
_transition_specs_lock = threading.Lock()
_original_make_transitions = statemachine.State.make_transitions


def _cached_make_transitions(
    self: Any, name_list: Sequence[Any]
) -> Tuple[List[str], Dict[str, Any]]:
    key = (type(self), id(name_list))
    spec = _transition_specs.get(key)
    if (
        spec is not None
        and spec[0] is name_list
        and (type(name_list) is tuple or spec[1] == tuple(name_list))
    ):
        names, items = spec[2], spec[3]
        return list(names), {
            name: (pattern, function.__get__(self), next_state)
            for name, pattern, function, next_state in items
        }

    names, transitions = _original_make_transitions(self, name_list)
    items = []
    for name, (pattern, method, next_state) in transitions.items():
        function = getattr(method, '__func__', None)
        if function is None or getattr(method, '__self__', None) is not self:
            # Not an ordinary method of this state: build it every time.
            return names, transitions
        items.append((name, pattern, function, next_state))
    with _transition_specs_lock:
        _transition_specs[key] = (name_list, tuple(name_list), list(names), items)
    return names, transitions


def install() -> None:
    """Swap in the cached ``State.make_transitions`` (idempotent)."""
    statemachine.State.make_transitions = _cached_make_transitions  # type: ignore[method-assign]
