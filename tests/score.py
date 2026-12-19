#!/usr/bin/env python3
"""Score scan.py against the answers for two made-up code sets.

    python3 tests/score.py

The same people wrote the scanner, the sample app and the answers, so this shows
what the scanner can and can't see. It does not predict results on your app.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import scan  # noqa: E402

SETS = {
    "Sample app": (HERE.parent / "sample-app", HERE / "expected.json"),
    "Second set": (HERE / "second-set", HERE / "second-set.json"),
}


def line_of(folder, item):
    """Line number of the answer. The text must be in the file."""
    for number, line in enumerate((folder / item["file"]).read_text().splitlines(), 1):
        if item["line_has"] in line:
            return number
    raise ValueError(f"{item['file']} has no line with: {item['line_has']}")


def score(name):
    folder, answer_file = SETS[name]
    answers = json.loads(answer_file.read_text())
    planted = {(p["check"], p["file"], line_of(folder, p)): p["what"] for p in answers["planted"]}
    safe = {(s["file"], line_of(folder, s)): s["what"] for s in answers["safe"]}
    found = {(f.check, f.file, f.line): f.what for f in scan.scan(folder)["findings"]}
    return {
        "planted": planted,
        "safe": safe,
        "caught": [k for k in planted if k in found],
        "missed": [k for k in planted if k not in found],
        "false_alarms": [k for k in found if k not in planted],
    }


def score_skill_run():
    """Compare one saved run of the Claude Code skill with the sample app's answers."""
    planted = score("Sample app")["planted"]
    run = json.loads((HERE / "skill-run.json").read_text())["findings"]
    found = {(f["check"], f["file"], f["line"]) for f in run}
    return [k for k in planted if k in found], [k for k in planted if k not in found], sorted(found - set(planted))


def main():
    for name in SETS:
        s = score(name)
        safe_flagged = {k[1:] for k in s["false_alarms"]} & set(s["safe"])
        print(f"== {name} ==")
        print(f"Planted mistakes caught: {len(s['caught'])} of {len(s['planted'])}")
        print(f"Safe look-alikes left alone: {len(s['safe']) - len(safe_flagged)} of {len(s['safe'])}")
        print(f"False alarms: {len(s['false_alarms'])}")
        print("Missed:")
        for check, file, line in s["missed"]:
            print(f"  [{check}] {file}:{line}  {s['planted'][(check, file, line)]}")
        print("False alarms:")
        for check, file, line in s["false_alarms"]:
            print(f"  [{check}] {file}:{line}  {s['safe'].get((file, line), 'not on the safe list')}")
        print()
    matched, missed, extra = score_skill_run()
    print("== Claude Code skill, one saved run on the sample app ==")
    print(f"Same check and line as our answers: {len(matched)} of {len(matched) + len(missed)}")
    print("Not matched:")
    for check, file, line in missed:
        print(f"  [{check}] {file}:{line}")
    print("Reported, but not in our answers:")
    for check, file, line in extra:
        print(f"  [{check}] {file}:{line}")


if __name__ == "__main__":
    main()
