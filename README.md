# TEN SECONDS VIP

VRChatのワールド「TEN SECONDS」のVIP会員の受付と名簿です。

- **受付** `desk/`：Cloudflare Workers で動く窓口。Discordのボタンが押されると、言葉、名前、公開か非公開かを1つずつ聞いて、その人だけの部屋を作ります
- **見回り** `bot.py`：GitHub Actions が、およそ10分ごとに動かします。お知らせの配達、期限の知らせ、名簿づくりをします
- ワールドは [`docs/v1.txt`](docs/v1.txt) だけを読みます。名前は SHA-256 で読めない形にしてあり、人数がわからないように、にせの行も混ぜてあります
- 「`*`」で始まる行は、自分で「公開」を選んだ人の名前です
- Discordの鍵は、GitHubとCloudflareの Secrets の中にだけあります

The VIP desk and member list for the VRChat world "TEN SECONDS". Names in `docs/v1.txt` are stored as salted SHA-256 hashes, padded with dummy rows. Lines starting with `*` are members who chose to show their name.
