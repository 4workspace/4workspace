#!/usr/bin/env python3
"""
Builds the SVG artwork used by the profile README, in dark and light variants.

All text is converted to vector outlines (Inter + JetBrains Mono, both SIL OFL),
so every graphic renders identically on every OS and browser.

    python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
    .venv/bin/python tools/build.py

Content lives in the CONTENT section below; edit it and re-run the script.
"""
from __future__ import annotations

import base64
import io
import pathlib
import urllib.request
import zipfile
from html import escape
from types import SimpleNamespace as NS

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONT_DIR = ROOT / "tools" / ".fonts"

# --------------------------------------------------------------------------- #
# CONTENT
# --------------------------------------------------------------------------- #
NAME = "Ahmet Çetin"
ROLE = "EMBEDDED SOFTWARE ENGINEER"
TAGLINE = "Firmware, PCBs and the software that drives them."
KEYWORDS = ["STM32", "ESP32", "C/C++", "KiCad", "Qt"]
LINKEDIN = "https://www.linkedin.com/in/acetin7/"
GITHUB_USER = "4workspace"
PORTFOLIO = "https://4workspace.github.io"

# Wide card at the top of the open-source section (photo is embedded into the SVG)
FEATURED = {
    "title": "Self-Balancing Robot with Camera Gimbal",
    "desc": "Balance control for a two-wheeled robot, built up from first principles in Python, "
            "ROS 2 and Gazebo, then carried over to a LimX TRON1 that keeps a 3-axis camera gimbal "
            "on target while it balances.",
    "tags": ["ROS 2", "Gazebo", "LQR", "EKF", "Python"],
    "image": "tools/media/tron1-featured.jpg",
    "repo": "self-balance-robot",
}

ABOUT = (
    "Embedded software engineer with 5+ years of experience on medical, defense and industrial "
    "automation products, and a B.Sc. in Electrical & Electronics Engineering from Erciyes "
    "University (2020). I work on C/C++ firmware, motion control, PLC programming and "
    "hardware–software integration, with a focus on software development, system integration "
    "and verification."
)
FOCUS = [
    ("Firmware", "STM32 (Cortex-M0 / M4 / M33) and ESP32: peripheral drivers, bootloaders and "
                 "firmware updates, RTOS, real-time and low-power optimisation"),
    ("Motion control", "servo systems with resolver, SSI and encoder feedback: speed, position, "
                       "acceleration and braking control with safe motion limits"),
    ("Industrial communication", "EtherCAT, CiA 402, Modbus TCP, TCP/IP and RS-485; PLC logic in "
                                 "Structured Text and FBD"),
    ("HMI & verification", "Qt/QML on embedded Linux, Nextion HMIs, Python test automation, "
                           "digital twin and HIL testing"),
]

# (category key, label, [chips]) - chips ending in "*" are highlighted
STACK = [
    ("fw", "Firmware", ["C*", "C++*", "STM32*", "ARM Cortex-M", "ESP32", "RTOS", "Bootloader",
                        "Peripheral drivers", "Low-power"]),
    ("io", "Communication", ["EtherCAT*", "CiA 402*", "Modbus TCP*", "TCP/IP", "RS-485", "UART",
                             "I2C", "SPI", "BLE", "RFID"]),
    ("hw", "Control & hardware", ["Motion control*", "Servo drives", "Resolver", "SSI", "Encoder",
                                  "PLC · ST / FBD", "Digital twin", "HIL", "KiCad*"]),
    ("sw", "Software & tools", ["Qt / QML*", "Python*", "Java", "Embedded Linux", "Cross-compilation",
                                "Test automation", "Nextion HMI", "Firebase", "Git"]),
]

# (date range, is current, organisation, role, sector, description)
EXPERIENCE = [
    (("APR 2026", "PRESENT"), True, "Digitest Savunma ve Havacılık", "Embedded Software Engineer · R&D",
     "DEFENSE & AEROSPACE",
     "Motion control for servo systems with resolver, SSI and encoder feedback: speed, position, "
     "acceleration and braking control, safe motion limits and seamless switching between control "
     "modes. EtherCAT / CiA 402 and Modbus TCP integration with PLCs and servo drives, modular PLC "
     "logic and state machines in ST and FBD, digital-twin and HIL testing, and Python test automation."),
    (("AUG 2025", "SEP 2026"), False, "Freelance", "Embedded Software Consultant · Part-time",
     "FOOD INDUSTRY",
     "Embedded software consulting for food-industry clients."),
    (("AUG 2024", "AUG 2025"), False, "KTS Ltd", "Embedded Software Engineer",
     "AUTOMOTIVE",
     "C/C++ software on embedded Linux and Qt/QML HMIs cross-compiled for several target boards. "
     "ESP32 firmware with UART, I2C and SPI peripherals, Nextion display HMIs and "
     "Firebase-connected devices."),
    (("JAN 2024", "AUG 2024"), False, "Proted", "Embedded Software Engineer",
     "MEDICAL · REHABILITATION",
     "STM32 firmware on Cortex-M0, M4 and M33: BLE connectivity, IMU sensor processing, bootloader "
     "architecture and firmware updates, ADC / PWM / DMA / timer / encoder drivers, and real-time, "
     "low-power optimisation."),
    (("JUL 2021", "DEC 2023"), False, "Private-sector R&D", "Embedded Systems Engineer",
     "DEFENSE · INDUSTRIAL · MEDICAL",
     "Hardware and firmware for defense, industrial and medical products: driver and application "
     "layers over PWM, ADC, DAC, timers, DMA, interrupts and I2C / SPI / UART / RS-485; RF units, "
     "motor control and portable power systems; debugging and revising existing firmware."),
    (("2016", "2020"), False, "Erciyes University", "B.Sc. Electrical & Electronics Engineering",
     "EDUCATION",
     "Graduation project: design and embedded firmware of an electroporation device."),
]

