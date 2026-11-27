# MILL AIニュース RSS（parapeek clock用）

AI・生成AI・ガジェットの新着を9媒体から集めて、1時間ごとに自動更新される
個人用RSSフィードです。本文は転載せず「タイトル＋短い概要＋元記事リンク」だけを載せます。

## 収集元（全9件、2026-11-09に取得確認済み）

OpenAI / Google DeepMind / Google AI Blog / Hugging Face / TechCrunch AI /
The Verge AI / ITmedia AI+ / Google News JP（生成AI検索）/ GIGAZINE（AIキーワードで抽出）

- 全体で最新30件、1媒体3〜4件になるよう自動でバランス調整します
- 21日より古い記事は入れません
- Anthropicは公式RSSがないため、Google News JPとGIGAZINE経由で間接カバーしています

## 公開手順（GitHub Pages・無料）

### 1. リポジトリを作る
1. github.com で **New repository** → 名前は `parapeek-ai-rss`（任意）→ **Public** で作成
2. このフォルダの中身をそのままアップロード／push する
   - gitが使える場合:
     ```
     git init && git add . && git commit -m "init"
     git branch -M main
     git remote add origin https://github.com/<あなたのID>/parapeek-ai-rss.git
     git push -u origin main
     ```
   - ※ `.github/workflows/` フォルダも含めること（自動更新の本体です）

### 2. 自動更新を許可する
- リポジトリの **Settings → Actions → General → Workflow permissions**
  → **Read and write permissions** を選んで Save

### 3. 公開する
- **Settings → Pages → Build and deployment**
  → Source: **Deploy from a branch** / Branch: **main** / フォルダ: **/docs** → Save
- 数分後にフィードURLが使えるようになります:
  ```
  https://<あなたのID>.github.io/parapeek-ai-rss/feed.xml
  ```
- このURLを parapeek clock に登録すれば完了です

## Echo Show 5用ダッシュボードも同梱（2026-11-20追加）

`docs/` には Echo Show 5のSilkブラウザで開く「ミュウ・ダッシュボード」
（`myu-dashboard.html`＋`myu-avatar.webp`）も入っています。
`feed.xml` と同じフォルダなので、公開後はニュースが自動で最新表示になります。

- ダッシュボードURL：`https://<あなたのID>.github.io/parapeek-ai-rss/myu-dashboard.html`
- Echo Show 5で「アレクサ、Silkを開いて」→ 上記URLを開いてブックマーク
- 毎時の自動更新（`.github/workflows/update-feed.yml`）は `feed.xml` と
  `index.html` だけを書き換えるので、ダッシュボードの2ファイルは消えません

### 4. 初回だけ手動実行（任意）
- **Actions** タブ → **Update AI News Feed** → **Run workflow**
- 以後は1時間ごとに自動更新されます

### 任意：フィード情報のURLを直す
`generate_feed.py` 先頭付近の `FEED_LINK` を、自分の公開URL
（`https://<あなたのID>.github.io/parapeek-ai-rss/`）に書き換えると綺麗です。
動作には影響しません。

## カスタマイズ

`generate_feed.py` の先頭ブロックだけ編集すればOKです。

- 媒体を足す／消す: `SOURCES`（`ai_only: False` にするとキーワード抽出になります）
- キーワード変更: `KEYWORDS`（GIGAZINE等の総合媒体の抽出用）
- 件数: `MAX_ITEMS`（全体）/ `MAX_PER_SOURCE`（1媒体の上限）
- 古さの上限: `MAX_AGE_DAYS`

編集したらローカルで `python3 generate_feed.py` を実行すると
`docs/feed.xml` が再生成されます（Python標準ライブラリのみ・追加インストール不要）。

## 動作確認済み（2026-11-09）

- 9媒体すべて取得成功、生成フィード30件、XMLとして妥当なことを確認済み
- DeepMindは時々gzip応答を返すため、展開処理＋最大3回リトライを入れてあります
