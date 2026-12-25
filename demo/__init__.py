"""A gated treasury desk, in front of a language model that proposes the moves.

Importing this package locates the framework before anything else imports ``gps``: the
demo borrows the gate, it does not carry one.
"""

from . import framework  # noqa: F401  - puts the framework package on sys.path
