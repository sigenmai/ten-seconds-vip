"""Discordに出す文。日本語、英語、中国語の順。"""

NL = "\n"


def _shops(cfg, lang):
    """「Patreon か pixivFANBOX」のように、いま使える会員ページをならべる"""
    n = [f"[{s['name']}]({s['url']})" if s.get("url") else s["name"] for s in cfg["shops"]]
    return n[0] if len(n) == 1 else {"ja": " か ", "en": " or ", "zh": " 或 "}[lang].join(n)


def start(cfg):
    w = cfg["world_name"]
    return [
        ("ja", "はじめに", f"""ここは、VRChatのワールド「{w}」のVIP会員の受付です。

**VIPになるまで**
1. {_shops(cfg, "ja")} で会員になる
2. その会員ページの設定で、Discordをつなぐ
3. 30分ほどで、**あなた専用の部屋**がこのサーバーに現れる
4. その部屋に、VRChatの表示名を書く

**見えるのは、あなたと運営だけ**
部屋の中身は、ほかの会員には見えません。あなたが会員だということも、ほかの会員には表示されません。

**気をつけてください**
運営が、パスワードやカード番号を聞くことはありません。支払いは、{_shops(cfg, "ja")} の公式ページだけで行います。"""),
        ("en", "Start here", f"""This is the VIP desk for the VRChat world "{w}".

**How to become a VIP**
1. Become a member on {_shops(cfg, "en")}
2. Connect Discord in your membership settings there
3. In about 30 minutes, **your own private room** appears in this server
4. Write your VRChat display name in that room

**Only you and the staff can see it**
Other members can't see your room, and they aren't shown that you are a member.

**Stay safe**
We never ask for your password or card number. You only ever pay on the official {_shops(cfg, "en")} page."""),
        ("zh", "开始", f"""这里是 VRChat 世界「{w}」的 VIP 会员受理处。

**成为 VIP 的步骤**
1. 在 {_shops(cfg, "zh")} 成为会员
2. 在该网站的会员设置中绑定 Discord
3. 大约 30 分钟后，本服务器会出现**您的专属房间**
4. 在房间里写下您的 VRChat 显示名称

**只有您和运营人员能看到**
其他会员看不到您的房间，也不会看到您是会员。

**请注意**
运营人员绝不会询问您的密码或银行卡号。付款只在 {_shops(cfg, "zh")} 的官方页面进行。"""),
    ]


def room(cfg):
    w = cfg["world_name"]
    return [
        ("ja", "ようこそ。ここは、あなた専用の部屋です", f"""**VRChatの表示名を、ここに1行で書いてください。**
VRChatで頭の上に出る名前を、そのまま写します。
✅ が付いたら登録完了です。1時間以内に、「{w}」でVIPになります。

・名前を変えたとき：`名前：新しい名前` と書く
・ロビーの支援者の板に名前を出すとき：`公開` と書く（やめるときは `非公開`）
・困ったとき：この部屋に、そのまま書いてください。運営が読みます

お知らせとアップデートも、この部屋に届きます。"""),
        ("en", "Welcome. This room is only for you", f"""**Write your VRChat display name here, on one line.**
Copy the name shown above your head in VRChat.
A ✅ means you are registered. You become a VIP in "{w}" within an hour.

• Changed your name? Write `name: your new name`
• Want your name on the supporter board in the lobby? Write `public` (to stop, write `private`)
• Need help? Just write it here. The staff will read it

News and updates also arrive in this room."""),
        ("zh", "欢迎。这是您的专属房间", f"""**请在这里用一行写下您的 VRChat 显示名称。**
请照抄 VRChat 中显示在您头顶的名称。
出现 ✅ 即登记完成。一小时内，您就会在「{w}」中成为 VIP。

• 改名后：请写 `名字：新名称`
• 想在大厅的支持者名单上显示名字：请写 `公开`（取消请写 `不公开`）
• 需要帮助时：直接写在这里，运营人员会查看

公告和更新也会发送到这个房间。"""),
    ]


