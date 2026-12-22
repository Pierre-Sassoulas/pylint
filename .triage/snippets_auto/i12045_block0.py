import tempfile
from pathlib import Path

from pylint.lint import Run
from pylint.reporters import CollectingReporter

SOURCE = """\
globals()["PAIR"] = (None, None)


class Meta(type):
    __get__, _unused = PAIR


class Deco(metaclass=Meta):
    def __init__(self, func):
        self.func = func


class Widget:
    @Deco
    def method(self):
        pass
"""

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp, "widget_mod.py")
    path.write_text(SOURCE, encoding="utf-8")
    reporter = CollectingReporter()
    Run([str(path), "--persistent=n", "--rcfile="], reporter=reporter, exit=False)

for msg in reporter.messages:
    if msg.symbol in {"astroid-error", "fatal"}:
        print(msg.msg_id, msg.symbol)
