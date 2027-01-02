"""Hypothesis settings for every test here."""

from hypothesis import settings

# The same examples on every run, none timed or stored, so the gate gives one answer.
settings.register_profile("gate", database=None, deadline=None, derandomize=True, max_examples=200)
settings.load_profile("gate")
