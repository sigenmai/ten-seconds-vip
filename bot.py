#!/usr/bin/env python3
"""TEN SECONDS のVIP受付ボット。GitHub Actions が、およそ10分ごとに動かす。

  python3 bot.py run     1. VIPのロールが外れた人、戻ってきた人に知らせる
                         2. 持ち主が ✅ を付けた「お知らせ」「アップデート」を、全員の部屋に届ける
                         3. 部屋にそのまま書かれた質問を、持ち主に知らせる
                         4. 持ち主だけのチャンネルに、会員の一覧を書き直す
                         5. ワールドが読む名簿 docs/v1.txt を作る。名前は読めない形（SHA-256）にする
  python3 bot.py setup   サーバーの形（名前、アイコン、チャンネル、案内文）を作る。何回動かしても同じ形になる

登録は、ボタンを押したその場で desk/worker.js が受け付けて、部屋の説明（トピック）に書く。ここでは、それを読む。
この置き場はだれでも見られるので、記録（ログ）には、人の名前も人数も出さない。
"""
import datetime, hashlib, json, os, re, sys, time

import names as N
import texts as T
from api import Discord, Refused

ROOT = os.path.dirname(os.path.abspath(__file__))
VIEW, SEND, EMBED, FILES, READ, REACT = 1 << 10, 1 << 11, 1 << 14, 1 << 15, 1 << 16, 1 << 6
MANAGE_CH, MANAGE_ROLES, MANAGE_GUILD = 1 << 4, 1 << 28, 1 << 5
BOT = VIEW | SEND | EMBED | FILES | READ | REACT
GOLD, RED, TEAL, GREY = 0xD9A441, 0xC8321E, 0x2FA37C, 0x6B6B6B
OK_, EYE, SENT, HALF = "✅", "👀", "📨", "⏳"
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


def topic(name, show, state, when, lang):
    return MARK + name + SEP + ("👑 ON" if show else "👑 OFF") + SEP + state + SEP + f"<t:{when}:d>" + SEP + lang


def untopic(s):
    """部屋の説明の所に、登録した内容を入れてある。(名前, 板に出すか, 状態, 名前を決めた時刻, 言葉)"""
    p = s[len(MARK):].rsplit(SEP, 4) if (s or "").startswith(MARK) else []
    if len(p) < 5:
        return None
    return p[0], p[1] == "👑 ON", p[2], int("0" + "".join(c for c in p[3] if c.isdigit())), p[4] if p[4] in T.ENDED else "en"


