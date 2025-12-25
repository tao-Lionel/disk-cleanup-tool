import sys
from pathlib import Path

# Add project root to sys.path to allow running as script
# Current file: src/disk_cleanup/main.py
# Root: ../../../
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

from src.disk_cleanup.cli import app

if __name__ == "__main__":
    app()
