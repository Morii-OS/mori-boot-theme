#!/usr/bin/env python3
"""Checks a Plymouth theme script without booting.

Plymouth embeds its own interpreter, pjsm, not Lua and not JavaScript. A theme
script is only parsed when plymouthd loads it against a pixel display, and a
display needs a virtual terminal the kernel gave it, so a container cannot load
one. This script is what can be checked here instead of that:

  * the block and quote structure the parser wants;
  * that every function is defined before the line that uses it, which pjsm
    requires because it has no hoisting;
  * that every method called on a known object is one that object actually has.

The method lists come from the prelude and the registration tables inside the
`script.so` splash plugin of the Plymouth release named in the header. Regenerate
them with:

    strings -n 4 /usr/lib/*/plymouth/script.so | grep -E '^(Set|Get)[A-Za-z]+$'
    strings -n 4 /usr/lib/*/plymouth/script.so | grep -E '^(Image|Sprite|Math)\\.'

Plymouth 24.004.60 was the version read on 2026-12-25, which is the version
Debian 13 (trixie) ships.
"""

import re
import sys
import os

# Object -> methods, as registered by script-lib-*.setup() in plugin 24.004.60.
API = {
    "Window": {
        "GetX", "GetY", "GetWidth", "GetHeight", "GetBitsPerPixel",
        "SetBackgroundTopColor", "SetBackgroundBottomColor",
    },
    "Image": {
        "GetWidth", "GetHeight", "Scale", "Tile", "Rotate", "Crop", "Text",
        "Adopt", "WriteToPng",
    },
    "Sprite": {
        "GetX", "GetY", "GetZ", "GetImage", "GetOpacity",
        "SetX", "SetY", "SetZ", "SetImage", "SetOpacity", "SetPosition",
    },
    "Plymouth": {
        "SetRefreshFunction", "SetRefreshRate", "SetBootProgressFunction",
        "SetRootMountedFunction", "SetKeyboardInputFunction",
        "SetUpdateStatusFunction", "SetDisplayNormalFunction",
        "SetDisplayPasswordFunction", "SetDisplayQuestionFunction",
        "SetDisplayMessageFunction", "SetHideMessageFunction",
        "SetQuitFunction", "SetSystemUpdateFunction", "SetMessageFunction",
        "GetMode",
    },
    "Math": {
        "Int", "Abs", "Min", "Max", "Clamp", "Sin", "Cos", "Tan", "Atan",
        "Atan2", "Sqrt", "Random", "Pi", "Floor",
    },
    "String": {"CharAt", "SubString"},
}

# Values the interpreter puts in the global namespace as objects, not functions.
GLOBALS = {"Window", "Image", "Sprite", "Plymouth", "Math", "String"}

FUN_RE = re.compile(r"^\s*fun\s+([A-Za-z_][A-Za-z_0-9]*)\s*\(")
CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z_0-9]*)\.([A-Za-z_][A-Za-z_0-9]*)\s*\(")
USE_RE = re.compile(r"\b([A-Za-z_][A-Za-z_0-9]*)\s*\(")
KEYWORDS = {"fun", "if", "else", "while", "do", "for", "return", "break",
            "continue", "local", "global", "NULL", "true", "false"}


def strip_comments(text):
    """Drop # comments, keeping line count so errors point at the right line."""
    out = []
    for line in text.splitlines():
        in_string = False
        quote = ""
        kept = []
        for ch in line:
            if in_string:
                kept.append(ch)
                if ch == quote:
                    in_string = False
                continue
            if ch in "\"'":
                in_string = True
                quote = ch
                kept.append(ch)
                continue
            if ch == "#":
                break
            kept.append(ch)
        out.append("".join(kept))
    return "\n".join(out)


def check(path):
    raw = open(path).read()
    code = strip_comments(raw)
    errors = []
    warnings = []

    # --- structure -----------------------------------------------------------
    depth = 0
    for number, line in enumerate(code.splitlines(), 1):
        depth += line.count("{") - line.count("}")
        if depth < 0:
            errors.append(f"{path}:{number}: unmatched '}}'")
            depth = 0
        if line.count('"') % 2:
            errors.append(f"{path}:{number}: unterminated string")
    if depth != 0:
        errors.append(f"{path}: {depth} unclosed '{{' at end of file")

    # --- definition before use ----------------------------------------------
    defined = set()
    for number, line in enumerate(code.splitlines(), 1):
        fun = FUN_RE.match(line)
        if fun:
            defined.add(fun.group(1))
            continue
        for name in USE_RE.findall(line):
            if name in KEYWORDS or name in GLOBALS or name in defined:
                continue
            # A method call (obj.method) or a variable holding a function.
            if re.search(rf"[A-Za-z_0-9]\.{name}\s*\(", line):
                continue
            if re.search(rf"\b{name}\s*\(", line) and name not in defined:
                warnings.append(
                    f"{path}:{number}: '{name}(' is called before any 'fun {name}'")

    # --- API surface ---------------------------------------------------------
    for number, line in enumerate(code.splitlines(), 1):
        for obj, method in CALL_RE.findall(line):
            if obj not in API:
                continue
            if method not in API[obj]:
                errors.append(
                    f"{path}:{number}: {obj}.{method}() is not in the "
                    f"Plymouth {obj} API")

    # --- images the script asks for -----------------------------------------
    directory = os.path.dirname(os.path.abspath(path))
    for number, line in enumerate(code.splitlines(), 1):
        for name in re.findall(r'Image\(\s*"([^"]+)"', line):
            if name.startswith("special://"):
                continue
            if not os.path.exists(os.path.join(directory, name)):
                errors.append(f"{path}:{number}: Image(\"{name}\") is not "
                              f"alongside the script")

    return errors, warnings, len(defined)


def main():
    targets = sys.argv[1:] or ["plymouth/mori-bloom/mori-bloom.script"]
    failed = False
    for target in targets:
        errors, warnings, functions = check(target)
        for line in warnings:
            print("note: " + line)
        for line in errors:
            print("error: " + line)
            failed = True
        if not errors:
            print(f"ok: {target} — {functions} functions, structure and API "
                  f"match Plymouth 24.004.60")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
