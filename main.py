"""Root entry point for platforms that expect main.py (including RelaxDev)."""

from pathlib import Path
import sys

# Make the project root importable even when the host starts this file
# from a different working directory.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ice_dynasty.bot import main as run_bot


if __name__ == "__main__":
    run_bot()
