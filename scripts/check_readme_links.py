#!/usr/bin/env python3
"""Extract every markdown link / image reference from README and other
docs (experiment_report.md, error_taxonomy.md, demo_video_script.md)
and verify the target file exists. Run from project root."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = [
    os.path.join(ROOT, "README.md"),
    os.path.join(ROOT, "docs", "experiment_report.md"),
    os.path.join(ROOT, "docs", "error_taxonomy.md"),
    os.path.join(ROOT, "docs", "demo_video_script.md"),
]

# patterns: ![alt](path) and [text](path)
PATTERNS = [
    re.compile(r"!\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)"),
    re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)"),
]

# skip URLs / anchors / mailto
def is_remote(target):
    return (target.startswith("http://") or target.startswith("https://")
            or target.startswith("mailto:") or target.startswith("#"))

missing = []
checked = 0
for doc in TARGETS:
    if not os.path.exists(doc):
        continue
    rel_doc = os.path.relpath(doc, ROOT)
    docs_dir = os.path.dirname(doc)
    with open(doc, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            # strip HTML comments to avoid false positives
            if "<!--" in line and "-->" in line:
                line = line.split("<!--", 1)[0] + line.split("-->", 1)[1]
            for p in PATTERNS:
                for m in p.finditer(line):
                    target = m.group(1)
                    if is_remote(target):
                        continue
                    # strip anchor
                    path = target.split("#", 1)[0]
                    if not path:
                        continue
                    # resolve relative to doc
                    abs_path = os.path.normpath(os.path.join(docs_dir, path))
                    checked += 1
                    if not os.path.exists(abs_path):
                        missing.append((rel_doc, line_no, target, abs_path))

print(f"Checked {checked} local link(s)/image(s) across "
      f"{sum(1 for d in TARGETS if os.path.exists(d))} doc(s)")
if missing:
    print("BROKEN LINKS:")
    for doc, ln, target, abs_path in missing:
        print(f"  {doc}:{ln}: {target!r} -> {abs_path}")
    sys.exit(1)
else:
    print("All local links resolve OK.")
