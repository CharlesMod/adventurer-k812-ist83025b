"""
oskeylog.py -- READ-ONLY OS-level key identifier (low-level keyboard hook).

The K812's keys reach Windows as normal keystrokes, but the HID keyboard
collection is owned by the OS so pywinusb can't read it. Instead we install a
WH_KEYBOARD_LL hook and log the virtual-key + scancode of each key as you press
it. Keys are PASSED THROUGH normally (nothing is blocked or written to the pad).

Map: physical key -> (VK, scancode) -> HID usage -> matrix (row,col) in config.ini.

Run:
    cd C:\\Users\\cmod\\Documents\\Software\\K812-firmware
    $env:PYTHONUTF8=1; python tools\\oskeylog.py

Press keypad keys ONE AT A TIME, in the order I give you. Each press appends a
line to tools\\keylog.txt. Press ONLY the K812 (not your main keyboard).
Ctrl-C (on your MAIN keyboard) to stop.
"""
import ctypes, ctypes.wintypes as w, sys

LOGPATH = r"C:\Users\cmod\Documents\Software\K812-firmware\tools\keylog.txt"
log = open(LOGPATH, "w", encoding="utf-8")

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
LLKHF_EXTENDED = 0x01

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# --- 64-bit-correct prototypes (HHOOK/LRESULT are pointer-sized) ---
ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, w.DWORD]
user32.CallNextHookEx.restype = LRESULT
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, w.WPARAM, w.LPARAM]
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
kernel32.GetModuleHandleW.restype = ctypes.c_void_p
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
user32.GetMessageW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]

# Map Windows VK -> readable name + likely HID usage id (for standard/numpad keys)
VK = {
 0x1B:("Esc",41),0x0D:("Enter/KP-Enter",None),0x08:("Backspace",42),0x09:("Tab",43),
 0x20:("Space",44),0x2E:("Delete",76),0x2D:("Insert",73),0x24:("Home",74),0x23:("End",77),
 0x21:("PageUp",75),0x22:("PageDown",78),0x25:("Left",80),0x26:("Up",82),0x27:("Right",79),
 0x28:("Down",81),0x0C:("Clear(KP5 numlk-off)",None),0x90:("NumLock",83),
 0x60:("KP 0",98),0x61:("KP 1",89),0x62:("KP 2",90),0x63:("KP 3",91),0x64:("KP 4",92),
 0x65:("KP 5",93),0x66:("KP 6",94),0x67:("KP 7",95),0x68:("KP 8",96),0x69:("KP 9",97),
 0x6A:("KP *",85),0x6B:("KP +",87),0x6D:("KP -",86),0x6E:("KP .",99),0x6F:("KP /",84),
 0x11:("Ctrl",224),0x10:("Shift",225),0x12:("Alt",226),
 0xA2:("LCtrl",224),0xA3:("RCtrl",228),0xA0:("LShift",225),0xA4:("LAlt",226),
 0xAD:("Mute",None),0xAF:("VolUp",None),0xAE:("VolDown",None),
 0xB0:("MediaNext",None),0xB1:("MediaPrev",None),0xB3:("MediaPlay",None),0xB2:("MediaStop",None),
}
for i in range(0x70,0x7C): VK[i]=(f"F{i-0x6F}", 58+(i-0x70))   # F1..F12 -> HID 58..69
for i in range(0x30,0x3A): VK[i]=(f"{chr(i)}", 30+((i-0x30+9)%10))  # 0-9 top row
for i in range(0x41,0x5B): VK[i]=(f"{chr(i)}", 4+(i-0x41))    # A-Z -> HID 4..29

# Current K812 config (config.ini row 0): HID code -> matrix index (col in row 0)
CFG_ROW0 = {233:0,84:1,85:2,42:3,95:4,96:5,97:6,86:7,92:8,93:9,94:10,87:11,
            89:12,90:13,91:14,88:15,98:16,183:17,99:18,244:19}

# PS/2 Set-1 scancode -> HID usage. Scancode is NumLock-independent = true key id.
SC2HID = {0x01:41,0x0E:42,0x0F:43,0x1C:40,0x39:44,0x45:83,0x37:85,
 0x3B:58,0x3C:59,0x3D:60,0x3E:61,0x3F:62,0x40:63,0x41:64,0x42:65,0x43:66,0x44:67,0x57:68,0x58:69,
 0x47:95,0x48:96,0x49:97,0x4A:86,0x4B:92,0x4C:93,0x4D:94,0x4E:87,0x4F:89,0x50:90,0x51:91,0x52:98,0x53:99,
 0x02:30,0x03:31,0x04:32,0x05:33,0x06:34,0x07:35,0x08:36,0x09:37,0x0A:38,0x0B:39,0x0C:45,0x0D:46}
SC2HID_EXT = {0x1C:88, 0x35:84}  # E0-prefixed: KP Enter, KP /

class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", w.DWORD),("scanCode", w.DWORD),
                ("flags", w.DWORD),("time", w.DWORD),
                ("dwExtraInfo", ctypes.POINTER(w.ULONG))]

HOOKPROC = ctypes.CFUNCTYPE(LRESULT, ctypes.c_int, w.WPARAM, w.LPARAM)
counter = [0]

def low_level(nCode, wParam, lParam):
    if nCode == 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
        kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
        vk, sc, fl = kb.vkCode, kb.scanCode, kb.flags
        extf = bool(fl & LLKHF_EXTENDED)
        ext = " EXT" if extf else ""
        name, _vkhid = VK.get(vk, (f"VK_0x{vk:02X}", None))
        # SCANCODE is the true (NumLock-independent) key identity:
        hidcode = (SC2HID_EXT.get(sc) if extf else SC2HID.get(sc))
        idx = CFG_ROW0.get(hidcode, None)
        idxs = f"row0_col{idx}" if idx is not None else "?? (special/unknown -> identify by elimination)"
        counter[0] += 1
        line = (f"#{counter[0]:>3}  vk=0x{vk:02X} sc=0x{sc:02X}{ext}  "
                f"=> {name}  HID={hidcode}  matrix={idxs}")
        print(line, flush=True); log.write(line+"\n"); log.flush()
    return user32.CallNextHookEx(0, nCode, wParam, lParam)

cb = HOOKPROC(low_level)
hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, ctypes.cast(cb, ctypes.c_void_p),
                                kernel32.GetModuleHandleW(None), 0)
if not hook:
    print("Failed to install hook:", ctypes.get_last_error()); sys.exit(1)
print("Hook installed. Press K812 keys one at a time. Log -> tools\\keylog.txt. Ctrl-C to stop.", flush=True)

msg = w.MSG()
try:
    while user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) != 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
except KeyboardInterrupt:
    pass
finally:
    user32.UnhookWindowsHookEx(hook); log.close()
