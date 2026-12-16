#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse
import hashlib
import json
import os
import random
import re
import sqlite3
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

try:
    import lxml
    PARSER = "lxml"
except ImportError:
    PARSER = "html.parser"

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "mmwatch.db")

CONFIG = {
    "channels": [
        "cgfreelance", "cgAIFreelance",
        "matchmove_vfx", "prodjob",
        "art_job_digital",
    ],
    "probe_channels": [
        "cgfreelance", "cgAIFreelance",
        "matchmove_vfx", "prodjob",
        "art_job_digital", "freelancetaverna",
        "mediajobs", "vfxjobs", "cgjobs",
        "cg_jobs", "vfx_jobs_ru", "kinorabota",
        "animation_jobs", "nukeartists",
        "houdini_ru", "motionhunter",
    ],
    "min_score": 4,
    "fresh_days": 21,
    "tg_pages": 3,
    "usd_rub": 83.5,
    "bot_token": "",
    "chat_id": "",
}
_cfg = os.path.join(HERE, "config.json")
if os.path.exists(_cfg):
    try:
        f = open(_cfg, encoding="utf-8-sig")
        CONFIG.update(json.load(f))
        f.close()
    except Exception as e:
        print("config.json error:", e)

STRONG = [
    "matchmove", "матчмув", "camera track",
    "camera tracking", "трекинг камер",
    "3dequalizer", "pftrack", "syntheyes",
    "syntheys", "rotomation", "ротоанимац",
    "object track", "обжект трек",
    "geo match", "body track", "geotracker",
    "facetracker", "keentools", "matchmoving",
]
MEDIUM = [
    "трекинг", "tracking", "nuke", "mocha",
    "ротоскоп", "roto", "cleanup", "клинап",
    "композитинг", "compositing", "дисторси",
    "анаморфот", "фотограмметр", "layout",
    "comfyui", "point cloud",
]
NEGATIVE = [
    "unity", "spine", "плейбл", "партиклы",
    "shader", "шейдер", "рилс", "reels",
    "монтажёр", "моушн-дизайнер", "геймдев",
    "gamedev", "слот", "igaming", "казино",
    "визуализац", "интерьер", "архитектур",
    "риггер", "риггинг",
]
REMOTE = [
    "удалён", "удален", "remote", "фриланс",
    "freelance", "проектн", "подряд",
    "part-time", "сдельн",
]
JOB = [
    "ищем", "вакансия", "требуется", "нужен",
    "нужна", "нужны", "в команду", "отклик",
    "hiring", "looking for", "приглашает",
    "набираем",
]
NEWS = [
    "вышла версия", "вышел апдейт", "обновлени",
    "туториал", "урок", "статья", "шоурил от",
    "новый шоурил", "представила", "представил",
    "анонс", "бета", "плагин", "github",
    "youtu.be", "youtube.com", "курс", "вебинар",
]
CLOSED = [
    "исполнитель найден", "вакансия закрыта",
    "позиция закрыта", "в архиве",
]
CV = [
    "#резюме", "ищу работу", "ищу заказы",
    "меня зовут", "обо мне", "мои работы",
    "предоставляю услуги",
]
LEAD = [
    "расширяем", "привлека", "на время проекта",
    "ищем подрядчик", "база фрилансеров",
    "берём в работу", "берем в работу",
    "в качестве вендора", "набираем команду",
]

EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
TG = re.compile(r"(?:t\.me/|@)([A-Za-z0-9_]{4,32})")
MONEY = re.compile(
    r"(\d[\d\s]{2,})\s*(₽|руб\.?|rub|\$|usd|€)",
    re.I)
UNIT = re.compile(
    r"за\s+шот|за\s+смену|за\s+кадр|"
    r"в\s+месяц|/?мес|в\s+час|"
    r"per\s+shot|per\s+day|per\s+hour",
    re.I)

S = requests.Session()
S.headers.update({
    "User-Agent": "Mozilla/5.0 MMWatch/4",
})


def fetch(url, params=None):
    for i in range(3):
        try:
            r = S.get(url, params=params, timeout=25)
            if r.status_code == 200:
                return r
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(4 * (i + 1))
    return None


