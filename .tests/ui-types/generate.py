"""Regenerate the UI's TypeScript types from the backend models.

Writes the JSON schema of the models the UI receives to
`hyperglass/ui/types/schema.json`, then generates `hyperglass/ui/types/generated.ts`
from it. Run from the repository root after a change to one of those models, with
the UI dependencies installed (`pnpm install` in `hyperglass/ui`):

    python .tests/ui-types/generate.py

The backend tests fail when `schema.json` is out of date, and the UI tests fail
when `generated.ts` does not match `schema.json`.
"""

# Standard Library
import sys
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[2]
UI = ROOT / "hyperglass" / "ui"


def main() -> None:
    """Write the UI schema, then the TypeScript types generated from it."""
    # Project
    from hyperglass.frontend.schema import SCHEMA_FILE, ui_schema_json

    SCHEMA_FILE.write_text(ui_schema_json())
    sys.stdout.write(f"Wrote {SCHEMA_FILE.relative_to(ROOT)}\n")
    sys.stdout.flush()

    node = shutil.which("node")
    if node is None:
        sys.exit("node is required to generate the TypeScript types")
    subprocess.run([node, "scripts/generate-types.mjs"], cwd=UI, check=True)  # noqa: S603


if __name__ == "__main__":
    main()
