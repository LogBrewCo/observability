"""Fuzz the Markdown and CLI help parsers in scripts/check.py with Atheris.

python3 tests/fuzz_check.py CORPUS_DIR -max_total_time=60
"""

from __future__ import annotations

import sys
from pathlib import Path

import atheris

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

with atheris.instrument_imports():
    import check


def test_one_input(data: bytes) -> None:
    provider = atheris.FuzzedDataProvider(data)
    skill_file = provider.ConsumeBool()
    usage_line = "logbrew " + provider.ConsumeUnicodeNoSurrogates(provider.ConsumeIntInRange(0, 200))
    text = provider.ConsumeUnicodeNoSurrogates(provider.remaining_bytes())

    pattern, flags = check.parse_usage(usage_line)
    assert all(name.startswith("--") and count >= 0 for name, count in flags.items()), flags
    assert all(kind in ("literal", "placeholder") for kind, _, _ in pattern), pattern

    for command in check.extract_commands(text):
        assert command.startswith("logbrew ") and not command.endswith(" --help"), command
        tokens = check.command_tokens(command)
        if tokens is None:
            continue
        assert not check.SHELL_STOP.intersection(tokens), tokens
        assert isinstance(check.matches(tokens[1:], (pattern, flags)), bool)

    problems, writes = check.unasked_writes(text, skill_file)
    assert writes >= 0, writes
    assert all(problem.startswith(("add the command", 'say "Ask first"')) for problem in problems), problems
    assert not check.failures, check.failures


if __name__ == "__main__":
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()
