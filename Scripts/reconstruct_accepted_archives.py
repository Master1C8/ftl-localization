#!/usr/bin/env python3
"""Reconstruct accepted editable game archives from an owned original and pinned payload.

Never writes the original or installed game. Output must be a new directory in dist/.
Reconstruction verifies accepted bytes; it does not approve later translation edits.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_ru_probe import pkg_entries, replace_members
sys.path.insert(0, str(ROOT / "Scripts"))
from restore_archival_inputs import restore

sha = lambda data: hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT / "dist" or not output.is_relative_to(ROOT / "dist") or output.exists():
        raise ValueError("Use a new task-owned output directory under dist/")
    pins = json.loads((ROOT / "archival-inputs.json").read_text())
    pin = next(p for p in pins["inputs"] if p["id"] == "accepted-macos-1.2.2-payload")
    restore(ROOT, pin, ROOT / ".build/archival-recovery")
    payload = ROOT / pin["destination"]
    manifest = json.loads((payload / "manifest.json").read_text())
    original = args.original_archive.read_bytes()
    if sha(original) != manifest["sourceArchiveSha256"]:
        raise ValueError("Unsupported owned original; no output written")
    replacements = {}
    for row in manifest["members"]:
        data = (payload / row["file"]).read_bytes()
        assert sha(data) == row["sha256"]
        replacements[row["path"]] = data
    replacements = {name: replacements[name] for name in pkg_entries(original) if name in replacements}
    russian = replace_members(original, replacements)
    assert sha(russian) == manifest["baseRussianArchiveSha256"]
    additions = {}
    for row in manifest["additionalMembers"]:
        data = (payload / row["file"]).read_bytes()
        assert sha(data) == row["sha256"]
        additions[row["path"]] = data
    multilingual = replace_members(russian, additions)
    assert sha(multilingual) == manifest["expectedInstalledArchiveSha256"]
    output.mkdir(parents=True, exist_ok=False)
    # Outputs are independent writes. A failed write leaves an explicit partial
    # directory for inspection; an existing directory is never overwritten.
    (output / "russian-ftl.dat").write_bytes(russian)
    (output / "multilingual-ftl.dat").write_bytes(multilingual)
    report = {"originalSha256": sha(original), "russianSha256": sha(russian),
              "multilingualSha256": sha(multilingual), "changedMembers": list(additions),
              "scope": "Exact accepted reconstruction only; no installed game/profile changed or new review claimed"}
    (output / "reconstruction.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
