#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "mmwatch.db")

# Впишите сюда СВОИ адреса, чтобы они не попадали
# в поле email контактов (вы сами шлёте реквизиты).
OWN = [
    # "you@example.com",
]
JUNK = ["@ftp.", "@ftp2.", "@status.",
        "cryptsoft.com"]

c = sqlite3.connect(DB)
rows = c.execute(
    "SELECT id, email, tg FROM contacts").fetchall()
fixed = 0
dead = 0
for i, email, tg in rows:
    if not email:
        continue
    keep = []
    for p in email.split(";"):
        low = p.strip().lower()
        if low in OWN:
            continue
        if any(j in low for j in JUNK):
            continue
        keep.append(p.strip())
    new = "; ".join(keep)
    if new != email:
        c.execute(
            "UPDATE contacts SET email=? WHERE id=?",
            (new, i))
        fixed += 1
    if not new and not tg:
        c.execute(
            "UPDATE contacts SET status='dead' "
            "WHERE id=?", (i,))
        dead += 1
c.commit()
print("emails cleaned:", fixed, "dead:", dead)
