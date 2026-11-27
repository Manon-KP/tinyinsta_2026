import importlib.util, sys
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
orig = load("main.py", "orig")
var = load("variants/paquets30/main.py", "var")
bad = 0
for prefix in ("f20", "f30", "f60", "f100"):
    for i in (1, 2, 3):
        u = f"{prefix}_u{i:05d}"
        a = [(e["created"], e["content"]) for e in orig.get_timeline(u, 20)]
        b = [(e["created"], e["content"]) for e in var.get_timeline(u, 20)]
        same = (a == b) and len(a) == 20
        bad += not same
        print(u, len(a), len(b), "IDENTIQUE" if same else "DIFFERENT")
print("tout identique" if not bad else f"{bad} difference(s)")
sys.exit(1 if bad else 0)
