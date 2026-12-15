# 今日の10件（スマホ用ページ）

毎朝6時ごろ（日本時間）に、その月の季節に合った商品10件と紹介文を作り、GitHub Pagesで公開します。
パソコンを切っていても、スマホで開けます。

- ページは2つに**分かれています**（取り違え防止）。ROOM用は `/`（赤い「楽天ROOM用ページ」）、インスタ用は `/insta/`（緑の「インスタ用ページ」。`ig/` フォルダの画像と文章。毎日は変わらず、投稿した番号を、スマホの中に記録して、次の番号へ進みます）。
- ページには、商品名・価格・レビュー・紹介文・「コピーして投稿画面へ」ボタンだけを載せます。**楽天のID・キーや投稿の履歴は載せません。**
- 楽天ROOMとInstagramへの**投稿は、自分の手で**行います（このページは、何も投稿しません）。
- 楽天のAPIが失敗した日も、ページは公開されます（ROOMのページは、前回の10件と、理由を表示します。実行の結果は、赤い×になります）。
- 楽天のアプリID・アクセスキーなどは、このリポジトリの Settings → Secrets に入れます（コードやページには出ません）。
- このフォルダの中身は、非公開リポジトリの `rakuten_room/` から `tools/sync_room_today.py` で複製したものです。ここでは直接編集しません。

## セール期間の一言（任意）
`sales.txt` に、楽天のセールの期間（日本時間）を書くと、その期間中だけ、ROOMの紹介文の先頭に、
「大感謝祭のうちに買っておきたい加湿器」のような一言が1行入ります（数字・値段・ポイントは入りません）。
期間外は、いつもの紹介文です。インスタ用ページには、影響しません。書き方は、`sales.txt` の先頭に書いてあります。
GitHubで `sales.txt` を開き、えんぴつのマークで直せます（スマホでも可）。反映は、Actions → Run workflow で、すぐにできます。

## 設定（最初の1回）
1. Settings → Pages → Build and deployment → Source を **GitHub Actions** にする。
2. Settings → Secrets and variables → Actions → New repository secret で、次を登録する。
   - `RAKUTEN_APP_ID`（楽天のアプリID）
   - `RAKUTEN_ACCESS_KEY`（アクセスキー）
   - `RAKUTEN_ALLOWED_SITE`（アプリ登録のサイト）
   - `RAKUTEN_AFFILIATE_ID`（任意）
3. 任意: Variables に `ROOM_BASE_TAGS`（先頭に付けたいハッシュタグ。カンマ区切り）。
4. Actions タブ → daily-room-picks → Run workflow で、初回を手動で実行する。
