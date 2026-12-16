#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import hashlib
import random
import re
import time
from datetime import datetime

from bs4 import BeautifulSoup

import mmwatch as M

PAGES = {
    "CGF": "https://cgfww.com/careers",
    "MainRoadPost": "https://www.mrpost.ru/ru/career",
    "GreenFX": "https://greenfx.ru",
    "FrameBakery": "https://www.framebakery.tv",
    "M-Frame": "https://mframe.team",
    "Algous": "https://algousstudio.ru/",
    "XOVP": "https://xovp.ru/",
    "JobVFX-MM": "https://jobvfx.com/"
                 "category/matchmove-camera-tracking",
}

HH_TERMS = [
    "matchmove", "матчмув", "трекинг камеры",
    "3DEqualizer", "PFTrack", "SynthEyes",
    "rotomation", "tracking artist",
]


def ensure_pages_table(c):
    c.execute(
        "CREATE TABLE IF NOT EXISTS pages("
        "name TEXT PRIMARY KEY, url TEXT, "
        "hash TEXT, checked TEXT)")
    c.commit()


def watch_pages(c):
    notes = []
    pages = M.CONFIG.get("watch_pages", PAGES)
    for name, url in pages.items():
        r = M.fetch(url)
        if not r:
            print("[!] " + name + " not fetched")
            continue
        soup = BeautifulSoup(r.text, M.PARSER)
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text(" ", strip=True)
        text = " ".join(text.split())
        h = hashlib.sha1(text.encode()).hexdigest()
        row = c.execute(
            "SELECT hash FROM pages WHERE name=?",
            (name,)).fetchone()
        if row is None:
            c.execute(
                "INSERT INTO pages VALUES(?,?,?,?)",
                (name, url, h,
                 datetime.now().isoformat()))
        elif row[0] != h:
            hits = [k for k in M.STRONG
                    if M.has(text.lower(), k)]
            c.execute(
                "UPDATE pages SET hash=?, checked=? "
                "WHERE name=?",
                (h, datetime.now().isoformat(), name))
            line = name + " page changed. Words: "
            line += ", ".join(hits[:6]) or "-"
            notes.append(line + "\n" + url)
        c.commit()
        time.sleep(random.uniform(1.2, 2.5))
    return notes


def parse_hh(c):
    new = []
    terms = M.CONFIG.get("hh_terms", HH_TERMS)
    for term in terms:
        r = M.fetch(
            "https://api.hh.ru/vacancies",
            params={
                "text": term,
                "per_page": 50,
                "period": M.CONFIG.get("hh_days", 14),
                "order_by": "publication_time",
            })
        if not r:
            continue
        data = r.json()
        for v in data.get("items", []):
            sn = v.get("snippet") or {}
            parts = [
                v.get("name", ""),
                sn.get("requirement") or "",
                sn.get("responsibility") or "",
            ]
            text = " ".join(parts)
            text = re.sub(r"<[^>]+>", " ", text)
            sal = v.get("salary")
            if sal:
                text += "\nSalary: "
                text += str(sal.get("from") or "")
                text += "-" + str(sal.get("to") or "")
                text += " " + str(sal.get("currency", ""))
                text += " в месяц"
            emp = (v.get("employer") or {}).get("name", "")
            it = M.store(
                c, "hh:" + str(v.get("id")),
                "hh:" + emp,
                v.get("alternate_url", ""),
                text, v.get("published_at", ""))
            if it:
                new.append(it)
        time.sleep(random.uniform(0.8, 1.6))
    return new


def main():
    c = M.db()
    ensure_pages_table(c)
    print("Scanning career pages...")
    notes = watch_pages(c)
    print("Scanning hh.ru...")
    items = parse_hh(c)
    M.notify(items,
             M.CONFIG["fresh_days"],
             M.CONFIG["min_score"])
    for n in notes:
        rr = M.send_tg(n)
        if rr:
            print("telegram note:", rr.status_code)
    print("Sites done: hh=" + str(len(items))
          + " page_notes=" + str(len(notes)))


if __name__ == "__main__":
    main()
