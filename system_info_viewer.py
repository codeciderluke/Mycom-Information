"""System Information Viewer.

Copyright (C) 2026 Codecider Lab

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version.

This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License along with
this program. If not, see <https://www.gnu.org/licenses/>.

---

A PyQt5 desktop app that collects hardware and software information about the
current machine and shows it as a card-based dashboard split into two tabs:
Hardware and Software.

The default view shows only summary specifications. Pressing "Details" (or
clicking any card) reveals the full specification list, which can be exported as
JSON or plain text.

Collection runs on a background thread so the UI never blocks, and every
platform-specific probe degrades to "Unavailable" instead of raising.
"""

from __future__ import annotations

import html
import math
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import psutil
from PyQt5 import QtCore, QtGui, QtPrintSupport, QtWidgets

import theme

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

APP_NAME = "System Information"
BRAND_TEXT = "Designed by Codecider Lab"

# A4 report margins, in millimetres.
PAGE_MARGIN_MM = 15.0

# A compact 16:9 window that leaves plenty of desktop free on a 1920x1080
# workspace. Clamped to the real screen at startup. At this width the card grid
# runs two columns; the detail panel opens below and scrolls when needed.
WINDOW_DEFAULT_WIDTH = 1280
WINDOW_DEFAULT_HEIGHT = 720
WINDOW_MIN_WIDTH = 960
WINDOW_MIN_HEIGHT = 640

# Card grid breakpoints. Only one section is on screen at a time, so the grid
# gets the full window width and can afford three columns at 1080p.
THREE_COLUMN_WIDTH = 1500
TWO_COLUMN_WIDTH = 1080

WINDOW_MARGIN = 28
SECTION_SPACING = 18
CARD_PADDING = 18
CARD_SPACING = 12
BUTTON_HEIGHT = 40
SAVE_BUTTON_MIN_WIDTH = 132
PREVIEW_WIDTH = 900
PREVIEW_HEIGHT = 1000
CARD_MIN_HEIGHT = 112
ICON_CHIP_SIZE = 44
ICON_CHIP_GLYPH = 22
PROGRESS_HEIGHT = 9
# Matches the QTabWidget::pane top offset in the stylesheet.
TAB_PANE_SPACING = 12

USAGE_WARNING_PERCENT = 75
USAGE_DANGER_PERCENT = 90

CMD_TIMEOUT = 8
STATUS_TICK_MS = 10_000

UNAVAILABLE = "Unavailable"
NOT_INSTALLED = "Not installed"

HARDWARE_KEYS = ("cpu", "motherboard", "gpu", "display", "memory", "storage", "bios")
SOFTWARE_KEYS = ("os", "python", "qt", "git", "node", "tools", "network")

# Detail row markers.
SECTION_MARK = "#"
GROUP_MARK = "##"

# Windows: keep subprocess calls from flashing a console window.
_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def run_command(args: Sequence[str], timeout: int = CMD_TIMEOUT) -> str | None:
    """Run a command and return its output, or None on any failure.

    Never raises: a missing binary, a non-zero exit, or a timeout all return
    None so a single failed probe cannot take the app down.
    """
    try:
        completed = subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            creationflags=_CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if completed.returncode != 0:
        return None

    # Tools such as `java -version` report to stderr on success, so read both.
    output = ((completed.stdout or "") + (completed.stderr or "")).strip()
    return output or None


def query_cim(
    class_name: str,
    properties: Sequence[str],
    namespace: str = "root/cimv2",
) -> list[dict[str, Any]]:
    """Query a WMI/CIM class through PowerShell and return it as a list of dicts."""
    if sys.platform != "win32":
        return []

    props = ",".join(properties)
    script = (
        f"Get-CimInstance -Namespace {namespace} -ClassName {class_name} "
        f"-ErrorAction Stop | "
        f"Select-Object {props} | ConvertTo-Json -Compress -Depth 3"
    )
    output = run_command(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script]
    )
    if not output:
        return []

    try:
        parsed = json.loads(output)
    except json.JSONDecodeError:
        return []

    if isinstance(parsed, dict):
        return [parsed]
    if isinstance(parsed, list):
        return [item for item in parsed if isinstance(item, dict)]
    return []


def read_text_file(path: str) -> str | None:
    """Read a small text file, returning None if it is missing or unreadable."""
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def format_bytes(num_bytes: float | None) -> str:
    """Format a byte count as a human readable string (e.g. ``32.0 GB``).

    Zero is a real measurement (unused swap, an empty volume), so only a missing
    or negative value counts as unavailable.
    """
    if num_bytes is None or num_bytes < 0:
        return UNAVAILABLE
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if value < 1024 or unit == "PB":
            precision = 0 if unit in ("B", "KB") else 1
            return f"{value:.{precision}f} {unit}"
        value /= 1024
    return UNAVAILABLE


def format_duration(seconds: float) -> str:
    """Format a second count as ``3 days 4 hours 12 min``."""
    seconds = int(max(seconds, 0))
    days, remainder = divmod(seconds, 86_400)
    hours, remainder = divmod(remainder, 3_600)
    minutes = remainder // 60

    parts: list[str] = []
    if days:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
    if hours:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    if minutes or not parts:
        parts.append(f"{minutes} min")
    return " ".join(parts)


