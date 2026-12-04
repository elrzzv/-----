"""Run the calendar-date example independently of the arithmetic experiment."""
from pathlib import Path
import argparse
import subprocess

DATE_CASES = [
    ('08.01.2026', '2026, 01, 08'),
    ('31.06.2026', 'ERROR'),
    ('29.02.1900', 'ERROR'),
    ('29.02.2000', '2000, 02, 29'),
    ('29.02.2024', '2024, 02, 29'),
    ('29.02.2026', 'ERROR'),
    ('00.00.0000', 'ERROR'),
    ('01.01.0000', 'ERROR'),
    ('01.01.0001', '0001, 01, 01'),
    ('31.12.9999', '9999, 12, 31'),
    ('30.04.2026', '2026, 04, 30'),
    ('31.04.2026', 'ERROR'),
    ('01.13.2026', 'ERROR'),
    ('00.01.2026', 'ERROR'),
    ('8.01.2026', 'ERROR'),
    ('08.1.2026', 'ERROR'),
    ('08/01/2026', 'ERROR'),
    ('08.01.2026x', 'ERROR'),
    ('', 'ERROR'),
    (' 08.01.2026', 'ERROR'),
    ('08.01.2026 ', 'ERROR'),
]


def main():
    parser = argparse.ArgumentParser(description="Check dates.sno against Gregorian calendar examples.")
    parser.add_argument("snobol", help="Path to the SNOBOL4 executable")
    parser.add_argument("--source", type=Path, default=Path(__file__).with_name("dates.sno"))
    args = parser.parse_args()
    executable = str(Path(args.snobol).resolve()) if Path(args.snobol).is_file() else args.snobol
    source = args.source.resolve()
    payload = ("\n".join(s for s, _ in DATE_CASES) + "\n").encode("ascii")
    result = subprocess.run([executable, "-b", str(source)], input=payload,
                            capture_output=True, timeout=30)
    if result.returncode:
        raise SystemExit(f"SNOBOL4 failed ({result.returncode}): {result.stderr.decode(errors='replace')}")
    actual = result.stdout.decode("ascii").splitlines()
    if len(actual) != len(DATE_CASES):
        raise SystemExit(f"Expected {len(DATE_CASES)} lines, got {len(actual)}: {actual!r}")
    failures = 0
    for (date, expected), observed in zip(DATE_CASES, actual):
        ok = observed == expected
        failures += not ok
        print(f"{'OK' if ok else 'FAIL'} {date!r}: {observed!r} (expected {expected!r})")
    print(f"Passed {len(DATE_CASES)-failures}/{len(DATE_CASES)}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