def db():
    c = sqlite3.connect(DB)
    c.execute(
        "CREATE TABLE IF NOT EXISTS posts("
        "uid TEXT PRIMARY KEY, source TEXT, "
        "url TEXT, text TEXT, published TEXT, "
        "found_at TEXT, score INT, bucket TEXT, "
        "tags TEXT, contacts TEXT, money TEXT, "
        "texthash TEXT, sources TEXT)")
    c.execute(
        "CREATE TABLE IF NOT EXISTS rates("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "uid TEXT, source TEXT, amount TEXT, "
        "unit TEXT, published TEXT, "
        "amount_num INT, currency TEXT, "
        "unit_norm TEXT)")
    c.commit()
    return c


def has(t, kw):
    if len(kw) <= 5:
        pat = (r"(?<![a-zа-я0-9])"
               + re.escape(kw)
               + r"(?![a-zа-я0-9])")
        return re.search(pat, t) is not None
    return kw in t


def texthash(text):
    t = text.lower().replace("ё", "е")
    for ch in CONFIG["channels"]:
        t = t.replace(ch.lower(), " ")
    t = re.sub(r"[^a-zа-я0-9]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return hashlib.sha1(t.encode()).hexdigest()


def unit_norm(s):
    s = s.lower()
    if "шот" in s or "shot" in s:
        return "shot"
    if "смен" in s or "day" in s:
        return "day"
    if "мес" in s or "month" in s:
        return "month"
    if "час" in s or "hour" in s:
        return "hour"
    if "кадр" in s:
        return "frame"
    if "ролик" in s:
        return "video"
    return ""


def money_list(raw):
    rx = re.compile(
        r"(?<!\d)(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)"
        r"\s*(₽|руб\.?|rub|\$|usd|€)", re.I)
    out = []
    seen = set()
    for m in rx.finditer(raw):
        num = re.sub(r"\s", "", m.group(1))
        if not num.isdigit():
            continue
        if len(num) > 1 and num[0] == "0":
            continue
        val = int(num)
        g = m.group(2).lower()
        if g in ("$", "usd"):
            cur = "USD"
        elif "€" in g:
            cur = "EUR"
        else:
            cur = "RUB"
        tail = raw[m.end():m.end() + 30]
        head = raw[max(0, m.start() - 20):m.start()]
        u = UNIT.search(tail) or UNIT.search(head)
        un = unit_norm(u.group(0) if u else "")
        if val < 100:
            continue
        if cur == "RUB" and un == "month" and val < 10000:
            continue
        if cur == "RUB" and un in ("shot", "video"):
            if val < 500:
                continue
        key = (num, cur, un)
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "raw": num + " " + m.group(2),
            "num": val,
            "cur": cur,
            "unit": un,
        })
    return out


def contacts_of(raw):
    emails = sorted(set(EMAIL.findall(raw)))
    clean = EMAIL.sub(" ", raw)
    bad = set(c.lower() for c in CONFIG["channels"])
    bad.update(["joinchat", "addstickers", "s"])
    hs = sorted(set(
        h for h in TG.findall(clean)
        if h.lower() not in bad))
    hs = ["@" + h for h in hs[:6]]
    return "; ".join(emails + hs)


def analyze(raw):
    t = raw.lower().replace("ё", "е")
    strong = [k for k in STRONG if has(t, k)]
    medium = [k for k in MEDIUM if has(t, k)]
    medium += [k for k in ["ai video", "ai-видео",
               "генерац", "нейросет"] if has(t, k)]
    neg = [k for k in NEGATIVE if has(t, k)]
    remote = [k for k in REMOTE if has(t, k)]
    ct = contacts_of(raw)
    ml = money_list(raw)
    job = any(has(t, k) for k in JOB) or has(t, "ищет")
    news = any(has(t, k) for k in NEWS)
    closed = any(has(t, k) for k in CLOSED)
    lead = any(has(t, k) for k in LEAD)
    vend = any(has(t, k) for k in
               ["мы из индии", "outsourc",
                "аутсорс", "per shot"])
    cv = any(has(t, k) for k in CV)
    rel = (bool(strong) or len(medium) >= 2
           or any(has(t, k) for k in
                  ["матчмув", "matchmove", "трек",
                   "вендор", "пул"]))
    if closed:
        bucket = "closed"
    elif vend and not job:
        bucket = "vendor_ad"
    elif lead and rel:
        bucket = "lead"
    elif cv and not job:
        bucket = "cv"
    elif job and strong:
        bucket = "job"
    elif job and (len(medium) >= 2 or rel):
        bucket = "adjacent"
    elif news or len(strong) >= 2:
        bucket = "news"
    else:
        bucket = "noise"
    score = (min(len(strong), 4) * 4
             + min(len(medium), 4)
             - min(len(neg), 3) * 3)
    if remote:
        score += 3
    if ct:
        score += 2
    if ml:
        score += 2
    if bucket == "news":
        score -= 8
    if bucket == "closed":
        score -= 10
    if bucket in ("cv", "vendor_ad"):
        score -= 6
    if bucket == "noise":
        score -= 4
    if bucket in ("noise", "adjacent") and score < 3:
        bucket = "noise"
    tags = ",".join(strong[:6])
    if remote:
        tags += ",remote"
    mstr = "; ".join(
        m["raw"] + (" / " + m["unit"] if m["unit"] else "")
        for m in ml)
    return {
        "score": score, "bucket": bucket,
        "tags": tags, "contacts": ct,
        "money_list": ml, "money": mstr,
    }


