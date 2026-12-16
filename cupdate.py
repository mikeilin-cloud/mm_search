#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse
import os
import re
from datetime import datetime

import contacts as C

KINDMAP = {
    "job": "studio",
    "lead": "vendor",
    "adjacent": "studio",
}


def harvest(c):
    q = ("SELECT source,bucket,contacts,tags,"
         "published,url,text FROM posts "
         "WHERE bucket IN "
         "('job','lead','adjacent')")
    added = 0
    seen = set()
    for row in c.execute(q).fetchall():
        (src, bucket, cts, tags, pub, url,
         text) = row
        if not cts:
            continue
        snippet = re.sub(r"\s+", " ", text)[:110]
        for tok in cts.split("; "):
            tok = tok.strip()
            if not tok:
                continue
            if tok.startswith("@"):
                email, tg = "", tok
            elif "@" in tok:
                email, tg = tok, ""
            else:
                continue
            key = email or tg
            if key in seen:
                continue
            seen.add(key)
            if email:
                dup = c.execute(
                    "SELECT id FROM contacts "
                    "WHERE email=?", (email,))
            else:
                dup = c.execute(
                    "SELECT id FROM contacts "
                    "WHERE tg=?", (tg,))
            if dup.fetchone():
                continue
            now = datetime.now().isoformat()[:16]
            note = ("auto: " + src + " "
                    + (pub or "")[:10] + " "
                    + snippet)
            c.execute(
                "INSERT OR IGNORE INTO contacts("
                "person,role,company,kind,email,tg,"
                "site,tags,note,added) VALUES("
                "?,?,?,?,?,?,?,?,?,?)",
                ("", "contact from post ("
                 + bucket + ")", key,
                 KINDMAP.get(bucket, "studio"),
                 email, tg, "", tags or "",
                 note, now))
            added += 1
    c.commit()
    print("harvested:", added)


def dump(c):
    path = os.path.join(C.HERE, "contacts_seed.txt")
    rows = c.execute(
        "SELECT person,role,company,kind,email,tg,"
        "site,tags,note FROM contacts "
        "ORDER BY id").fetchall()
    lines = ["# person|role|company|kind|email|tg|"
             "site|tags|note"]
    for r in rows:
        cells = [x.replace("|", "/") for x in r]
        lines.append("|".join(cells))
    f = open(path, "w", encoding="utf-8")
    f.write("\n".join(lines) + "\n")
    f.close()
    print("dumped", len(rows), "rows to",
          os.path.basename(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harvest", action="store_true")
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--q", default="")
    ap.add_argument("--kind", default="")
    ap.add_argument("--status", default="")
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--add", default="")
    ap.add_argument("--set", nargs=2, default=None)
    a = ap.parse_args()
    c = C.db()
    if a.harvest:
        harvest(c)
    if a.dump:
        dump(c)
    if a.set:
        C.set_status(c, int(a.set[0]), a.set[1])
    if a.add:
        C.add(c, a.add)
    if a.html:
        C.to_html(c)
    if a.list or not (a.harvest or a.dump or a.add
                      or a.set or a.html):
        C.list_c(c, a.q, a.kind, a.status)


if __name__ == "__main__":
    main()
