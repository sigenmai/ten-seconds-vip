"""Discord と話す所。混んでいたら待って、つながらなければやり直す"""
import json, os, time, urllib.error, urllib.parse, urllib.request

API = os.environ.get("DISCORD_API", "https://discord.com/api/v10")
WAIT = float(os.environ.get("WAIT_MAX", "90"))


class Refused(Exception):
    def __init__(s, code, what, body=""):
        super().__init__(f"{what} → {code} {body}")
        s.code = code


class Discord:
    def __init__(s, token):
        s.t = token

    def __call__(s, method, path, body=None, files=None):
        what = f"{method} {path.split('?')[0]}"
        h = {"Authorization": "Bot " + s.t, "User-Agent": "DiscordBot (https://github.com/sigenmai/ten-seconds-vip, 2)"}
        data = None
        if files:   # 画像を付けるとき
            b = "----tensecondsvip"
            data = f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n{json.dumps(body)}\r\n'.encode()
            for i, (name, raw) in enumerate(files):
                data += f'--{b}\r\nContent-Disposition: form-data; name="files[{i}]"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + raw + b"\r\n"
            data += f"--{b}--\r\n".encode()
            h["Content-Type"] = "multipart/form-data; boundary=" + b
        elif body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        elif method in ("PUT", "POST"):
            data = b""
        for n in range(7):
            try:
                with urllib.request.urlopen(urllib.request.Request(API + path, data=data, method=method, headers=h), timeout=40) as r:
                    b = r.read()
                    return json.loads(b) if b else None
            except urllib.error.HTTPError as e:
                b = e.read()
                if e.code == 429:
                    w = float(json.loads(b or b"{}").get("retry_after", 2)) + .3
                    if w > WAIT:   # とても長く待たされるときは、次の回にまわす
                        raise Refused(429, what, f"{w:.0f}秒待ち")
                    time.sleep(w)
                    continue
                if e.code >= 500 and n < 4:
                    time.sleep(1 + n * 3)
                    continue
                raise Refused(e.code, what, b[:300].decode(errors="replace"))
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if n >= 4:
                    raise Refused(0, what, str(e))
                time.sleep(1 + n * 3)
        raise Refused(429, what, "混みすぎている")

    def members(s, guild):
        out, after = [], "0"
        while True:
            p = s("GET", f"/guilds/{guild}/members?limit=1000&after={after}")
            out += p
            if len(p) < 1000:
                return out
            after = max((m["user"]["id"] for m in p), key=int)

    def messages(s, ch, after=None, most=3000):
        """新しい順。after があれば、それより新しい物だけ"""
        out, before = [], ""
        while len(out) < most:
            p = s("GET", f"/channels/{ch}/messages?limit=100" + (f"&before={before}" if before else ""))
            out += [m for m in p if after is None or int(m["id"]) > int(after)]
            if len(p) < 100 or (after is not None and int(p[-1]["id"]) <= int(after)):
                break
            before = p[-1]["id"]
        return out

    def react(s, ch, mid, e):
        s("PUT", f"/channels/{ch}/messages/{mid}/reactions/{urllib.parse.quote(e)}/@me")

    def say(s, ch, embeds, text="", ping=(), files=None, buttons=()):
        b = {"content": text, "embeds": embeds, "allowed_mentions": {"parse": [], "users": list(ping)}}
        if buttons:
            b["components"] = [{"type": 1, "components": [{"type": 2, "style": 1, "custom_id": i, "label": t} for i, t in buttons]}]
        return s("POST", f"/channels/{ch}/messages", b, files)
