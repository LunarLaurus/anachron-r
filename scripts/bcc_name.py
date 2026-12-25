"""Print the name of the native program built from a Borland BCC32.EXE: bcc + its version digits + "-r".

usage: python3 -I scripts/bcc_name.py BORLAND_DIR/BIN/BCC32.EXE
The version is the one the compiler prints in its banner ("Borland C++ 4.52 for Win32" gives bcc452-r, "5.5.1" gives
bcc551-r). Some releases carry the banner whole; others build it at run time from a version string stored on its own
(4.52 stores "4.52" between two NUL bytes, and also holds an unrelated padded "Borland C++ 4.5"), so the banner is
looked for first and the lone version string second. Exits 1, printing nothing on stdout, when neither gives one answer.
"""
import re
import sys

BANNER = re.compile(rb"Borland C\+\+ (\d+\.\d+(?:\.\d+)?) for Win32")
LONE_VERSION = re.compile(rb"\x00(\d\.\d{1,2}(?:\.\d)?)\x00")


def version(raw: bytes) -> str:
    """Return the version BCC32 prints, or "" when the file does not say it unambiguously."""
    found = {m.group(1) for m in BANNER.finditer(raw)}
    if not found:
        found = {m.group(1) for m in LONE_VERSION.finditer(raw)}
    return found.pop().decode() if len(found) == 1 else ""


def main() -> int:
    """Print the program name for the BCC32.EXE named by the only argument."""
    if len(sys.argv) != 2:
        print("usage: bcc_name.py BCC32.EXE", file=sys.stderr)
        return 2
    with open(sys.argv[1], "rb") as f:
        v = version(f.read())
    if not v:
        print(f"{sys.argv[1]}: no single Borland C++ version in the file, so no name for the program", file=sys.stderr)
        return 1
    print("bcc" + v.replace(".", "") + "-r")
    return 0


if __name__ == "__main__":
    sys.exit(main())