# Private/professional work: described, never linked.
WORK = [
    ("radio", "LoRa P2P driver for STM32", "C · STM32F407 · LoRa",
     "HAL-based AT-command library for RAK3172 / RAK3272S modules: interrupt-driven UART "
     "parsing, P2P radio configuration, continuous RX and hex payload TX, plus a Python test tool."),
    ("air", "Air quality monitor PCB", "KiCad · DFM · PCBA",
     "Sensor board designed in KiCad and laid out single-sided so the whole board can be "
     "assembled by the fab, with no hand soldering."),
    ("drop", "ESP32 dosing controller", "C++ · ESP32",
     "Liquid dosing firmware driven by flow-sensor feedback."),
    ("key", "Desktop license manager", "C++ · Qt / QML",
     "Licensing tool for desktop applications, written in C++ with a QML interface."),
]

# (icon, title, description, language dot colour, tags, repository)
PROJECTS = [
    ("chip", "Electroporation Pulse Generator",
     "Graduation project: STM32F4 firmware for a gene-transfer device with MOSFET-switched "
     "outputs, three voltage levels and adjustable pulse count and width.",
     "#555555", "C · STM32F4 · StdPeriph", "Electroporation_device_design-Updated-"),
    ("window", "Qt Motor Controller",
     "Qt/C++ desktop app that finds an FTDI adapter by VID/PID and drives motor "
     "direction and speed over UART from a worker thread.",
     "#f34b7d", "C++ · Qt · QSerialPort", "Qt_examples"),
    ("network", "TCP/IP Client & Server",
     "Winsock TCP server and client in C++ that walk through every step of a "
     "connection: socket, bind, listen, accept, send and receive.",
     "#f34b7d", "C++ · Winsock · TCP/IP", "TCP-IP"),
    ("braces", "Modern C++ Threads",
     "Focused std::thread examples: launching threads, running work in parallel, and "
     "passing callables and arguments by reference.",
     "#f34b7d", "C++ · std::thread", "Modern-Cpp"),
]

# --------------------------------------------------------------------------- #
# THEMES
# --------------------------------------------------------------------------- #
THEMES = {
    "dark": NS(
        surface="#0f1621", surface2="#141d2a", stroke="#1f2a39", stroke2="#2c3a4d",
        text="#e8eef5", muted="#9caabb", faint="#6b7a8e",
        accent="#2dd4bf", copper="#d6a35c", trace_op=0.42,
        banner_a="#0a1019", banner_b="#0f1c2b", dot="#1c2939",
        chip_body="#101926", glow_op=0.16,
        cat={"fw": "#2dd4bf", "io": "#60a5fa", "hw": "#e3a857", "sw": "#a78bfa"},
    ),
    "light": NS(
        surface="#f8fafc", surface2="#f1f5f9", stroke="#e2e8f0", stroke2="#cbd5e1",
        text="#0f172a", muted="#475569", faint="#7b8a9e",
        accent="#0d9488", copper="#b7791f", trace_op=0.5,
        banner_a="#f8fafc", banner_b="#ecf3f6", dot="#d3dde7",
        chip_body="#ffffff", glow_op=0.10,
        cat={"fw": "#0d9488", "io": "#2563eb", "hw": "#b7791f", "sw": "#7c3aed"},
    ),
}

# --------------------------------------------------------------------------- #
# FONTS
# --------------------------------------------------------------------------- #
FONT_SOURCES = {
    "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip": [
        "extras/ttf/Inter-Regular.ttf", "extras/ttf/Inter-Medium.ttf",
        "extras/ttf/Inter-SemiBold.ttf", "extras/ttf/InterDisplay-SemiBold.ttf",
        "extras/ttf/InterDisplay-Bold.ttf"],
    "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip": [
        "fonts/ttf/JetBrainsMono-Regular.ttf", "fonts/ttf/JetBrainsMono-Medium.ttf"],
}


def ensure_fonts() -> None:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    for url, members in FONT_SOURCES.items():
        names = [pathlib.PurePosixPath(m).name for m in members]
        if all((FONT_DIR / n).exists() for n in names):
            continue
        print("downloading", url)
        with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url).read())) as z:
            for m, n in zip(members, names):
                (FONT_DIR / n).write_bytes(z.read(m))


NO_LIGATURES = {"kern": True, "liga": False, "calt": False}


