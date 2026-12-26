# TEN SECONDS VIP

VRChatのワールド「TEN SECONDS」のVIP会員の受付と名簿です。GitHub Actions が、およそ10分ごとに動かします。

- Discordサーバーで VIP のロールが付いた人に、その人だけの部屋を作り、VRChatの表示名を受け付けます
- ワールドは [`docs/v1.txt`](docs/v1.txt) だけを読みます。名前は SHA-256 で読めない形にしてあり、人数がわからないように、にせの行も混ぜてあります
- 「`*`」で始まる行は、自分で「公開」を選んだ人の名前です
- Discordの鍵は、GitHubの Secrets の中にだけあります

The VIP desk and member list for the VRChat world "TEN SECONDS". Names in `docs/v1.txt` are stored as salted SHA-256 hashes, padded with dummy rows. Lines starting with `*` are members who chose to show their name.
