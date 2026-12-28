"""Small static checks for the Pine scripts:  python -m tools.check_pine

Not a compiler. Paste the script into TradingView's Pine Editor for that.
"""
import pathlib, re


def strip(line):
    """Drop string contents and comments."""
    line = re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)
    return line.split("//")[0].rstrip()


def check(src):
    bad, stack, cont, base, seen = [], [], False, 0, {}
    for n, raw in enumerate(src.split("\n"), 1):
        if "\t" in raw: bad.append(f"{n}: tab character")
        if raw != raw.rstrip(): bad.append(f"{n}: trailing whitespace")
        code = strip(raw)
        if not code.strip(): continue
        ind = len(code)-len(code.lstrip())
        if cont and not stack and (ind <= base or ind % 4 == 0):
            bad.append(f"{n}: wrapped line outside brackets must not be indented by a multiple of 4")
        if not cont and not stack: base = ind
        for ch in code:
            if ch in "([": stack.append(ch)
            elif ch in ")]":
                if not stack or {")": "(", "]": "["}[ch] != stack.pop(): bad.append(f"{n}: unmatched {ch}")
        nxt = next((strip(l) for l in src.split("\n")[n:] if strip(l).strip()), "")
        cont = bool(re.search(r"([+\-*/?:,]|\band|\bor)$", code) or re.match(r"\s*([?:]|and\b|or\b)", nxt))
        m = re.match(r"(?:var(?:ip)?\s+)?(?:[a-z]+(?:<\w+>)?\s+)?(\w+)\s*=(?!=)", code)
        if m and ind == 0 and not code.startswith(("indicator", "strategy")):
            if m[1] in seen: bad.append(f"{n}: '{m[1]}' already declared on line {seen[m[1]]}")
            seen[m[1]] = n
        if "location.absolute" in code: bad.append(f"{n}: check that location.absolute is given a price")
    if stack: bad.append("end of file: unclosed bracket")
    return bad


if __name__ == "__main__":
    files = sorted((pathlib.Path(__file__).resolve().parent.parent/"pine").glob("*.pine"))
    problems = [f"{f.name}:{p}" for f in files for p in check(f.read_text(encoding="utf-8"))]
    print("\n".join(problems) or "OK: no problems found")
    raise SystemExit(bool(problems))
