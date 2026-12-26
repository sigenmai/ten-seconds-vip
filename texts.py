"""ボットがDiscordに出す文。会員に見せる物は、日本語、英語、中国語。ボタンを押したときの文は desk/texts.js にある"""


def _shops(cfg, lang):
    """「Patreon か pixivFANBOX」のように、いま使える会員ページをならべる"""
    n = [f"[{s['name']}]({s['url']})" if s.get("url") else s["name"] for s in cfg["shops"]]
    return n[0] if len(n) == 1 else {"ja": " か ", "en": " or ", "zh": " 或 "}[lang].join(n)


def start(cfg):
    w = cfg["world_name"]
    return [
        ("はじめに", f"""VRChatのワールド「{w}」の、VIP会員の受付です。ようこそお越しくださいました。

**VIPになるまで**
1. {_shops(cfg, "ja")} で会員になる
2. 会員ページの設定で、Discordをつなぐ
3. 下の「日本語で登録する」を押し、2つの質問に答える

ご登録が終わると、**あなた専用のお部屋**をご用意します。お部屋は、あなたと運営だけに見えます。ほかの会員に、あなたのことが表示されることはありません。

**お気をつけください**
運営が、パスワードやカード番号をお尋ねすることはありません。お支払いは、{_shops(cfg, "ja")} の公式ページだけで行います。"""),
        ("Start here", f"""Welcome. This is the VIP desk for the VRChat world "{w}".

**How to become a VIP**
1. Become a member on {_shops(cfg, "en")}
2. Connect Discord in your membership settings
3. Press "Register in English" below and answer two questions

When you finish, we prepare **your own private room**. Only you and the staff can see it, and nothing about you is shown to other members.

**Please stay safe**
We never ask for your password or card number. You only ever pay on the official {_shops(cfg, "en")} page."""),
        ("开始", f"""欢迎您。这里是 VRChat 世界「{w}」的 VIP 会员受理处。

**成为 VIP 的步骤**
1. 在 {_shops(cfg, "zh")} 成为会员
2. 在会员设置中绑定 Discord
3. 点击下方的“用中文登记”，回答两个问题

登记完成后，我们会为您准备**专属房间**。房间只有您和运营人员能看到，其他会员不会看到任何关于您的信息。

**请您注意**
运营人员绝不会询问您的密码或银行卡号。付款只在 {_shops(cfg, "zh")} 的官方页面进行。"""),
    ]


BUTTONS = [("go:ja", "日本語で登録する"), ("go:en", "Register in English"), ("go:zh", "用中文登记")]

ENDED = {
    "ja": ("VIPの期限が終了しました", "これまでのご支援、誠にありがとうございました。もう一度会員になっていただくと、同じお名前のまま、自動でVIPに戻ります。"),
    "en": ("Your VIP membership has ended", "Thank you very much for your support. If you become a member again, you are a VIP again automatically, with the same name."),
    "zh": ("您的 VIP 已到期", "非常感谢您一直以来的支持。重新成为会员后，会以相同的名称自动恢复 VIP。")}
BACK = {
    "ja": ("お帰りなさいませ", "VIPに戻りました。1時間以内に、ワールドにも反映されます。"),
    "en": ("Welcome back", "You are a VIP again. It takes effect in the world within an hour."),
    "zh": ("欢迎您回来", "您已恢复 VIP。一小时内会在世界中生效。")}

NEWS = {"news": "お知らせ / News / 公告", "update": "アップデート / Updates / 更新"}

TOPIC = {   # 会員に見えるのは start だけ。ほかは、持ち主だけのチャンネル
    "start": "VIP会員のご登録はこちらです / Register as a VIP member here / 请在此登记 VIP 会员",
    "news": "ここに書いて、自分で ✅ を付けると、VIP全員の部屋に「お知らせ」として届く（15分くらい）。送り終わると 📨 が付く。1行目が題名になる。画像も貼れる。",
    "update": "ここに書いて、自分で ✅ を付けると、VIP全員の部屋に「アップデート」として届く（15分くらい）。送り終わると 📨 が付く。1行目が題名になる。画像も貼れる。",
    "guide": "このサーバーの動かし方。君だけに見える。",
    "log": "新しい登録、名前の変更、質問がここに出る。質問が来たら、部屋を開いて返事を書けばいい。",
    "list": "会員の一覧。ボットが10〜20分ごとに書き直す。",
}

GUIDE = [("このサーバーの動かし方", """ふだん、することはありません。登録は「はじめに」のボタンで、その場で終わります。

**VIPになる流れ**
1. 会員になった人に、PatreonがロールVIP-Patreonを付ける
2. その人が「はじめに」のボタンを押して、名前と、公開か非公開かを答える
3. 専用の部屋ができて、1時間以内にワールドでVIPになる
4. 会員をやめるとロールが外れて、VIPも外れる

**友達をVIPにする**
サーバーに招待して、その人に「VIP」ロールを付ける。登録は同じボタンから。ロールを外すと、VIPも外れる。

**お知らせを出す**
<#{news}> か <#{update}> に書いて、自分で ✅ を付ける。全員の部屋に届いて、📨 が付いたら完了。1行目が題名になる。画像も貼れる。届いたあとの直しは反映されないので、✅ の前に読み返す。

**質問に答える**
質問が来ると、<#{log}> に知らせが出る。その部屋を開いて、ふつうに返事を書く。

**名前を代わりに直す**
その人の部屋の会員証で「お名前を変更」を押す。君が押すと、7日の決まりに関係なく変えられる。

**今の会員を見る**
<#{list}> に一覧がある。"""), ("困ったとき", """・**一覧の「最後に見た時刻」が2時間以上前**：見回りのボットが止まっている。Claudeに「VIPのボットが止まってる」と伝える
・**ボタンを押しても「インタラクションに失敗しました」と出る**：窓口（Cloudflare）が止まっている。Claudeに伝える
・**ボットの鍵がもれたかもしれない**：Discordの開発者ページで「トークンをリセット」して、GitHubとCloudflareの `DISCORD_TOKEN` を新しい鍵に書きかえる
・**ロールの名前（VIP、VIP-Patreon、VIP-FANBOX）は変えない**。ボットが名前で見分けている""")]

ABOUT = """TEN SECONDS のVIP受付です。ご登録いただいたお名前は、ご本人と運営だけが見られます。
VIP desk for TEN SECONDS. Your registration is seen only by you and the staff.
TEN SECONDS 的 VIP 受理处。您的登记信息只有您和运营人员能看到。"""
