import os
import sys


def check_tree(root, scandir=os.scandir, read=None):
    if read is None:
        def read(path):
            with open(path, "rb") as stream:
                return stream.read()

    def walk(path, is_root):
        for entry in scandir(path):
            if entry.is_symlink() or entry.name == "__pycache__":
                return False
            if entry.is_dir(follow_symlinks=False):
                if not (is_root and entry.name == ".git") and not walk(entry.path, False):
                    return False
            else:
                try:
                    data = read(entry.path)
                    if b"\0" in data:
                        return False
                    data.decode("utf-8")
                except (OSError, UnicodeError):
                    return False
        return True

    try:
        return walk(root, True)
    except OSError:
        return False


if __name__ == "__main__":
    if not check_tree("."):
        print("project tree check failed", file=sys.stderr)
        raise SystemExit(1)
