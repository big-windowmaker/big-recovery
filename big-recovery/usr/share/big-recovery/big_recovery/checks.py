"""What is wrong with this computer, read without changing anything.

Each check returns a Finding when it sees a problem and None when it does not.
One that cannot read what it needs raises: "not checked" is never "no problem".
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio, GLib

# A root file system with less than this free fails package updates and
# leaves the desktop unable to save its state.
LOW_SPACE_BYTES = 3 * 1024**3
LOW_SPACE_FRACTION = 0.05

PACMAN_LOG = Path("/var/log/pacman.log")
PACMAN_LOCK = Path("/var/lib/pacman/db.lck")
SAFE_VIDEO = Path("/run/big-driver-manager/safe-video.env")
NVIDIA_FALLBACK = Path("/run/big-driver-manager/nvidia-fallback")
DRM = Path("/sys/class/drm")
PROC = Path("/proc")
# Where the live system mounts the medium it started from.
LIVE = (Path("/run/miso/bootmnt"), Path("/run/archiso/bootmnt"))
# Programs that change packages without a process named pacman (libalpm):
# pamac-broker is Pamac's root service; pamac-daemon is an older Pamac's.
PACKAGE_MANAGERS = frozenset({"pacman", "pamac-broker", "pamac-daemon", "packagekitd"})
# Drivers that only put the firmware's framebuffer on screen: no GPU driver.
FIRMWARE_DRIVERS = frozenset(
    {"simple-framebuffer", "simpledrm", "efi-framebuffer", "vesa-framebuffer"}
)

# NetworkManager's NMState: 70 is NM_STATE_CONNECTED_GLOBAL.
NM_CONNECTED_GLOBAL = 70


@dataclass(frozen=True)
class Finding:
    """One problem, in the order its fix has to come."""

    kind: str  # disk, network, update, video
    detail: dict


def disk(path: str = "/") -> Finding | None:
    if live():
        return None  # the root is this computer's memory
    usage = shutil.disk_usage(path)
    if usage.free >= LOW_SPACE_BYTES and usage.free / usage.total >= LOW_SPACE_FRACTION:
        return None
    return Finding(
        "disk", {"used": usage.used, "total": usage.total, "free": usage.free}
    )


def live() -> bool:
    return any(path.exists() for path in LIVE)


def _network_manager(name: str):
    return (
        Gio.bus_get_sync(Gio.BusType.SYSTEM)
        .call_sync(
            "org.freedesktop.NetworkManager",
            "/org/freedesktop/NetworkManager",
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", ("org.freedesktop.NetworkManager", name)),
            GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE,
            3000,
        )
        .unpack()[0]
    )


def network() -> Finding | None:
    state = _network_manager("State")
    return (
        None if state == NM_CONNECTED_GLOBAL else Finding("network", {"state": state})
    )


def connection_type() -> str:
    """NetworkManager's type of the connection in use ("802-3-ethernet",
    "802-11-wireless", ...), "" when there is none."""
    return _network_manager("PrimaryConnectionType")


def package_manager_running(proc: Path = PROC, lock: Path = PACMAN_LOCK) -> bool:
    """A program is changing packages. Pamac's broker stays a minute after its
    work, and libalpm keeps the lock only while it works."""
    if not lock.exists() or stale_lock(lock):
        return False
    for process in proc.iterdir():
        if not process.name.isdigit():
            continue
        try:
            if (process / "comm").read_text(
                encoding="utf-8"
            ).strip() in PACKAGE_MANAGERS:
                return True
        except OSError:
            continue  # ended while being read
    return False


def interrupted_transaction(log_tail: str) -> bool:
    """The last pacman transaction in the log started and never finished."""
    started = log_tail.rfind("[ALPM] transaction started")
    if started < 0:
        return False
    after = log_tail[started:]
    return (
        "[ALPM] transaction completed" not in after
        and "[ALPM] transaction failed" not in after
    )


def last_transaction_time(log_tail: str) -> GLib.DateTime | None:
    """When the last pacman transaction in the log started."""
    times = re.findall(
        r"^\[([^\]]+)\] \[ALPM\] transaction started", log_tail, re.MULTILINE
    )
    if not times:
        return None
    # pacman writes ISO 8601 with a "-0300" offset; GLib wants "-03:00".
    stamp = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", times[-1])
    return GLib.DateTime.new_from_iso8601(stamp, None)


def boot_time(stat: Path = PROC / "stat") -> float:
    for line in stat.read_text(encoding="utf-8").splitlines():
        if line.startswith("btime "):
            return float(line.split()[1])
    raise ValueError("no btime in /proc/stat")


def stale_lock(lock: Path = PACMAN_LOCK) -> bool:
    """A lock from before this boot belongs to no running program; a newer one
    may be pamac's or auto-unlock-pacman's at work."""
    try:
        return lock.stat().st_mtime < boot_time()
    except OSError:
        return False


def update(log: Path = PACMAN_LOG, lock: Path = PACMAN_LOCK) -> Finding | None:
    if package_manager_running():
        return Finding("update", {"running": True})
    stale = stale_lock(lock)
    # From the last start on: one transaction's hooks can fill megabytes.
    data = log.read_bytes()
    start = max(data.rfind(b"[ALPM] transaction started"), 0)
    tail = data[data.rfind(b"\n", 0, start) + 1 :].decode("utf-8", errors="replace")
    interrupted = interrupted_transaction(tail)
    if not (stale or interrupted):
        return None
    return Finding(
        "update",
        {
            "running": False,
            "stale_lock": stale,
            "interrupted": interrupted,
            "started": last_transaction_time(tail),
        },
    )


def _firmware_only(drm: Path = DRM) -> bool:
    cards = [c for c in drm.glob("card[0-9]*") if "-" not in c.name]
    if not cards:
        return False
    for card in cards:
        driver = (card / "device" / "driver").resolve().name
        if driver not in FIRMWARE_DRIVERS:
            return False
    return True


def video_driver(drm: Path = DRM) -> str:
    """The kernel driver of the first video card, "" when there is none."""
    for card in sorted(drm.glob("card[0-9]*")):
        if "-" not in card.name:
            return (card / "device" / "driver").resolve().name
    return ""


def video_off_by_choice(cmdline: Path = PROC / "cmdline") -> bool:
    """This start was asked for without the video card's driver."""
    return "nomodeset" in cmdline.read_text(encoding="utf-8").split()


def video() -> Finding | None:
    safe = SAFE_VIDEO.exists()
    fallback = NVIDIA_FALLBACK.exists()
    firmware = _firmware_only() and not video_off_by_choice()
    if not (safe or fallback or firmware):
        return None
    return Finding(
        "video",
        {"safe_video": safe, "nvidia_fallback": fallback, "firmware_only": firmware},
    )
