import socket

HOSTS = [
    ("149.154.175.53", "DC1"),
    ("149.154.167.51", "DC2"),
    ("149.154.175.100", "DC3"),
    ("149.154.167.91", "DC4"),
    ("91.108.56.130", "DC5"),
]
for h, name in HOSTS:
    for p in (80, 443):
        try:
            s = socket.create_connection((h, p), timeout=6)
            s.close()
            print(name, h, p, "OK")
        except Exception:
            print(name, h, p, "fail")
