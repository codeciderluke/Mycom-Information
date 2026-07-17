# Third-party notices

System Information Viewer bundles or links against the components below. Each
remains under its own licence; this file records them and explains why the
project as a whole is distributed under the GNU GPL v3.

| Component  | Version  | Licence      | Project |
|------------|----------|--------------|---------|
| PyQt5      | 5.15.11  | GPL v3       | https://www.riverbankcomputing.com/software/pyqt/ |
| PyQt5-Qt5  | 5.15.2   | LGPL v3      | https://www.qt.io/ |
| PyQt5-sip  | 12.18.0  | BSD-2-Clause | https://github.com/Python-SIP/sip |
| psutil     | 7.2.2    | BSD-3-Clause | https://github.com/giampaolo/psutil |

Licence strings above were read from the installed package metadata
(`pip show`), not copied from documentation.

## Why this project is GPL v3

PyQt5 is dual-licensed: GPL v3, or a commercial licence from Riverbank
Computing. This project uses the GPL-licensed PyPI build, and the GPL requires
that a work linking against it be distributed under GPL-compatible terms.
**Choosing a permissive licence such as MIT or Apache-2.0 for this project is
therefore not an option** while it depends on the GPL build of PyQt5.

If you need to ship this code under different terms, you must obtain a
commercial PyQt5 licence from Riverbank Computing, or port the UI to a toolkit
with a permissive licence (for example PySide6 under LGPL v3).

The remaining dependencies impose no such restriction: BSD-2-Clause,
BSD-3-Clause and LGPL v3 are all compatible with GPL v3.

## Qt (LGPL v3)

The `PyQt5-Qt5` wheel bundles the Qt libraries under LGPL v3. LGPL v3 permits
distribution inside a GPL v3 work. A copy of the Qt licence text ships inside
the installed package at
`site-packages/PyQt5_Qt5-<version>.dist-info/LICENSE`.

## Icons

The vector icons in `theme.py` are hand-written SVG path data drawn in the
visual style of the [Lucide](https://lucide.dev/) icon set (ISC licence), and
some paths follow Lucide's geometry closely. Lucide's ISC licence permits reuse
with attribution, which this notice provides.

    ISC License

    Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as
    part of Feather (MIT). All other copyright (c) for Lucide are held by
    Lucide Contributors 2022.

    Permission to use, copy, modify, and/or distribute this software for any
    purpose with or without fee is hereby granted, provided that the above
    copyright notice and this permission notice appear in all copies.

    THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
    WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
    MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY
    SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
    WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
    ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR
    IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

## Build tooling

PyInstaller is used to produce the release executable. It is a build-time tool
and is not linked into the application; its bootloader carries an exception
permitting distribution of the resulting binaries.
