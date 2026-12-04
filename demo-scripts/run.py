"""Запуск примеров на Рефале и SNOBOL4."""

import argparse
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
MAX_LENGTH = 4096
MAX_DEPTH = 128
TIMEOUT_SECONDS = 10


def main():
    parser = argparse.ArgumentParser(
        description='Преобразование формального арифметического текста'
    )
    parser.add_argument('--language', choices=['refal', 'snobol4'], default='refal')
    parser.add_argument('--file', type=Path)
    parser.add_argument('expression', nargs='?')
    args = parser.parse_args()

    if args.file is not None:
        lines = args.file.read_text(encoding='utf-8').splitlines()
    elif args.expression is not None:
        lines = [args.expression]
    else:
        lines = sys.stdin.read().splitlines()

    if args.language == 'refal':
        command = [str(BASE / 'transform.exe')]
    else:
        source = BASE / 'transform.sno'
        command = ['snobol4', '-b', str(source)]

    for line in lines:
        if len(line) > MAX_LENGTH:
            print(f'LIMIT: input length > {MAX_LENGTH}')
            continue

        # Считаем глубину для ограничения запуска. Синтаксис проверит программа.
        depth = 0
        peak_depth = 0
        for char in line:
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
            peak_depth = max(peak_depth, depth)

        if peak_depth > MAX_DEPTH:
            print(f'LIMIT: bracket depth > {MAX_DEPTH}')
            continue

        try:
            # Программы читают вход построчно и работают с символами ASCII.
            data = (line + '\n').encode('ascii')
        except UnicodeEncodeError:
            print('ERROR')
            continue

        try:
            result = subprocess.run(
                command,
                input=data,
                capture_output=True,
                timeout=TIMEOUT_SECONDS,
                cwd=BASE,
            )
        except subprocess.TimeoutExpired:
            print('LIMIT: process timeout')
            continue
        except FileNotFoundError:
            raise SystemExit('Нужны snobol4 в PATH или собранный transform.exe. См. ../README.md.') from None

        if result.returncode:
            print('RUNTIME_ERROR')
            sys.stderr.buffer.write(result.stderr)
        else:
            sys.stdout.write(result.stdout.decode('ascii').replace('\r\n', '\n'))


if __name__ == '__main__':
    main()
