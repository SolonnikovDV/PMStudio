import os
import subprocess
import sys


def main() -> int:
    env = os.environ.copy()
    src_path = os.path.abspath("src")
    env["PYTHONPATH"] = src_path + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.call([sys.executable, "-m", "pytest"], env=env)


if __name__ == "__main__":
    raise SystemExit(main())