def age_days(pub):
    if not pub:
        return 0
    try:
        d = datetime.fromisoformat(
            pub.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - d
        return max(0, delta.days)
    except Exception:
        return 0


def store(c, uid, source, url, text, pub):
    th = texthash(text)
    row = c.execute(
        "SELECT uid, sources FROM posts "
        "WHERE texthash=?", (th,)).fetchone()
    if row:
        srcs = set(
            s for s in (row[1] or "").split(";") if s)
        srcs.add(source)
        c.execute(
            "UPDATE posts SET sources=? WHERE uid=?",
            (";".join(sorted(srcs)), row[0]))
        c.commit()
        return None
    a = analyze(text)
    now = datetime.now(timezone.utc).isoformat()
    c.execute(
        "INSERT OR IGNORE INTO posts VALUES("
        "?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (uid, source, url, text, pub, now,
         a["score"], a["bucket"], a["tags"],
         a["contacts"], a["money"], th, source))
    for m in a["money_list"]:
        c.execute(
            "INSERT INTO rates(uid,source,amount,"
            "unit,published,amount_num,currency,"
            "unit_norm) VALUES(?,?,?,?,?,?,?,?)",
            (uid, source, m["raw"], m["unit"],
             pub, m["num"], m["cur"], m["unit"]))
    c.commit()
    return {
        "uid": uid, "sources": source, "url": url,
        "text": text, "published": pub,
        "age": age_days(pub), "score": a["score"],
        "bucket": a["bucket"],
        "contacts": a["contacts"],
        "money": a["money"],
    }


def parse_tg(c, pages):
    new = []
    for ch in CONFIG["channels"]:
        before = None
        for p in range(pages):
            params = {"before": before} if before else None
            r = fetch("https://t.me/s/" + ch, params)
            if not r:
                print("[!] " + ch + " not fetched")
                break
            soup = BeautifulSoup(r.text, PARSER)
            sel = "div.tgme_widget_message[data-post]"
            msgs = soup.select(sel)
            if not msgs:
                print("[!] " + ch + " 0 posts")
                break
            ids = []
            cnt = 0
            for m in msgs:
                pid = m.get("data-post", "")
                try:
                    ids.append(int(pid.split("/")[-1]))
                except ValueError:
                    continue
                el = m.select_one(
                    ".tgme_widget_message_text")
                text = (el.get_text("\n", strip=True)
                        if el else "")
                if len(text) < 30:
                    continue
                a = m.select_one(
                    "a.tgme_widget_message_date")
                url = (a.get("href") if a
                       else "https://t.me/" + pid)
                tm = m.select_one("time[datetime]")
                pub = tm["datetime"] if tm else ""
                item = store(
                    c, pid, "tg:" + ch, url, text, pub)
                if item:
                    cnt += 1
                    new.append(item)
            print("    " + ch + " p" + str(p + 1)
                  + " posts " + str(len(msgs))
                  + " new " + str(cnt))
            if not ids:
                break
            before = min(ids)
            time.sleep(random.uniform(1.6, 3.2))
    return new


