"""
Entry point for the Simple Recipe Organizer desktop application.
Run with: python main.py
"""

from __future__ import annotations

from pathlib import Path

from db import get_database
from ui import run_app


def ensure_images_folder() -> None:
    images_dir = Path(__file__).resolve().parent / "images"
    images_dir.mkdir(exist_ok=True)


def main() -> None:
    ensure_images_folder()
    database = get_database()
    run_app(database)


if __name__ == "__main__":
    main()