class Font:
    _count = 0

    def __init__(self, filename: str, features: dict | None = None):
        path = FONT_DIR / filename
        self.features = features or {"kern": True, "liga": True, "calt": True}
        self.hb = hb.Font(hb.Face(path.read_bytes()))
        self.tt = TTFont(path)
        self.upem = self.tt["head"].unitsPerEm
        self.glyphset = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        Font._count += 1
        self.key = f"f{Font._count}"
        self._paths: dict[int, str] = {}

    def shape(self, text: str):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, self.features)
        x, out = 0, []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((info.codepoint, x + pos.x_offset, pos.y_offset))
            x += pos.x_advance
        return out, x

    def width(self, text: str, size: float, tracking: float = 0.0) -> float:
        glyphs, adv = self.shape(text)
        return adv * size / self.upem + tracking * max(len(glyphs) - 1, 0)

    def path(self, gid: int) -> str:
        if gid not in self._paths:
            pen = SVGPathPen(self.glyphset, ntos=lambda v: f"{v:.0f}")
            self.glyphset[self.order[gid]].draw(pen)
            self._paths[gid] = pen.getCommands()
        return self._paths[gid]


def wrap(font: Font, text: str, size: float, max_width: float) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and font.width(trial, size) > max_width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


# --------------------------------------------------------------------------- #
# SVG CANVAS
# --------------------------------------------------------------------------- #
def f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


class Canvas:
    def __init__(self, w: float, h: float, title: str):
        self.w, self.h, self.title = w, h, title
        self.defs: list[str] = []
        self.body: list[str] = []
        self.css: list[str] = []
        self._glyph_ids: dict[tuple[str, int], str | None] = {}

    def add(self, *items: str) -> None:
        self.body.extend(items)

    def _glyph(self, font: Font, gid: int) -> str | None:
        key = (font.key, gid)
        if key not in self._glyph_ids:
            d = font.path(gid)
            gref = f"{font.key}g{gid}" if d else None
            if gref:
                self.defs.append(f'<path id="{gref}" d="{d}"/>')
            self._glyph_ids[key] = gref
        return self._glyph_ids[key]

    def text(self, s: str, x: float, y: float, font: Font, size: float, fill: str,
             anchor: str = "start", tracking: float = 0.0, opacity: float | None = None) -> float:
        glyphs, adv = font.shape(s)
        sc = size / font.upem
        tr = tracking / sc
        width = (adv + tr * max(len(glyphs) - 1, 0)) * sc
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        uses = []
        for i, (gid, gx, gy) in enumerate(glyphs):
            ref = self._glyph(font, gid)
            if ref:
                uses.append(f'<use href="#{ref}" x="{gx + tr * i:.0f}" y="{gy:.0f}"/>')
        op = f' fill-opacity="{opacity}"' if opacity is not None else ""
        self.add(f'<g fill="{fill}"{op} transform="translate({f(x)} {f(y)}) '
                 f'scale({sc:.5f} {-sc:.5f})">{"".join(uses)}</g>')
        return width

    def icon(self, name: str, x: float, y: float, size: float, color: str, stroke: float = 1.7):
        k = size / 24
        self.add(f'<g transform="translate({f(x)} {f(y)}) scale({k:.4f})" fill="none" '
                 f'stroke="{color}" stroke-width="{stroke / k:.2f}" stroke-linecap="round" '
                 f'stroke-linejoin="round"><path d="{ICONS[name]}"/></g>')

    def svg(self) -> str:
        t = escape(self.title)
        style = f"<style>{''.join(self.css)}</style>" if self.css else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(self.w)}" height="{f(self.h)}" '
                f'viewBox="0 0 {f(self.w)} {f(self.h)}" role="img" aria-label="{t}">'
                f"<title>{t}</title>{style}<defs>{''.join(self.defs)}</defs>"
                f"{''.join(self.body)}</svg>\n")


def circle_path(cx: float, cy: float, r: float) -> str:
    return f"M{cx - r} {cy}a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0 {-2 * r} 0"


# 24x24 stroke icons
ICONS = {
    "chip": "M7 7h10v10H7zM9.5 3v4M14.5 3v4M9.5 17v4M14.5 17v4M3 9.5h4M3 14.5h4M17 9.5h4M17 14.5h4"
            "M10 10h4v4h-4z",
    "radio": circle_path(12, 12, 1.6) + "M8.5 8.5a5 5 0 0 0 0 7M15.5 8.5a5 5 0 0 1 0 7"
             "M5.6 5.6a9 9 0 0 0 0 12.8M18.4 5.6a9 9 0 0 1 0 12.8",
    "screen": "M3.5 4.5h17v11.5h-17zM9 20h6M12 16v4",
    "air": "M3 9h10a2.5 2.5 0 1 0-2.5-2.5M3 13h14a2.5 2.5 0 1 1-2.5 2.5M3 17h6",
    "drop": "M12 3.5c-3.2 4.2-6 7.3-6 10.5a6 6 0 0 0 12 0c0-3.2-2.8-6.3-6-10.5z",
    "key": circle_path(8, 15.5, 4) + "M11 12.5l8.5-8.5M16 8l2.5 2.5M18.5 5.5l2 2",
    "drone": circle_path(6, 6, 2.8) + circle_path(18, 6, 2.8) + circle_path(6, 18, 2.8)
             + circle_path(18, 18, 2.8) + "M8.2 8.2l2 2M15.8 8.2l-2 2M8.2 15.8l2-2M15.8 15.8l-2-2"
             "M10.2 10.2h3.6v3.6h-3.6z",
    "window": "M3 4.5h18v15H3zM3 8.5h18M6 6.5h.01M8.5 6.5h.01M11 6.5h.01M7 12.5h10M7 15.5h6",
    "factory": "M3 20.5h18M4 20.5v-9l5 3v-3l5 3V5.5h5v15M16.5 9h.01",
    "bolt": "M13.5 3L5 13.5h6.5L10.5 21 19 10.5h-6.5z",
    "network": "M9 3.5h6v5H9zM3 15.5h6v5H3zM15 15.5h6v5h-6zM12 8.5v3.5M6 15.5V12h12v3.5",
    "braces": "M8.5 4C6.5 4 6 5 6 6.5v3C6 10.8 5.2 12 4 12c1.2 0 2 1.2 2 2.5v3C6 19 6.5 20 8.5 20"
              "M15.5 4c2 0 2.5 1 2.5 2.5v3c0 1.3.8 2.5 2 2.5-1.2 0-2 1.2-2 2.5v3c0 1.5-.5 2.5-2.5 2.5",
    "arrow": "M7 17L17 7M8.5 7H17v8.5",
    "grid": "M4.5 4.5h6v6h-6zM13.5 4.5h6v6h-6zM4.5 13.5h6v6h-6zM13.5 13.5h6v6h-6z",
    "lock": "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
}


