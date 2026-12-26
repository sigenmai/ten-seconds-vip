#!/usr/bin/env python3
"""TEN SECONDS のVIP受付ボット。GitHub Actions が、およそ10分ごとに動かす。

  python3 bot.py run     1. VIPのロールが付いた人に、その人だけの部屋を作る
                         2. 部屋に書かれた VRChat の名前を読んで、✅ を付けて返事をする
                         3. 持ち主が ✅ を付けた「お知らせ」「アップデート」を、全員の部屋に届ける
                         4. 持ち主だけのチャンネルに、会員の一覧を書き直す
                         5. ワールドが読む名簿 docs/v1.txt を作る。名前は読めない形（SHA-256）にする
  python3 bot.py setup   サーバーの形（名前、アイコン、チャンネル、案内文）を作る。何回動かしても同じ形になる

この置き場はだれでも見られるので、記録（ログ）には、人の名前も人数も出さない。
"""
import datetime, hashlib, json, os, sys, time

import names as N
import texts as T
from api import Discord, Refused

ROOT = os.path.dirname(os.path.abspath(__file__))
VIEW, SEND, EMBED, FILES, READ, REACT = 1 << 10, 1 << 11, 1 << 14, 1 << 15, 1 << 16, 1 << 6
MANAGE_CH, MANAGE_ROLES, MANAGE_GUILD = 1 << 4, 1 << 28, 1 << 5
BOT = VIEW | SEND | EMBED | FILES | READ | REACT
MEMBER = VIEW | SEND | EMBED | FILES | READ
GOLD, RED, TEAL, GREY = 0xD9A441, 0xC8321E, 0x2FA37C, 0x6B6B6B
OK_, NO_, EYE, SENT, HALF = "✅", "❓", "👀", "📨", "⏳"
MARK, CAT = "VRChat: ", "VIP ROOMS"
SEP = " ・ "


def path(*p):
    return os.path.join(ROOT, *p)


def load(p, d=None):
    return json.load(open(path(p), encoding="utf8")) if os.path.exists(path(p)) else d


def save(p, d):
    open(path(p), "w", encoding="utf8", newline="\n").write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def embed(title, text, color, **k):
    return {"title": title[:256], "description": text[:4096], "color": color, **k}


def over(i, allow=0, deny=0, member=False):
    return {"id": str(i), "type": 1 if member else 0, "allow": str(allow), "deny": str(deny)}


def topic(name, show, state):
    return MARK + (name or T.ROOM_TOPIC[1]) + SEP + ("👑 ON" if show else "👑 OFF") + SEP + state


def untopic(s):
    """部屋の説明の所に、登録した名前と状態を入れてある。(名前, 板に出すか, 状態)"""
    p = (s or "")[len(MARK):].rsplit(SEP, 2)
    return ("" if len(p) < 3 or p[0] == T.ROOM_TOPIC[1] else p[0], len(p) == 3 and p[1] == "👑 ON", p[2] if len(p) == 3 else "")


def short(user):
    return "".join(c for c in user["username"].lower() if c.isalnum() or c in "_-")[:60] or "member"


def called(m):
    return m.get("nick") or m["user"].get("global_name") or m["user"]["username"]


