#!/usr/bin/env python3
"""Build the Tessl plugin in the empty or missing folder at the path in $1.

The folder holds a copy of plugins/logbrew, the Tessl manifest that
`tessl plugin import` writes from the Claude Code manifest, and evals/ with 1
Tessl eval scenario for each case in tests/evals.json. `tessl eval run` and
`tessl plugin publish` read the folder.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
REPLY = "Write your reply to the person in `reply.md`."


JsonObject = dict[str, object]


def as_dict(value: object) -> JsonObject:
    return value if isinstance(value, dict) else {}


def as_str(value: object) -> str:
    return value if isinstance(value, str) else ""


def as_list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def task_text(case: JsonObject) -> str:
    parts = [as_str(case.get("prompt")), as_str(as_dict(case.get("scenario")).get("setup")), REPLY]
    return "\n\n".join(part for part in parts if part) + "\n"


def criteria(case: JsonObject) -> JsonObject:
    items = as_list(as_dict(case.get("scenario")).get("criteria"))
    skill = as_str(case.get("skill"))
    prompt = as_str(case.get("prompt"))
    if case.get("should_trigger") is False:
        expected_skill = as_str(case.get("expected_skill"))
        if expected_skill:
            context = f"Boundary check: the {skill} skill must not trigger; {expected_skill} should answer: {prompt}"
        else:
            context = f"Negative trigger check: the {skill} skill must not trigger for: {prompt}"
    else:
        context = f"The {skill} skill answers: {prompt}"
    return {
        "context": context,
        "type": "weighted_checklist",
        "checklist": [{**as_dict(item), "max_score": 1} for item in items],
    }


def write_scenario(case: JsonObject, folder: Path) -> None:
    folder.mkdir(parents=True)
    (folder / "task.md").write_text(task_text(case), encoding="utf-8")
    (folder / "criteria.json").write_text(json.dumps(criteria(case), indent=2) + "\n", encoding="utf-8")
    fixture = as_dict(case.get("scenario")).get("fixture")
    if isinstance(fixture, str) and fixture:
        source = FIXTURES / fixture
        shutil.copytree(source, folder, dirs_exist_ok=True)
        include = [f"./{path.name}" for path in sorted(source.iterdir()) if path.is_dir()]
        (folder / "scenario.json").write_text(json.dumps({"include": include}, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} OUTPUT_DIR", file=sys.stderr)
        return 2
    out = Path(sys.argv[1])
    if out.exists() and any(out.iterdir()):
        print(f"{out} is not empty", file=sys.stderr)
        return 2
    tessl = shutil.which("tessl")
    if tessl is None:
        print("tessl not found on PATH", file=sys.stderr)
        return 2
    shutil.copytree(ROOT / "plugins" / "logbrew", out, dirs_exist_ok=True)
    subprocess.run(
        [tessl, "plugin", "import", str(out), "--workspace", "logbrew", "--public", "--no-project", "--json"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    raw_cases: object = json.loads((ROOT / "tests" / "evals.json").read_text(encoding="utf-8"))
    for case_obj in as_list(raw_cases):
        case = as_dict(case_obj)
        write_scenario(case, out / "evals" / as_str(case.get("id")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
