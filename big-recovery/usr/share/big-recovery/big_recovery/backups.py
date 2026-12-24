"""Settings put aside before a repair, and back on request.

One folder per repair under the person's state directory: the files, numbered,
and a manifest naming where each came from.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from gi.repository import GLib

FOLDER = Path(GLib.get_user_state_dir()) / "big-recovery" / "backups"
MANIFEST = "manifest.json"


@dataclass(frozen=True)
class Backup:
    folder: Path
    kind: str  # what was repaired: "display" or "desktop"
    desktop: str  # the name of the desktop it belongs to
    when: float
    paths: list[Path]


def save(kind: str, desktop: str, paths: list[Path], root: Path = FOLDER) -> Backup:
    """Copy the files and folders; the originals stay as they are. The backup
    appears whole or not at all."""
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=".new-", dir=root))
    try:
        for number, path in enumerate(paths):
            _copy(path, folder / str(number))
        when = time.time()
        manifest = {
            "kind": kind,
            "desktop": desktop,
            "when": when,
            "paths": [str(path) for path in paths],
        }
        (folder / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        final = root / f"{time.strftime('%Y%m%d-%H%M%S')}-{kind}-{folder.name[5:]}"
        folder.rename(final)
    except OSError:
        shutil.rmtree(folder)
        raise
    return Backup(final, kind, desktop, when, paths)


def saved(kind: str, desktop: str, root: Path = FOLDER) -> list[Backup]:
    """Every backup of this kind and desktop, the newest first."""
    found = []
    for path in root.glob(f"*/{MANIFEST}"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if (data["kind"], data["desktop"]) == (kind, desktop):
                paths = [Path(p) for p in data["paths"]]
                found.append(Backup(path.parent, kind, desktop, data["when"], paths))
        except (ValueError, KeyError):
            continue  # damaged by a power cut: an older backup still serves
    return sorted(found, key=lambda backup: backup.when, reverse=True)


def _copy(path: Path, to: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.copytree(path, to, symlinks=True)
    else:
        shutil.copy2(path, to, follow_symlinks=False)


def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def restore(backup: Backup) -> None:
    """Put the files back. What is in their place now becomes the newest backup,
    so restoring that one returns to it. Only renames happen between the first
    file changed and the last; a failure renames them back."""
    beside: list[Path] = []
    swapped = []
    present = None
    try:
        for number, path in enumerate(backup.paths):
            path.parent.mkdir(parents=True, exist_ok=True)
            folder = tempfile.mkdtemp(prefix=f".{path.name}.", dir=path.parent)
            beside.append(Path(folder))
            _copy(backup.folder / str(number), beside[-1] / "new")
        there = [path for path in backup.paths if os.path.lexists(path)]
        if there:
            present = save(backup.kind, backup.desktop, there, backup.folder.parent)
        for path, folder in zip(backup.paths, beside, strict=True):
            if path in there:
                path.rename(folder / "old")
            swapped.append((path, folder))
            (folder / "new").rename(path)
    except OSError:
        for path, folder in swapped:
            if os.path.lexists(path):
                path.rename(folder / "new")
            if os.path.lexists(folder / "old"):
                (folder / "old").rename(path)
        if present:
            shutil.rmtree(present.folder)
        for folder in beside:
            shutil.rmtree(folder)
        raise
    shutil.rmtree(backup.folder)
    for folder in beside:
        # The files are back: what cannot be removed, such as a folder of
        # root's, does not make this a failure.
        shutil.rmtree(folder, ignore_errors=True)
