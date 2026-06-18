import compileall
import os
import subprocess
import sys


def main() -> int:
    src_path = os.path.abspath("src")
    env = os.environ.copy()
    env["PYTHONPATH"] = src_path + os.pathsep + env.get("PYTHONPATH", "")
    if not compileall.compile_dir("src", quiet=1):
        return 1
    return subprocess.call([sys.executable, "-m", "pytest"], env=env)


if __name__ == "__main__":
    raise SystemExit(main())

