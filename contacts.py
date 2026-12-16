#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse
import os
import sqlite3
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "mmwatch.db")
SEED = os.path.join(HERE, "contacts_seed.txt")
FIELDS = ["person", "role", "company", "kind",
          "email", "tg", "site", "tags", "note"]


def db():
    c = sqlite3.connect(DB)
    c.execute(
        "CREATE TABLE IF NOT EXISTS contacts("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "person TEXT, role TEXT, company TEXT, "
        "kind TEXT, email TEXT, tg TEXT, "
        "site TEXT, tags TEXT, note TEXT, "
        "status TEXT DEFAULT 'new', "
        "touch TEXT, added TEXT)")
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ix_cc "
        "ON contacts(person, company)")
    c.commit()
    return c


def seed(c):
    if not os.path.exists(SEED):
        print("No contacts_seed.txt next to script")
        return
    try:
        f = open(SEED, encoding="utf-8-sig")
        lines = f.readlines()
        f.close()
    except UnicodeDecodeError:
        print("contacts_seed.txt is not UTF-8")
        return
    n = 0
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) != len(FIELDS):
            print("skip line", i, "fields",
                  len(parts))
            continue
        d = dict(zip(FIELDS, parts))
        now = datetime.now().isoformat()[:16]
        cur = c.execute(
            "INSERT OR IGNORE INTO contacts("
            "person,role,company,kind,email,tg,"
            "site,tags,note,added) VALUES("
            "?,?,?,?,?,?,?,?,?,?)",
            (d["person"], d["role"], d["company"],
             d["kind"], d["email"], d["tg"],
             d["site"], d["tags"], d["note"], now))
        n += cur.rowcount
    c.commit()
    total = c.execute(
        "SELECT COUNT(*) FROM contacts").fetchone()[0]
    print("seeded:", n, "total:", total)


def show(rows):
    for r in rows:
        (i, person, role, company, kind, email,
         tg, site, tags, note, status, touch) = r
        who = person or company
        print(str(i).rjust(3), status, kind, who)
        print("     ", role, "@", company)
        bits = []
        if email:
            bits.append(email)
        if tg:
            bits.append(tg)
        if site:
            bits.append(site)
        print("     ", "  ".join(bits))
        if tags:
            print("      tags:", tags)
        if note:
            print("      note:", note)
        print("")


def list_c(c, q, kind, status):
    sql = ("SELECT id,person,role,company,kind,"
           "email,tg,site,tags,note,status,touch "
           "FROM contacts WHERE 1=1")
    args = []
    if kind:
        sql += " AND kind=?"
        args.append(kind)
    if status:
        sql += " AND status=?"
        args.append(status)
    if q:
        sql += (" AND (person||role||company||tags"
                "||note) LIKE ?")
        args.append("%" + q + "%")
    sql += " ORDER BY kind, company, person"
    show(c.execute(sql, args).fetchall())


def set_status(c, cid, status):
    now = datetime.now().isoformat()[:16]
    c.execute(
        "UPDATE contacts SET status=?, touch=? "
        "WHERE id=?", (status, now, cid))
    c.commit()
    print("contact", cid, "->", status)


def add(c, spec):
    parts = spec.split("|")
    if len(parts) != len(FIELDS):
        print("need 9 fields separated by |")
        return
    d = dict(zip(FIELDS, parts))
    now = datetime.now().isoformat()[:16]
    c.execute(
        "INSERT OR IGNORE INTO contacts("
        "person,role,company,kind,email,tg,"
        "site,tags,note,added) VALUES("
        "?,?,?,?,?,?,?,?,?,?)",
        (d["person"], d["role"], d["company"],
         d["kind"], d["email"], d["tg"],
         d["site"], d["tags"], d["note"], now))
    c.commit()
    print("added")


def to_html(c):
    import html as H
    rows = c.execute(
        "SELECT id,person,role,company,kind,email,"
        "tg,site,tags,note,status,touch "
        "FROM contacts ORDER BY kind,company")
    tr = ""
    for r in rows.fetchall():
        (i, person, role, company, kind, email,
         tg, site, tags, note, status, touch) = r
        em = ""
        if email:
            em = ("<a href='mailto:" + email + "'>"
                  + email + "</a>")
        tgl = ""
        if tg:
            tgl = ("<a href='https://t.me/"
                   + tg.lstrip("@") + "'>" + tg
                   + "</a>")
        st = ""
        if site:
            st = ("<a href='" + site + "'>" + site
                  + "</a>")
        tr += ("<tr data-k='" + kind + "' data-s='"
               + status + "'><td>" + str(i)
               + "</td><td>" + status + "</td><td>"
               + kind + "</td><td>" + H.escape(person)
               + "</td><td>" + H.escape(role)
               + "</td><td>" + H.escape(company)
               + "</td><td>" + em + "</td><td>"
               + tgl + "</td><td>" + st + "</td><td>"
               + H.escape(tags) + "</td><td>"
               + H.escape(note) + "</td><td>"
               + (touch or "") + "</td></tr>")
    page = ("<!doctype html><meta charset=utf-8>"
            "<title>Contacts</title>"
            "<style>body{font:13px/1.4 system-ui;"
            "margin:16px}table{border-collapse:"
            "collapse}td,th{border:1px solid #ccc;"
            "padding:4px 6px;vertical-align:top}"
            "input,select{padding:4px;margin:4px}"
            "</style><h2>Contacts</h2>"
            "<input id=q placeholder='search'>"
            "<select id=k><option value=''>all kinds"
            "</option><option>vendor</option>"
            "<option>hr</option><option>sup</option>"
            "<option>producer</option>"
            "<option>studio</option>"
            "<option>platform</option>"
            "<option>client</option>"
            "<option>net</option></select>"
            "<select id=s><option value=''>status"
            "</option><option>new</option>"
            "<option>written</option>"
            "<option>replied</option>"
            "<option>partner</option>"
            "<option>dead</option></select>"
            "<table><tr><th>id</th><th>status</th>"
            "<th>kind</th><th>person</th><th>role</th>"
            "<th>company</th><th>email</th><th>tg</th>"
            "<th>site</th><th>tags</th><th>note</th>"
            "<th>touch</th></tr>" + tr + "</table>"
            "<script>const q=document.getElementById"
            "('q'),k=document.getElementById('k'),"
            "s=document.getElementById('s');"
            "function f(){const v=q.value.toLower"
            "Case();document.querySelectorAll('tr')"
            ".forEach((r,i)=>{if(!i)return;"
            "const ok=(k.value===''||r.dataset.k==="
            "k.value)&&(s.value===''||r.dataset.s==="
            "s.value)&&r.innerText.toLowerCase()"
            ".includes(v);r.style.display=ok?'':"
            "'none'})}q.oninput=f;k.onchange=f;"
            "s.onchange=f;</script>")
    open(os.path.join(HERE, "contacts.html"), "w",
         encoding="utf-8").write(page)
    print("contacts.html ready")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--q", default="")
    ap.add_argument("--kind", default="")
    ap.add_argument("--status", default="")
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--add", default="")
    ap.add_argument("--set", nargs=2, default=None,
                    metavar=("ID", "STATUS"))
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    c = db()
    if a.seed:
        seed(c)
    if a.set:
        set_status(c, int(a.set[0]), a.set[1])
    if a.add:
        add(c, a.add)
    if a.html:
        to_html(c)
    if a.list or not (a.seed or a.html or a.add
                      or a.set):
        list_c(c, a.q, a.kind, a.status)


if __name__ == "__main__":
    main()
