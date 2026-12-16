#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse
import asyncio
import json
import os
import re
import sqlite3
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SESS = os.path.join(HERE, "mmwatch_session")
DB = os.path.join(HERE, "mmwatch.db")

try:
    from telethon import TelegramClient
    from telethon.tl.types import User
    from telethon.errors import FloodWaitError
    OK = True
except ImportError:
    OK = False

MIN_HITS = 3
MIN_MONEY = 1

WORK = [
    "matchmove", "матчмув", "матчмувинг",
    "camera track", "трекинг", "трек камер",
    "3de", "3dequalizer", "syntheyes",
    "pftrack", "rotomation", "ротоанимац",
    "обжект", "object track", "шот", "shots",
    "сдач", "сдал", "правк", "супервайзер",
    "supervisor", "композ", "compositing",
    "nuke", "mocha", "layout", "фотограмм",
]
MONEY = [
    "оплат", "счёт", "счет", "реквизит",
    "договор", "акт", "аванс", "предоплат",
    "ставка", "рейт", "rate", "руб", "usd",
    "invoice", "nda",
]
EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def read_cfg():
    p = os.path.join(HERE, "config.json")
    if not os.path.exists(p):
        return {}
    f = open(p, encoding="utf-8-sig")
    d = json.load(f)
    f.close()
    return d


def auto_proxy():
    p = urllib.request.getproxies()
    v = p.get("https") or p.get("http") or ""
    m = re.search(r"//([^:/]+):(\d+)", v)
    if m:
        return (m.group(1), int(m.group(2)))
    return None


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


async def scan_one(client, me, ent, limit, cutoff):
    hits = 0
    money = 0
    emails = set()
    sample = ""
    last = None
    try:
        async for m in client.iter_messages(
                ent, limit=limit):
            if m.date and m.date < cutoff:
                break
            txt = m.message or ""
            if not txt:
                continue
            if last is None:
                last = m.date
            low = txt.lower()
            for w in WORK:
                if w in low:
                    hits += 1
                    if not sample:
                        if m.sender_id != me.id:
                            sample = txt[:90]
                    break
            for w in MONEY:
                if w in low:
                    money += 1
                    break
            for e in EMAIL_RE.findall(txt):
                emails.add(e)
    except FloodWaitError as e:
        print("  flood wait", e.seconds, "sec")
        await asyncio.sleep(e.seconds + 1)
    except Exception as e:
        return None, str(e)
    return {
        "hits": hits, "money": money,
        "emails": emails, "sample": sample,
        "last": last,
    }, None


async def run(client, a):
    await client.start()
    me = await client.get_me()
    cutoff = datetime.now(timezone.utc) - timedelta(
        days=a.months * 30)
    dialogs = await client.get_dialogs()
    total = len(dialogs)
    print("dialogs:", total)
    found = []
    for i, d in enumerate(dialogs):
        ent = d.entity
        if not isinstance(ent, User) or ent.bot:
            continue
        if ent.id == me.id:
            continue
        if d.date and d.date < cutoff:
            continue
        res, err = await scan_one(
            client, me, ent, a.limit, cutoff)
        if err:
            print("  skip:", err)
            continue
        if res and res["hits"] >= MIN_HITS \
                and res["money"] >= MIN_MONEY:
            name = d.title or ("id" + str(ent.id))
            if ent.username:
                tg = "@" + ent.username
            else:
                tg = "id:" + str(ent.id)
            em = "; ".join(sorted(res["emails"])[:2])
            last = res["last"]
            found.append({
                "name": name, "tg": tg,
                "hits": res["hits"],
                "money": res["money"],
                "email": em,
                "last": str(last)[:10] if last else "",
                "sample": res["sample"],
            })
        if i % 50 == 0:
            print("  scanned", i, "of", total,
                  " candidates:", len(found))
        await asyncio.sleep(0.15)
    print("")
    print("=== candidates:", len(found), "===")
    for f in found:
        print(f["name"], "|", f["tg"])
        print("   work msgs:", f["hits"],
              " money msgs:", f["money"],
              " last:", f["last"])
        if f["email"]:
            print("   email:", f["email"])
        if f["sample"]:
            print("   e.g.:", f["sample"])
        print("")
    if not a.apply:
        print("dry run: add --apply to write to db")
        return
    c = db()
    now = datetime.now().isoformat()[:16]
    n = 0
    for f in found:
        dup = c.execute(
            "SELECT id FROM contacts WHERE tg=?",
            (f["tg"],)).fetchone()
        if not dup and f["email"]:
            em = f["email"].split("; ")[0]
            dup = c.execute(
                "SELECT id FROM contacts "
                "WHERE email=?", (em,)).fetchone()
        if dup:
            print("exists:", f["tg"])
            continue
        note = ("personal chat; work msgs "
                + str(f["hits"]) + "; money msgs "
                + str(f["money"]) + "; last "
                + f["last"] + "; e.g. " + f["sample"])
        c.execute(
            "INSERT OR IGNORE INTO contacts("
            "person,role,company,kind,email,tg,"
            "site,tags,note,added) VALUES("
            "?,?,?,?,?,?,?,?,?,?)",
            (f["name"],
             "client / sup (personal chat)",
             "", "client", f["email"], f["tg"], "",
             "personal,matchmove", note, now))
        n += 1
    c.commit()
    print("written:", n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--months", type=int, default=36)
    ap.add_argument("--limit", type=int, default=800)
    ap.add_argument("--proxy", default="")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not OK:
        print("run: python -m pip install telethon")
        return
    cfg = read_cfg()
    api_id = cfg.get("api_id")
    api_hash = cfg.get("api_hash")
    if not api_id or not api_hash:
        print("add api_id and api_hash to config.json")
        return
    proxy = None
    if a.proxy:
        h, p = a.proxy.split(":")
        proxy = (h, int(p))
    else:
        proxy = auto_proxy()
    kw = {}
    if proxy:
        kw["proxy"] = ("http", proxy[0], proxy[1])
        print("using proxy:", proxy)
    client = TelegramClient(
        SESS, int(api_id), api_hash, **kw)
    asyncio.run(run(client, a))


if __name__ == "__main__":
    main()
