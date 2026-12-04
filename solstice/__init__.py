"""DST-correct recurrence engine.

Occurrences are generated in local wall-clock time and then resolved to
absolute instants, so a 09:00 daily meeting stays at 09:00 across DST.
Times that do not exist (spring-forward gap) shift forward; times that
occur twice (fall-back overlap) fire once, at the first instant.
"""

from .rrule import Occurrence, Rule, occurrences, parse, resolve

__all__ = ["Occurrence", "Rule", "occurrences", "parse", "resolve"]
