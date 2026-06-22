"""Static, read-only recon of the Instant IST83025B burning tool .exe.
No execution. Parses PE headers/imports, scans strings, hunts embedded firmware."""
import struct, re, sys, collections, math

PATH = sys.argv[1] if len(sys.argv) > 1 else \
    r"C:\Users\cmod\Downloads\20240819112054\英斯特IST83025B烧录程序V2.01.[20221205].exe"

data = open(PATH, "rb").read()
print(f"file size: {len(data):,} bytes")

# --- PE header basics ---
e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
assert data[e_lfanew:e_lfanew+4] == b"PE\0\0", "not a PE"
machine = struct.unpack_from("<H", data, e_lfanew+4)[0]
numsec  = struct.unpack_from("<H", data, e_lfanew+6)[0]
opt_off = e_lfanew + 24
magic   = struct.unpack_from("<H", data, opt_off)[0]
is_pe32p = (magic == 0x20b)
print(f"machine: 0x{machine:04X} ({'x64' if machine==0x8664 else 'x86' if machine==0x14c else '?'}), "
      f"sections: {numsec}, optmagic: 0x{magic:04X} ({'PE32+' if is_pe32p else 'PE32'})")

# data directories
dd_off = opt_off + (112 if is_pe32p else 96)
numdd  = struct.unpack_from("<I", data, opt_off + (108 if is_pe32p else 92))[0]
def dd(i):
    rva, sz = struct.unpack_from("<II", data, dd_off + i*8)
    return rva, sz
CLR_rva, CLR_sz = dd(14)
IMP_rva, IMP_sz = dd(1)
RES_rva, RES_sz = dd(2)
print(f".NET/CLR dir: rva=0x{CLR_rva:X} size={CLR_sz}  -> {'**.NET ASSEMBLY (decompile with ILSpy/dnSpy)**' if CLR_rva else 'native (no CLR)'}")

# section table
sec_off = opt_off + struct.unpack_from("<H", data, e_lfanew+20)[0]
secs = []
for i in range(numsec):
    o = sec_off + i*40
    name = data[o:o+8].rstrip(b"\0").decode("latin1")
    vsz, vaddr, rsz, raddr = struct.unpack_from("<IIII", data, o+8)
    secs.append((name, vaddr, vsz, raddr, rsz))
def rva2off(rva):
    for _, va, vsz, ra, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return ra + (rva - va)
    return None

def entropy(b):
    if not b: return 0
    c = collections.Counter(b); n = len(b)
    return -sum((v/n)*math.log2(v/n) for v in c.values())

print("\nsections:")
for name, va, vsz, ra, rsz in secs:
    seg = data[ra:ra+rsz]
    print(f"  {name:8s} vaddr=0x{va:06X} vsize=0x{vsz:06X} rawsize=0x{rsz:06X} entropy={entropy(seg[:65536]):.2f}")

# --- imports (DLL names only; quick scan) ---
print("\nimported DLLs (USB transport tells us how it talks to the device):")
imp_off = rva2off(IMP_rva) if IMP_rva else None
dlls = []
if imp_off:
    i = imp_off
    while True:
        ent = data[i:i+20]
        if len(ent) < 20 or ent == b"\0"*20: break
        name_rva = struct.unpack_from("<I", ent, 12)[0]
        if name_rva == 0: break
        no = rva2off(name_rva)
        if no:
            nm = data[no:data.index(b"\0", no)].decode("latin1", "replace")
            dlls.append(nm)
        i += 20
for d in dlls:
    flag = ""
    dl = d.lower()
    if any(k in dl for k in ("hid","winusb","libusb","setupapi","usb")): flag = "   <-- USB"
    if "mscoree" in dl: flag = "   <-- .NET"
    print(f"  {d}{flag}")

# --- strings of interest ---
def strings(b, minlen=4):
    # ascii
    for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minlen, b):
        yield m.group().decode("latin1")
    # utf-16le
    for m in re.finditer((rb"(?:[\x20-\x7e]\x00){%d,}" % minlen), b):
        yield m.group().decode("utf-16le", "replace")

KEYS = ("hid","winusb","libusb","setupapi","WriteFile","ReadFile","DeviceIoControl",
        "Feature","Report",".bin",".hex",".fw","firmware","flash","erase","eeprom",
        "30fa","30FA","2330","2350","0x23","page","sector","boot","isp","ISP","Vid","Pid",
        "verify","download","upgrade","CreateFile","\\\\?\\hid","HidD_","HidP_")
print("\nstrings of interest (deduped):")
seen = set()
for s in strings(data):
    for k in KEYS:
        if k in s and s not in seen:
            seen.add(s)
            print("   ", repr(s)[:140])
            break

# --- embedded firmware hunt ---
print("\nembedded-firmware hunt:")
# Intel HEX text?
hexrecs = re.findall(rb":[0-9A-Fa-f]{8,}", data)
print(f"  Intel-HEX-looking records: {len(hexrecs)}")
# Look for big high-entropy regions away from code (candidate raw fw blob)
WIN = 4096
hot = []
for off in range(0, len(data) - WIN, WIN):
    e = entropy(data[off:off+WIN])
    if e > 7.3:
        hot.append((off, e))
if hot:
    # collapse contiguous
    runs = []
    s = hot[0][0]; p = hot[0][0]
    for off, e in hot[1:]:
        if off == p + WIN: p = off
        else: runs.append((s, p+WIN)); s = off; p = off
    runs.append((s, p+WIN))
    print(f"  high-entropy (>7.3) runs (possible compressed/encrypted fw or just resources):")
    for a, b in runs[:20]:
        print(f"    0x{a:08X}-0x{b:08X}  ({b-a} bytes)")
print("\n[done]")