def format_relative(moment: datetime) -> str:
    """Format how long ago ``moment`` was, in coarse human terms."""
    seconds = (datetime.now() - moment).total_seconds()
    if seconds < 10:
        return "just now"
    if seconds < 60:
        return f"{int(seconds)} seconds ago"
    if seconds < 3_600:
        minutes = int(seconds // 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    hours = int(seconds // 3_600)
    return f"{hours} hour{'s' if hours != 1 else ''} ago"


def first_line(text: str | None) -> str:
    """Return the first non-empty line of ``text``, or ``Unavailable``."""
    if not text:
        return UNAVAILABLE
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line
    return UNAVAILABLE


def clean(value: Any, fallback: str = UNAVAILABLE) -> str:
    """Normalise a collected value into a display string."""
    if value is None:
        return fallback
    text = str(value).strip()
    return text or fallback


def parse_wmi_date(value: str | None) -> str:
    """Convert a WMI CIM_DATETIME / JSON date into ``YYYY-MM-DD``."""
    if not value:
        return UNAVAILABLE
    text = str(value)

    # PowerShell's ConvertTo-Json renders DateTime as "/Date(1699999999999)/".
    if text.startswith("/Date("):
        digits = "".join(ch for ch in text if ch.isdigit() or ch == "-")
        try:
            return datetime.fromtimestamp(int(digits) / 1000).strftime("%Y-%m-%d")
        except (ValueError, OverflowError, OSError):
            return UNAVAILABLE

    # Raw CIM_DATETIME looks like 20240115000000.000000+000.
    if len(text) >= 8 and text[:8].isdigit():
        try:
            return datetime.strptime(text[:8], "%Y%m%d").strftime("%Y-%m-%d")
        except ValueError:
            pass

    try:
        return datetime.fromisoformat(text.split(".")[0]).strftime("%Y-%m-%d")
    except ValueError:
        return text


def safe_collect(
    name: str,
    func: Callable[[], Any],
    default: Any,
    errors: list[str],
) -> Any:
    """Run a collector, recording (not raising) any failure."""
    try:
        return func()
    except Exception as exc:  # noqa: BLE001 - a probe must never kill the app
        errors.append(f"{name}: {exc}")
        return default


def usage_level(percent: float | None) -> str:
    """Classify a usage percentage for progress-bar colouring."""
    if percent is None:
        return "normal"
    if percent >= USAGE_DANGER_PERCENT:
        return "danger"
    if percent >= USAGE_WARNING_PERCENT:
        return "warning"
    return "normal"


# --------------------------------------------------------------------------- #
# Data collection
# --------------------------------------------------------------------------- #


class SystemInfoCollector:
    """Collects hardware and software information for the current machine.

    Every method is best-effort: values that cannot be determined on the current
    platform come back as ``Unavailable`` rather than raising.
    """

    # (key, display name, executable, version arguments)
    TOOLS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
        ("git", "Git", "git", ("--version",)),
        ("node", "Node.js", "node", ("--version",)),
        ("npm", "npm", "npm", ("--version",)),
        ("docker", "Docker", "docker", ("--version",)),
        ("java", "Java", "java", ("-version",)),
        ("dotnet", ".NET", "dotnet", ("--version",)),
        ("cmake", "CMake", "cmake", ("--version",)),
        (
            "powershell",
            "PowerShell",
            "powershell",
            ("-NoProfile", "-NonInteractive", "-Command", "$PSVersionTable.PSVersion.ToString()"),
        ),
    )

    _VERSION_RE = re.compile(r"\d+(?:\.\d+)+[\w.+-]*")

    @staticmethod
    def collect(screens: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Collect the full system information tree.

        ``screens`` comes from :meth:`capture_screens`, which must run on the GUI
        thread; this method runs on a worker thread and cannot touch QScreen.
        """
        errors: list[str] = []

        cpu = safe_collect("CPU", SystemInfoCollector.collect_cpu, {}, errors)
        motherboard = safe_collect(
            "Motherboard", SystemInfoCollector.collect_motherboard, {}, errors
        )
        gpu = safe_collect("GPU", SystemInfoCollector.collect_gpu, [], errors)
        displays = safe_collect(
            "Display", lambda: SystemInfoCollector.collect_displays(screens), [], errors
        )
        memory = safe_collect("Memory", SystemInfoCollector.collect_memory, {}, errors)
        storage = safe_collect("Storage", SystemInfoCollector.collect_storage, [], errors)
        bios = safe_collect("BIOS", SystemInfoCollector.collect_bios, {}, errors)
        software = safe_collect(
            "Software", SystemInfoCollector.collect_software, {}, errors
        )
        network = safe_collect("Network", SystemInfoCollector.collect_network, [], errors)

        data: dict[str, Any] = {
            "hardware": {
                "cpu": cpu,
                "motherboard": motherboard,
                "gpu": gpu,
                "display": displays,
                "memory": memory,
                "storage": storage,
                "bios": bios,
            },
            "software": software,
            "network": network,
        }
        data["overview"] = SystemInfoCollector._build_overview(data)
        data["meta"] = {
            "collected_at": datetime.now().isoformat(timespec="seconds"),
            "errors": errors,
        }
        return data

    # -- overview ---------------------------------------------------------- #

    @staticmethod
    def _build_overview(data: dict[str, Any]) -> dict[str, Any]:
        """Build the one-line header summary from already collected sections."""
        os_info = data.get("software", {}).get("os", {})
        cpu = data.get("hardware", {}).get("cpu", {})
        memory = data.get("hardware", {}).get("memory", {})
        return {
            "os": clean(os_info.get("name")),
            "cpu": clean(cpu.get("model")),
            "memory_total": format_bytes(memory.get("total_bytes")),
            "hostname": clean(os_info.get("hostname")),
        }

    # -- hardware ---------------------------------------------------------- #

    @staticmethod
    def collect_cpu() -> dict[str, Any]:
        """Collect CPU model, core counts, frequency and current usage."""
        info: dict[str, Any] = {
            "model": SystemInfoCollector._cpu_model(),
            "physical_cores": psutil.cpu_count(logical=False),
            "logical_cores": psutil.cpu_count(logical=True),
            "architecture": platform.machine() or UNAVAILABLE,
            "usage_percent": psutil.cpu_percent(interval=0.3),
        }

        try:
            freq = psutil.cpu_freq()
        except (OSError, NotImplementedError, AttributeError):
            freq = None
        info["current_frequency_mhz"] = round(freq.current) if freq and freq.current else None
        info["max_frequency_mhz"] = round(freq.max) if freq and freq.max else None
        return info

    @staticmethod
    def _cpu_model() -> str:
        """Read the CPU marketing name using the best source per platform."""
        if sys.platform == "win32":
            rows = query_cim("Win32_Processor", ["Name"])
            if rows:
                return clean(rows[0].get("Name"))
            return clean(os.environ.get("PROCESSOR_IDENTIFIER"))

        if sys.platform == "darwin":
            return first_line(run_command(["sysctl", "-n", "machdep.cpu.brand_string"]))

        cpuinfo = read_text_file("/proc/cpuinfo")
        if cpuinfo:
            for line in cpuinfo.splitlines():
                if line.lower().startswith(("model name", "hardware")):
                    _, _, value = line.partition(":")
                    if value.strip():
                        return value.strip()
        return clean(platform.processor())

    @staticmethod
    def collect_motherboard() -> dict[str, Any]:
        """Collect mainboard vendor/model, plus the whole-system model name."""
        if sys.platform == "win32":
            board = query_cim(
                "Win32_BaseBoard", ["Manufacturer", "Product", "Version", "SerialNumber"]
            )
            system = query_cim("Win32_ComputerSystem", ["Manufacturer", "Model"])
            board_row = board[0] if board else {}
            system_row = system[0] if system else {}
            return {
                "manufacturer": clean(board_row.get("Manufacturer")),
                "product": clean(board_row.get("Product")),
                "version": clean(board_row.get("Version")),
                "serial": clean(board_row.get("SerialNumber")),
                "system_manufacturer": clean(system_row.get("Manufacturer")),
                "system_model": clean(system_row.get("Model")),
            }

        if sys.platform == "darwin":
            output = run_command(["system_profiler", "SPHardwareDataType"])
            model = UNAVAILABLE
            if output:
                for line in output.splitlines():
                    if "Model Identifier" in line:
                        model = clean(line.partition(":")[2].strip())
                        break
            return {
                "manufacturer": "Apple Inc.",
                "product": model,
                "version": UNAVAILABLE,
                "serial": UNAVAILABLE,
                "system_manufacturer": "Apple Inc.",
                "system_model": model,
            }

        return {
            "manufacturer": clean(read_text_file("/sys/class/dmi/id/board_vendor")),
            "product": clean(read_text_file("/sys/class/dmi/id/board_name")),
            "version": clean(read_text_file("/sys/class/dmi/id/board_version")),
            "serial": clean(read_text_file("/sys/class/dmi/id/board_serial")),
            "system_manufacturer": clean(read_text_file("/sys/class/dmi/id/sys_vendor")),
            "system_model": clean(read_text_file("/sys/class/dmi/id/product_name")),
        }

    @staticmethod
    def capture_screens() -> list[dict[str, Any]]:
        """Read per-screen geometry from Qt. Must be called on the GUI thread."""
        app = QtWidgets.QApplication.instance()
        if app is None:
            return []

        primary = app.primaryScreen()
        screens: list[dict[str, Any]] = []
        for screen in app.screens():
            geometry = screen.geometry()
            ratio = screen.devicePixelRatio()
            screens.append(
                {
                    "name": clean(screen.name()),
                    # Qt reports logical pixels; the panel's real mode is the
                    # logical size scaled back up by the device pixel ratio.
                    "width_px": int(round(geometry.width() * ratio)),
                    "height_px": int(round(geometry.height() * ratio)),
                    "logical_width_px": geometry.width(),
                    "logical_height_px": geometry.height(),
                    "scale_percent": int(round(ratio * 100)),
                    "refresh_hz": int(round(screen.refreshRate())) or None,
                    "primary": screen is primary,
                }
            )
        return screens

    @staticmethod
    def collect_displays(screens: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        """Collect connected monitors, enriched with EDID identity on Windows."""
        displays = [dict(screen) for screen in (screens or [])]
        for display in displays:
            display.setdefault("model", UNAVAILABLE)
            display.setdefault("serial", UNAVAILABLE)
            display.setdefault("year", None)
            display.setdefault("diagonal_inch", None)
            display.setdefault("size_mm", None)

        if sys.platform == "win32":
            SystemInfoCollector._enrich_displays_windows(displays)
        return displays

    @staticmethod
    def _enrich_displays_windows(displays: list[dict[str, Any]]) -> None:
        """Add EDID model name and physical size from the root/wmi monitor classes.

        Qt screen order and WMI instance order are matched positionally: there is
        no shared key between them, so identity is only applied when the two
        lists agree on how many monitors exist.
        """
        ids = query_cim(
            "WmiMonitorID",
            ["UserFriendlyName", "ManufacturerName", "SerialNumberID", "YearOfManufacture"],
            namespace="root/wmi",
        )
        params = query_cim(
            "WmiMonitorBasicDisplayParams",
            ["MaxHorizontalImageSize", "MaxVerticalImageSize"],
            namespace="root/wmi",
        )
        if not ids or len(ids) != len(displays):
            return

        for index, display in enumerate(displays):
            row = ids[index]
            display["model"] = SystemInfoCollector._decode_edid(row.get("UserFriendlyName"))
            display["manufacturer_code"] = SystemInfoCollector._decode_edid(
                row.get("ManufacturerName")
            )
            display["serial"] = SystemInfoCollector._decode_edid(row.get("SerialNumberID"))
            year = row.get("YearOfManufacture")
            display["year"] = int(year) if isinstance(year, (int, float)) and year else None

            if index >= len(params):
                continue
            # EDID reports image size in whole centimetres.
            width_cm = params[index].get("MaxHorizontalImageSize")
            height_cm = params[index].get("MaxVerticalImageSize")
            if not width_cm or not height_cm:
                continue
            display["size_mm"] = [int(width_cm) * 10, int(height_cm) * 10]
            diagonal_cm = math.hypot(float(width_cm), float(height_cm))
            display["diagonal_inch"] = round(diagonal_cm / 2.54, 1)

    @staticmethod
    def _decode_edid(value: Any) -> str:
        """Decode a WMI uint16 character array (EDID string) into text."""
        if not isinstance(value, list):
            return UNAVAILABLE
        text = "".join(chr(code) for code in value if isinstance(code, int) and code > 0)
        return text.strip() or UNAVAILABLE

    @staticmethod
    def collect_gpu() -> list[dict[str, Any]]:
        """Collect every detected display adapter."""
        if sys.platform == "win32":
            gpus = SystemInfoCollector._gpu_windows()
        elif sys.platform == "darwin":
            gpus = SystemInfoCollector._gpu_macos()
        else:
            gpus = SystemInfoCollector._gpu_linux()

        SystemInfoCollector._refine_gpu_with_nvidia_smi(gpus)
        return gpus

    @staticmethod
    def _gpu_windows() -> list[dict[str, Any]]:
        rows = query_cim(
            "Win32_VideoController", ["Name", "AdapterRAM", "DriverVersion"]
        )
        gpus: list[dict[str, Any]] = []
        for row in rows:
            ram = row.get("AdapterRAM")
            gpus.append(
                {
                    "model": clean(row.get("Name")),
                    "memory_bytes": int(ram) if isinstance(ram, (int, float)) and ram > 0 else None,
                    "driver_version": clean(row.get("DriverVersion")),
                }
            )
        return gpus

    @staticmethod
    def _gpu_linux() -> list[dict[str, Any]]:
        output = run_command(["lspci"])
        if not output:
            return []
        gpus: list[dict[str, Any]] = []
        for line in output.splitlines():
            lowered = line.lower()
            if "vga compatible controller" in lowered or "3d controller" in lowered:
                _, _, description = line.partition(":")
                _, _, model = description.partition(":")
                gpus.append(
                    {
                        "model": clean(model.strip() or description.strip()),
                        "memory_bytes": None,
                        "driver_version": UNAVAILABLE,
                    }
                )
        return gpus

    @staticmethod
    def _gpu_macos() -> list[dict[str, Any]]:
        output = run_command(["system_profiler", "-json", "SPDisplaysDataType"])
        if not output:
            return []
        try:
            parsed = json.loads(output)
        except json.JSONDecodeError:
            return []

        gpus: list[dict[str, Any]] = []
        for item in parsed.get("SPDisplaysDataType", []):
            if not isinstance(item, dict):
                continue
            vram = item.get("spdisplays_vram") or item.get("spdisplays_vram_shared")
            gpus.append(
                {
                    "model": clean(item.get("sppci_model") or item.get("_name")),
                    "memory_bytes": SystemInfoCollector._parse_vram(vram),
                    "driver_version": clean(item.get("spdisplays_revision-id")),
                }
            )
        return gpus

    @staticmethod
    def _parse_vram(value: Any) -> int | None:
        """Parse strings such as ``8 GB`` / ``1536 MB`` into a byte count."""
        if not value:
            return None
        parts = str(value).split()
        if len(parts) < 2 or not parts[0].isdigit():
            return None
        factor = {"MB": 1024**2, "GB": 1024**3}.get(parts[1].upper())
        return int(parts[0]) * factor if factor else None

    @staticmethod
    def _refine_gpu_with_nvidia_smi(gpus: list[dict[str, Any]]) -> None:
        """Fix up NVIDIA VRAM/driver values, which WMI reports incorrectly.

        Win32_VideoController.AdapterRAM is a 32-bit field and saturates at 4 GB,
        so cards with more memory report the wrong size. nvidia-smi is exact.
        """
        if not gpus or not shutil.which("nvidia-smi"):
            return

        output = run_command(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ]
        )
        if not output:
            return

        for line in output.splitlines():
            fields = [field.strip() for field in line.split(",")]
            if len(fields) != 3:
                continue
            name, total_mib, driver = fields
            for gpu in gpus:
                if name.lower() not in str(gpu.get("model", "")).lower():
                    continue
                try:
                    gpu["memory_bytes"] = int(float(total_mib)) * 1024**2
                except ValueError:
                    pass
                gpu["driver_version"] = driver or gpu.get("driver_version", UNAVAILABLE)
                break

    @staticmethod
    def collect_memory() -> dict[str, Any]:
        """Collect physical and swap memory usage."""
        virtual = psutil.virtual_memory()
        info: dict[str, Any] = {
            "total_bytes": virtual.total,
            "used_bytes": virtual.used,
            "available_bytes": virtual.available,
            "usage_percent": virtual.percent,
        }
        try:
            swap = psutil.swap_memory()
            info["swap_total_bytes"] = swap.total
            info["swap_used_bytes"] = swap.used
            info["swap_usage_percent"] = swap.percent
        except (OSError, RuntimeError):
            info["swap_total_bytes"] = None
            info["swap_used_bytes"] = None
            info["swap_usage_percent"] = None
        return info

    @staticmethod
    def collect_storage() -> list[dict[str, Any]]:
        """Collect usage for every mounted, readable partition."""
        system_root = os.environ.get("SystemDrive", "C:") + "\\" if sys.platform == "win32" else "/"
        disks: list[dict[str, Any]] = []

        for partition in psutil.disk_partitions(all=False):
            if "cdrom" in partition.opts.lower() or not partition.fstype:
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (OSError, PermissionError):
                continue

            disks.append(
                {
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "filesystem": partition.fstype,
                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,
                    "usage_percent": usage.percent,
                    "is_system": os.path.normcase(partition.mountpoint)
                    == os.path.normcase(system_root),
                }
            )

        if disks and not any(disk["is_system"] for disk in disks):
            disks[0]["is_system"] = True
        return disks

    @staticmethod
    def collect_bios() -> dict[str, Any]:
        """Collect BIOS / firmware vendor, version and release date."""
        if sys.platform == "win32":
            rows = query_cim(
                "Win32_BIOS", ["Manufacturer", "SMBIOSBIOSVersion", "ReleaseDate"]
            )
            if rows:
                row = rows[0]
                return {
                    "manufacturer": clean(row.get("Manufacturer")),
                    "version": clean(row.get("SMBIOSBIOSVersion")),
                    "release_date": parse_wmi_date(row.get("ReleaseDate")),
                }
            return {"manufacturer": UNAVAILABLE, "version": UNAVAILABLE, "release_date": UNAVAILABLE}

        if sys.platform == "darwin":
            output = run_command(["system_profiler", "SPHardwareDataType"])
            version = UNAVAILABLE
            if output:
                for line in output.splitlines():
                    if "Boot ROM Version" in line or "System Firmware Version" in line:
                        _, _, value = line.partition(":")
                        version = clean(value.strip())
                        break
            return {"manufacturer": "Apple Inc.", "version": version, "release_date": UNAVAILABLE}

        return {
            "manufacturer": clean(read_text_file("/sys/class/dmi/id/bios_vendor")),
            "version": clean(read_text_file("/sys/class/dmi/id/bios_version")),
            "release_date": clean(read_text_file("/sys/class/dmi/id/bios_date")),
        }

    # -- software ---------------------------------------------------------- #

    @staticmethod
    def collect_software() -> dict[str, Any]:
        """Collect OS, Python, Qt and developer tool information."""
        return {
            "os": SystemInfoCollector.collect_os(),
            "python": SystemInfoCollector.collect_python(),
            "qt": SystemInfoCollector.collect_qt(),
            "tools": SystemInfoCollector.collect_tools(),
        }

    @staticmethod
    def collect_os() -> dict[str, Any]:
        """Collect OS name, version, architecture, hostname, boot time, uptime."""
        name = SystemInfoCollector._os_name()
        try:
            boot_timestamp = psutil.boot_time()
            boot_time = datetime.fromtimestamp(boot_timestamp)
            uptime_seconds = max(datetime.now().timestamp() - boot_timestamp, 0)
        except (OSError, RuntimeError, OverflowError):
            boot_time = None
            uptime_seconds = 0.0

        return {
            "name": name,
            "version": clean(platform.version()),
            "release": clean(platform.release()),
            "architecture": clean(platform.machine()),
            "hostname": clean(platform.node() or socket.gethostname()),
            "boot_time": boot_time.strftime("%Y-%m-%d %H:%M:%S") if boot_time else UNAVAILABLE,
            "uptime": format_duration(uptime_seconds) if boot_time else UNAVAILABLE,
        }

    @staticmethod
    def _os_name() -> str:
        """Read the OS product name (e.g. ``Windows 11 Pro``)."""
        if sys.platform == "win32":
            rows = query_cim("Win32_OperatingSystem", ["Caption"])
            if rows:
                return clean(rows[0].get("Caption"))
            return f"Windows {platform.release()}".strip()

        if sys.platform == "darwin":
            return f"macOS {platform.mac_ver()[0]}".strip()

        release = read_text_file("/etc/os-release")
        if release:
            for line in release.splitlines():
                if line.startswith("PRETTY_NAME="):
                    return line.partition("=")[2].strip().strip('"')
        return clean(f"{platform.system()} {platform.release()}".strip())

    @staticmethod
    def collect_python() -> dict[str, Any]:
        """Collect the running interpreter's version and location."""
        return {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": clean(sys.executable),
            "compiler": clean(platform.python_compiler()),
        }

    @staticmethod
    def collect_qt() -> dict[str, Any]:
        """Collect the PyQt and Qt versions this app is running against."""
        return {
            "pyqt_version": QtCore.PYQT_VERSION_STR,
            "qt_version": QtCore.QT_VERSION_STR,
        }

    @staticmethod
    def collect_tools() -> list[dict[str, Any]]:
        """Detect common developer tools and their versions."""
        tools: list[dict[str, Any]] = []
        for key, name, executable, arguments in SystemInfoCollector.TOOLS:
            path = shutil.which(executable)
            if not path:
                tools.append(
                    {"key": key, "name": name, "installed": False, "version": NOT_INSTALLED, "path": None}
                )
                continue

            output = run_command(SystemInfoCollector._build_command(path, arguments))
            tools.append(
                {
                    "key": key,
                    "name": name,
                    "installed": True,
                    "version": SystemInfoCollector._parse_version(output),
                    "path": path,
                }
            )
        return tools

    @staticmethod
    def _build_command(path: str, arguments: Sequence[str]) -> list[str]:
        """Build an argv for a resolved executable.

        Windows batch shims (npm.cmd, and friends) are not executable images, so
        CreateProcess cannot launch them directly — they must go through cmd.
        """
        if sys.platform == "win32" and path.lower().endswith((".cmd", ".bat")):
            return ["cmd", "/c", path, *arguments]
        return [path, *arguments]

    @staticmethod
    def _parse_version(output: str | None) -> str:
        """Reduce a tool's version output to a bare version string.

        Handles the common shapes: ``git version 2.43.0``, ``v22.1.0``,
        ``Docker version 25.0.3, build abc``, ``openjdk version "21.0.1"``.
        """
        line = first_line(output)
        if line == UNAVAILABLE:
            return UNAVAILABLE
        match = SystemInfoCollector._VERSION_RE.search(line)
        return match.group(0) if match else line

    @staticmethod
    def find_tool(tools: Iterable[dict[str, Any]], key: str) -> dict[str, Any]:
        """Look up a single detected tool by key."""
        for tool in tools:
            if tool.get("key") == key:
                return tool
        return {"key": key, "name": key, "installed": False, "version": NOT_INSTALLED, "path": None}

    # -- network ----------------------------------------------------------- #

    @staticmethod
    def collect_network() -> list[dict[str, Any]]:
        """Collect up interfaces with an IPv4 address."""
        interfaces: list[dict[str, Any]] = []
        addresses = psutil.net_if_addrs()
        try:
            stats = psutil.net_if_stats()
        except (OSError, RuntimeError):
            stats = {}

        for name, address_list in addresses.items():
            ipv4 = ""
            mac = ""
            for address in address_list:
                if address.family == socket.AF_INET and not ipv4:
                    ipv4 = address.address
                elif getattr(psutil, "AF_LINK", None) and address.family == psutil.AF_LINK and not mac:
                    mac = address.address

            if not ipv4 or ipv4.startswith("127."):
                continue

            stat = stats.get(name)
            interfaces.append(
                {
                    "name": name,
                    "ipv4": ipv4,
                    "mac": mac or UNAVAILABLE,
                    "is_up": bool(stat.isup) if stat else True,
                    "speed_mbps": stat.speed if stat and stat.speed else None,
                }
            )
        return interfaces


# --------------------------------------------------------------------------- #
# Background worker
# --------------------------------------------------------------------------- #


class InfoWorker(QtCore.QThread):
    """Runs :meth:`SystemInfoCollector.collect` off the UI thread."""

    completed = QtCore.pyqtSignal(dict)
    failed = QtCore.pyqtSignal(str)

    def __init__(
        self,
        screens: list[dict[str, Any]],
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        # Captured on the GUI thread: QScreen must not be touched from here.
        self._screens = screens

    def run(self) -> None:  # noqa: D102 - QThread entry point
        try:
            self.completed.emit(SystemInfoCollector.collect(self._screens))
        except Exception as exc:  # noqa: BLE001 - surface, never crash
            self.failed.emit(str(exc))


# --------------------------------------------------------------------------- #
# Widgets
# --------------------------------------------------------------------------- #


class ElidedLabel(QtWidgets.QLabel):
    """A QLabel that elides its text with an ellipsis instead of growing."""

    def __init__(self, text: str = "", parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._full_text = text
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred
        )

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._full_text = text
        super().setText(text)
        metrics = QtGui.QFontMetrics(self.font())
        self.setToolTip(text if metrics.horizontalAdvance(text) > self.width() else "")
        self.update()

    def minimumSizeHint(self) -> QtCore.QSize:  # noqa: N802 - Qt naming
        return QtCore.QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:  # noqa: N802 - Qt naming
        painter = QtGui.QPainter(self)
        metrics = painter.fontMetrics()
        elided = metrics.elidedText(self._full_text, QtCore.Qt.ElideRight, self.width())
        painter.drawText(self.rect(), int(self.alignment()), elided)


class IconChip(QtWidgets.QLabel):
    """A rounded, tinted square holding an item's vector icon."""

    def __init__(self, key: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._key = key
        self.setFixedSize(ICON_CHIP_SIZE, ICON_CHIP_SIZE)
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.refresh_theme()

    def refresh_theme(self) -> None:
        """Re-render the glyph and tint for the active palette."""
        p = theme.palette()
        color = theme.accent(self._key)
        self.setPixmap(theme.icon_pixmap(self._key, color, size=ICON_CHIP_GLYPH))
        self.setStyleSheet(
            f"background: {theme.tint(color, p.chip_fill)};"
            f"border: 1px solid {theme.tint(color, p.chip_border)};"
            "border-radius: 11px;"
        )


class InfoCard(QtWidgets.QFrame):
    """A selectable card showing an icon, a title, a headline value and a subtitle."""

    clicked = QtCore.pyqtSignal(str)

    def __init__(
        self,
        key: str,
        title: str,
        value: str = UNAVAILABLE,
        subtitle: str = "",
        show_progress: bool = False,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.key = key
        self.setObjectName("infoCard")
        self.setProperty("selected", False)
        self.setMinimumHeight(CARD_MIN_HEIGHT)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setAccessibleName(title)
        self.setToolTip(f"Show {title} details")

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(CARD_PADDING, CARD_PADDING, CARD_PADDING, CARD_PADDING)
        layout.setSpacing(12)
        self._chip = IconChip(key)
        layout.addWidget(self._chip, 0, QtCore.Qt.AlignTop)

        body = QtWidgets.QVBoxLayout()
        body.setSpacing(2)

        self._title_label = QtWidgets.QLabel(title)
        self._title_label.setObjectName("cardTitle")
        body.addWidget(self._title_label)

        self._value_label = ElidedLabel(value)
        self._value_label.setObjectName("cardValue")
        body.addWidget(self._value_label)

        self._subtitle_label = ElidedLabel(subtitle)
        self._subtitle_label.setObjectName("cardSubtitle")
        self._subtitle_label.setVisible(bool(subtitle))
        body.addWidget(self._subtitle_label)

        self._progress = QtWidgets.QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(PROGRESS_HEIGHT)
        self._progress.setProperty("level", "normal")
        self._progress.setVisible(show_progress)
        body.addSpacing(2)
        body.addWidget(self._progress)
        body.addStretch(1)

        layout.addLayout(body, 1)

    def set_data(self, value: str, subtitle: str = "") -> None:
        """Update the card's headline value and subtitle."""
        self._value_label.setText(value)
        self._subtitle_label.setText(subtitle)
        self._subtitle_label.setVisible(bool(subtitle))

    def set_progress(self, percent: float | None) -> None:
        """Show a usage bar, or hide it when ``percent`` is None."""
        if percent is None:
            self._progress.setVisible(False)
            return
        self._progress.setVisible(True)
        self._progress.setValue(int(max(0, min(100, percent))))
        self._progress.setProperty("level", usage_level(percent))
        self._progress.style().unpolish(self._progress)
        self._progress.style().polish(self._progress)

    def set_selected(self, selected: bool) -> None:
        """Apply or clear the selected visual state."""
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def refresh_theme(self) -> None:
        """Re-render palette-dependent parts the stylesheet cannot reach."""
        self._chip.refresh_theme()

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:  # noqa: N802 - Qt naming
        if event.button() == QtCore.Qt.LeftButton:
            self.setFocus(QtCore.Qt.MouseFocusReason)
            self.clicked.emit(self.key)
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:  # noqa: N802 - Qt naming
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter, QtCore.Qt.Key_Space):
            self.clicked.emit(self.key)
            event.accept()
            return
        super().keyPressEvent(event)


class SectionPanel(QtWidgets.QFrame):
    """A panel holding a responsive grid of :class:`InfoCard`.

    Used as a tab page, so the section name lives on the tab itself and only the
    caption is repeated here.
    """

    MAX_COLUMNS = 3

    def __init__(
        self,
        caption: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("sectionPanel")
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)

        self._cards: list[InfoCard] = []
        self._columns = 1

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(CARD_SPACING)

        if caption:
            caption_label = QtWidgets.QLabel(caption)
            caption_label.setObjectName("sectionCaption")
            layout.addWidget(caption_label)
            layout.addSpacing(2)

        self._grid = QtWidgets.QGridLayout()
        self._grid.setSpacing(CARD_SPACING)
        layout.addLayout(self._grid)
        layout.addStretch(1)

    def add_card(self, card: InfoCard) -> None:
        """Append a card to the panel."""
        self._cards.append(card)
        self._relayout()

    def set_columns(self, columns: int) -> None:
        """Re-flow the cards into ``columns`` columns."""
        columns = max(1, min(self.MAX_COLUMNS, columns))
        if columns == self._columns:
            return
        self._columns = columns
        self._relayout()

    def _relayout(self) -> None:
        for card in self._cards:
            self._grid.removeWidget(card)
        for index, card in enumerate(self._cards):
            self._grid.addWidget(card, index // self._columns, index % self._columns)
        for column in range(self.MAX_COLUMNS):
            self._grid.setColumnStretch(column, 1 if column < self._columns else 0)

        # A hidden tab page does not re-activate its layout on its own, so its
        # sizeHint would keep reporting the previous column count.
        self._grid.invalidate()
        self.layout().activate()
        self.updateGeometry()


class DetailPanel(QtWidgets.QFrame):
    """The panel showing the full specification list."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("detailPanel")

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(4)

        self._title_label = QtWidgets.QLabel("Details")
        self._title_label.setObjectName("detailTitle")
        layout.addWidget(self._title_label)

        self._hint_label = QtWidgets.QLabel("")
        self._hint_label.setObjectName("detailHint")
        layout.addWidget(self._hint_label)
        layout.addSpacing(12)

        self._grid = QtWidgets.QGridLayout()
        self._grid.setHorizontalSpacing(24)
        self._grid.setVerticalSpacing(7)
        self._grid.setColumnMinimumWidth(0, 180)
        self._grid.setColumnStretch(1, 1)
        layout.addLayout(self._grid)

    def _clear_grid(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def show_details(self, title: str, rows: Sequence[tuple[str, str]], hint: str = "") -> None:
        """Render ``rows`` as a selectable key/value list under ``title``.

        Rows are ``(key, value)`` pairs, with three special forms:
        ``("#", text)`` a section heading, ``("##", text)`` a group heading and
        ``("", "")`` a horizontal divider.
        """
        self._title_label.setText(title)
        self._hint_label.setText(hint)
        self._hint_label.setVisible(bool(hint))
        self._clear_grid()

        for index, (key, value) in enumerate(rows):
            if key == SECTION_MARK:
                label = QtWidgets.QLabel(value)
                label.setObjectName("detailSection")
                label.setContentsMargins(0, 14, 0, 4)
                self._grid.addWidget(label, index, 0, 1, 2)
            elif key == GROUP_MARK:
                icon_row = self._build_group_header(value)
                self._grid.addWidget(icon_row, index, 0, 1, 2)
            elif not key and not value:
                separator = QtWidgets.QFrame()
                separator.setObjectName("divider")
                separator.setFixedHeight(1)
                self._grid.addWidget(separator, index, 0, 1, 2)
            else:
                key_label = QtWidgets.QLabel(key)
                key_label.setObjectName("detailKey")
                key_label.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)

                value_label = QtWidgets.QLabel(value)
                value_label.setObjectName("detailValue")
                value_label.setWordWrap(True)
                value_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)

                self._grid.addWidget(key_label, index, 0)
                self._grid.addWidget(value_label, index, 1)

    def _build_group_header(self, text: str) -> QtWidgets.QWidget:
        """Build a group heading with its matching icon."""
        key, _, title = text.partition("|")
        container = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(container)
        row.setContentsMargins(0, 10, 0, 2)
        row.setSpacing(8)

        icon = QtWidgets.QLabel()
        icon.setPixmap(theme.icon_pixmap(key, theme.accent(key), size=15))
        row.addWidget(icon)

        label = QtWidgets.QLabel(title or key)
        label.setObjectName("detailGroup")
        row.addWidget(label)
        row.addStretch(1)
        return container


# --------------------------------------------------------------------------- #
# Main window
# --------------------------------------------------------------------------- #


class MainWindow(QtWidgets.QMainWindow):
    """The dashboard window: header, Hardware/Software panels, detail panel."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(theme.app_icon())
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self._apply_default_geometry()

        self._data: dict[str, Any] = {}
        self._cards: dict[str, InfoCard] = {}
        self._selected_key: str | None = None
        self._worker: InfoWorker | None = None
        self._last_updated: datetime | None = None
        self._fitted = False

        self._build_ui()
        self._apply_theme()

        self._status_timer = QtCore.QTimer(self)
        self._status_timer.setInterval(STATUS_TICK_MS)
        self._status_timer.timeout.connect(self._tick_status)
        self._status_timer.start()

        QtCore.QTimer.singleShot(0, self.refresh)

    # -- construction ------------------------------------------------------ #

    def _build_ui(self) -> None:
        root = QtWidgets.QWidget()
        root.setObjectName("rootWidget")
        self.setCentralWidget(root)

        root_layout = QtWidgets.QVBoxLayout(root)
        root_layout.setContentsMargins(WINDOW_MARGIN, WINDOW_MARGIN, WINDOW_MARGIN, WINDOW_MARGIN)
        root_layout.setSpacing(SECTION_SPACING)
        root_layout.addLayout(self._build_header())

        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

        content = QtWidgets.QWidget()
        content.setObjectName("contentWidget")
        content_layout = QtWidgets.QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(SECTION_SPACING)

        self._hardware_panel = SectionPanel("Processor, graphics, memory and storage")
        self._software_panel = SectionPanel("Operating system and installed tooling")
        self._build_cards()

        # Hardware and Software are tab pages; Hardware opens first.
        self._tabs = QtWidgets.QTabWidget()
        self._tabs.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum
        )
        self._tabs.addTab(
            self._hardware_panel, theme.make_icon("hardware", theme.accent("hardware"), 17), "  Hardware"
        )
        self._tabs.addTab(
            self._software_panel, theme.make_icon("software", theme.accent("software"), 17), "  Software"
        )
        self._tabs.setCurrentIndex(0)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        content_layout.addWidget(self._tabs)

        self._detail_panel = DetailPanel()
        self._detail_panel.setVisible(False)
        content_layout.addWidget(self._detail_panel)
        content_layout.addStretch(1)

        scroll_area.setWidget(content)
        self._scroll_area = scroll_area
        root_layout.addWidget(scroll_area, 1)

        footer = QtWidgets.QLabel(BRAND_TEXT)
        footer.setObjectName("appFooter")
        footer.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        root_layout.addWidget(footer)

    def _build_header(self) -> QtWidgets.QHBoxLayout:
        header = QtWidgets.QHBoxLayout()
        header.setSpacing(12)

        left = QtWidgets.QVBoxLayout()
        left.setSpacing(2)

        title_row = QtWidgets.QHBoxLayout()
        title_row.setSpacing(10)
        title_icon = QtWidgets.QLabel()
        title_icon.setPixmap(theme.app_icon().pixmap(32, 32))
        title_row.addWidget(title_icon)

        title = QtWidgets.QLabel(APP_NAME)
        title.setObjectName("appTitle")
        title_row.addWidget(title)
        title_row.addStretch(1)
        left.addLayout(title_row)

        self._summary_label = ElidedLabel("Collecting system information...")
        self._summary_label.setObjectName("appSummary")
        left.addWidget(self._summary_label)

        self._status_label = QtWidgets.QLabel("Ready")
        self._status_label.setObjectName("appStatus")
        left.addWidget(self._status_label)

        header.addLayout(left, 1)
        header.addLayout(self._build_header_buttons())
        return header

    def _build_header_buttons(self) -> QtWidgets.QVBoxLayout:
        self._refresh_button = QtWidgets.QPushButton("  Refresh")
        self._refresh_button.setObjectName("primaryButton")
        self._refresh_button.setIcon(theme.make_icon("refresh", "#FFFFFF", 18))
        self._refresh_button.setToolTip("Collect system information again")
        self._refresh_button.clicked.connect(self.refresh)

        self._details_button = QtWidgets.QPushButton("  Details")
        self._details_button.setObjectName("secondaryButton")
        self._details_button.setIcon(theme.make_icon("details", theme.palette().text_secondary, 18))
        self._details_button.setCheckable(True)
        self._details_button.setToolTip("Show the full specification list")
        self._details_button.toggled.connect(self._on_details_toggled)

        self._save_button = QtWidgets.QPushButton("  Save")
        self._save_button.setObjectName("secondaryButton")
        self._save_button.setProperty("menu", True)
        self._save_button.setIcon(theme.make_icon("save", theme.palette().text_secondary, 18))
        self._save_button.setToolTip("Save the collected information as JSON or text")
        # The dropdown indicator overlaps the label unless the width is pinned.
        self._save_button.setMinimumWidth(SAVE_BUTTON_MIN_WIDTH)

        save_menu = QtWidgets.QMenu(self)
        save_menu.addAction("JSON file (.json)", self.export_json)
        save_menu.addAction("Text file (.txt)", self.export_text)
        save_menu.addAction("PDF report (.pdf)", self.export_pdf)
        self._save_button.setMenu(save_menu)

        self._print_button = QtWidgets.QPushButton()
        self._print_button.setObjectName("secondaryButton")
        self._print_button.setProperty("compact", True)
        self._print_button.setFixedWidth(BUTTON_HEIGHT)
        self._print_button.setToolTip("Print the specification report (A4)")
        self._print_button.clicked.connect(self.print_report)

        self._theme_button = QtWidgets.QPushButton()
        self._theme_button.setObjectName("secondaryButton")
        self._theme_button.setProperty("compact", True)
        self._theme_button.setFixedWidth(BUTTON_HEIGHT)
        self._theme_button.clicked.connect(self._toggle_theme)

        buttons = QtWidgets.QHBoxLayout()
        buttons.setSpacing(8)
        for button in (
            self._refresh_button,
            self._details_button,
            self._save_button,
            self._print_button,
            self._theme_button,
        ):
            button.setFixedHeight(BUTTON_HEIGHT)
            button.setCursor(QtCore.Qt.PointingHandCursor)
            buttons.addWidget(button)

        self._details_button.setEnabled(False)
        self._save_button.setEnabled(False)
        self._print_button.setEnabled(False)

        wrapper = QtWidgets.QVBoxLayout()
        wrapper.addLayout(buttons)
        wrapper.addStretch(1)
        return wrapper

    def _build_cards(self) -> None:
        titles = {
            "cpu": "CPU",
            "motherboard": "Motherboard",
            "gpu": "GPU",
            "display": "Display",
            "memory": "Memory",
            "storage": "Storage",
            "bios": "BIOS / Firmware",
            "os": "Operating System",
            "python": "Python",
            "qt": "PyQt / Qt",
            "git": "Git",
            "node": "Node.js / npm",
            "tools": "Developer Tools",
            "network": "Network",
        }
        for key in HARDWARE_KEYS + SOFTWARE_KEYS:
            panel = self._hardware_panel if key in HARDWARE_KEYS else self._software_panel
            card = InfoCard(key, titles[key], show_progress=key in ("memory", "storage"))
            card.clicked.connect(self._on_card_clicked)
            panel.add_card(card)
            self._cards[key] = card

    # -- responsive layout ------------------------------------------------- #

    def _apply_default_geometry(self) -> None:
        """Size for 1080p, clamped to the real screen, and centre the window."""
        screen = QtWidgets.QApplication.primaryScreen()
        if screen is None:
            self.resize(WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT)
            return

        available = screen.availableGeometry()
        self.resize(
            min(WINDOW_DEFAULT_WIDTH, available.width()),
            min(WINDOW_DEFAULT_HEIGHT, available.height()),
        )
        self._centre_on_screen()

    def _centre_on_screen(self) -> None:
        """Centre the window on the screen that hosts it."""
        screen = self.screen() if hasattr(self, "screen") else None
        screen = screen or QtWidgets.QApplication.primaryScreen()
        if screen is None:
            return
        frame = self.frameGeometry()
        frame.moveCenter(screen.availableGeometry().center())
        self.move(frame.topLeft())

    def _fit_window_to_summary(self) -> None:
        """Grow the window once so the summary cards need no scrolling.

        Sized against the taller of the two tabs, so switching tabs never
        introduces a scrollbar. The detail panel is deliberately left out of the
        calculation: it opens into the space below and scrolls when it is long.
        """
        if self._fitted or self.isMaximized() or self.isFullScreen():
            return

        viewport_height = self._scroll_area.viewport().height()
        if viewport_height <= 0:
            return  # not laid out yet
        self._fitted = True

        tallest_page = max(
            page.sizeHint().height()
            for page in (self._hardware_panel, self._software_panel)
        )
        needed_content = (
            tallest_page + self._tabs.tabBar().sizeHint().height() + TAB_PANE_SPACING
        )
        # Everything outside the scroll viewport: header, footer and margins.
        chrome = self.height() - viewport_height

        screen = QtWidgets.QApplication.primaryScreen()
        limit = screen.availableGeometry().height() if screen else needed_content + chrome
        height = min(needed_content + chrome, limit)
        if height <= self.height():
            return

        self.resize(self.width(), height)
        self._centre_on_screen()

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        width = self.width()
        if width >= THREE_COLUMN_WIDTH:
            columns = 3
        elif width >= TWO_COLUMN_WIDTH:
            columns = 2
        else:
            columns = 1
        self._hardware_panel.set_columns(columns)
        self._software_panel.set_columns(columns)
        self._sync_tab_height()

    def _on_tab_changed(self, _index: int) -> None:
        # The selected card is no longer on screen, so drop back to the full
        # list rather than showing details for a hidden item.
        self._select_card(None)
        self._sync_tab_height()
        self._update_details()

    def _sync_tab_height(self) -> None:
        """Cap the tab widget to the height its current page actually needs.

        QTabWidget reports the full available height as its sizeHint here, so a
        Maximum size policy alone lets the page swallow the space the detail
        panel opens into.
        """
        page = self._tabs.currentWidget()
        if page is None:
            return
        self._tabs.setMaximumHeight(
            page.sizeHint().height()
            + self._tabs.tabBar().sizeHint().height()
            + TAB_PANE_SPACING
        )

    # -- theme ------------------------------------------------------------- #

    def _toggle_theme(self) -> None:
        """Switch between the dark and light palettes."""
        theme.toggle_mode()
        self._apply_theme()

    def _apply_theme(self) -> None:
        """Re-skin the whole window for the active palette."""
        p = theme.palette()
        app = QtWidgets.QApplication.instance()
        if app is not None:
            theme.apply_palette(app, p)

        # Icons are baked pixmaps, so the stylesheet cannot recolour them.
        self._refresh_button.setIcon(theme.make_icon("refresh", p.on_primary, 18))
        self._details_button.setIcon(theme.make_icon("details", p.text_secondary, 18))
        self._save_button.setIcon(theme.make_icon("save", p.text_secondary, 18))
        self._print_button.setIcon(theme.make_icon("print", p.text_secondary, 18))
        for index, key in enumerate(("hardware", "software")):
            self._tabs.setTabIcon(index, theme.make_icon(key, theme.accent(key), 17))
        for card in self._cards.values():
            card.refresh_theme()

        going_light = p.name == theme.DARK.name
        self._theme_button.setIcon(
            theme.make_icon("sun" if going_light else "moon", p.text_secondary, 18)
        )
        self._theme_button.setToolTip(
            "Switch to the light theme" if going_light else "Switch to the dark theme"
        )
        self._update_details()  # rebuilds the group icons

    # -- data flow --------------------------------------------------------- #

    def refresh(self) -> None:
        """Kick off a background collection run."""
        if self._worker is not None and self._worker.isRunning():
            return

        self._set_busy(True)
        self._set_status("Collecting system information...")

        self._worker = InfoWorker(SystemInfoCollector.capture_screens(), self)
        self._worker.completed.connect(self._on_completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _on_completed(self, data: dict[str, Any]) -> None:
        self._data = data
        self._last_updated = datetime.now()
        self._update_header()
        self._update_cards()
        self._sync_tab_height()
        self._update_details()
        # Once the cards carry real text their height is final; let the pending
        # layout pass run before measuring what the window needs.
        QtCore.QTimer.singleShot(0, self._fit_window_to_summary)

        errors = data.get("meta", {}).get("errors", [])
        if errors:
            self._set_status("Some information could not be retrieved", tone="warning")
        else:
            self._tick_status()

    def _on_failed(self, message: str) -> None:
        self._set_status(f"Collection failed: {message}", tone="danger")

    def _on_worker_finished(self) -> None:
        self._set_busy(False)
        self._worker = None

    def _set_busy(self, busy: bool) -> None:
        has_data = bool(self._data)
        self._refresh_button.setEnabled(not busy)
        self._save_button.setEnabled(not busy and has_data)
        self._print_button.setEnabled(not busy and has_data)
        self._details_button.setEnabled(not busy and has_data)

    def _set_status(self, message: str, tone: str = "normal") -> None:
        self._status_label.setText(message)
        self._status_label.setProperty("tone", tone)
        self._status_label.style().unpolish(self._status_label)
        self._status_label.style().polish(self._status_label)

    def _tick_status(self) -> None:
        """Refresh the "Updated N ago" text without re-collecting anything."""
        if self._last_updated is None or self._status_label.property("tone") in ("warning", "danger"):
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self._set_status(f"Updated {format_relative(self._last_updated)}")

    # -- rendering --------------------------------------------------------- #

    def _update_header(self) -> None:
        overview = self._data.get("overview", {})
        summary = " · ".join(
            part
            for part in (
                overview.get("os"),
                overview.get("cpu"),
                f"{overview.get('memory_total')} RAM" if overview.get("memory_total") else None,
            )
            if part and part != UNAVAILABLE
        )
        stamp = self._last_updated.strftime("%Y-%m-%d %H:%M:%S") if self._last_updated else ""
        self._summary_label.setText(f"{summary}    Last updated {stamp}" if summary else UNAVAILABLE)

    def _update_cards(self) -> None:
        hardware = self._data.get("hardware", {})
        software = self._data.get("software", {})
        tools = software.get("tools", [])

        self._update_cpu_card(hardware.get("cpu", {}))
        self._update_motherboard_card(hardware.get("motherboard", {}))
        self._update_gpu_card(hardware.get("gpu", []))
        self._update_display_card(hardware.get("display", []))
        self._update_memory_card(hardware.get("memory", {}))
        self._update_storage_card(hardware.get("storage", []))
        self._update_bios_card(hardware.get("bios", {}))

        self._update_os_card(software.get("os", {}))
        self._update_python_card(software.get("python", {}))
        self._update_qt_card(software.get("qt", {}))
        self._update_git_card(tools)
        self._update_node_card(tools)
        self._update_tools_card(tools)
        self._update_network_card(self._data.get("network", []))

    def _update_cpu_card(self, cpu: dict[str, Any]) -> None:
        parts = []
        if cpu.get("physical_cores"):
            parts.append(f"{cpu['physical_cores']} physical")
        if cpu.get("logical_cores"):
            parts.append(f"{cpu['logical_cores']} logical")
        if cpu.get("usage_percent") is not None:
            parts.append(f"{cpu['usage_percent']:.0f}%")
        self._cards["cpu"].set_data(clean(cpu.get("model")), " · ".join(parts))

    def _update_motherboard_card(self, board: dict[str, Any]) -> None:
        manufacturer = clean(board.get("manufacturer"))
        product = clean(board.get("product"))
        value = product if manufacturer == UNAVAILABLE else f"{manufacturer} {product}"
        system_model = clean(board.get("system_model"), "")
        self._cards["motherboard"].set_data(value.strip(), system_model)

    def _update_display_card(self, displays: list[dict[str, Any]]) -> None:
        card = self._cards["display"]
        if not displays:
            card.set_data(UNAVAILABLE, "")
            return

        primary = next((d for d in displays if d.get("primary")), displays[0])
        model = clean(primary.get("model"))
        if model == UNAVAILABLE:
            model = clean(primary.get("name"))

        parts = []
        if primary.get("width_px") and primary.get("height_px"):
            parts.append(f"{primary['width_px']} × {primary['height_px']}")
        if primary.get("refresh_hz"):
            parts.append(f"{primary['refresh_hz']} Hz")
        if primary.get("diagonal_inch"):
            parts.append(f'{primary["diagonal_inch"]}"')
        if len(displays) > 1:
            parts.append(f"+{len(displays) - 1} more")
        card.set_data(model, " · ".join(parts))

    def _update_gpu_card(self, gpus: list[dict[str, Any]]) -> None:
        if not gpus:
            self._cards["gpu"].set_data(UNAVAILABLE, "")
            return

        primary = gpus[0]
        parts = []
        if primary.get("memory_bytes"):
            parts.append(format_bytes(primary["memory_bytes"]))
        driver = clean(primary.get("driver_version"))
        if driver != UNAVAILABLE:
            parts.append(f"Driver {driver}")
        if len(gpus) > 1:
            parts.append(f"+{len(gpus) - 1} more")
        self._cards["gpu"].set_data(clean(primary.get("model")), " · ".join(parts))

    def _update_memory_card(self, memory: dict[str, Any]) -> None:
        card = self._cards["memory"]
        total = memory.get("total_bytes")
        if not total:
            card.set_data(UNAVAILABLE, "")
            card.set_progress(None)
            return

        percent = memory.get("usage_percent") or 0
        card.set_data(
            f"{format_bytes(memory.get('used_bytes'))} / {format_bytes(total)}",
            f"{percent:.0f}% used · {format_bytes(memory.get('available_bytes'))} available",
        )
        card.set_progress(percent)

    def _update_storage_card(self, disks: list[dict[str, Any]]) -> None:
        card = self._cards["storage"]
        if not disks:
            card.set_data(UNAVAILABLE, "")
            card.set_progress(None)
            return

        system_disk = next((disk for disk in disks if disk.get("is_system")), disks[0])
        percent = system_disk.get("usage_percent") or 0
        suffix = f" · {len(disks)} volumes" if len(disks) > 1 else ""
        card.set_data(
            f"{system_disk['mountpoint']}  "
            f"{format_bytes(system_disk.get('used_bytes'))} / {format_bytes(system_disk.get('total_bytes'))}",
            f"{percent:.0f}% used · {format_bytes(system_disk.get('free_bytes'))} free{suffix}",
        )
        card.set_progress(percent)

    def _update_bios_card(self, bios: dict[str, Any]) -> None:
        manufacturer = clean(bios.get("manufacturer"))
        version = clean(bios.get("version"))
        value = version if manufacturer == UNAVAILABLE else f"{manufacturer} {version}"
        self._cards["bios"].set_data(value.strip(), f"Released {clean(bios.get('release_date'))}")

    def _update_os_card(self, os_info: dict[str, Any]) -> None:
        parts = [
            clean(os_info.get("architecture")),
            clean(os_info.get("hostname")),
            f"up {clean(os_info.get('uptime'))}",
        ]
        self._cards["os"].set_data(
            clean(os_info.get("name")),
            " · ".join(part for part in parts if part and UNAVAILABLE not in part),
        )

    def _update_python_card(self, python_info: dict[str, Any]) -> None:
        self._cards["python"].set_data(
            f"{clean(python_info.get('implementation'))} {clean(python_info.get('version'))}",
            clean(python_info.get("executable"), ""),
        )

    def _update_qt_card(self, qt_info: dict[str, Any]) -> None:
        self._cards["qt"].set_data(
            f"PyQt {clean(qt_info.get('pyqt_version'))}",
            f"Qt {clean(qt_info.get('qt_version'))}",
        )

    def _update_git_card(self, tools: list[dict[str, Any]]) -> None:
        git = SystemInfoCollector.find_tool(tools, "git")
        self._cards["git"].set_data(
            clean(git.get("version")) if git.get("installed") else NOT_INSTALLED,
            clean(git.get("path"), "") if git.get("installed") else "",
        )

    def _update_node_card(self, tools: list[dict[str, Any]]) -> None:
        node = SystemInfoCollector.find_tool(tools, "node")
        npm = SystemInfoCollector.find_tool(tools, "npm")
        if not node.get("installed"):
            self._cards["node"].set_data(NOT_INSTALLED, "")
            return
        subtitle = f"npm {npm['version']}" if npm.get("installed") else f"npm {NOT_INSTALLED}"
        self._cards["node"].set_data(f"Node.js {clean(node.get('version'))}", subtitle)

    def _update_tools_card(self, tools: list[dict[str, Any]]) -> None:
        extras = [tool for tool in tools if tool.get("key") not in ("git", "node", "npm")]
        installed = [tool for tool in extras if tool.get("installed")]
        if not installed:
            self._cards["tools"].set_data("None detected", f"{len(extras)} tools checked")
            return
        self._cards["tools"].set_data(
            ", ".join(tool["name"] for tool in installed),
            f"{len(installed)} of {len(extras)} detected",
        )

    def _update_network_card(self, interfaces: list[dict[str, Any]]) -> None:
        if not interfaces:
            self._cards["network"].set_data("No active interface", "")
            return
        primary = interfaces[0]
        suffix = f" · +{len(interfaces) - 1} more" if len(interfaces) > 1 else ""
        self._cards["network"].set_data(clean(primary.get("ipv4")), f"{primary['name']}{suffix}")

    # -- details ----------------------------------------------------------- #

    def _on_details_toggled(self, checked: bool) -> None:
        if not checked:
            self._select_card(None)
        self._update_details()

    def _on_card_clicked(self, key: str) -> None:
        # Clicking a card focuses that item and opens the detail view.
        self._select_card(key)
        if self._details_button.isChecked():
            self._update_details()
        else:
            self._details_button.setChecked(True)  # triggers _update_details

    def _select_card(self, key: str | None) -> None:
        self._selected_key = key
        for card_key, card in self._cards.items():
            card.set_selected(card_key == key)

    def _update_details(self) -> None:
        """Render the detail panel for the current selection, or hide it."""
        if not self._details_button.isChecked() or not self._data:
            self._detail_panel.setVisible(False)
            return

        self._detail_panel.setVisible(True)
        if self._selected_key:
            card = self._cards[self._selected_key]
            builder = self._detail_builders()[self._selected_key]
            self._detail_panel.show_details(
                card.accessibleName(),
                builder(),
                hint="Press Details again to return to the summary.",
            )
        else:
            self._detail_panel.show_details(
                "Full specifications",
                self._all_detail_rows(),
                hint="Click any card above to focus a single item.",
            )

    def _detail_builders(self) -> dict[str, Callable[[], list[tuple[str, str]]]]:
        return {
            "cpu": self._cpu_details,
            "motherboard": self._motherboard_details,
            "gpu": self._gpu_details,
            "display": self._display_details,
            "memory": self._memory_details,
            "storage": self._storage_details,
            "bios": self._bios_details,
            "os": self._os_details,
            "python": self._python_details,
            "qt": self._qt_details,
            "git": lambda: self._single_tool_details("git"),
            "node": self._node_details,
            "tools": self._tools_details,
            "network": self._network_details,
        }

    def _all_detail_rows(self) -> list[tuple[str, str]]:
        """Every specification, grouped by section — also used by the text export."""
        builders = self._detail_builders()
        rows: list[tuple[str, str]] = []
        for section, keys in (("Hardware", HARDWARE_KEYS), ("Software", SOFTWARE_KEYS)):
            rows.append((SECTION_MARK, section))
            for key in keys:
                rows.append((GROUP_MARK, f"{key}|{self._cards[key].accessibleName()}"))
                rows.extend(builders[key]())
        return rows

    def _cpu_details(self) -> list[tuple[str, str]]:
        cpu = self._data.get("hardware", {}).get("cpu", {})
        return [
            ("Model", clean(cpu.get("model"))),
            ("Architecture", clean(cpu.get("architecture"))),
            ("Physical cores", clean(cpu.get("physical_cores"))),
            ("Logical cores", clean(cpu.get("logical_cores"))),
            ("Current frequency", f"{cpu['current_frequency_mhz']} MHz" if cpu.get("current_frequency_mhz") else UNAVAILABLE),
            ("Max frequency", f"{cpu['max_frequency_mhz']} MHz" if cpu.get("max_frequency_mhz") else UNAVAILABLE),
            ("Current usage", f"{cpu['usage_percent']:.0f}%" if cpu.get("usage_percent") is not None else UNAVAILABLE),
        ]

    def _motherboard_details(self) -> list[tuple[str, str]]:
        board = self._data.get("hardware", {}).get("motherboard", {})
        return [
            ("Manufacturer", clean(board.get("manufacturer"))),
            ("Product", clean(board.get("product"))),
            ("Version", clean(board.get("version"))),
            ("Serial number", clean(board.get("serial"))),
            ("", ""),
            ("System manufacturer", clean(board.get("system_manufacturer"))),
            ("System model", clean(board.get("system_model"))),
        ]

    def _display_details(self) -> list[tuple[str, str]]:
        displays = self._data.get("hardware", {}).get("display", [])
        if not displays:
            return [("Displays", UNAVAILABLE)]

        rows: list[tuple[str, str]] = []
        for index, display in enumerate(displays):
            if index:
                rows.append(("", ""))
            label = clean(display.get("model"))
            if display.get("primary"):
                label = f"{label}  (primary)"
            rows.append(("Model", label))
            rows.append(("Manufacturer", clean(display.get("manufacturer_code"))))
            rows.append(("Output", clean(display.get("name"))))

            width, height = display.get("width_px"), display.get("height_px")
            rows.append(
                ("Resolution", f"{width} × {height}" if width and height else UNAVAILABLE)
            )
            rows.append(
                (
                    "Logical resolution",
                    f"{display['logical_width_px']} × {display['logical_height_px']}"
                    f"  ({display.get('scale_percent', 100)}% scaling)",
                )
            )
            rows.append(
                ("Refresh rate", f"{display['refresh_hz']} Hz" if display.get("refresh_hz") else UNAVAILABLE)
            )
            rows.append(
                (
                    "Screen size",
                    f'{display["diagonal_inch"]}"' if display.get("diagonal_inch") else UNAVAILABLE,
                )
            )
            size_mm = display.get("size_mm")
            if size_mm:
                rows.append(("Panel size", f"{size_mm[0]} × {size_mm[1]} mm"))
            rows.append(("Serial number", clean(display.get("serial"))))
            rows.append(("Year", clean(display.get("year"))))
        return rows

    def _gpu_details(self) -> list[tuple[str, str]]:
        gpus = self._data.get("hardware", {}).get("gpu", [])
        if not gpus:
            return [("Model", UNAVAILABLE)]

        rows: list[tuple[str, str]] = []
        for index, gpu in enumerate(gpus):
            if index:
                rows.append(("", ""))
            rows.append(("Model", clean(gpu.get("model"))))
            rows.append(("Memory", format_bytes(gpu.get("memory_bytes"))))
            rows.append(("Driver", clean(gpu.get("driver_version"))))
        return rows

    def _memory_details(self) -> list[tuple[str, str]]:
        memory = self._data.get("hardware", {}).get("memory", {})
        return [
            ("Total", format_bytes(memory.get("total_bytes"))),
            ("Used", format_bytes(memory.get("used_bytes"))),
            ("Available", format_bytes(memory.get("available_bytes"))),
            ("Usage", f"{memory['usage_percent']:.0f}%" if memory.get("usage_percent") is not None else UNAVAILABLE),
            ("Swap total", format_bytes(memory.get("swap_total_bytes"))),
            ("Swap used", format_bytes(memory.get("swap_used_bytes"))),
        ]

    def _storage_details(self) -> list[tuple[str, str]]:
        disks = self._data.get("hardware", {}).get("storage", [])
        if not disks:
            return [("Volumes", UNAVAILABLE)]

        rows: list[tuple[str, str]] = []
        for index, disk in enumerate(disks):
            if index:
                rows.append(("", ""))
            label = f"{disk['mountpoint']}{'  (system)' if disk.get('is_system') else ''}"
            rows.append(("Volume", label))
            rows.append(("Device", clean(disk.get("device"))))
            rows.append(("File system", clean(disk.get("filesystem"))))
            rows.append(
                (
                    "Usage",
                    f"{format_bytes(disk.get('used_bytes'))} / {format_bytes(disk.get('total_bytes'))}"
                    f"  ({disk.get('usage_percent', 0):.0f}%)",
                )
            )
            rows.append(("Free", format_bytes(disk.get("free_bytes"))))
        return rows

    def _bios_details(self) -> list[tuple[str, str]]:
        bios = self._data.get("hardware", {}).get("bios", {})
        return [
            ("Manufacturer", clean(bios.get("manufacturer"))),
            ("Version", clean(bios.get("version"))),
            ("Release date", clean(bios.get("release_date"))),
        ]

    def _os_details(self) -> list[tuple[str, str]]:
        os_info = self._data.get("software", {}).get("os", {})
        return [
            ("Name", clean(os_info.get("name"))),
            ("Release", clean(os_info.get("release"))),
            ("Version", clean(os_info.get("version"))),
            ("Architecture", clean(os_info.get("architecture"))),
            ("Computer name", clean(os_info.get("hostname"))),
            ("Boot time", clean(os_info.get("boot_time"))),
            ("Uptime", clean(os_info.get("uptime"))),
        ]

    def _python_details(self) -> list[tuple[str, str]]:
        python_info = self._data.get("software", {}).get("python", {})
        return [
            ("Version", clean(python_info.get("version"))),
            ("Implementation", clean(python_info.get("implementation"))),
            ("Executable", clean(python_info.get("executable"))),
            ("Compiler", clean(python_info.get("compiler"))),
        ]

    def _qt_details(self) -> list[tuple[str, str]]:
        qt_info = self._data.get("software", {}).get("qt", {})
        return [
            ("PyQt version", clean(qt_info.get("pyqt_version"))),
            ("Qt version", clean(qt_info.get("qt_version"))),
        ]

    def _single_tool_details(self, key: str) -> list[tuple[str, str]]:
        tools = self._data.get("software", {}).get("tools", [])
        tool = SystemInfoCollector.find_tool(tools, key)
        return [
            ("Installed", "Yes" if tool.get("installed") else "No"),
            ("Version", clean(tool.get("version"))),
            ("Path", clean(tool.get("path"))),
        ]

    def _node_details(self) -> list[tuple[str, str]]:
        return self._single_tool_details("node") + [("", "")] + self._single_tool_details("npm")

    def _tools_details(self) -> list[tuple[str, str]]:
        tools = self._data.get("software", {}).get("tools", [])
        if not tools:
            return [("Tools", UNAVAILABLE)]
        return [
            (tool["name"], tool["version"] if tool.get("installed") else NOT_INSTALLED)
            for tool in tools
        ]

    def _network_details(self) -> list[tuple[str, str]]:
        interfaces = self._data.get("network", [])
        if not interfaces:
            return [("Interfaces", "No active interface")]

        rows: list[tuple[str, str]] = []
        for index, interface in enumerate(interfaces):
            if index:
                rows.append(("", ""))
            rows.append(("Interface", clean(interface.get("name"))))
            rows.append(("IPv4", clean(interface.get("ipv4"))))
            rows.append(("MAC", clean(interface.get("mac"))))
            rows.append(("Status", "Up" if interface.get("is_up") else "Down"))
            if interface.get("speed_mbps"):
                rows.append(("Speed", f"{interface['speed_mbps']} Mbps"))
        return rows

    # -- export ------------------------------------------------------------ #

    def export_json(self) -> None:
        """Save the collected information as a UTF-8 JSON file."""
        path = self._ask_save_path("json", "JSON files (*.json)")
        if path:
            payload = json.dumps(self._data, ensure_ascii=False, indent=2, default=str)
            self._write_file(path, payload)

    def export_text(self) -> None:
        """Save the collected information as a UTF-8 plain text report."""
        path = self._ask_save_path("txt", "Text files (*.txt)")
        if path:
            self._write_file(path, self._build_text_report())

    def _ask_save_path(self, extension: str, file_filter: str) -> str | None:
        if not self._data:
            self._set_status("Nothing to export yet", tone="warning")
            return None

        default_name = f"system_info_{datetime.now():%Y%m%d_%H%M%S}.{extension}"
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save system information", str(Path.home() / default_name), file_filter
        )
        return path or None

    def _write_file(self, path: str, content: str) -> None:
        try:
            Path(path).write_text(content, encoding="utf-8")
        except OSError as exc:
            QtWidgets.QMessageBox.critical(
                self, "Save failed", f"Could not save the file:\n\n{exc}"
            )
            return
        self._set_status(f"Saved to {Path(path).name}")

    def export_pdf(self) -> None:
        """Save the specification report as an A4 PDF."""
        path = self._ask_save_path("pdf", "PDF files (*.pdf)")
        if not path:
            return

        printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
        printer.setOutputFormat(QtPrintSupport.QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        printer.setDocName(f"{APP_NAME} report")
        self._apply_a4_layout(printer)

        try:
            self._render_report(printer)
        except Exception as exc:  # noqa: BLE001 - report to the user, never crash
            QtWidgets.QMessageBox.critical(
                self, "Save failed", f"Could not create the PDF:\n\n{exc}"
            )
            return
        self._set_status(f"Saved to {Path(path).name}")

    def print_report(self) -> None:
        """Open an A4 print preview for the specification report."""
        if not self._data:
            self._set_status("Nothing to print yet", tone="warning")
            return

        printer = QtPrintSupport.QPrinter(QtPrintSupport.QPrinter.HighResolution)
        printer.setDocName(f"{APP_NAME} report")
        self._apply_a4_layout(printer)

        preview = QtPrintSupport.QPrintPreviewDialog(printer, self)
        preview.setWindowTitle("Print preview (A4)")
        preview.resize(PREVIEW_WIDTH, PREVIEW_HEIGHT)
        preview.paintRequested.connect(self._render_report)
        preview.exec_()

    @staticmethod
    def _apply_a4_layout(printer: QtPrintSupport.QPrinter) -> None:
        """Force portrait A4 with even margins, whatever the printer default is."""
        printer.setPageLayout(
            QtGui.QPageLayout(
                QtGui.QPageSize(QtGui.QPageSize.A4),
                QtGui.QPageLayout.Portrait,
                QtCore.QMarginsF(
                    PAGE_MARGIN_MM, PAGE_MARGIN_MM, PAGE_MARGIN_MM, PAGE_MARGIN_MM
                ),
                QtGui.QPageLayout.Millimeter,
            )
        )

    def _render_report(self, printer: QtPrintSupport.QPrinter) -> None:
        """Paint the HTML report onto ``printer`` (also drives the preview)."""
        document = QtGui.QTextDocument()
        document.setHtml(self._build_html_report())
        document.print_(printer)

    def _build_html_report(self) -> str:
        """Render the full specification list as an A4 report document.

        Shares :meth:`_all_detail_rows` with the UI and the text export, and is
        deliberately printed dark-on-white regardless of the active theme.
        """
        overview = self._data.get("overview", {})
        stamp = self._last_updated or datetime.now()
        summary = " · ".join(
            part
            for part in (
                clean(overview.get("os"), ""),
                clean(overview.get("cpu"), ""),
                f"{clean(overview.get('memory_total'), '')} RAM",
            )
            if part.strip() and UNAVAILABLE not in part
        )

        out: list[str] = [
            "<html><head><meta charset='utf-8'><style>",
            "body { font-family: 'Segoe UI','Malgun Gothic',sans-serif; color: #111827; }",
            "h1 { font-size: 19pt; margin: 0 0 2pt 0; }",
            "h2 { font-size: 13pt; color: #1D4ED8; margin: 18pt 0 2pt 0;"
            " border-bottom: 1px solid #93C5FD; }",
            "h3 { font-size: 10.5pt; margin: 11pt 0 1pt 0; }",
            "p.meta { font-size: 8.5pt; color: #6B7280; margin: 0 0 1pt 0; }",
            "p.brand { font-size: 8pt; color: #9CA3AF; margin: 22pt 0 0 0;"
            " border-top: 1px solid #E5E7EB; padding-top: 5pt; }",
            "td.k { font-size: 8.5pt; color: #6B7280; }",
            "td.v { font-size: 9.5pt; color: #111827; }",
            "</style></head><body>",
            f"<h1>{html.escape(APP_NAME)} Report</h1>",
            f"<p class='meta'>Generated {stamp:%Y-%m-%d %H:%M:%S}"
            f" &nbsp;·&nbsp; Computer {html.escape(clean(overview.get('hostname')))}</p>",
        ]
        if summary:
            out.append(f"<p class='meta'>{html.escape(summary)}</p>")

        in_table = False
        for key, value in self._all_detail_rows():
            if key in (SECTION_MARK, GROUP_MARK):
                if in_table:
                    out.append("</table>")
                    in_table = False
                if key == SECTION_MARK:
                    out.append(f"<h2>{html.escape(value)}</h2>")
                else:
                    out.append(f"<h3>{html.escape(value.partition('|')[2])}</h3>")
                continue

            if not key and not value:
                # Separator between repeats of the same shape (node vs npm, disk
                # vs disk). Break the table so the blocks do not read as one run.
                if in_table:
                    out.append("</table>")
                    in_table = False
                continue

            if not in_table:
                out.append("<table width='100%' cellspacing='0' cellpadding='2'>")
                in_table = True
            out.append(
                f"<tr><td class='k' width='32%'>{html.escape(key)}</td>"
                f"<td class='v'>{html.escape(value)}</td></tr>"
            )

        if in_table:
            out.append("</table>")

        errors = self._data.get("meta", {}).get("errors", [])
        if errors:
            out.append("<h2>Not collected</h2>")
            out.append("<table width='100%' cellspacing='0' cellpadding='2'>")
            out += [f"<tr><td class='v'>{html.escape(e)}</td></tr>" for e in errors]
            out.append("</table>")

        out.append(f"<p class='brand'>{html.escape(BRAND_TEXT)}</p>")
        out.append("</body></html>")
        return "\n".join(out)

    def _build_text_report(self) -> str:
        """Render the full specification list as plain text.

        Shares :meth:`_all_detail_rows` with the UI, so the report and the
        Details panel can never drift apart.
        """
        overview = self._data.get("overview", {})
        stamp = self._last_updated or datetime.now()

        lines = [
            APP_NAME.upper(),
            f"Generated  {stamp:%Y-%m-%d %H:%M:%S}",
            f"Computer   {clean(overview.get('hostname'))}",
            f"Summary    {clean(overview.get('os'))} · {clean(overview.get('cpu'))}"
            f" · {clean(overview.get('memory_total'))} RAM",
        ]

        for key, value in self._all_detail_rows():
            if key == SECTION_MARK:
                lines += ["", "=" * 64, f" {value.upper()}", "=" * 64]
            elif key == GROUP_MARK:
                title = value.partition("|")[2]
                lines += ["", f"[{title}]"]
            elif not key and not value:
                lines.append("")
            else:
                lines.append(f"  {key:<20} {value}")

        errors = self._data.get("meta", {}).get("errors", [])
        if errors:
            lines += ["", "=" * 64, " NOT COLLECTED", "=" * 64]
            lines += [f"  {error}" for error in errors]

        lines.append("")
        return "\n".join(lines)

    # -- lifecycle --------------------------------------------------------- #

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # noqa: N802 - Qt naming
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(2_000)
        super().closeEvent(event)


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #


def main() -> int:
    """Start the application event loop."""
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    theme.apply_palette(app)
    app.setWindowIcon(theme.app_icon())

    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
