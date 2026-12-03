from pathlib import Path
env = Path(__file__).resolve().parent.parent / ".env"
for line in env.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        if k.strip() == "AI_API_KEY":
            print(f"Key found: True")
            print(f"Key length: {len(v.strip().strip(chr(34)).strip(chr(39)))}")
            print(f"Key prefix: {v.strip()[:8]}...")
            exit(0)
print("Key found: False")