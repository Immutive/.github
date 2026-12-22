"""Read the versioned policy destination. Fail before enabling either writer."""
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "policy" / "target.txt"


def read(path=SOURCE):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular policy/target.txt")
    value = path.read_bytes()
    for target in ("legacy", "monorepo"):
        if value in (target.encode(), (target + "\n").encode(), (target + "\r\n").encode()):
            return target
    raise ValueError("Expected one policy target, either monorepo or legacy")


if __name__ == "__main__":
    print("target=" + read())