def esc(s):
    return re.sub(r"([\\_*~`|>#\[\]()\-.])", r"\\\1", s)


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
        s.patreon = s.shop(roles, "patreon", "VIP-Patreon")
        s.ch = s.d("GET", f"/guilds/{s.g}/channels")

    def lift(s, roles, r, v):
        """r を v のすぐ上へ動かす。印を付けるボットは、その印より上にいないといけない"""
        me = next((x["position"] for x in roles if x["id"] == s.botrole), 0)
        if me <= v["position"]:
            return
        up = sorted((x for x in roles if 0 < x["position"] < me and x is not r), key=lambda x: (x["position"], -int(x["id"])))
        up.insert(up.index(v) + 1, r)
        try:
            s.d("PATCH", f"/guilds/{s.g}/roles", [{"id": x["id"], "position": k + 1} for k, x in enumerate(up)])
        except Refused as e:
            s.err.append(f"役職の並びを直せなかった：{r['name']} →{e}")
            return
        for k, x in enumerate(up):
            x["position"] = k + 1
        s.log.append(f"🔧 役職の並びで、**{r['name']}** を **{v['name']}** より上へ動かした。これで、支払いのある会員に印が付く")

    def shop(s, roles, bot, name):
        """支払いのサイトの公式ボットが、会員に印（役職）を付けられる状態か"""
        r = next((x for x in roles if (x.get("tags") or {}).get("bot_id") and x["tags"]["bot_id"] != s.c["app"] and bot in x["name"].lower()), None)
        v = next((x for x in roles if x["name"] == name), None)
        if not r:
            return "まだつながっていない"
        if v and r["position"] <= v["position"]:
            s.lift(roles, r, v)
        if v and r["position"] <= v["position"]:
            return f"つながっているが、印を付けられない（役職の並びで、{r['name']} を {name} より上へ動かす）"
        if not int(r["permissions"]) & (MANAGE_ROLES | 1 << 3):
            return f"つながっているが、印を付けられない（{r['name']} に「ロールの管理」の権限がない）"
        return "つながっている"

    def people(s):
        s.mem = {m["user"]["id"]: m for m in s.d.members(s.g)}
        s.vip = {}   # 人 → (段階, 入った所)
        for i, m in s.mem.items():
            t = [s.tier[r] for r in m["roles"] if r in s.tier]
            if t and not m["user"].get("bot"):
                s.vip[i] = (max(x[0] for x in t), "・".join(sorted({s.c["source"].get(x[1], x[1]) for x in t})))
        s.room = {}   # 人 → 部屋
        for c in s.ch:
            if c["type"] == 0 and untopic(c.get("topic")):
                for o in c.get("permission_overwrites", []):
                    if o["type"] == 1 and o["id"] != s.c["app"]:
                        s.room[o["id"]] = c

    def mine(s, extra=0):
        return over(s.botrole, BOT | extra) if s.botrole else over(s.c["app"], BOT | extra, member=True)

    # ---- 部屋 ----
    def state(s, i, st):
        c = s.room[i]
        n, show, _, w, l = untopic(c["topic"])
        t = topic(n, show, st, w, l)
        if t != c["topic"]:
            s.d("PATCH", f"/channels/{c['id']}", {"topic": t})
            c["topic"] = t
        return l

    def keep(s):
        """新しい部屋に最新のお知らせを届ける。期限が切れた人と戻ってきた人に知らせる"""
        for i, c in s.room.items():
            st, who = untopic(c["topic"])[2], esc(called(s.mem[i])) if i in s.mem else c["name"]
            try:
                if i in s.vip and st == "VIP NEW":
                    for kind in ("news", "update"):
                        old = [x for x in s.posts(kind) if s.has(x, SENT)]
                        if old and s.now - s.when(old[0]["id"]) < 86400 * 60:
                            s.copy(kind, old[0], [c["id"]], check=True)
                    s.state(i, "VIP ON")
                elif i in s.vip and st != "VIP ON":
                    s.d.say(c["id"], [embed(*T.BACK[s.state(i, "VIP ON")], GOLD)])
                    s.log.append(f"＋ **{who}** がVIPに戻った（{s.vip[i][1]}）")
                elif i not in s.vip and not st.startswith("VIP OFF"):
                    s.d.say(c["id"], [embed(*T.ENDED[s.state(i, "VIP OFF " + s.day)], GREY)])
                    s.log.append(f"− **{who}** のVIPが終わった")
                if i in s.mem and s.v["has_room"] not in s.mem[i]["roles"]:
                    s.d("PUT", f"/guilds/{s.g}/members/{i}/roles/{s.v['has_room']}")
            except Refused as e:
                s.err.append(f"部屋の世話：{e}")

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
                    if m["author"]["id"] == i and i != s.owner and m.get("type", 0) in (0, 19) and not s.has(m, EYE):
                        s.d.react(c["id"], m["id"], EYE)
                        s.log.append(f"💬 **{esc(called(s.mem[i])) if i in s.mem else c['name']}** が部屋に書きこんだ → <#{c['id']}>")
            except Refused as e:   # 読めなかった物は、次の回にもう一度読む。印が付いた物は、二度は読まない
                s.err.append(f"部屋の書きこみ：{e}")
                top = -1
        if top > 0:
            s.seen = top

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
            if i in s.room:
                n, show = untopic(s.room[i]["topic"])[:2]
                got[n] = (max(t, got.get(n, (0, 0))[0]), show or got.get(n, (0, False))[1])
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
            n, show = untopic(s.room[i]["topic"])[:2] if i in s.room else ("", False)
            wait += not n
            rows.append(f"{OK_ if n else HALF} {esc(called(s.mem[i]))}　**{esc(n) or '登録まだ'}**　{src}{'　👑' if show else ''}")
        src = {}
        for _, x in s.vip.values():
            src[x] = src.get(x, 0) + 1
        head = f"VIP **{len(s.vip)}人**" + (f"（{'、'.join(f'{k} {v}人' for k, v in sorted(src.items()))}）" if src else "") + f"\n登録がまだの人　{wait}人\nPatreonとの連携　{s.patreon}\n最後に見た時刻　<t:{s.now}:R>\n\n"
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
        print("Patreonとの連携：" + s.patreon)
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
