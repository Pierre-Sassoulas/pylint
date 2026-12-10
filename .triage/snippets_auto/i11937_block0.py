import os
import tempfile
from io import StringIO

from pylint.lint import Run
from pylint.reporters.text import TextReporter

src = "import unittest\n\n\nclass T(unittest.TestCase):\n    pass\n\n\nunittest.makeSuite(T)\n"
path = os.path.join(tempfile.mkdtemp(), "a.py")
with open(path, "w") as f:
    f.write(src)

out = StringIO()
Run(
    [path, "--disable=all", "--enable=deprecated-method", "--py-version=3.11"],
    reporter=TextReporter(out),
    exit=False,
)
print("deprecated-method emitted:", "deprecated-method" in out.getvalue())
