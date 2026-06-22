# K812 keypad firmware-hijack — working notes

## Target
- Device: "Adventurer K812" RGB wired keypad
- USB: **VID 0x30FA / PID 0x2350**, rev 1.00, product string "USB Keyboard", mfr "INSTANT"
- Silicon vendor: **Wuxi Instant Microelectronics** (VID 0x30FA is registered to them).
  Chip lid is marked **"Inster 201"** — house/abbreviated marking for "Instant".
- No public dump/flash tool or QMK port exists for this vendor (unlike Sinowealth/SONiX).
- Goal: replace stock firmware → remap keys + custom/reactive-per-key RGB. **Route A** (keep the
  stock MCU, flash it) per operator.

## USB topology (from pywinusb enumeration)
- MI_00: boot keyboard.
- MI_01 composite collections:
  - col01: UsagePage 0x000C (Consumer) — media keys, input 3B.
  - col02: UsagePage 0x0001 Usage 0x80 (System Control) — input 2B.
  - col06: **UsagePage 0xFF00**, Input report id 6, usage 0xFF00002F (3B) — vendor INPUT channel
    (special-key/macro/status events host-bound).
  - col07: **UsagePage 0xFF01**, **Feature report id 7, 8 bytes**, usage 0xFF010020 — vendor
    COMMAND channel. Live: GET_FEATURE returns `07 00 41 40 01 01 02 01`. This is where lighting/
    remap config — and very likely an "enter ISP" magic command — are issued. Command set unknown
    (no vendor software to sniff). Writes here are UNVALIDATED → risky until we understand it.

## Decisions / strategy
- Reliable backbone = get firmware out via HARDWARE, then locate the USB handler + ISP routine in
  the dump to learn the FF01 command set and flashing protocol.
- Biggest possible shortcut: if firmware lives in a SEPARATE external SPI flash (25-series SOIC8),
  we can clip + dump + modify + rewrite with no MCU cooperation at all. CHECK THIS FIRST.

## Open questions (gating)
1. CPU core: 8051-class (SDCC) vs ARM Cortex-M (SWD, arm-gcc)? → tells toolchain.
2. Flashing path: external SPI flash / hardware debug port (SWD/JTAG/2-wire) / HID-ISP via FF01?
3. Read protection on stock firmware?

## Tools in this repo
- tools/bootloader_watch.py — detects ISP re-enumeration when replugging with a key combo held.

## Environment notes
- Win11, Python 3.11.7. pywinusb installed. PlatformIO present (~/.platformio) — usable for builds.
- No Wireshark/USBPcap installed (would need it to sniff HID traffic later).
