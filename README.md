# Mycom-Information

**System Information Viewer** — a desktop dashboard that collects the hardware
and software specifications of the machine it runs on, and exports them as JSON,
plain text, or a printable A4 PDF report.

Built with PyQt5. Windows is the primary target; Linux and macOS are supported
on a best-effort basis (see [Platform support](#platform-support)).

![Hardware tab](docs/screenshots/hardware-dark.png)

## Features

- **Two tabs, Hardware and Software**, each a grid of summary cards.
- **Summary first, detail on demand.** The default view shows only headline
  values; `Details` expands the full specification list, and clicking any card
  focuses that single item.
- **Dark and light themes**, switched from the header.
- **Export** to JSON, plain text, or an A4 PDF report, plus direct printing with
  a print preview.
- **Non-blocking.** Collection runs on a background thread, so the window never
  freezes while probing hardware.
- **Degrades instead of crashing.** Any probe that fails on your platform is
  reported as `Unavailable`; the app never dies because one lookup failed.

### Software tab

![Software tab](docs/screenshots/software-dark.png)

### Full specifications

Press `Details` for every collected field, or click a card to focus one item.

![Details panel](docs/screenshots/details-dark.png)

### Light theme

![Light theme](docs/screenshots/hardware-light.png)

> Screenshots are rendered from a fictional sample machine, not from a real
> system: the values, serial numbers and addresses shown are made up.

## What it collects

**Hardware** — CPU (model, cores, frequency, live usage), motherboard (vendor,
model, serial, system model), GPU (model, VRAM, driver), display (EDID model,
physical and logical resolution, refresh rate, panel size, year), memory
(physical and swap), storage (per-volume usage), BIOS/firmware.

**Software** — operating system (version, architecture, boot time, uptime),
Python, PyQt/Qt, Git, Node.js/npm, detected developer tools (Docker, Java, .NET,
CMake, PowerShell), and active network interfaces.

> **Privacy note.** Exported reports include identifying details: the computer
> name, motherboard and monitor serial numbers, MAC and IP addresses, and local
> file paths. Review a report before sharing it publicly or attaching it to a
> bug tracker.

## Requirements

- Python 3.10 or newer
- PyQt5 and psutil (see `requirements.txt`)

## Quick start

### Windows

```bat
run.bat
```

On first run this creates a `.venv` virtual environment, installs the
dependencies, and starts the app. Subsequent runs skip straight to launching.

### Any platform

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# .venv/bin/python -m pip install -r requirements.txt     # Linux / macOS

.venv/Scripts/python system_info_viewer.py                # Windows
# .venv/bin/python system_info_viewer.py                  # Linux / macOS
```

### Prebuilt executable

A Windows executable is attached to each
[release](https://github.com/codeciderluke/Mycom-Information/releases). It needs
no Python installation.

## Building a release

```bat
build.bat
```

Produces a single self-contained executable at `dist/SystemInfoViewer.exe` using
PyInstaller. The build script installs PyInstaller into the virtual environment
if it is missing.

Because the application links against the GPL build of PyQt5, any binary you
distribute must be accompanied by the corresponding source under the GPL — see
[Licence](#licence).

## Project layout

```text
system_info_viewer.py   Collector, widgets, main window, exporters
theme.py                Palettes, type scale, inline SVG icons, stylesheet
run.bat                 Bootstrap the venv and launch
build.bat               Produce the release executable
requirements.txt        Runtime dependencies
```

The collector is deliberately separate from the UI: `SystemInfoCollector` has no
Qt widget dependencies and can be imported on its own.

```python
from system_info_viewer import SystemInfoCollector

data = SystemInfoCollector.collect()
print(data["hardware"]["cpu"]["model"])
print(data["meta"]["errors"])   # probes that failed, if any
```

The Details panel, the text export and the PDF report all render from a single
row source, so the three outputs cannot drift apart.

## Design document

[`docs/design-spec.md`](docs/design-spec.md) is the original design brief the
first implementation was built from, translated from Korean. It is a historical
record: later requirements overrode parts of it, and the document ends with a
table of every place the shipped app deliberately diverges — most visibly the
tabs, which the brief originally asked to remove.

## Platform support

| Area | Windows | Linux | macOS |
|------|---------|-------|-------|
| CPU, memory, storage, network | Yes | Yes | Yes |
| OS, Python, Qt, dev tools | Yes | Yes | Yes |
| GPU | WMI + `nvidia-smi` | `lspci` | `system_profiler` |
| BIOS / firmware | WMI | `/sys/class/dmi/id` | `system_profiler` |
| Motherboard | WMI | `/sys/class/dmi/id` | `system_profiler` |
| Display identity (EDID model, panel size) | Yes | Not implemented | Not implemented |

Resolution, refresh rate and scaling come from Qt on every platform. On Linux
and macOS the monitor's EDID model name and physical size are not read, so those
fields report `Unavailable`; everything else still works.

Every external command runs with a timeout, and a failure only marks that one
field unavailable.

## Licence

**GPL-3.0-or-later.** See [LICENSE](LICENSE).

This is not a free choice: PyQt5 is distributed under the GPL v3, and linking
against it requires GPL-compatible terms for the combined work. A permissive
licence such as MIT or Apache-2.0 is not available while this project depends on
the GPL build of PyQt5.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the full dependency
licence list, the Lucide icon attribution, and the options if you need
different terms.
