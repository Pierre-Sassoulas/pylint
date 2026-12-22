import subprocess
import sys
import tempfile

SRC = '''"""Doc."""
import sys


def f(x):
    """Doc."""
    match x:
        case 1 if sys.exit(1):
            pass
        case _:
            pass
    print("reachable")
'''

with tempfile.TemporaryDirectory() as d:
    with open(d + "/mod.py", "w", encoding="utf-8") as fh:
        fh.write(SRC)
    out = subprocess.run(
        [sys.executable, "-m", "pylint", "--disable=all", "--enable=unreachable", "mod.py"],
        capture_output=True,
        text=True,
        cwd=d,
        check=False,
    ).stdout
print(out)
