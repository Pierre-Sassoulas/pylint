import os
import sys
import tempfile
from io import StringIO

from pylint.lint import Run
from pylint.reporters.text import TextReporter

SRC = '''"""m"""


class C:
    """c"""

    def __enter__(self):
        return self

    def __exit__(self, /, exc_type, value, tb):
        return None
'''

d = tempfile.mkdtemp()
path = os.path.join(d, "mod.py")
with open(path, "w") as f:
    f.write(SRC)
out = StringIO()
Run(
    [path, "--disable=all", "--enable=unexpected-special-method-signature"],
    reporter=TextReporter(out),
    exit=False,
)
print("EXPECTED: no unexpected-special-method-signature for __exit__(self, /, exc_type, value, tb)")
res = out.getvalue().strip().replace(d + os.sep, "")
print("ACTUAL:", res or "no messages")
sys.exit(1 if "unexpected-special-method-signature" in res else 0)
