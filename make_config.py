#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "config.json")

old = {}
if os.path.exists(PATH):
    try:
        f = open(PATH, encoding="utf-8-sig")
        old = json.load(f)
        f.close()
        print("old config read ok")
    except Exception as e:
        print("old config broken:", e)


def ask(label, key, secret=False):
    cur = old.get(key, "")
    if cur and secret:
        hint = "  [now: set, Enter = keep]"
    elif cur:
        hint = "  [now: " + str(cur) + ", Enter = keep]"
    else:
        hint = ""
    v = input(label + hint + " > ").strip()
    if v:
        return v
    return cur


print("Enter values. Empty input keeps current.")
token = ask("bot_token", "bot_token", True)
chat = ask("chat_id", "chat_id")
api_id = ask("api_id", "api_id")
api_hash = ask("api_hash", "api_hash", True)

cfg = {
    "bot_token": token,
    "chat_id": chat,
    "min_score": old.get("min_score", 4),
    "fresh_days": old.get("fresh_days", 21),
    "tg_pages": old.get("tg_pages", 3),
    "usd_rub": old.get("usd_rub", 83.5),
}
if api_id:
    cfg["api_id"] = int(api_id)
if api_hash:
    cfg["api_hash"] = api_hash

f = open(PATH, "w", encoding="utf-8")
json.dump(cfg, f, indent=2, ensure_ascii=False)
f.close()
print("written:", PATH)
f = open(PATH, encoding="utf-8-sig")
print("check:", sorted(json.load(f).keys()))
f.close()
