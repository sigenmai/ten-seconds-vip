"""サーバーの形を作る。何回動かしても、同じ形になる"""
import base64, hashlib, os

import texts as T
from api import Refused
from bot import BOT, CAT, EMBED, FILES, GOLD, MANAGE_GUILD, REACT, READ, SEND, VIEW, embed, over, path, save

STAFF = {   # 持ち主だけのチャンネル
    "list": "📋｜会員の一覧", "log": "📜｜記録と質問", "news": "📢｜お知らせを書く", "update": "🔧｜アップデートを書く", "hand": "✍｜手書きで追加"}
FIRST = {"list": "一般", "update": "クリップとハイライト", "news": "vip-登録", "hand": "vip-手書き"}   # はじめからあった物を、作りかえて使う
AWAY = {("ロビー", 2), ("ゲーム", 2), ("お知らせ-news-公告", 15)}   # 使わない物。中身がないときだけ消す


def b64(p):
    return "data:image/png;base64," + base64.b64encode(open(path(p), "rb").read()).decode()


def setup(b):
    b.look()
    d, g, c, v, bad = b.d, b.g, b.c, b.v, []

    def do(what, *a):
        try:
            return d(*a)
        except Refused as e:
            bad.append(f"{what}：{e}")

    by = lambda i: next((x for x in b.ch if x["id"] == i), None) if i else None
    named = lambda n, *t: next((x for x in b.ch if x["name"] == n and x["type"] in t), None)

    # ロール
    r = next((x for x in b.rolelist if x["id"] == v.get("has_room") or x["name"] == "部屋あり"), None) or d("POST", f"/guilds/{g}/roles", {"name": "部屋あり", "permissions": "0", "hoist": False, "mentionable": False})
    v["has_room"] = r["id"]
    for x in b.rolelist:   # みんなの権限は、全部なし。見えるのは、チャンネルごとに許した物だけ
        if (x["id"] == g or x["name"] in c["roles"]) and x["permissions"] != "0":
            do(f"ロール「{x['name']}」の権限をなしにする（いまの位置 {x['position']}）", "PATCH", f"/guilds/{g}/roles/{x['id']}", {"permissions": "0"})

    # 入れ物（カテゴリー）
    def cat(k, name, old, ow):
        x = by(v.get(k)) or named(name, 4) or next((x for x in b.ch if x["type"] == 4 and x["name"] in old), None)
        body = {"name": name, "permission_overwrites": ow}
        x = d("PATCH", f"/channels/{x['id']}", body) if x else d("POST", f"/guilds/{g}/channels", {**body, "type": 4})
        v[k] = x["id"]
        return x["id"]
    hide = [over(g, deny=VIEW), b.mine()]
    cat("cat_main", c["world_name"], ["テキストチャンネル", "Text Channels"], [over(g, VIEW | READ, SEND | REACT | EMBED | FILES), over(v["has_room"], deny=VIEW), b.mine()])
    b.ch = d("GET", f"/guilds/{g}/channels")
    rooms = next((x for x in b.ch if x["type"] == 4 and x["name"].upper().startswith(CAT)), None) or d("POST", f"/guilds/{g}/channels", {"name": CAT, "type": 4, "permission_overwrites": hide})
    cat("cat_staff", "運営（君だけに見える）", ["ボイスチャンネル", "Voice Channels"], hide)

    # はじめに
    body = {"name": "📖｜はじめに-start-开始", "topic": T.TOPIC["start"], "parent_id": v["cat_main"], "permission_overwrites": [over(g, VIEW | READ, SEND | REACT | EMBED | FILES), over(v["has_room"], deny=VIEW), b.mine()]}
    x = by(v.get("start"))
    x = d("PATCH", f"/channels/{x['id']}", body) if x else d("POST", f"/guilds/{g}/channels", {**body, "type": 0})
    v["start"] = x["id"]

    # 持ち主だけのチャンネル
    for k, name in STAFF.items():
        x = by(v.get(k)) or named(name, 0) or (named(FIRST[k], 0) if k in FIRST else None)
        body = {"name": name, "topic": T.TOPIC[k], "parent_id": v["cat_staff"], "permission_overwrites": hide}
        x = d("PATCH", f"/channels/{x['id']}", body) if x else d("POST", f"/guilds/{g}/channels", {**body, "type": 0})
        v[k] = x["id"]
    save("server.json", v)

    # 使わない物を消す
    for x in b.ch:
        if (x["name"], x["type"]) in AWAY and not x.get("last_message_id"):
            do(f"使わないチャンネル「{x['name']}」を消す", "DELETE", f"/channels/{x['id']}")

    # ならび順
    do("ならび順", "PATCH", f"/guilds/{g}/channels", [{"id": i, "position": n} for n, i in enumerate([v["cat_main"], rooms["id"], v["cat_staff"], v["start"]] + [v[k] for k in STAFF])])

    # サーバーとボットの名前と絵
    me = next((x for x in b.rolelist if x["id"] == b.botrole), None)
    if me and int(me["permissions"]) & MANAGE_GUILD:
        do("サーバーの名前とアイコン", "PATCH", f"/guilds/{g}", {"name": c["server_name"], "icon": b64("art/icon.png"), "verification_level": 2, "default_message_notifications": 0,
            "explicit_content_filter": 2, "system_channel_id": None, "afk_channel_id": None})
    do("ボットの絵", "PATCH", "/users/@me", {"avatar": b64("art/bot.png")})
    do("ボットの説明", "PATCH", "/applications/@me", {"description": T.ABOUT})

    # 案内文。変わったときだけ、出し直す
    raw = open(path("art/start.png"), "rb").read()
    pic = f"start-{hashlib.md5(raw).hexdigest()[:8]}.png"
    want = [embed(t, x, GOLD) for _, t, x in T.start(c)]
    old = [m for m in d.messages(v["start"]) if m["author"]["id"] == c["app"]]
    have = [(e.get("title"), e.get("description")) for m in reversed(old) for e in m.get("embeds", []) if e.get("title")]
    if have != [(e["title"], e["description"]) for e in want] or not any(a["filename"] == pic for m in old for a in m.get("attachments", [])):
        for m in old:
            do("前の案内文を片づける", "DELETE", f"/channels/{v['start']}/messages/{m['id']}")
        d.say(v["start"], [], files=[(pic, raw)])
        d.say(v["start"], want)
    save("server.json", v)
    print("サーバーの形を作った。うまくいかなかった事", len(bad))
    for x in bad:
        print("  ", x[:300])
