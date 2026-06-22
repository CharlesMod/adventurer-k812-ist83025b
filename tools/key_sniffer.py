"""
key_sniffer.py -- READ-ONLY live key identifier for the K812 (30FA:2350).

Opens every HID collection the keypad exposes and prints the decoded HID usage
of each key as you press it. Nothing is written to the device. Use this to bind
each PHYSICAL key position to the matrix code the firmware currently sends, so we
can remap by (row,col) correctly.

Run:
    cd C:\\Users\\cmod\\Documents\\Software\\K812-firmware
    $env:PYTHONUTF8=1; python tools\\key_sniffer.py

Then press keys ONE AT A TIME in this order (pause ~1s between each), and tell me
what you pressed. A log is also written to tools\\keylog.txt.

Press order to use (matches your described layout):
    1  top-left            2  top-right
    3  lower-left (=CtrlC) 4  one right of it (=CtrlV)
    5  the key right of paste (=single 0)
    6  lower-right tall key (=Enter)
    7  the key one above Enter (=+)
    ...then every remaining key, left-to-right, top-to-bottom, and finally
    rotate the knob each way + press the knob if it has one.

Ctrl-C to stop.
"""
import sys, time
import pywinusb.hid as hid

LOG = open(r"C:\Users\cmod\Documents\Software\K812-firmware\tools\keylog.txt", "w", encoding="utf-8")

# USB HID Keyboard/Keypad usage page (0x07) names
KB = {4:"a",5:"b",6:"c",7:"d",8:"e",9:"f",10:"g",11:"h",12:"i",13:"j",14:"k",15:"l",
16:"m",17:"n",18:"o",19:"p",20:"q",21:"r",22:"s",23:"t",24:"u",25:"v",26:"w",27:"x",
28:"y",29:"z",30:"1",31:"2",32:"3",33:"4",34:"5",35:"6",36:"7",37:"8",38:"9",39:"0",
40:"Enter(Return)",41:"Esc",42:"Backspace",43:"Tab",44:"Space",45:"-",46:"=",47:"[",
48:"]",49:"\\",51:";",52:"'",53:"`",54:",",55:".",56:"/",57:"CapsLock",
58:"F1",59:"F2",60:"F3",61:"F4",62:"F5",63:"F6",64:"F7",65:"F8",66:"F9",67:"F10",
68:"F11",69:"F12",70:"PrtSc",71:"ScrLk",72:"Pause",73:"Ins",74:"Home",75:"PgUp",
76:"Del",77:"End",78:"PgDn",79:"Right",80:"Left",81:"Down",82:"Up",83:"NumLock",
84:"KP /",85:"KP *",86:"KP -",87:"KP +",88:"KP Enter",89:"KP 1",90:"KP 2",91:"KP 3",
92:"KP 4",93:"KP 5",94:"KP 6",95:"KP 7",96:"KP 8",97:"KP 9",98:"KP 0",99:"KP .",
224:"LCtrl",225:"LShift",226:"LAlt",227:"LGui/Win",228:"RCtrl",229:"RShift",
230:"RAlt",231:"RGui"}
MODS = {0x01:"LCtrl",0x02:"LShift",0x04:"LAlt",0x08:"LWin",
        0x10:"RCtrl",0x20:"RShift",0x40:"RAlt",0x80:"RWin"}

def decode_keyboard(raw):
    # raw may start with a report id; a boot-kbd report is [mod, resv, k1..k6]
    b = list(raw)
    # try to find the 8-byte keyboard frame
    if len(b) >= 8:
        mod, _, *keys = b[:8]
    elif len(b) >= 2:
        mod = b[0]; keys = b[1:]
    else:
        return None
    parts = []
    for bit, name in MODS.items():
        if mod & bit: parts.append(name)
    for k in keys:
        if k: parts.append(KB.get(k, f"0x{k:02X}({k})"))
    return "+".join(parts) if parts else None

counter = [0]
def make_handler(tag):
    def handler(data):
        hexs = " ".join(f"{x:02X}" for x in data)
        dec = decode_keyboard(data)
        # only count "press" frames (non-empty)
        nonempty = any(data[1:]) if len(data) > 1 else any(data)
        if nonempty:
            counter[0] += 1
            line = f"#{counter[0]:>3}  [{tag}]  {hexs}" + (f"   => {dec}" if dec else "   => (no kbd-page key; raw above)")
            print(line, flush=True); LOG.write(line+"\n"); LOG.flush()
    return handler

def main():
    devs = hid.HidDeviceFilter(vendor_id=0x30FA, product_id=0x2350).get_devices()
    opened = []
    for d in devs:
        try:
            d.open()
            caps = d.hid_caps
            tag = f"UP=0x{caps.usage_page:04X}" if caps else "?"
            d.set_raw_data_handler(make_handler(tag))
            opened.append(d)
        except Exception as e:
            print("  (skip a collection:", e, ")")
    print(f"\nListening on {len(opened)} collections. Press keys now "
          f"(see press order in the file header). Ctrl-C to stop.\n")
    try:
        while True: time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        for d in opened:
            try: d.close()
            except: pass
        LOG.close()
        print("\nstopped. log saved to tools\\keylog.txt")

if __name__ == "__main__":
    main()
