# PyQt5 System Information Viewer — UI redesign specification

> **About this document.** This is an English translation of the original
> Korean design brief (`CLAUDE_CODE_SYSTEM_INFO_UI_SPEC.md`) that the first
> implementation was built from. It is kept as a **historical record of the
> original intent**, not as a description of the current app.
>
> The shipped application deliberately departs from this brief in several
> places — most visibly, it *uses* tabs, which §24 asked to remove. See
> [Divergences from this specification](#divergences-from-this-specification)
> at the end before treating any section here as current behaviour.

## 1. Project goal

Redesign the existing PyQt5 system information tool into a modern, simple,
card-based dashboard.

The program collects the current computer's hardware and key software
information and presents it in two core sections:

- Hardware
- Software

Reduce the existing complex tab- and table-centric structure so the key
information can be grasped on a single screen.

---

## 2. Scope of work

Existing file:

```text
system_info_viewer.py
```

Keep a single-file structure if possible; if the code grows too long, it may be
split as follows:

```text
system_info_viewer/
├── main.py
├── collectors.py
├── widgets.py
├── styles.py
└── requirements.txt
```

Staying single-file takes priority; modularise only when maintenance requires
it.

---

## 3. Technology stack

- Python 3.10 or newer
- PyQt5
- psutil
- Standard library
  - platform
  - subprocess
  - pathlib
  - socket
  - json
  - shutil
  - datetime
  - os
  - sys

Install command:

```bash
pip install PyQt5 psutil
```

---

## 4. Overall UI direction

Reference the visual character of these products:

- Windows 11 Settings
- Linear
- Notion
- Arc Browser

Core principles:

- Card-based layout
- Remove excessive borders
- Generous whitespace
- Low-saturation background
- Minimal use of accent colour
- Key information visible on one screen
- Details provided by selection or expansion
- Remove unnecessary tabs
- Composition centred on icon, title and headline value

---

## 5. Overall screen structure

```text
┌──────────────────────────────────────────────────────────────┐
│ System Information                     Refresh   Export JSON │
│ OS · CPU · RAM · Last updated                                │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│ ┌──────────────── Hardware ────────────────┐                 │
│ │ CPU                                      │                 │
│ │ GPU                                      │                 │
│ │ Memory                                   │                 │
│ │ Storage                                  │                 │
│ │ BIOS / Firmware                          │                 │
│ └──────────────────────────────────────────┘                 │
│                                                              │
│ ┌──────────────── Software ────────────────┐                 │
│ │ Operating System                         │                 │
│ │ Python                                   │                 │
│ │ PyQt / Qt                                │                 │
│ │ Git                                      │                 │
│ │ Node.js / npm                            │                 │
│ │ Docker / Java / .NET / CMake             │                 │
│ └──────────────────────────────────────────┘                 │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│ Selected item details                                        │
└──────────────────────────────────────────────────────────────┘
```

When the window is wide enough, place Hardware and Software in two columns.

When the window narrows, the layout should be flexible enough to stack
vertically.

If automatic responsive handling is complex in PyQt5, set a minimum window size
and implement the default screen as a two-column structure.

Recommended minimum size:

```text
960 × 640
```

Recommended default size:

```text
1180 × 760
```

---

## 6. Header composition

Place the following elements in the header.

### Left

- App title
- System summary
- Last collection time

Example:

```text
System Information
Windows 11 Pro · Intel Core i7-14700K · 32 GB RAM
Last updated 2026-07-17 14:31:22
```

### Right

- Refresh button
- Export JSON button

Button style:

- Height about 36px
- Rounded corners
- Refresh is the primary button
- Export JSON is the secondary button
- Icons may be used
- Prefer text or Qt standard icons over emoji

---

## 7. Hardware section

The Hardware section consists of several information rows or small cards inside
one large panel.

Required items:

### CPU

Headline values:

- CPU model name
- Physical core count
- Logical core count
- Current usage

Example:

```text
CPU
Intel Core i7-14700K
20 physical · 28 logical · 17%
```

### GPU

Headline values:

- GPU model name
- VRAM
- Driver version

Items that cannot be read are hidden or shown as `Unavailable`.

### Memory

Headline values:

- Total RAM
- Used RAM
- Usage percentage

Show a progress bar where possible.

Example:

```text
Memory
17.9 GB / 32.0 GB
56%
```

### Storage

Headline values:

- Primary system disk
- Total capacity
- Used capacity
- Usage percentage

When several disks exist, show the system disk as the headline value and list
them all in the detail area.

### BIOS / Firmware

Headline values:

- Manufacturer
- Version
- Date

---

## 8. Software section

The Software section shows the operating system and key development tools.

Required items:

### Operating System

- OS name
- OS version
- Architecture
- Computer name
- Boot time
- Uptime

### Python

- Python version
- Executable path

### PyQt / Qt

- PyQt version
- Qt version

### Git

- Installed or not
- Version

### Node.js

- Node.js version
- npm version

### Other tools

Detect the following automatically:

- Docker
- Java
- .NET
- CMake
- PowerShell

Tools that are not installed are hidden on the default screen or shown as
`Not installed`.

Recommended approach:

- Show only installed items in the default list
- Show the full detection result in the detail area

---

## 9. Information card component

Create a reusable `InfoCard` or `InfoRow` class.

Recommended interface:

```python
class InfoCard(QtWidgets.QFrame):
    clicked = QtCore.pyqtSignal(str)

    def __init__(
        self,
        key: str,
        title: str,
        value: str,
        subtitle: str = "",
        icon: QtGui.QIcon | None = None,
        parent=None,
    ):
        ...
```

Required capabilities:

- Title
- Headline value
- Secondary text
- Selectable
- Hover state
- Selected state
- Updates the detail area on click
- Elides long text
- Provides a data update method

Example:

```python
def set_data(self, value: str, subtitle: str = "") -> None:
    ...
```

---

## 10. Section panel component

Compose Hardware and Software as a reusable section component.

Recommended interface:

```python
class SectionPanel(QtWidgets.QFrame):
    def __init__(self, title: str, parent=None):
        ...

    def add_card(self, card: InfoCard) -> None:
        ...
```

Composition:

- Section title
- Optional description text
- Card list
- White background
- Subtle border
- Rounded corners
- Inner padding of 20px or more

---

## 11. Detail area

Show the details of the selected item at the bottom of the screen.

Default state:

```text
Select an item to view details.
```

When CPU is selected:

```text
CPU

Model               Intel Core i7-14700K
Physical cores      20
Logical cores       28
Current frequency   5200 MHz
Current usage       17%
```

When GPU is selected:

```text
GPU

Model               NVIDIA GeForce RTX 4080
Memory              16 GB
Driver               572.18
```

Detail area implementation:

- `QFrame`
- Title `QLabel`
- Key/value list
- `QGridLayout`
- Long values copyable via `QLabel` or a read-only `QLineEdit`
- Enabling text selection is recommended

```python
label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
```

---

## 12. Scrolling

The whole content may exceed the window, so place the central content inside a
`QScrollArea`.

Recommended structure:

```text
QMainWindow
└── centralWidget
    └── QVBoxLayout
        ├── Header
        └── QScrollArea
            └── ContentWidget
                └── QVBoxLayout
                    ├── Hardware / Software layout
                    └── Detail panel
```

Settings:

```python
scroll_area.setWidgetResizable(True)
scroll_area.setFrameShape(QtWidgets.QFrame.NoFrame)
```

---

## 13. Colour system

Implement the light theme first.

```text
Background       #F4F6F8
Surface          #FFFFFF
Primary          #2563EB
Primary Hover    #1D4ED8
Primary Soft     #EFF6FF
Text Primary     #111827
Text Secondary   #6B7280
Border           #E5E7EB
Divider          #EEF0F3
Success          #16A34A
Warning          #D97706
Danger           #DC2626
```

Avoid excessive use of colour.

Use the Primary colour only for these elements:

- Primary button
- Selected card
- Progress bar
- Links or emphasised text

---

## 14. Typography

Prefer the operating system's default UI font.

Recommended order:

```text
Segoe UI
Pretendard
Malgun Gothic
Apple SD Gothic Neo
sans-serif
```

PyQt5 stylesheet example:

```css
QWidget {
    font-family: "Segoe UI", "Pretendard", "Malgun Gothic", sans-serif;
    font-size: 13px;
}
```

Recommended sizes:

```text
App title        24px / 700
Section title    17px / 700
Card title       13px / 600
Headline value   16px / 700
Secondary text   12px / 400
Detail key       12px / 500
Detail value     13px / 500
```

---

## 15. Spacing and sizing

Recommended baseline:

```text
Window outer margin   24px
Section spacing       16px
Card inner padding    16px
Card spacing          8px
Button height         36px
Card minimum height   78px
Panel radius          14px
Card radius           10px
```

---

## 16. Style implementation

Manage QSS as a separate constant or file.

Example:

```python
APP_STYLE = """
QMainWindow {
    background: #F4F6F8;
}

QFrame#sectionPanel {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 14px;
}

QFrame#infoCard {
    background: #FFFFFF;
    border: 1px solid transparent;
    border-radius: 10px;
}

QFrame#infoCard:hover {
    background: #F8FAFC;
    border: 1px solid #E5E7EB;
}

QFrame#infoCard[selected="true"] {
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
}
"""
```

Re-apply the style after changing the selected state.

```python
widget.style().unpolish(widget)
widget.style().polish(widget)
widget.update()
```

---

## 17. Data collection structure

Keep the existing background thread approach so the UI thread never stalls.

Recommended structure:

```python
class InfoWorker(QtCore.QThread):
    completed = QtCore.pyqtSignal(dict)
    failed = QtCore.pyqtSignal(str)

    def run(self):
        ...
```

While refreshing:

- Disable the Refresh button
- Show a loading state
- Disable the Export button
- Existing data may stay on the cards
- Change the status text to `Collecting system information...`

After completion:

- Update card headline values
- Store the detail data
- Update the last collection time
- Re-enable the buttons

After failure:

- Show an error message
- Keep the existing data
- Re-enable the Refresh button

---

## 18. Data model

The collection result keeps the following structure:

```python
{
    "overview": {...},
    "hardware": {
        "cpu": {...},
        "gpu": [...],
        "memory": {...},
        "storage": [...],
        "bios": {...},
    },
    "software": {
        "os": {...},
        "python": {...},
        "qt": {...},
        "tools": [...],
    },
    "network": [...],
}
```

Keeping the existing Korean key structure is acceptable, but English keys are
recommended in the internal code.

Manage only the UI display strings in Korean or English.

---

## 19. Per-OS information lookup

### Windows

- CPU: PowerShell `Get-CimInstance Win32_Processor`
- GPU: `Win32_VideoController`
- BIOS: `Win32_BIOS`
- OS: `Win32_OperatingSystem`

### Linux

- CPU: `/proc/cpuinfo`
- GPU: `lspci`
- BIOS: `/sys/class/dmi/id`
- OS: `/etc/os-release`

### macOS

- CPU: `sysctl`
- GPU: `system_profiler SPDisplaysDataType`
- Firmware: `system_profiler SPHardwareDataType`

Command execution must always have a timeout.

```python
subprocess.run(..., timeout=8)
```

A command failure must not be treated as a whole-program error.

Only the items that failed to be read are shown as `Unavailable`.

---

## 20. Memory and storage progress

Memory and Storage may use a progress bar.

`QProgressBar` style example:

```css
QProgressBar {
    background: #EEF2F7;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background: #2563EB;
    border-radius: 4px;
}
```

Hide the text inside the progress bar.

```python
progress_bar.setTextVisible(False)
```

---

## 21. Icon policy

Do not create external image file dependencies.

Priority:

1. Qt standard icons
2. Simple character icons
3. Emoji

If external SVG or PNG files are added, use an `assets` folder.

```text
assets/
├── cpu.svg
├── gpu.svg
├── memory.svg
├── storage.svg
└── software.svg
```

However, the initial implementation must look complete even without icons.

---

## 22. JSON export

Keep the existing JSON save feature.

File name:

```text
system_info_YYYYMMDD_HHMMSS.json
```

JSON requirements:

- UTF-8
- `ensure_ascii=False`
- indent 2

```python
json.dumps(data, ensure_ascii=False, indent=2)
```

---

## 23. Status display

Put a small status text below the header or at the top right.

Status examples:

```text
Ready
Collecting information...
Updated 3 seconds ago
Some information could not be retrieved
```

Use modal message boxes only for fatal errors.

Report partial lookup failures only in the status text.

---

## 24. Existing UI to remove or reduce

Remove the following elements or exclude them from the default screen.

- The multi-tab structure at the top
- The large table that shows all information at once
- Default exposure of the full network interface list
- Excessive tree structures
- Strong borders
- Dark header background
- Giving every value the same visual importance

Network information may be included in Software or in the detail area, or
placed as a separate small section.

---

## 25. Accessibility and usability

- All text keeps sufficient contrast.
- The clickable area of a card is the whole card.
- Keyboard Tab navigation must work.
- Buttons must have tooltips.
- Long paths must be selectable and copyable with the mouse.
- Do not convey state by colour alone.
- The minimum font size is 12px or larger.

---

## 26. Code quality requirements

- Use type hints
- Remove duplicated UI construction code
- Separate the information collection functions from the UI code
- Apply a timeout to every subprocess call
- Handle per-OS exceptions
- Ensure the app does not exit when a lookup fails in the user's environment
- Minimise global state
- Turn hard-coded numbers into constants
- Keep `if __name__ == "__main__":`
- Add a short docstring to the main classes and functions

---

## 27. Recommended class structure

```python
class SystemInfoCollector:
    @staticmethod
    def collect() -> dict:
        ...

    @staticmethod
    def collect_cpu() -> dict:
        ...

    @staticmethod
    def collect_gpu() -> list[dict]:
        ...

    @staticmethod
    def collect_memory() -> dict:
        ...

    @staticmethod
    def collect_storage() -> list[dict]:
        ...

    @staticmethod
    def collect_software() -> dict:
        ...


class InfoWorker(QtCore.QThread):
    completed = QtCore.pyqtSignal(dict)
    failed = QtCore.pyqtSignal(str)


class InfoCard(QtWidgets.QFrame):
    clicked = QtCore.pyqtSignal(str)


class SectionPanel(QtWidgets.QFrame):
    ...


class DetailPanel(QtWidgets.QFrame):
    ...


class MainWindow(QtWidgets.QMainWindow):
    ...
```

In a single file, place the classes above in the same file.

---

## 28. Implementation order

1. Keep and tidy the existing collection logic
2. Remove the existing tab UI
3. Implement the header
4. Implement `InfoCard`
5. Implement `SectionPanel`
6. Wire up the Hardware cards
7. Wire up the Software cards
8. Implement the detail panel
9. Implement the card selected state
10. Refresh data updates
11. Wire up the JSON export
12. Tidy the QSS
13. Review Windows, Linux and macOS exception handling
14. Test window sizing and scrolling

---

## 29. Completion criteria

All of the following must hold.

- The UI does not freeze when the app runs.
- Hardware and Software are visually clearly separated.
- There are no unnecessary tabs on the default screen.
- CPU, GPU, Memory, Storage and BIOS information is shown.
- Key software such as OS, Python, PyQt, Qt, Git and Node.js is shown.
- Clicking a card shows the details at the bottom.
- Memory and Storage usage can be grasped intuitively.
- Refresh works correctly.
- Button states change appropriately while refreshing.
- JSON saving works correctly.
- The app does not exit when some information fails to be read.
- The main UI is usable at 960 × 640.
- The UI is modern, centred on a light background, cards and whitespace.

---

## 30. Final request text

The following request was passed to Claude Code together with this document.

```text
Please refactor the existing system_info_viewer.py according to this
development specification.

Key requirements:
- Keep PyQt5
- Keep the existing system information collection features
- A modern card UI centred on the two sections Hardware / Software
- Remove the tab structure
- Show details when a card is clicked
- Keep the background thread
- Ensure the app does not exit on lookup failure on Windows, Linux or macOS
- Keep the JSON export
- Write complete, runnable code
- Verify there are no syntax errors after the change
```

---

## Divergences from this specification

The shipped application intentionally differs from the brief above. Later
requirements overrode earlier ones; where the two conflict, the app is correct
and this document is historical.

| Area | Specification | As shipped | Why |
|------|---------------|------------|-----|
| Tabs | §24: remove the tab structure; §5: two columns side by side | Hardware and Software are **tab pages**, Hardware first | Explicitly requested after the first implementation, reversing §24 |
| Theme | §13: light theme only | **Dark by default**, with a light/dark toggle | Requested later; the light palette still follows §13's colours |
| Window size | §5: 1180 × 760 default, 960 × 640 minimum | 1280 × 720 default, auto-grown at startup so the cards need no scrolling | Tuned for a 1920 × 1080 desktop on request |
| Hardware items | §7: CPU, GPU, Memory, Storage, BIOS | Adds **Motherboard** and **Display** | Requested later |
| Export | §22: JSON only | JSON, plain text and an **A4 PDF report**, plus printing | Requested later |
| Icons | §21: Qt standard icons, no external assets | Inline SVG rendered through QtSvg | Honours the "no external image files" rule while looking better than Qt's stock icons |
| Detail area | §11: always visible at the bottom | Hidden by default; opens via the `Details` button or a card click | "Show only the summary first" was requested later |
| File layout | §2: single file preferred | `system_info_viewer.py` + `theme.py` | The theme grew large enough to warrant §2's allowance for splitting |
| Branding | not specified | "Designed by Codecider Lab" in the footer and the report | Requested later |

Everything else — the background worker, the `Unavailable` degradation rule,
per-OS lookups with timeouts, the data model, accessibility rules and the code
quality requirements — follows the specification as written.