# --------------------------------------------------------------------------- #
# ARTWORK
# --------------------------------------------------------------------------- #
def banner(t, F) -> Canvas:
    W, H = 840, 240
    c = Canvas(W, H, f"{NAME} — Embedded Software Engineer")
    cx, cy, half = 694, 120, 52          # chip centre and half-size
    c.defs += [
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{t.banner_a}"/><stop offset="1" stop-color="{t.banner_b}"/>'
        f'</linearGradient>',
        f'<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<circle cx="8" cy="8" r="1" fill="{t.dot}"/></pattern>',
        '<linearGradient id="fade" x1="0" x2="1"><stop offset=".42" stop-color="#fff" stop-opacity="0"/>'
        '<stop offset=".78" stop-color="#fff"/></linearGradient>',
        f'<mask id="m"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>',
        f'<radialGradient id="glow"><stop offset="0" stop-color="{t.accent}" stop-opacity="{t.glow_op}"/>'
        f'<stop offset="1" stop-color="{t.accent}" stop-opacity="0"/></radialGradient>',
        f'<clipPath id="clip"><rect width="{W}" height="{H}" rx="16"/></clipPath>',
    ]
    c.css.append(
        ".p{fill:none;stroke-width:2.2;stroke-linecap:round;stroke-dasharray:18 1100;"
        "stroke-dashoffset:1118;animation:run 7s linear infinite}"
        "@keyframes run{to{stroke-dashoffset:0}}"
        "@media (prefers-reduced-motion:reduce){.p{animation:none;stroke-opacity:0}}"
    )
    c.add(f'<rect width="{W}" height="{H}" rx="16" fill="url(#bg)"/>', '<g clip-path="url(#clip)">')
    c.add(f'<rect width="{W}" height="{H}" fill="url(#dots)" mask="url(#m)"/>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="190" fill="url(#glow)"/>')

    # --- copper traces fanning out of the chip -----------------------------
    pitch, n, pin = 13, 7, 9
    offs = [(i - (n - 1) / 2) * pitch for i in range(n)]
    traces = []
    left_end = [560, 512, 590, 488, 548, 500, 575]
    for i, o in enumerate(offs):                       # west side -> vias
        x0, y0 = cx - half - pin, cy + o
        y1 = cy + o * 2.05
        x1 = x0 - 12
        x2 = x1 - abs(y1 - y0)
        traces.append((f"M{f(x0)} {f(y0)}H{f(x1)}L{f(x2)} {f(y1)}H{left_end[i]}", (left_end[i], y1)))
    for i, o in enumerate(offs):                       # north side -> off board
        x0, y0 = cx + o, cy - half - pin
        dx = o * 1.1
        traces.append((f"M{f(x0)} {f(y0)}V{f(y0 - 8)}L{f(x0 + dx)} {f(y0 - 8 - abs(dx))}V-4", None))
    for i, o in enumerate(offs):                       # south side -> off board
        x0, y0 = cx + o, cy + half + pin
        dx = o * 1.1
        traces.append((f"M{f(x0)} {f(y0)}V{f(y0 + 8)}L{f(x0 + dx)} {f(y0 + 8 + abs(dx))}V{H + 4}", None))
    for i, o in enumerate(offs):                       # east side -> off board
        x0, y0 = cx + half + pin, cy + o
        y1 = cy + o * 1.7
        traces.append((f"M{f(x0)} {f(y0)}H{f(x0 + 10)}L{f(x0 + 10 + abs(y1 - y0))} {f(y1)}H{W + 4}", None))

    c.add(f'<g mask="url(#m)">')
    c.add(f'<g fill="none" stroke="{t.copper}" stroke-opacity="{t.trace_op}" stroke-width="1.6" '
          f'stroke-linejoin="round">' + "".join(f'<path d="{d}"/>' for d, _ in traces) + "</g>")
    for d, via in traces:
        if via:
            vx, vy = via
            c.add(f'<circle cx="{f(vx)}" cy="{f(vy)}" r="4.2" fill="{t.banner_a}" stroke="{t.copper}" '
                  f'stroke-opacity="{min(1, t.trace_op + .25)}" stroke-width="1.6"/>')
    pulses = [0, 3, 5, 8, 10, 15, 19, 23, 26]       # which traces carry an animated signal
    for k, idx in enumerate(pulses):
        c.add(f'<path class="p" d="{traces[idx][0]}" stroke="{t.accent}" '
              f'style="animation-delay:-{k * 0.83:.2f}s"/>')
    c.add("</g>")

    # --- chip body -----------------------------------------------------------
    pins = []
    for o in offs:
        pins += [f'<rect x="{f(cx - half - pin)}" y="{f(cy + o - 2.2)}" width="{pin}" height="4.4" rx="1"/>',
                 f'<rect x="{f(cx + half)}" y="{f(cy + o - 2.2)}" width="{pin}" height="4.4" rx="1"/>',
                 f'<rect x="{f(cx + o - 2.2)}" y="{f(cy - half - pin)}" width="4.4" height="{pin}" rx="1"/>',
                 f'<rect x="{f(cx + o - 2.2)}" y="{f(cy + half)}" width="4.4" height="{pin}" rx="1"/>']
    c.add(f'<g fill="{t.copper}" fill-opacity=".9">{"".join(pins)}</g>')
    c.add(f'<rect x="{cx - half}" y="{cy - half}" width="{2 * half}" height="{2 * half}" rx="9" '
          f'fill="{t.chip_body}" stroke="{t.stroke2}" stroke-width="1.2"/>')
    c.add(f'<rect x="{cx - half + 9}" y="{cy - half + 9}" width="{2 * half - 18}" height="{2 * half - 18}" '
          f'rx="5" fill="none" stroke="{t.accent}" stroke-opacity=".35"/>')
    c.add(f'<circle cx="{cx - half + 18}" cy="{cy - half + 18}" r="2.6" fill="{t.faint}"/>')
    c.text("AÇ", cx, cy + 8, F.display_bold, 26, t.text, anchor="middle")
    c.text("EMBEDDED", cx, cy + 27, F.mono_med, 7.5, t.faint, anchor="middle", tracking=1.6)
    c.add("</g>")

    # --- identity -------------------------------------------------------------
    x = 48
    c.text(ROLE, x, 78, F.mono_med, 12, t.accent, tracking=2.4)
    c.text(NAME, x - 2, 136, F.display_semibold, 52, t.text, tracking=-0.6)
    c.text(TAGLINE, x, 171, F.regular, 17, t.muted)
    cur = x
    for i, k in enumerate(KEYWORDS):
        if i:
            c.add(f'<circle cx="{f(cur + 9)}" cy="{f(201.5)}" r="1.8" fill="{t.accent}"/>')
            cur += 18
        cur += c.text(k, cur, 206, F.mono, 12.5, t.faint)
    c.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="15.5" fill="none" stroke="{t.stroke}"/>')
    return c