class Bot:
    def __init__(s, cfg, srv, d, secret):
        s.c, s.v, s.d, s.secret, s.g = cfg, srv, d, secret, cfg["guild"]
        s.log, s.err = [], []
        s.now = int(time.time())
        s.day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    # ---- いまのサーバーを読む ----
    def look(s):
        s.guild = s.d("GET", f"/guilds/{s.g}")
        s.owner = s.guild["owner_id"]
        roles = s.d("GET", f"/guilds/{s.g}/roles")
        s.tier = {r["id"]: (s.c["roles"][r["name"]], r["name"]) for r in roles if r["name"] in s.c["roles"]}
        s.botrole = next((r["id"] for r in roles if (r.get("tags") or {}).get("bot_id") == s.c["app"]), None)
        s.rolelist = roles
        s.ch = s.d("GET", f"/guilds/{s.g}/channels")

    def people(s):
        s.mem = {m["user"]["id"]: m for m in s.d.members(s.g)}
        s.vip = {}   # 人 → (段階, 入った所)
        for i, m in s.mem.items():
            t = [s.tier[r] for r in m["roles"] if r in s.tier]
            if t and not m["user"].get("bot"):
                s.vip[i] = (max(x[0] for x in t), "・".join(sorted({s.c["source"].get(x[1], x[1]) for x in t})))
        s.room = {}   # 人 → 部屋
        for c in s.ch:
            if c["type"] == 0 and (c.get("topic") or "").startswith(MARK):
                for o in c.get("permission_overwrites", []):
                    if o["type"] == 1 and o["id"] != s.c["app"]:
                        s.room[o["id"]] = c

    def mine(s, extra=0):
        return over(s.botrole, BOT | extra) if s.botrole else over(s.c["app"], BOT | extra, member=True)

    # ---- 部屋 ----
    def category(s):
        n = {}
        for c in s.ch:
            n[c.get("parent_id")] = n.get(c.get("parent_id"), 0) + 1
        for c in s.ch:
            if c["type"] == 4 and c["name"].upper().startswith(CAT) and n.get(c["id"], 0) < 50:
                return c["id"]
        k = len([c for c in s.ch if c["type"] == 4 and c["name"].upper().startswith(CAT)])
        c = s.d("POST", f"/guilds/{s.g}/channels", {"name": CAT + (f" {k + 1}" if k else ""), "type": 4, "permission_overwrites": [over(s.g, deny=VIEW), s.mine()]})
        s.ch.append(c)
        return c["id"]

    def make(s, i):
        m = s.mem[i]
        if len(s.ch) >= 490:
            s.err.append("チャンネルの数が上限（500）に近いので、新しい部屋を作れない")
            return
        c = s.d("POST", f"/guilds/{s.g}/channels", {"name": "🔑｜" + short(m["user"]), "type": 0, "parent_id": s.category(), "topic": topic("", False, "VIP ON"),
                "permission_overwrites": [over(s.g, deny=VIEW), over(i, MEMBER, member=True), s.mine()]})
        s.ch.append(c)
        s.room[i] = c
        s.d.say(c["id"], [embed(t, b, GOLD) for _, t, b in T.room(s.c)], f"<@{i}>", ping=[i])
        for kind in ("news", "update"):   # 新しく入った人にも、いちばん新しいお知らせを見せる
            old = [x for x in s.posts(kind) if s.has(x, SENT)]
            if old and s.now - s.when(old[0]["id"]) < 86400 * 60:
                s.copy(kind, old[0], [c["id"]])
        s.log.append(f"＋ **{called(m)}** がVIPになった（{s.vip[i][1]}）。部屋を作った <#{c['id']}>")

    def set(s, i, **k):
        """部屋の説明の所を書き直す。10分に2回までの決まりがあるので、変わったときだけ"""
        c = s.room[i]
        n, show, st = untopic(c["topic"])
        t = topic(k.get("name", n), k.get("show", show), k.get("state", st))
        if t != c["topic"]:
            s.d("PATCH", f"/channels/{c['id']}", {"topic": t})
            c["topic"] = t

    def keep(s):
        """部屋を作る、ロールを付ける、期限が切れた人と戻ってきた人に知らせる"""
        for i in sorted(s.vip, key=int):
            try:
                if i not in s.room:
                    s.make(i)
                elif untopic(s.room[i]["topic"])[2] != "VIP ON":
                    s.set(i, state="VIP ON")
                    s.d.say(s.room[i]["id"], [embed(*T.BACK, GOLD)])
                    s.log.append(f"＋ **{called(s.mem[i])}** がVIPに戻った（{s.vip[i][1]}）")
                if i in s.room and s.v.get("has_room") and s.v["has_room"] not in s.mem[i]["roles"]:
                    s.d("PUT", f"/guilds/{s.g}/members/{i}/roles/{s.v['has_room']}")
            except Refused as e:
                s.err.append(f"部屋の用意：{e}")
        for i, c in s.room.items():
            if i not in s.vip and untopic(c["topic"])[2] == "VIP ON":
                try:
                    s.set(i, state="VIP OFF " + s.day)
                    s.d.say(c["id"], [embed(*T.ENDED, GREY)])
                    s.log.append(f"− **{called(s.mem[i]) if i in s.mem else c['name']}** のVIPが終わった")
                except Refused as e:
                    s.err.append(f"期限の知らせ：{e}")

    # ---- 部屋の書きこみを読む ----
    def has(s, m, e, mine=True):
        return any(r["emoji"].get("name") == e and (r.get("me") or not mine) for r in m.get("reactions", []))

    def when(s, i):
        return (int(i) >> 22) / 1000 + 1420070400

    def hear(s):
        top = max([s.seen] + [int(c.get("last_message_id") or 0) for c in s.room.values()])
        for i, c in list(s.room.items()):
            last = int(c.get("last_message_id") or 0)
            if last <= s.seen:
                continue
            try:
                for m in reversed(s.d.messages(c["id"], after=s.seen)):
                    if m["author"]["id"] == i and m.get("type", 0) in (0, 19) and not any(s.has(m, e) for e in (OK_, NO_, EYE)):
                        s.answer(i, c, m)
            except Refused as e:   # 読めなかった物は、次の回にもう一度読む。印が付いた物は、二度は読まない
                s.err.append(f"部屋の書きこみ：{e}")
                top = -1
        if top > 0:
            s.seen = top

    def answer(s, i, c, m):
        name, show, st = untopic(c["topic"])
        a = N.read(m["content"])
        who = called(s.mem[i]) if i in s.mem else c["name"]
        if a[0] == "name" and a[1] and (a[3] or not name):
            s.set(i, name=a[1], show=show or a[2])
            s.d.react(c["id"], m["id"], OK_)
            s.d.say(c["id"], [embed(*T.done(a[1]), GOLD)], reply=m["id"])
            s.log.append(f"✏ **{who}** の名前：{a[1]}" + (f"（前は {name}）" if name else ""))
        elif a[0] in ("show", "hide"):
            if name:
                s.set(i, show=a[0] == "show")
            s.d.react(c["id"], m["id"], OK_ if name else NO_)
            s.d.say(c["id"], [embed(*((T.SHOWN if a[0] == "show" else T.HIDDEN) if name else T.FIRST), GOLD if name else RED)], reply=m["id"])
        elif a[0] == "name" and not a[1] or not name:
            s.d.react(c["id"], m["id"], NO_)
            s.d.say(c["id"], [embed(*T.BAD, RED)], reply=m["id"])
            s.ask(who, c, m)
        else:   # 名前を登録したあとの、ふつうの書きこみ。持ち主に知らせる
            s.d.react(c["id"], m["id"], EYE)
            s.ask(who, c, m)

    def ask(s, who, c, m):
        s.log.append(f"💬 **{who}** が部屋に書きこんだ → <#{c['id']}>")

    # ---- お知らせを届ける ----
    def posts(s, kind):
        if kind not in s.post:
            s.post[kind] = s.d("GET", f"/channels/{s.v[kind]}/messages?limit=40") if s.v.get(kind) else []
        return s.post[kind]

    def parts(s, kind, m):
        """書きこみを、題名と本文と画像に分ける"""
        l = (m["content"] or "").strip().split("\n")
        title = l[0].strip("#* ").strip()
        body = "\n".join(l[1:]).strip()
        if len(title) > 250:
            title, body = title[:250] + "…", m["content"]
        pics = [a for a in m.get("attachments", []) if (a.get("content_type") or "").startswith("image/")][:4]
        return title or T.NEWS[kind], body, pics

    def copy(s, kind, m, rooms, check=False):
        import urllib.request
        title, body, pics = s.parts(kind, m)
        files = []
        for k, a in enumerate(pics):
            with urllib.request.urlopen(urllib.request.Request(a["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
                files.append((f"{k}.{a['filename'].rsplit('.', 1)[-1].lower()}", r.read()))
        e = [embed(title, body, GOLD if kind == "news" else TEAL, author={"name": T.NEWS[kind]}, timestamp=m["timestamp"])]
        for k, (n, _) in enumerate(files):
            if k:
                e.append({"color": e[0]["color"], "image": {"url": "attachment://" + n}})
            else:
                e[0]["image"] = {"url": "attachment://" + n}
        bad = 0
        for r in rooms:
            try:
                if check and any(x["author"].get("bot") and any(y.get("title") == e[0]["title"] and (y.get("description") or "") == e[0]["description"].strip() for y in x.get("embeds", [])) for x in s.d("GET", f"/channels/{r}/messages?limit=30")):
                    continue
                s.d.say(r, e, files=files or None)
            except Refused as x:
                bad += 1
                s.err.append(f"お知らせの配達：{x}")
        return bad

    def deliver(s):
        for kind in ("news", "update"):
            for m in reversed(s.posts(kind)):
                if m["author"].get("bot") or not s.has(m, OK_, mine=False) or s.has(m, SENT):
                    continue
                half = s.has(m, HALF)   # 前の回が途中で止まっていたら、まだ届いていない部屋にだけ送る
                if not half:
                    s.d.react(s.v[kind], m["id"], HALF)
                to = [s.room[i]["id"] for i in s.vip if i in s.room]
                if s.copy(kind, m, to, check=half) == 0:
                    s.d.react(s.v[kind], m["id"], SENT)
                    m.setdefault("reactions", []).append({"emoji": {"name": SENT}, "me": True})
                    s.log.append(f"📨 {T.NEWS[kind].split(' ')[0]}「{s.parts(kind, m)[0]}」を {len(to)}部屋に届けた")

    # ---- 名簿 ----
    def roll(s):
        """名前 → (段階, 板に出すか)"""
        got = {}
        for i, (t, _) in s.vip.items():
            n, show, _ = untopic(s.room[i]["topic"]) if i in s.room else ("", False, "")
            if n:
                got[n] = (max(t, got.get(n, (0, 0))[0]), show or got.get(n, (0, False))[1])
        s.hands = []
        for m in s.d.messages(s.v["hand"]) if s.v.get("hand") else []:
            if m["author"].get("bot") or m.get("type", 0) not in (0, 19):
                continue
            good = True
            for l in (m["content"] or "").split("\n"):
                n, show = N.clean(l)
                if n:
                    s.hands.append(n)
                    got.setdefault(n, (1, show))
                elif l.strip():
                    good = False
            if not s.has(m, OK_ if good else NO_):
                try:
                    s.d.react(s.v["hand"], m["id"], OK_ if good else NO_)
                except Refused as e:
                    s.err.append(f"手書きの印：{e}")
        return got

    def text(s, got):
        """1行目 TS1,日付,行数　次から 読めない名前,段階　「*」で始まる行は、板に出していい名前。
        人数がわからないように、にせの行を足して、行数をきりのいい数にそろえる"""
        ks = {}
        for n, (t, _) in got.items():
            k = N.key(s.c["salt"], n)
            ks[k] = max(ks.get(k, 0), t)
        p = s.c.get("pad", 64)
        j = 0
        while len(ks) % p or not ks:
            ks.setdefault(hashlib.sha256(f"{s.secret}/{j}".encode()).hexdigest()[:16], 1)
            j += 1
        return "\n".join([f"TS1,{s.day.replace('-', '')},{len(ks)}"] + sorted(f"{k},{t}" for k, t in ks.items())
                         + [f"*{n},{t}" for n, (t, w) in sorted(got.items(), key=lambda x: (-x[1][0], x[0].lower())) if w]) + "\n"

    # ---- 持ち主だけの一覧 ----
    def panel(s, got):
        rows, wait = [], 0
        for i, (t, src) in sorted(s.vip.items(), key=lambda x: called(s.mem[x[0]]).lower()):
            n, show, _ = untopic(s.room[i]["topic"]) if i in s.room else ("", False, "")
            wait += not n
            rows.append(f"{OK_ if n else HALF} {called(s.mem[i])}　**{n or 'まだ名前なし'}**　{src}{'　👑' if show else ''}")
        for n in s.hands:
            rows.append(f"{OK_} **{n}**　手書き")
        src = {}
        for _, x in s.vip.values():
            src[x] = src.get(x, 0) + 1
        head = f"VIP **{len(s.vip) + len(s.hands)}人**（" + "、".join([f"{k} {v}人" for k, v in sorted(src.items())] + [f"手書き {len(s.hands)}人"]) + f"）\n名前がまだの人　{wait}人\n最後に見た時刻　<t:{s.now}:R>\n\n"
        body = ""
        for k, r in enumerate(rows):
            if len(head) + len(body) + len(r) > 3700:
                body += f"ほか {len(rows) - k}人"
                break
            body += r + "\n"
        if s.err:
            head += "".join(f"⚠ {x[:200]}\n" for x in sorted(set(s.err))[:5]) + "\n"
        e = embed("会員の一覧", head + (body or "まだだれもいない"), RED if s.err else GOLD, footer={"text": f"👑 は支援者の板に名前を出す人　／　読んだ所 {s.seen}・{s.names}"})
        if s.note:
            s.d("PATCH", f"/channels/{s.v['list']}/messages/{s.note}", {"embeds": [e]})
        else:
            s.v["note"] = s.d.say(s.v["list"], [e])["id"]
            save("server.json", s.v)

    def news_for_owner(s):
        s.log += [f"⚠ {x[:200]}" for x in sorted(set(s.err))[:5] if x[:200] not in s.was]   # 同じ失敗が続くときは、最初の1回だけ知らせる
        for k in range(0, len(s.log), 15):
            t = "\n".join(s.log[k:k + 15])[:1900]
            s.d.say(s.v["log"], [], (f"<@{s.owner}>\n" if "💬" in t else "") + t, ping=[s.owner])

    # ---- 1回ぶん ----
    def run(s, force=False):
        s.look()
        if not s.tier:
            raise SystemExit("VIPのロールが見つからない。サーバーのロールの名前と、config.json の roles を同じにする")
        s.people()
        s.post, s.note, s.seen, s.names, s.was = {}, None, 0, 0, ""
        for m in s.pinned():   # 一覧の下に、前の回にどこまで読んだかと、名前の数を書いてある
            e = (m.get("embeds") or [{}])[0]
            f = (e.get("footer") or {}).get("text", "")
            if m["author"]["id"] == s.c["app"] and "読んだ所 " in f:
                s.note, s.was = m["id"], e.get("description") or ""
                s.seen, s.names = [int(x) for x in f.split("読んだ所 ")[1].split("・")]
                break
        s.keep()
        s.hear()
        s.deliver()
        got = s.roll()
        p = path(s.c["out"])
        old = open(p, encoding="utf8").read() if os.path.exists(p) else ""
        new = s.text(got)
        if s.names >= 6 and len(got) * 2 < s.names and old and not force:   # 半分より多くが急に消えたら、まちがいかもしれない
            s.err.append(f"名簿をそのままにした：名前が {s.names}人から {len(got)}人に急に減った。まちがいかもしれない。正しければ、GitHubのActionsで「force」を選んで動かす")
            new = old
        else:
            s.names = len(got)
        if new != old:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf8", newline="\n").write(new)
        s.panel(got)
        s.news_for_owner()
        print("名簿を書きかえた" if new != old else "名簿は変わっていない", "／ うまくいかなかった事", len(s.err))
        for x in sorted(set(s.err)):
            print("  ", x.split("：")[0], "→" + x.rsplit("→", 1)[-1][:120] if "→" in x else "")

    def pinned(s):
        if s.v.get("note"):
            try:
                return [s.d("GET", f"/channels/{s.v['list']}/messages/{s.v['note']}")]
            except Refused as e:
                if e.code != 404:
                    raise
        return s.d("GET", f"/channels/{s.v['list']}/messages?limit=50")


def main():
    cfg, srv = load("config.json"), load("server.json", {})
    token = os.environ.get("DISCORD_TOKEN", "").strip()
    if not token:
        raise SystemExit("DISCORD_TOKEN がない")
    b = Bot(cfg, srv, Discord(token), hashlib.sha256(token.encode()).hexdigest())
    try:
        if sys.argv[1:] == ["setup"]:
            from setup import setup
            setup(b)
        else:
            b.run(os.environ.get("FORCE") == "1")
    except Refused as e:
        raise SystemExit(f"Discordに断られた：{e}")


if __name__ == "__main__":
    main()
