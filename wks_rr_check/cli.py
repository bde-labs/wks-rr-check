import os
import sys

USAGE = "usage: wks-rr-check <file>"
_LIMIT = 4096
_S_IFMT = 0o170000
_S_IFREG = 0o100000


def _read_path(path: str) -> bytes:
    """Read at most 4096 bytes. A larger regular file is too-large and is not parsed."""
    fd = os.open(path, os.O_RDONLY)
    try:
        info = os.fstat(fd)
        if (info.st_mode & _S_IFMT) == _S_IFREG and info.st_size > _LIMIT:
            return b"\0" * (_LIMIT + 1)
        data = b""
        while len(data) < _LIMIT:
            chunk = os.read(fd, _LIMIT - len(data))
            if not chunk:
                break
            data += chunk
        return data
    finally:
        os.close(fd)


def read_file(path: str, opener=None) -> bytes:
    if opener is None:
        opener = _read_path
    return opener(path)


def number(token: bytes):
    if not 1 <= len(token) <= 3 or not token.isdigit():
        return None
    if len(token) > 1 and token.startswith(b"0"):
        return None
    value = int(token)
    return value if value <= 255 else None


def parse(data: bytes):
    if len(data) > 4096:
        return "too-large", None
    if data.endswith(b"\n"):
        data = data[:-1]
    if any(not (48 <= c <= 57 or 65 <= c <= 90 or 97 <= c <= 122 or c in (46, 32, 9)) for c in data):
        return "bad-shape", None
    tokens = [part for part in data.replace(b"\t", b" ").split(b" ") if part]
    if len(tokens) < 2:
        return "bad-shape", None
    if tokens[0].lower() == b"wks":
        return "bad-type", None
    groups = tokens[0].split(b".")
    if len(groups) != 4 or any(number(group) is None for group in groups):
        return "bad-address", None
    protocol = tokens[1].lower()
    if protocol == b"tcp":
        protocol_value = 6
    elif protocol == b"udp":
        protocol_value = 17
    else:
        protocol_value = number(protocol)
        if protocol_value is None:
            return "bad-protocol", None
    ports = []
    for token in tokens[2:]:
        port = number(token)
        if port is None:
            return "bad-port", None
        ports.append(str(port))
    result = "wks " + tokens[0].decode("ascii") + " " + str(protocol_value)
    if ports:
        result += " " + " ".join(ports)
    return None, result


def main(argv=None, opener=None, stdout=None, stderr=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if stdout is None:
        stdout = sys.stdout
    if stderr is None:
        stderr = sys.stderr
    if len(argv) == 1 and argv[0] in ("-h", "--help"):
        print(USAGE, file=stdout)
        return 0
    if len(argv) != 1 or argv[0].startswith("-"):
        print(USAGE, file=stderr)
        return 2
    try:
        data = read_file(argv[0], opener)
    except OSError:
        print("error unreadable", file=stderr)
        return 1
    error, result = parse(data)
    if error:
        print("error " + error, file=stderr)
        return 1
    print(result, file=stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