def section(t, F, idx: str, title: str, note: str | None = None) -> Canvas:
    W, H = 840, 40
    c = Canvas(W, H, title)
    c.text(idx, 0, 26, F.mono_med, 12.5, t.accent, tracking=0.5)
    end = 32 + c.text(title, 32, 27, F.display_semibold, 20, t.text, tracking=-0.2)
    right = W
    if note:
        nw = F.mono.width(note, 11.5, 0.6)
        c.text(note, W, 25.5, F.mono, 11.5, t.faint, anchor="end", tracking=0.6)
        c.icon("lock", W - nw - 19, 13, 14, t.faint, 1.5)
        right = W - nw - 32
    c.add(f'<path d="M{f(end + 16)} 21.5H{f(right)}" stroke="{t.stroke2}" stroke-width="1"/>')
    return c


def balanced_lines(widths: list[float], gap: float, max_width: float) -> list[list[int]]:
    """Greedy wrap, then shrink the target width while the line count holds (no orphans)."""
    def greedy(limit):
        lines, cur, used = [], [], 0.0
        for i, w in enumerate(widths):
            need = w if not cur else used + gap + w
            if cur and need > limit:
                lines.append(cur)
                cur, used = [i], w
            else:
                cur, used = cur + [i], need
        return lines + [cur]

    best = greedy(max_width)
    lo, hi = max(widths), max_width
    while hi - lo > 1:
        mid = (lo + hi) / 2
        if len(greedy(mid)) <= len(best):
            hi = mid
        else:
            lo = mid
    return greedy(hi)