# 部屋の中での返事
def done(name):
    return "登録しました / Registered / 登记完成", f"""# {name}
1時間以内に、ワールドでVIPになります。ちがっていたら `名前：正しい名前` と書いてください。
You become a VIP in the world within an hour. Wrong name? Write `name: correct name`.
一小时内，您就会在世界中成为 VIP。如果写错了，请写 `名字：正确名称`。"""


SHOWN = "支援者の板 / Supporter board / 支持者名单", """1時間以内に、ロビーの支援者の板に名前が出ます。やめるときは `非公開` と書いてください。
Your name appears on the supporter board in the lobby within an hour. To stop, write `private`.
一小时内，您的名字会出现在大厅的支持者名单上。取消请写 `不公开`。"""
HIDDEN = "支援者の板 / Supporter board / 支持者名单", """支援者の板から、名前を外しました。
Your name has been removed from the supporter board.
已从支持者名单中移除您的名字。"""
FIRST = "先に名前を登録してください / Register your name first / 请先登记名称", """VRChatの表示名だけを、1行で書いてください。
Please write only your VRChat display name, on one line.
请只用一行写下您的 VRChat 显示名称。"""
BAD = "名前を読み取れませんでした / Couldn't read a name / 无法识别名称", """VRChatの表示名だけを、1行で書いてください。質問だった場合は、運営が読むまでお待ちください。
Please write only your VRChat display name, on one line. If this was a question, the staff will read it.
请只用一行写下您的 VRChat 显示名称。如果这是提问，运营人员会查看。"""
ENDED = "VIPの期限が終わりました / Your VIP has ended / VIP 已到期", """これまでの支援、ありがとうございました。会員に戻ると、同じ名前のまま、自動でVIPに戻ります。
Thank you for your support. If you become a member again, you are a VIP again automatically, with the same name.
感谢您一直以来的支持。重新成为会员后，会以相同的名称自动恢复 VIP。"""
BACK = "おかえりなさい / Welcome back / 欢迎回来", """VIPに戻りました。1時間以内に、ワールドにも反映されます。
You are a VIP again. It takes effect in the world within an hour.
您已恢复 VIP。一小时内会在世界中生效。"""

NEWS = {"news": "お知らせ / News / 公告", "update": "アップデート / Updates / 更新"}

TOPIC = {
    "start": "VIPになる方法 / How to become a VIP / 成为 VIP 的方法",
    "news": "ここに書いて、自分で ✅ を付けると、VIP全員の部屋に「お知らせ」として届く（15分くらい）。送り終わると 📨 が付く。1行目が題名になる。画像も貼れる。",
    "update": "ここに書いて、自分で ✅ を付けると、VIP全員の部屋に「アップデート」として届く（15分くらい）。送り終わると 📨 が付く。1行目が題名になる。画像も貼れる。",
    "hand": "Discordに入っていない人や友達をVIPにする場所。VRChatの表示名を、1行に1人ずつ書く。書きこみを消すと、VIPから外れる。名前のうしろに「公開」と書くと、支援者の板にも出る。反映は1時間くらい。",
    "list": "会員の一覧。ボットが15分くらいごとに書き直す。部屋に質問が来たときも、ここに知らせが出る。",
}
ROOM_TOPIC = "VRChat: {name}", "まだ名前がありません / No name yet / 尚未登记", "支援者の板に表示中 / On the supporter board / 显示在支持者名单上", "期限切れ / Ended / 已到期"
ABOUT = """TEN SECONDS のVIP受付です。登録した名前は、本人と運営のほかには見えません。
VIP desk for TEN SECONDS. The name you register is seen only by you and the staff.
TEN SECONDS 的 VIP 受理处。您登记的名称只有您和运营人员能看到。"""
TOPIC["log"] = "ボットの記録。新しいVIP、名前の登録、部屋への質問がここに出る。質問が来たら、部屋を開いて返事を書けばいい。"
TOPIC["list"] = "会員の一覧。ボットが10〜20分ごとに書き直す。"
