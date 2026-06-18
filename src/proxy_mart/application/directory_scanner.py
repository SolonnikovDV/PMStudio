from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DirectoryEntry:
    name: str
    path: str


@dataclass(frozen=True)
class DirectoryListing:
    current_path: str
    parent_path: str
    directories: list[DirectoryEntry]


class DirectoryScanner:
    def list_directories(self, path: str = "") -> DirectoryListing:
        current = Path(path).expanduser() if path else Path.home()
        current = current.resolve()
        if not current.exists() or not current.is_dir():
            raise ValueError("Каталог не найден.")

        directories = []
        for child in current.iterdir():
            if child.is_dir() and not child.name.startswith("."):
                directories.append(DirectoryEntry(child.name, str(child)))

        directories.sort(key=lambda item: item.name.lower())
        parent = str(current.parent) if current.parent != current else ""
        return DirectoryListing(str(current), parent, directories)