def stack(t, F) -> Canvas:
    W, gutter, pad = 840, 12, 20
    chip_h, gap, size = 26, 7, 12
    pw = (W - gutter) / 2
    panels = []
    for key, label, chips in STACK:
        names = [ch.rstrip("*") for ch in chips]
        widths = [F.mono.width(n, size) + 20 for n in names]
        lines = balanced_lines(widths, gap, pw - 2 * pad)
        panels.append((key, label, chips, names, widths, lines))
    row_h = []
    for r in range(0, len(panels), 2):
        n = max(len(p[5]) for p in panels[r:r + 2])
        row_h.append(pad + 30 + n * chip_h + (n - 1) * gap + pad)
    H = sum(row_h) + gutter * (len(row_h) - 1)
    c = Canvas(W, H, "Toolbox: " + "; ".join(
        f"{label}: {', '.join(ch.rstrip('*') for ch in chips)}" for _, label, chips in STACK))
    for i, (key, label, chips, names, widths, lines) in enumerate(panels):
        col = t.cat[key]
        r = i // 2
        px = (i % 2) * (pw + gutter)
        py = sum(row_h[:r]) + gutter * r
        c.add(f'<rect x="{f(px + .5)}" y="{f(py + .5)}" width="{f(pw - 1)}" height="{f(row_h[r] - 1)}" '
              f'rx="14" fill="{t.surface}" stroke="{t.stroke}"/>')
        c.add(f'<circle cx="{f(px + pad + 4)}" cy="{f(py + pad + 7)}" r="4" fill="{col}"/>')
        c.text(label.upper(), px + pad + 16, py + pad + 11, F.mono_med, 11.5, t.muted, tracking=1.8)
        y = py + pad + 30
        for line in lines:
            x = px + pad
            for idx in line:
                name, w, hl = names[idx], widths[idx], chips[idx].endswith("*")
                if hl:
                    c.add(f'<rect x="{f(x + .5)}" y="{f(y + .5)}" width="{f(w - 1)}" height="{chip_h - 1}" '
                          f'rx="7" fill="{col}" fill-opacity=".09" stroke="{col}" stroke-opacity=".55"/>')
                    c.text(name, x + 10, y + 17.3, F.mono_med, size, t.text)
                else:
                    c.add(f'<rect x="{f(x + .5)}" y="{f(y + .5)}" width="{f(w - 1)}" height="{chip_h - 1}" '
                          f'rx="7" fill="{t.surface2}" stroke="{t.stroke}"/>')
                    c.text(name, x + 10, y + 17.3, F.mono, size, t.muted)
                x += w + gap
            y += chip_h + gap
    return c


def experience(t, F) -> Canvas:
    W, pad, rail_x, text_x = 840, 24, 160, 186
    dsize, lh = 13, 19.5
    rows, y = [], 8
    for dates, current, org, role, sector, desc in EXPERIENCE:
        lines = wrap(F.regular, desc, dsize, W - text_x - pad)
        h = 70 + (len(lines) - 1) * lh + 24
        rows.append((dates, current, org, role, sector, lines, y, h))
        y += h
    H = y + 8
    c = Canvas(W, H, "Experience: " + "; ".join(
        f"{role}, {org} ({d[0].title()} – {d[1].title()}): {desc}"
        for d, _, org, role, _, desc in EXPERIENCE))
    c.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{t.surface}" stroke="{t.stroke}"/>')
    dot_y = [ry + 25 for *_, ry, _ in rows]
    c.add(f'<path d="M{rail_x} {f(dot_y[0])}V{f(dot_y[-1])}" stroke="{t.stroke2}" stroke-width="1.5"/>')
    for i, (dates, current, org, role, sector, lines, ry, rh) in enumerate(rows):
        if i:
            c.add(f'<path d="M{text_x} {f(ry)}H{W - pad}" stroke="{t.stroke}"/>')
        dy = dot_y[i]
        if current:
            c.add(f'<circle cx="{rail_x}" cy="{f(dy)}" r="9" fill="{t.accent}" fill-opacity=".16"/>'
                  f'<circle cx="{rail_x}" cy="{f(dy)}" r="4.5" fill="{t.accent}"/>')
        else:
            c.add(f'<circle cx="{rail_x}" cy="{f(dy)}" r="4.5" fill="{t.surface}" stroke="{t.faint}" '
                  f'stroke-width="1.5"/>')
        dcol = t.accent if current else t.faint
        c.text(dates[0], pad, ry + 29, F.mono_med, 11.5, t.muted if not current else t.accent, tracking=0.8)
        c.text(dates[1], pad, ry + 46, F.mono, 11.5, dcol, tracking=0.8)
        c.text(org, text_x, ry + 30, F.semibold, 15.5, t.text, tracking=-0.1)
        c.text(sector, W - pad, ry + 29, F.mono, 10.5, t.faint, anchor="end", tracking=1)
        c.text(role, text_x, ry + 50, F.medium, 13, t.muted)
        for j, line in enumerate(lines):
            c.text(line, text_x, ry + 70 + j * lh, F.regular, dsize, t.muted)
    return c


