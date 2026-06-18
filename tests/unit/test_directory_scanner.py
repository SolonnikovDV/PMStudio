from pathlib import Path

import pytest

from proxy_mart.application.directory_scanner import DirectoryScanner


def test_directory_scanner_lists_only_first_level_directories(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = first / "second"
    second.mkdir(parents=True)
    (tmp_path / "file.txt").write_text("ignored")

    listing = DirectoryScanner().list_directories(str(tmp_path))

    assert [entry.name for entry in listing.directories] == ["first"]
    assert all("second" not in entry.path for entry in listing.directories)


def test_directory_scanner_rejects_missing_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        DirectoryScanner().list_directories(str(tmp_path / "missing"))
