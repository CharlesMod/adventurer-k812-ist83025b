"""
Build a modified K812 config from the stock export, applying the agreed remap.
Reads the stock ExpOrImpFiles, writes a new set under build/ExpOrImpFiles.
Only the SIMPLE (single-keycode) remaps are applied here; the two combos
(Ctrl+C / Ctrl+V) are left as-is until we capture the tool's combo encoding.
"""
import os, re, shutil

SRC = r"C:\Users\cmod\Downloads\20240819113120\ExpOrImpFiles"
OUT = r"C:\Users\cmod\Documents\Software\K812-firmware\build\ExpOrImpFiles"

# matrix index (row 0 col) -> new HID usage code, SIMPLE keys only
SIMPLE = {
    0: 41,    # top-left  : special(233) -> Esc
    3: 59,    # top-right : Backspace     -> F2
    11: 226,  # above Enter: KP+          -> Left Alt
    18: 98,   # right of paste: KP.       -> single 0 (Keypad 0)
}
# combos still to encode (placeholders, untouched for now):
#   16: KP0  -> Ctrl+C
#   17: "00" -> Ctrl+V

os.makedirs(OUT, exist_ok=True)
for fn in os.listdir(SRC):
    shutil.copy2(os.path.join(SRC, fn), os.path.join(OUT, fn))

def patch(path, keyfmt):
    with open(path, "r", encoding="latin1") as f:
        lines = f.readlines()
    changed = []
    for i, ln in enumerate(lines):
        for idx, code in SIMPLE.items():
            key = keyfmt.format(idx=idx)
            m = re.match(rf"^{re.escape(key)}=(\d+)\s*$", ln)
            if m:
                old = m.group(1)
                lines[i] = f"{key}={code}\n"
                changed.append((key, old, code))
    with open(path, "w", encoding="latin1") as f:
        f.writelines(lines)
    return changed

c1 = patch(os.path.join(OUT, "config.ini"),   "KD_0_{idx}")
c2 = patch(os.path.join(OUT, "KBconfig.ini"), "0_{idx}")

print("config.ini  KD_0_* changes:")
for k, o, n in c1: print(f"   {k}: {o} -> {n}")
print("KBconfig.ini 0_* changes:")
for k, o, n in c2: print(f"   {k}: {o} -> {n}")
print(f"\nWrote modified set to:\n  {OUT}")
print("Still TODO (combos): idx16 -> Ctrl+C, idx17 -> Ctrl+V")
