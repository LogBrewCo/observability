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


def task_text(case: dict) -> str:
    parts = [case["prompt"], case["scenario"].get("setup", ""), REPLY]
    return "\n\n".join(part for part in parts if part) + "\n"


def criteria(case: dict) -> dict:
    return {
        "context": f"The {case['skill']} skill answers: {case['prompt']}",
        "type": "weighted_checklist",
        "checklist": [{**item, "max_score": 1} for item in case["scenario"]["criteria"]],
    }


def write_scenario(case: dict, folder: Path) -> None:
    folder.mkdir(parents=True)
    (folder / "task.md").write_text(task_text(case), encoding="utf-8")
    (folder / "criteria.json").write_text(json.dumps(criteria(case), indent=2) + "\n", encoding="utf-8")
    fixture = case["scenario"].get("fixture")
    if fixture:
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
    shutil.copytree(ROOT / "plugins" / "logbrew", out, dirs_exist_ok=True)
    subprocess.run(
        ["tessl", "plugin", "import", str(out), "--workspace", "logbrew", "--public", "--no-project", "--json"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    for case in json.loads((ROOT / "tests" / "evals.json").read_text(encoding="utf-8")):
        write_scenario(case, out / "evals" / case["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
