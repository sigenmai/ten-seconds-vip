"""サーバーの形を作る。何回動かしても、同じ形になる"""
import base64, hashlib, os

import texts as T
from api import Refused
from bot import CAT, EMBED, FILES, GOLD, MANAGE_GUILD, REACT, READ, SEND, VIEW, embed, over, path, save

STAFF = {   # 持ち主だけのチャンネル
    "list": "📋｜会員の一覧", "log": "📜｜記録と質問", "news": "📢｜お知らせを書く", "update": "🔧｜アップデートを書く", "guide": "📘｜動かし方"}
FIRST = {"list": "一般", "update": "クリップとハイライト", "news": "vip-登録", "guide": "vip-手書き"}   # はじめからあった物を、作りかえて使う
AWAY = {("ロビー", 2), ("ゲーム", 2), ("お知らせ-news-公告", 15)}   # 使わない物。中身がないときだけ消す


def b64(p):
    return "data:image/png;base64," + base64.b64encode(open(path(p), "rb").read()).decode()


def show(b, do, ch, want, pic=None, buttons=()):
    """ボットの出した案内文を、いまの文にそろえる"""
    old = [m for m in b.d.messages(ch) if m["author"]["id"] == b.c["app"] and m.get("type", 0) == 0]
    have = [(e.get("title"), e.get("description")) for m in reversed(old) for e in m.get("embeds", []) if e.get("title")]
    btn = [x["custom_id"] for m in old for row in m.get("components") or [] for x in row["components"]]
    if have == [(e["title"], e["description"]) for e in want] and btn == [i for i, _ in buttons] and (not pic or any(a["filename"] == pic[0] for m in old for a in m.get("attachments", []))):
        return
    for m in old:
        do("前の案内文を片づける", "DELETE", f"/channels/{ch}/messages/{m['id']}")
    if pic:
        b.d.say(ch, [], files=[pic])
    b.d.say(ch, want, buttons=buttons)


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
    v["owner"], v["bot_role"], v["vip_roles"] = b.owner, b.botrole, {i: x[1] for i, x in b.tier.items()}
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

    # 配った招待リンクが、君だけに見える「動かし方」から作られていると、入った人が空のページに出てしまう。リンクの出る所は変えられないので、2つのチャンネルの役目を入れかえる
    code = v.get("invite") or c.get("invite")
    j = do("招待リンクの確認", "GET", f"/invites/{code}?with_expiration=true") if code else None
    room = ((j or {}).get("channel") or {}).get("id")
    if room and room == v.get("guide") and by(v.get("start")):
        old = {x: d.messages(x) for x in (room, v["start"])}
        if all(m["author"]["id"] == c["app"] for m in old[room]):   # 人の書いた文があるときは、見えるようにしてはいけない
            for x in old:
                for m in old[x]:
                    if m["author"]["id"] == c["app"]:
                        do("前の案内文を片づける", "DELETE", f"/channels/{x}/messages/{m['id']}")
            v["start"], v["guide"] = room, v["start"]
            print("「はじめに」と「動かし方」のチャンネルを入れかえた")
        else:
            print("「動かし方」に人の書いた文があるので、入れかえない", [(m.get("type", 0), "持ち主" if m["author"]["id"] == b.owner else "ほかの人") for m in old[room] if m["author"]["id"] != c["app"]])

    # はじめに
    body = {"name": "📖｜はじめに-start-开始", "topic": T.TOPIC["start"], "parent_id": v["cat_main"], "permission_overwrites": [over(g, VIEW | READ, SEND | REACT | EMBED | FILES), over(v["has_room"], deny=VIEW), b.mine()]}
    x = by(v.get("start"))
    x = d("PATCH", f"/channels/{x['id']}", body) if x else d("POST", f"/guilds/{g}/channels", {**body, "type": 0})
    v["start"] = x["id"]

    # 持ち主だけのチャンネル
    v["guide"] = v.pop("hand", None) or v.get("guide")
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
    if c.get("endpoint"):   # ボタンが押されたときに、Discordが呼ぶ窓口
        do("ボタンの窓口", "PATCH", "/applications/@me", {"interactions_endpoint_url": c["endpoint"]})

    # 持ち主のための説明
    show(b, do, v["guide"], [embed(t, x.replace("{news}", v["news"]).replace("{update}", v["update"]).replace("{log}", v["log"]).replace("{list}", v["list"]), GOLD) for t, x in T.GUIDE])

    # 招待リンク。ワールドの案内板に書いてあるので、いつまでも使えて、「はじめに」に出ないと困る
    m = next((x for x in (do("招待リンクの回数", "GET", f"/channels/{room}/invites") or []) if x["code"] == code), None) if room else None   # 使える回数は、チャンネルの一覧にだけ出る
    good = bool(j) and j.get("guild", {}).get("id") == g and not j.get("expires_at") and room == v["start"] and not (m and (m.get("max_uses") or m.get("max_age") or m.get("temporary")))
    print("招待リンク", code, "そのまま使える" if good else "作り直す（期限か回数の決まりがある、「はじめに」に出ない、または使えない）", "回数は", "見えない" if not m else m.get("max_uses") or "無制限")
    if not good:
        n = do("いつまでも使える招待リンクを作る", "POST", f"/channels/{v['start']}/invites", {"max_age": 0, "max_uses": 0, "temporary": False, "unique": False})
        if n:
            v["invite"] = n["code"]
            print("新しい招待リンク", n["code"])

    # 案内文。変わったときだけ、出し直す
    raw = open(path("art/start.png"), "rb").read()
    pic = f"start-{hashlib.md5(raw).hexdigest()[:8]}.png"
    show(b, do, v["start"], [embed(t, x, GOLD) for t, x in T.start(c)], (pic, raw), T.BUTTONS)
    save("server.json", v)
    now = {x["id"]: x for x in d("GET", f"/guilds/{g}/channels")}
    for k in ("start", "guide"):
        print(now[v[k]]["name"], "文", len(d.messages(v[k])), "だれでも見える" if any(o["id"] == g and int(o["allow"]) & VIEW for o in now[v[k]]["permission_overwrites"]) else "君だけに見える")
    print("サーバーの形を作った。うまくいかなかった事", len(bad))
    for x in bad:
        print("  ", x[:300])
