"""
bootloader_watch.py  -- K812 / Inster-201 ISP-mode detector

Many cheap HID keyboard MCUs (Sinowealth, SONiX, and likely Wuxi 'Instant')
enter an in-system-programming / DFU bootloader when a specific key (or key
combo) is held while the device is plugged in. In that mode the device
re-enumerates under a DIFFERENT USB VID/PID. This tool snapshots every USB
device currently present, then polls and prints anything that appears or
disappears -- so when you replug the keypad holding a candidate combo, a new
VID/PID popping up is the bootloader.

Usage (PowerShell):
    $env:PYTHONUTF8=1; python tools\bootloader_watch.py

Then, one combo at a time, UNPLUG the keypad, hold the candidate key(s), and
plug it back in. Watch for a line like:
    [+] NEW  VID_XXXX&PID_YYYY ...
Try, in order: Esc, the top-left key, the bottom-left key, Fn+Esc, both outer
keys together, the rotary press (if any). Give each ~3 seconds before unplugging.

Ctrl-C to stop.
"""
import subprocess, time, sys, re

PS = ["powershell", "-NoProfile", "-Command",
      "Get-PnpDevice -PresentOnly | "
      "Where-Object { $_.InstanceId -match 'USB\\\\VID_' } | "
      "ForEach-Object { $_.InstanceId }"]

def snapshot():
    out = subprocess.run(PS, capture_output=True, text=True).stdout
    ids = set()
    for line in out.splitlines():
        m = re.search(r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})", line)
        if m:
            ids.add(f"VID_{m.group(1).upper()}&PID_{m.group(2).upper()}")
    return ids

def main():
    print("Baseline snapshot... (do NOT touch the keypad yet)")
    base = snapshot()
    for x in sorted(base):
        mark = "  <- K812 (normal mode)" if x == "VID_30FA&PID_2350" else ""
        print("   ", x, mark)
    print(f"\nBaseline has {len(base)} USB VID/PIDs. Now replug the keypad with a "
          "candidate key held.\nWatching for changes (Ctrl-C to stop)...\n")
    prev = set(base)
    try:
        while True:
            cur = snapshot()
            for x in sorted(cur - prev):
                flag = "  *** POSSIBLE BOOTLOADER ***" if x != "VID_30FA&PID_2350" else "  (normal mode back)"
                print(f"[+] NEW  {x}{flag}")
            for x in sorted(prev - cur):
                print(f"[-] GONE {x}")
            prev = cur
            time.sleep(0.4)
    except KeyboardInterrupt:
        print("\nstopped.")

if __name__ == "__main__":
    main()
