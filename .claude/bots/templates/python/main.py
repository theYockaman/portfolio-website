"""Starting point for a shared Portfolio bot."""

import os
from pathlib import Path


def main() -> int:
    """Write run artifacts to the runner-provided directory."""
    root = Path(os.environ["PORTFOLIO_PROJECT_ROOT"])
    output = Path(os.environ["PORTFOLIO_BOT_RUN_DIR"])
    print(f"Project: {root}")
    (output / "result.txt").write_text("Bot completed.\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