def work(t, F) -> Canvas:
    W, pad, text_x = 840, 24, 84
    tsize, dsize, lh = 15.5, 13.5, 20
    rows, y = [], 6
    for icon, title, tags, desc in WORK:
        lines = wrap(F.regular, desc, dsize, W - text_x - pad)
        h = 20 + 22 + len(lines) * lh + 16
        rows.append((icon, title, tags, lines, y, h))
        y += h
    H = y + 6
    c = Canvas(W, H, "Selected work (private repositories): " + "; ".join(
        f"{title} — {desc}" for _, title, _, desc in WORK))
    c.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{t.surface}" stroke="{t.stroke}"/>')
    for i, (icon, title, tags, lines, ry, rh) in enumerate(rows):
        if i:
            c.add(f'<path d="M{text_x} {f(ry)}H{W - pad}" stroke="{t.stroke}"/>')
        by = ry + 20
        c.add(f'<rect x="{pad + .5}" y="{f(by + .5)}" width="39" height="39" rx="10" fill="{t.accent}" '
              f'fill-opacity=".08" stroke="{t.accent}" stroke-opacity=".28"/>')
        c.icon(icon, pad + 10, by + 10, 20, t.accent)
        c.text(title, text_x, by + 16, F.semibold, tsize, t.text, tracking=-0.1)
        c.text(tags, W - pad, by + 15, F.mono, 11.5, t.faint, anchor="end")
        for j, line in enumerate(lines):
            c.text(line, text_x, by + 16 + 22 + j * lh, F.regular, dsize, t.muted)
    return c


def card(t, F, icon, title, desc, dot, tags, side: str) -> Canvas:
    """One project card. The image is 420 wide; the card is 412 of it, leaving a
    transparent 8px edge on the inner side so two adjacent images form a 16px gutter
    (matching the vertical gap between card rows)."""
    W, CW, H, pad = 420, 412, 196, 22
    c = Canvas(W, H, f"{title} — {desc}")
    ox = 0 if side == "left" else W - CW
    c.add(f'<g transform="translate({ox} 0)">')
    c.add(f'<rect x=".5" y=".5" width="{CW - 1}" height="{H - 1}" rx="14" fill="{t.surface}" stroke="{t.stroke}"/>')
    c.add(f'<rect x="{pad + .5}" y="{pad + .5}" width="37" height="37" rx="10" fill="{t.accent}" '
          f'fill-opacity=".08" stroke="{t.accent}" stroke-opacity=".28"/>')
    c.icon(icon, pad + 9.5, pad + 9.5, 19, t.accent)
    c.icon("arrow", CW - pad - 16, pad + 2, 16, t.faint, 1.6)
    c.text(title, pad, 90, F.semibold, 16.5, t.text, tracking=-0.15)
    for j, line in enumerate(wrap(F.regular, desc, 13, CW - 2 * pad)[:3]):
        c.text(line, pad, 114 + j * 19, F.regular, 13, t.muted)
    c.add(f'<circle cx="{pad + 5}" cy="{H - 24}" r="5" fill="{dot}"/>')
    c.text(tags, pad + 17, H - 19.6, F.mono, 11.5, t.faint)
    c.add("</g>")
    return c


def featured(t, F) -> Canvas:
    """Wide card for the featured project, with an embedded photo on the right."""
    W, H, pad = 840, 300, 28
    iw, ih = 300, 260
    ix, iy = W - 20 - iw, 20
    c = Canvas(W, H, f"{FEATURED['title']} — {FEATURED['desc']}")
    data = base64.b64encode((ROOT / FEATURED["image"]).read_bytes()).decode()
    c.defs.append(f'<clipPath id="ph"><rect x="{ix}" y="{iy}" width="{iw}" height="{ih}" rx="10"/></clipPath>')
    c.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{t.surface}" stroke="{t.stroke}"/>')
    c.add(f'<image href="data:image/jpeg;base64,{data}" x="{ix}" y="{iy}" width="{iw}" height="{ih}" '
          f'preserveAspectRatio="xMidYMid slice" clip-path="url(#ph)"/>')
    c.add(f'<rect x="{ix + .5}" y="{iy + .5}" width="{iw - 1}" height="{ih - 1}" rx="10" fill="none" '
          f'stroke="{t.stroke}"/>')
    tw = ix - 2 * pad
    c.text("FEATURED PROJECT", pad, 52, F.mono_med, 11.5, t.accent, tracking=2)
    y = 88
    for line in wrap(F.display_semibold, FEATURED["title"], 22, tw):
        c.text(line, pad, y, F.display_semibold, 22, t.text, tracking=-0.3)
        y += 28
    y += 4
    for line in wrap(F.regular, FEATURED["desc"], 13.5, tw)[:4]:
        c.text(line, pad, y, F.regular, 13.5, t.muted)
        y += 20
    x, cy = pad, H - 82
    for tag in FEATURED["tags"]:
        w = F.mono.width(tag, 11.5) + 18
        c.add(f'<rect x="{f(x + .5)}" y="{cy + .5}" width="{f(w - 1)}" height="25" rx="6" fill="{t.surface2}" '
              f'stroke="{t.stroke}"/>')
        c.text(tag, x + 9, cy + 17, F.mono, 11.5, t.muted)
        x += w + 6
    lw = c.text("View repository", pad, H - 30, F.medium, 13.5, t.accent)
    c.icon("arrow", pad + lw + 6, H - 43, 14, t.accent, 1.6)
    return c