def reindex(c):
    rows = c.execute(
        "SELECT uid,source,text,published "
        "FROM posts").fetchall()
    seen = {}
    for uid, source, text, pub in rows:
        a = analyze(text)
        th = texthash(text)
        if th in seen:
            keep = seen[th]
            old = c.execute(
                "SELECT sources FROM posts WHERE uid=?",
                (keep,)).fetchone()[0] or ""
            srcs = set(s for s in old.split(";") if s)
            srcs.add(source)
            c.execute(
                "UPDATE posts SET sources=? WHERE uid=?",
                (";".join(sorted(srcs)), keep))
            c.execute(
                "DELETE FROM posts WHERE uid=?", (uid,))
            continue
        seen[th] = uid
        c.execute(
            "UPDATE posts SET score=?,bucket=?,"
            "tags=?,contacts=?,money=?,texthash=?,"
            "sources=COALESCE(sources,source) "
            "WHERE uid=?",
            (a["score"], a["bucket"], a["tags"],
             a["contacts"], a["money"], th, uid))
    c.execute("DELETE FROM rates")
    rows2 = c.execute(
        "SELECT uid,source,published,text "
        "FROM posts").fetchall()
    for uid, source, pub, text in rows2:
        for m in money_list(text):
            c.execute(
                "INSERT INTO rates(uid,source,amount,"
                "unit,published,amount_num,currency,"
                "unit_norm) VALUES(?,?,?,?,?,?,?,?)",
                (uid, source, m["raw"], m["unit"],
                 pub, m["num"], m["cur"], m["unit"]))
    c.commit()
    left = c.execute(
        "SELECT COUNT(*) FROM posts").fetchone()[0]
    print("Reindexed:", len(rows), "-> left:", left)
    q = ("SELECT bucket,COUNT(*) FROM posts "
         "GROUP BY bucket ORDER BY 2 DESC")
    for b, n in c.execute(q):
        print("  ", b, n)


def rates(c):
    usd = float(CONFIG.get("usd_rub", 83.5))
    print("=== Rates from ads ===")
    q = ("SELECT currency,unit_norm,COUNT(*) AS n "
         "FROM rates WHERE COALESCE(unit_norm,'')<>'' "
         "GROUP BY currency,unit_norm "
         "HAVING COUNT(*)>=2 ORDER BY n DESC")
    rows = c.execute(q).fetchall()
    if not rows:
        print("Not enough data yet.")
    for cur, un, n in rows:
        vals = sorted(r[0] for r in c.execute(
            "SELECT amount_num FROM rates "
            "WHERE currency=? AND unit_norm=? "
            "AND amount_num>0", (cur, un)))
        if not vals:
            continue
        med = int(statistics.median(vals))
        line = (cur + " / " + un + " n=" + str(n)
                + " min=" + str(min(vals))
                + " med=" + str(med)
                + " max=" + str(max(vals)))
        if cur == "USD":
            line += " (~" + str(int(med * usd)) + " RUB)"
        print(line)
    print("--- last 15 ---")
    q2 = ("SELECT source,amount,unit_norm,published "
          "FROM rates WHERE COALESCE(unit_norm,'')<>'' "
          "ORDER BY published DESC LIMIT 15")
    for s, a, u, p in c.execute(q2):
        print(" ", (p or "?")[:10], s[:24], a, "/", u)


def list_items(c, bucket):
    q = ("SELECT score,COALESCE(sources,source),"
         "published,contacts,money,url,text "
         "FROM posts WHERE bucket=? "
         "ORDER BY published DESC LIMIT 50")
    rows = c.execute(q, (bucket,)).fetchall()
    if not rows:
        print("No records:", bucket)
        return
    print("=== " + bucket.upper()
          + " (" + str(len(rows)) + ") ===")
    for sc, srcs, pub, ct, mn, url, text in rows:
        print("")
        print("[" + str(sc) + "]",
              (pub or "?")[:10], srcs)
        if ct:
            print("contacts:", ct)
        if mn:
            print("money:", mn)
        print(url)
        print(re.sub(r"\s+", " ", text)[:400])


def probe():
    keys = ["matchmove", "матчмув", "3dequalizer",
            "pftrack", "syntheyes", "трекинг камер",
            "rotomation", "ротоанимац", "object track"]
    print("Channel probe (0 posts = missing/private):")
    for ch in CONFIG.get("probe_channels", []):
        r = fetch("https://t.me/s/" + ch)
        if not r:
            print("  ", ch, "unavailable")
            continue
        msgs = BeautifulSoup(r.text, PARSER).select(
            "div.tgme_widget_message[data-post]")
        txt = " ".join(
            m.get_text(" ", strip=True) for m in msgs)
        hits = sum(txt.lower().count(k) for k in keys)
        print("  ", ch, "posts", len(msgs),
              "mm-hits", hits)
        time.sleep(random.uniform(1.2, 2.4))


