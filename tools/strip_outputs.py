"""git clean filter: drop notebook outputs on the way into git.
My local notebooks keep their outputs - only the committed copy is clean
(outputs have my face crops, my voice transcripts and local paths)."""
import json
import sys

nb = json.load(sys.stdin)
for cell in nb.get("cells", []):
    if cell.get("cell_type") == "code":
        cell["outputs"] = []
        cell["execution_count"] = None
    cell.get("metadata", {}).pop("execution", None)
nb.get("metadata", {}).pop("widgets", None)
sys.stdout.reconfigure(encoding="utf-8", newline="\n")
json.dump(nb, sys.stdout, indent=1, ensure_ascii=False)
sys.stdout.write("\n")