def button(t, F, kind: str = "linkedin") -> Canvas:
    label = {"linkedin": "Connect on LinkedIn", "portfolio": "View portfolio"}[kind]
    H, size = 46, 14.5
    lw = F.medium.width(label, size)
    W = 16 + 24 + 12 + lw + 14 + 14 + 18
    c = Canvas(W, H, label)
    c.add(f'<rect x=".5" y=".5" width="{f(W - 1)}" height="{H - 1}" rx="{(H - 1) / 2}" fill="{t.surface}" '
          f'stroke="{t.stroke2}"/>')
    if kind == "linkedin":
        c.add('<rect x="16" y="11" width="24" height="24" rx="5" fill="#0a66c2"/>')
        c.text("in", 28.5, 28.3, F.display_bold, 14.5, "#ffffff", anchor="middle")
    else:
        c.add(f'<rect x="16" y="11" width="24" height="24" rx="6" fill="{t.accent}"/>')
        c.icon("grid", 20, 15, 16, t.surface, 1.8)
    c.text(label, 52, 28.2, F.medium, size, t.text)
    c.icon("arrow", 52 + lw + 12, 16, 14, t.faint, 1.6)
    return c


# --------------------------------------------------------------------------- #
# README
# --------------------------------------------------------------------------- #
def pic(name: str, alt: str, width: str | None = None) -> str:
    w = f' width="{width}"' if width else ""
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{escape(alt)}" src="assets/{name}-light.svg"{w}></picture>')


def readme(sections: dict) -> str:
    def title(key: str) -> str:
        return pic(f"title-{key}", sections[key][1])

    parts = [
        "<!-- Generated by tools/build.py; edit the CONTENT section there and re-run. -->",
        pic("header", f"{NAME} — Embedded Software Engineer. {TAGLINE}", "100%"),
        "<br>",
        title("about"),
        ABOUT,
        "\n".join(f"- **{k}** — {v}" for k, v in FOCUS),
        "<br>",
        title("experience"),
        pic("experience", "Experience: " + "; ".join(
            f"{role}, {org} ({d[0].title()} – {d[1].title()})"
            for d, _, org, role, _, _ in EXPERIENCE), "100%"),
        "<br>",
        title("toolbox"),
        pic("stack", "Toolbox: " + "; ".join(
            f"{label}: {', '.join(ch.rstrip('*') for ch in chips)}" for _, label, chips in STACK), "100%"),
        "<br>",
        title("work"),
        pic("work", "Selected work: " + "; ".join(f"{ti} — {de}" for _, ti, _, de in WORK), "100%"),
        "<br>",
        title("projects"),
        f'<a href="https://github.com/{GITHUB_USER}/{FEATURED["repo"]}">'
        f'{pic("featured", FEATURED["title"] + " — " + FEATURED["desc"], "100%")}</a>',
    ]
    for i in range(0, len(PROJECTS), 2):
        cells = []
        for j, (_, ti, de, _, _, repo) in enumerate(PROJECTS[i:i + 2], i + 1):
            cells.append(f'<a href="https://github.com/{GITHUB_USER}/{repo}">'
                         f'{pic(f"project-{j}", f"{ti} — {de}", "49.9%")}</a>')
        # no whitespace between the two links: the gutter is drawn inside the images
        parts.append("<p>" + "".join(cells) + "</p>")
    parts += [
        "<br>",
        title("contact"),
        f'<a href="{LINKEDIN}">{pic("linkedin", "Connect on LinkedIn")}</a>&nbsp;&nbsp;'
        f'<a href="{PORTFOLIO}">{pic("portfolio", "View portfolio")}</a>',
    ]
    return "\n\n".join(parts) + "\n"


# --------------------------------------------------------------------------- #
def main() -> None:
    ensure_fonts()
    F = NS(
        regular=Font("Inter-Regular.ttf"), medium=Font("Inter-Medium.ttf"),
        semibold=Font("Inter-SemiBold.ttf"), display_semibold=Font("InterDisplay-SemiBold.ttf"),
        display_bold=Font("InterDisplay-Bold.ttf"),
        mono=Font("JetBrainsMono-Regular.ttf", NO_LIGATURES),
        mono_med=Font("JetBrainsMono-Medium.ttf", NO_LIGATURES),
    )
    OUT.mkdir(exist_ok=True)
    for stale in OUT.glob("*.svg"):
        stale.unlink()
    sections = {
        "about": ("01", "About", None),
        "experience": ("02", "Experience", None),
        "toolbox": ("03", "Toolbox", None),
        "work": ("04", "Selected work", "private repositories"),
        "projects": ("05", "Open-source projects", None),
        "contact": ("06", "Get in touch", None),
    }
    for mode, t in THEMES.items():
        out = {
            "header": banner(t, F),
            "experience": experience(t, F),
            "stack": stack(t, F),
            "work": work(t, F),
            "linkedin": button(t, F, "linkedin"),
            "portfolio": button(t, F, "portfolio"),
            "featured": featured(t, F),
        }
        for key, (idx, title, note) in sections.items():
            out[f"title-{key}"] = section(t, F, idx, title, note)
        for i, (icon, title, desc, dot, tags, _repo) in enumerate(PROJECTS, 1):
            out[f"project-{i}"] = card(t, F, icon, title, desc, dot, tags,
                                       "left" if i % 2 else "right")
        for name, canvas in out.items():
            (OUT / f"{name}-{mode}.svg").write_text(canvas.svg(), encoding="utf-8")
    (ROOT / "README.md").write_text(readme(sections), encoding="utf-8")
    print(f"wrote README.md and {len(list(OUT.glob('*.svg')))} files to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
