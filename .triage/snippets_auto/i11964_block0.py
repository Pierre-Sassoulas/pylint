import os
import tempfile

from pylint.lint import Run
from pylint.reporters import CollectingReporter

src = """\
globals()["HOOKS"] = (None, None)


class Meta(type):
    setUp, tearDown = HOOKS


class Widget(metaclass=Meta):
    def start(self):
        self._value = 1
"""
path = os.path.join(tempfile.mkdtemp(), "a.py")
with open(path, "w") as f:
    f.write(src)

reporter = CollectingReporter()
Run(
    [path, "--disable=missing-docstring,undefined-variable", "--persistent=n", "--rcfile="],
    reporter=reporter,
    exit=False,
)
for msg in reporter.messages:
    print(msg.msg_id, msg.symbol)