def send_tg(text):
    tok = CONFIG["bot_token"]
    chat = CONFIG["chat_id"]
    if not (tok and chat):
        return None
    url = ("https://api.telegram.org/bot"
           + tok + "/sendMessage")
    return S.post(url, json={
        "chat_id": chat, "text": text,
        "disable_web_page_preview": True,
    }, timeout=30)


def notify(items, fresh, min_score):
    jobs = [i for i in items
            if i["bucket"] == "job"
            and i["age"] <= fresh
            and i["score"] >= min_score]
    leads = [i for i in items
             if i["bucket"] == "lead"]
    adj = [i for i in items
           if i["bucket"] == "adjacent"
           and i["age"] <= fresh
           and i["score"] >= min_score]
    jobs.sort(key=lambda x: -x["score"])
    adj.sort(key=lambda x: -x["score"])
    blocks = []

    def add(title, arr):
        if not arr:
            return
        blocks.append(title + " ("
                      + str(len(arr)) + ")")
        for i in arr:
            body = i["text"][:380]
            head = ("score " + str(i["score"])
                    + " | " + i["sources"] + " | "
                    + (i["published"] or "?")[:10])
            b = head + "\n" + body + "\n"
            if i["contacts"]:
                b += "Contacts: " + i["contacts"] + "\n"
            if i["money"]:
                b += "Money: " + i["money"] + "\n"
            b += i["url"]
            blocks.append(b)

    add("MATCHMOVE jobs", jobs)
    add("VENDORS / pools", leads)
    add("ADJACENT", adj)
    if not blocks:
        print("Nothing new.")
        return
    txt = "\n\n".join(blocks)
    open(os.path.join(HERE, "digest.md"), "w",
         encoding="utf-8").write(txt)
    if CONFIG["bot_token"] and CONFIG["chat_id"]:
        chunks = []
        cur = ""
        for b in blocks:
            if len(cur) + len(b) > 3500:
                chunks.append(cur)
                cur = ""
            cur += b + "\n\n"
        if cur:
            chunks.append(cur)
        for ch in chunks:
            rr = send_tg(ch)
            print("telegram:",
                  rr.status_code if rr else "no cfg")
            time.sleep(1)
    print("Done: job=" + str(len(jobs))
          + " lead=" + str(len(leads))
          + " adjacent=" + str(len(adj)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int,
                    default=CONFIG["tg_pages"])
    ap.add_argument("--fresh", type=int,
                    default=CONFIG["fresh_days"])
    ap.add_argument("--min-score", type=int,
                    default=CONFIG["min_score"])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--reindex", action="store_true")
    ap.add_argument("--rates", action="store_true")
    ap.add_argument("--leads", action="store_true")
    ap.add_argument("--list", default="")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--test-notify",
                    action="store_true")
    ap.add_argument("--loop", type=float, default=0)
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    bot = "yes" if CONFIG["bot_token"] else "no"
    print("MM Watch v4 | bot:", bot,
          "| min_score", CONFIG["min_score"])
    c = db()
    if a.selftest:
        r = fetch("https://t.me/s/cgfreelance")
        if not r:
            print("FAIL: t.me unavailable")
            return
        sel = "div.tgme_widget_message[data-post]"
        msgs = BeautifulSoup(r.text, PARSER).select(sel)
        print("OK: posts", len(msgs))
        return
    if a.test_notify:
        rr = send_tg("MM Watch test OK.")
        print(rr.status_code if rr else "no config")
        return
    if a.probe:
        probe()
        return
    if a.reindex:
        reindex(c)
        return
    if a.rates:
        rates(c)
        return
    if a.leads:
        list_items(c, "lead")
        return
    if a.list:
        list_items(c, a.list)
        return
    while True:
        print(datetime.now().strftime("%H:%M"),
              "scanning...")
        items = parse_tg(c, a.pages)
        notify(items, a.fresh, a.min_score)
        if not a.loop:
            break
        time.sleep(a.loop * 3600)


if __name__ == "__main__":
    main()
