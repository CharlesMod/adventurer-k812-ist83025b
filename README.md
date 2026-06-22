# Hacking the Adventurer K812 RGB Keypad (Wuxi Instant **IST83025B**)

A complete, reproducible guide to **remapping keys, macros, and RGB** on the
*Adventurer K812* wired numpad/macropad — and, more generally, on any cheap
Chinese RGB keyboard built on a **Wuxi Instant Microelectronics** MCU.

It documents the full reverse-engineering path from "mystery chip with a fake
marking" to a working custom key layout, the **non-obvious gotchas** that waste
hours (built-in *Copy/Paste* don't work; macros only run in *Game Mode*), and a
set of read-only Python tools for identifying any HID keyboard from the host
side.

> **TL;DR** The chip is an 8051-based **IST83025B**. You don't need to solder or
> dump firmware — the vendor's Windows "burning tool" reconfigures it over USB.
> The traps are: (1) the chip's marking (`Inster 201`) is fake; the real ID comes
> from the **USB VID `0x30FA` = Wuxi Instant**; (2) the tool's **`Copy`/`Paste`**
> functions emit *consumer* usages that most apps ignore — you must use a
> **macro** for real `Ctrl+C`/`Ctrl+V`; (3) **macros only execute in Game Mode**
> (toggle on-device with **FN+M**).

---

## Hardware facts

| Item | Value |
|---|---|
| Product | "Adventurer K812" RGB wired keypad (numpad + rotary knob) |
| Chip marking | `Inster 201` — **fake / house marking**, ignore it |
| Real MCU | **Wuxi Instant Microelectronics `IST83025B`** (8051 / MCS‑51 core) |
| Storage | 64K EEPROM (config is burned here; firmware itself is vendor mask/flash) |
| Normal USB ID | `VID 0x30FA  PID 0x2350` (product string "USB Keyboard", mfr "INSTANT") |
| ISP/bootloader USB ID | `VID 0x30FA  PID 0x2330` (device re-enumerates here while burning) |
| Datasheet | `https://www.instant-sys.com/uploads/pdf/norm/SPEC/IST83025B_Spec_CN_V1.02.pdf` (Chinese) |
| Vendor of *this* board | "SHI XING SHENG" (海星升) |

`VID 0x30FA` is **registered to Wuxi Instant Microelectronics** — that single fact
is what identifies the silicon, because the physical chip is re-marked. "Inster"
is just a sloppy rendering of "**Inst**ant".

---

## What you need

1. **The vendor burning/config tool** — a Windows app named
   `英斯特IST83025B烧录程序V2.01.exe` ("Instant IST83025B burning program").
   It both **configures** the keymap/LED/macros *and* **burns** them to the chip.
   Sold/distributed by the board vendor; search the model + "烧录工具" (burning
   tool) or ask the seller. (It's a native Delphi app; talks to the device as a
   plain HID device, no extra driver.)
2. **Windows** (the tool is Windows-only).
3. *(Optional)* Python 3 + `pywinusb` for the host-side identification tools in
   [`tools/`](tools/).

> ⚠️ The tool writes a backup next to its own install dir. If it's under
> `C:\Program Files`, you'll get **`备份失败!` ("backup failed")** — just **run it
> as Administrator**, or run it from a writable folder.

---

## Crash course: the tool's UI (Chinese → English)

| Chinese | English | Notes |
|---|---|---|
| `普通模式` / `游戏模式` | Normal Mode / **Game Mode** | **two separate keymaps.** Macros only run in Game Mode |
| `导入配置` / `导出配置` | Import / Export config | reads/writes a `.zip` of `ExpOrImpFiles` |
| `保存配置` / `复位配置` | Save / Reset config | |
| `烧录` | **Burn / Flash** | writes config to the device |
| `读取配置` | Read config (from device) | |
| `高级设置>>` | Advanced settings | tabs: Fn/scroll, **宏管理 (Macros)**, LED |
| `按键拷贝` → `拷贝按键` | "Key copy" → **Copy Keys** | clones the Normal-mode layout into Game Mode |
| `宏管理` | Macro management | record/store macros |
| `键盘录制` | Keyboard record | record a key sequence into a macro |
| `存储宏赋值` / `存储宏1..20` | Storage-macro assignment / slots 1–20 | bind a recorded macro to a slot |
| `常规重复` / `重复直到按键释放` / `重复直到再次按下` | Normal repeat (count) / repeat-until-release / repeat-until-pressed-again | for **Ctrl+C/V use Normal repeat = 1** |
| `滚轮功能选择` `顺时`/`逆时` | Scroll-wheel function, CW/CCW | the knob (default Volume +/−) |
| `保存` / `确定` / `取消` | Save / OK / Cancel | |

Screenshots of the tool are in [`screenshots/`](screenshots/).

---

## Key concepts you must understand first

### 1. The matrix and how the config indexes keys
The config addresses keys as `KD_<r>_<c>` (Key‑Down) and `KU_<r>_<c>` (Fn layer),
where the chip supports an 8×20 matrix. **The K812 only populates column `r=0`**,
so its 20 keys are `KD_0_0` … `KD_0_19`. In the tool's grid that's the **leftmost
data column (R0)**, rows **C0–C19**.

### 2. Three kinds of "key function" — and which ones actually work
- **Plain keys / modifiers** (e.g. `Esc`, `F2`, `KeyPad 0`, `L-Alt`): stored as a
  **standard USB-HID usage code** in `KD_0_c`. These just work. ✅
- **Built-in `Copy` / `Paste` / media keys**: these emit **HID *Consumer* usages**
  (AC Copy `0x021C`, AC Paste `0x021D`, etc.). **Windows and most apps ignore
  them** — the key appears to "do nothing." ❌ *Do not use these for Ctrl+C/V.*
- **Macros**: a recorded sequence (e.g. `Ctrl↓ C↓ C↑ Ctrl↑`) that sends real
  keystrokes. ✅ **BUT macros only execute in Game Mode** (see below).

### 3. Normal Mode vs Game Mode (the big one)
There are **two independent keymaps**. Macros are a Game-Mode feature; a key
bound to a macro is inert in Normal Mode. To use macros day-to-day you keep the
keypad **in Game Mode** (toggle with **FN+M**; enable **`FN+M模式保存`/mode-save**
so it persists across unplugs). Use **Copy Keys (`拷贝按键`)** to clone your full
Normal-Mode layout into Game Mode so *everything else* keeps working there too.

---

## Walkthrough — what we built on the K812

Physical layout (4 columns; knob = Volume; the bottom-right **Enter is 2-tall**):

```
 ┌──────────┬──────────┬──────────┬──────────────┐  matrix col (R0 / C#):
 │ C0       │ C1       │ C2       │ C3           │
 │ LedMode  │ KeyPad / │ KeyPad * │ Backspace    │
 ├──────────┼──────────┼──────────┼──────────────┤
 │ C4  KP7  │ C5  KP8  │ C6  KP9  │ C7  KP-      │
 ├──────────┼──────────┼──────────┼──────────────┤
 │ C8  KP4  │ C9  KP5  │ C10 KP6  │ C11 KP+      │
 ├──────────┼──────────┼──────────┼──────────────┤
 │ C12 KP1  │ C13 KP2  │ C14 KP3  │ C15 KP Enter │
 ├──────────┼──────────┼──────────┤   (2-tall)   │
 │ C16 KP0  │ C17 "00" │ C18 KP.  │              │
 └──────────┴──────────┴──────────┴──────────────┘
```
The three "special" keys are `C0 = LedMode`, `C17 = 00` (double-zero),
`C19 = KBD Mode` (these emit no standard keyboard event — they're vendor
functions). `C19` isn't on the physical 4×5 grid above; it's the knob/extra.

### Our remap (example)
| Cell | Stock | New | Type |
|---|---|---|---|
| C0 | LedMode | **Esc** (HID 41) | plain |
| C3 | Backspace | **F2** (HID 59) | plain |
| C11 | KeyPad + | **L-Alt** (HID 226) | plain |
| C16 | KeyPad 0 | **Ctrl+C** | macro |
| C17 | 00 | **Ctrl+V** | macro |
| C18 | KeyPad . | **KeyPad 0** (HID 98) | plain |

### Step 1 — load your board's config
Open the tool **as Administrator**, plug in the keypad, **`导入配置` (Import)** your
board's stock config zip (or **`读取配置`/Read** from the device). The leftmost
column should now read `KeyPad /`, `KeyPad *`, … confirming it loaded.

### Step 2 — set the plain keys (Normal Mode)
In the **R0 column**, use each cell's dropdown: C0→`ESCAPE`, C3→`F2`,
C11→`L-Alt`, C18→`KeyPad 0`. (Pick functions by name from the long dropdown.)

### Step 3 — record the macros
`高级设置>>` → **`宏管理`** tab:
1. `新建` (New) → name it e.g. **Copy** → `键盘录制>>` → click `录制` (Record) →
   on your keyboard press **Ctrl+C** → `停止` (Stop) → `确定`. The step list should
   read `[↓]L‑CTRL  [↓]C  [↑]C  [↑]L‑CTRL`. Trim the delays to **~10 ms** each.
2. Set the repeat radio to **`常规重复` (Normal repeat) = 1** (otherwise it spams).
3. In **`存储宏赋值`**, set **`存储宏1` → Copy**. Repeat for **Paste** (Ctrl+V) →
   **`存储宏2`**. Click `保存` then `确定`.

### Step 4 — bind macros in **Game Mode**
1. Switch the grid to **Game Mode** (`游戏模式` radio in the `按键拷贝` box; the
   title bar shows `[游戏模式]`).
2. Click **`拷贝按键` (Copy Keys)** to clone your Normal-Mode layout into Game Mode
   (so Esc/F2/Alt/KeyPad-0 and all digits carry over).
3. Now the dropdowns expose your macros — set **C16 → `Copy1`**, **C17 → `Paste1`**.

### Step 5 — burn & switch the device to Game Mode
1. **`烧录` (Burn)**. Success looks like `检测到64K EEPROM!` → `烧录完成`.
2. On the keypad press **FN + M** to enter Game Mode (mode-save keeps it there).
   A mode-indicator LED changes if you enabled "WinLock light → mode indicator".
3. Test: select text → **Copy key** → click away → **Paste key**. 🎉

---

## Reference

### Useful USB-HID keyboard usage codes (what goes in `KD_0_c`)
```
4–29  = a–z            41 = Esc           58–69 = F1–F12
30–39 = 1 2 3 4 5 6 7 8 9 0 (top row)     40 = Enter   42 = Backspace
84 KP/  85 KP*  86 KP-  87 KP+  88 KP-Enter
89–97 = KP1..KP9   98 = KP0   99 = KP.
224 LCtrl 225 LShift 226 LAlt 227 LGui  228 RCtrl 229 RShift 230 RAlt 231 RGui
255 = unused/NULL      254 = "User Define" (macro key; only fires in Game Mode)
```
Codes ≥ ~125 that aren't modifiers are usually **vendor/consumer** functions
(Copy/Paste/Media/LedMode/KBD-Mode) — convenient on paper, but many won't work
as you'd expect in normal apps.

### `config.ini` (inside the exported `ExpOrImpFiles.zip`)
- `[Init]` block: `VID1/PID1` = **burn** IDs (`0x30FA/0x2330`), `VID2/PID2` =
  **normal** IDs (`0x30FA/0x2350`), `EEPROM=4`, board/IC names.
- `[Config1]`: the keymap `KD_0_*` (base) and `KU_0_*` (Fn layer), `DSCROLL0/1`
  (knob), `MACRO_MAP*` (macro-slot activation), plus a large LED block
  (`LED_COL_*` 4-bit RGB palette, `HR_/HG_/HB_*` effect layers incl.
  reactive-to-keypress, zones, and a `BOOT_LED` raw animation frame).
- A macro key sets `KD_0_c = 254`; the recorded steps live in binary `macro.dat`.

The stock K812 export is included at
[`reference/stock_ExpOrImpFiles/`](reference/stock_ExpOrImpFiles/) for diffing.

---

## Host-side tools (read-only, no device writes)

All in [`tools/`](tools/), Python 3 + `pip install pywinusb`:

| Script | Purpose |
|---|---|
| `oskeylog.py` | Global low-level keyboard hook; prints each key's **scancode → HID code → matrix index**. The reliable way to map physical keys, because Windows owns the HID keyboard collection so you can't read it directly. |
| `key_sniffer.py` | Enumerates the device's HID collections and tries to read raw input reports (shows why the keyboard collection is unreadable; still useful for vendor collections). |
| `bootloader_watch.py` | Watches USB enumeration so you can catch the `PID 0x2330` bootloader appearing (e.g. when probing key-combo ISP entry). |
| `pe_recon.py` | Static, read-only PE analysis of the vendor `.exe` (imports, strings, embedded blobs) — how we learned it's HID-based and native Delphi. |
| `build_config.py` | Applies a remap dict to a copy of the stock `ExpOrImpFiles` (the file-based path for the *plain* keys). |

### How to identify *any* unknown HID keyboard from the host
```powershell
# list HID/USB devices and their VID:PID; the maker's VID identifies the silicon
Get-PnpDevice -PresentOnly | ? { $_.Class -in 'HIDClass','USB','Keyboard' } |
  Select Status,Class,FriendlyName,InstanceId
```
Then look up the VID (e.g. the‑sz.com / devicehunt.com). Re-marked chips lie;
**the USB VID usually doesn't.**

---

## Gotchas / troubleshooting

- **`备份失败!` on import** → run the tool **as Administrator** (it writes a backup
  into its install dir).
- **A remapped key "does nothing"** → you probably used a **consumer** function
  (`Copy`/`Paste`/media). Use a **macro** for real keystroke combos.
- **Macro key does nothing** → the device isn't in **Game Mode**. Press **FN+M**;
  enable **`FN+M模式保存`** so it sticks; make sure you bound the macro on the
  **Game-Mode** grid and used **`拷贝按键`** to bring the rest of your layout over.
- **Macro spams while held** → set repeat to **`常规重复` = 1**.
- **Stuck modifier after a macro** → make sure the recorded steps include the
  **release** events (`[↑]`) for every modifier.
- Don't trust the chip's silkscreen marking; trust the **USB VID**.

---

## How this was figured out (for the curious / for LLMs)

1. Enumerated USB → found `30FA:2350`; VID `0x30FA` = **Wuxi Instant**, so the
   `Inster 201` marking is fake.
2. Found the chip is **IST83025B** (8051) from the vendor config files' ReadMe +
   datasheet; bootloader `PID 0x2330` from `config.ini`'s `[Init]` comments.
3. Static-analyzed the burning `.exe` (native Delphi, HID transport — so flashing
   is HID-ISP, no soldering).
4. Mapped physical keys → matrix indices with a **low-level keyboard hook**
   (`oskeylog.py`), decoding **scancodes** (NumLock-independent) → HID → config
   index.
5. Diffed an exported config to learn the wire format (`KD_0_c` = HID code;
   `254` = macro key; macros in `macro.dat`).
6. Discovered the two traps empirically: built-in Copy/Paste send **consumer**
   usages (logged as *no keyboard event*), and macros run **only in Game Mode**.

---

## Credits / license

Reverse-engineered and documented by the community for interoperability and
repair. The vendor tool and firmware are the property of Wuxi Instant
Microelectronics / the board vendor; this repo contains **no** vendor binaries —
only host-side tools, notes, and a config reference.

Released under the **MIT License** (see `LICENSE`). Contributions for other
Instant-based boards (different key counts, LED layouts) very welcome.
