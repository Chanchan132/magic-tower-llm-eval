"""Use the same replay and grouping protocol as RC2 with a distinct log format."""
from functools import partial

from ..rc2 import study
from . import engine

SCHEMA = engine.SCHEMA
run = partial(study.run, rules=engine)
verify = partial(study.verify, rules=engine)
summarize = partial(study.summarize, rules=engine)
