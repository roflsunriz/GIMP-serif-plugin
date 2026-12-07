# 更新・復旧手順

## 更新前

GIMP 3 と Python 3.10 以上を用意する。編集画像を XCF で保存し、GIMP を終了する。
インストール済みの `serif-dialogue` と `serif-text-outline` をプラグインフォルダー外へバックアップする。

## 検証・配布物の作成

リポジトリ直下で実行する。

```powershell
ruff check plug-ins tests tools
ruff format --check plug-ins tests tools
python -m compileall -q plug-ins tests tools
python -m unittest discover -s tests -p 'test_*.py'
python tools/run-gimp-tests.py
python tools/package.py
```

Ruff は開発時のみ使う。利用者の GIMP に追加する必要はない。
`dist/gimp-serif-plugins-<VERSION の値>.zip` に 2 つのプラグインと必要な辞書・利用説明が入る。
既定値や利用方法を変えたら README、要件、CHANGELOG、検証記録も更新する。

## GitHub Releases への公開

GitHub CLI の認証と、このリポジトリへの書き込み権限を用意する。
実行時依存は GIMP 付属のものと Python 標準ライブラリのみ。
GitHub Actions の依存は固定したコミットを使用し、公開前に更新と Dependabot の脆弱性警告も確認する。
Dependabot は毎月28日09:00（Asia/Tokyo）に Actions の更新をまとめる。
同日12時〜23時の定期処理で全チェック成功済みの更新だけをマージする。
失敗した PR は原因を修正して同じ月末処理または次回の月末処理で再検証し、チェックを省略してマージしない。

1. `main` を最新にし、作業ツリー、既存タグ、公開済みリリースを確認する。
2. `VERSION` を未使用の `major.minor.patch` に更新する。初回は `0.1.0`。
3. `CHANGELOG.md` の未公開分を `## [0.1.0] - YYYY-MM-DD` のような見出しへ移し、空の `Unreleased` を残す。変更内容と検証環境も確認する。
4. 上記の全検証を実行し、次のコマンドで公開物と本文を確認する。以降の例の版は実際の `VERSION` に合わせる。

```powershell
python tools/release.py v0.1.0
Get-Content -Encoding UTF8 dist/release-notes.md
Get-Content -Encoding UTF8 dist/SHA256SUMS.txt
git diff --check
git status --short --branch
```

5. 変更をコミットして `main` へ push し、Checks の成功を確認する。検証済みの同じコミットへ注釈付きタグを作成して push する。

```powershell
git push origin main
git tag -a v0.1.0 -m 'v0.1.0'
git push origin v0.1.0
gh run list --workflow release.yml
```

タグの push で Release が起動し、Windows / Ubuntu、Python 3.10 / 3.14 で Checks を再実行する。
成功後、タグと `VERSION` の一致、対象の変更履歴、ZIP の内容と実行権限を検証する。
ZIP は改行・ファイル日時・権限を固定して作成し、`SHA256SUMS.txt` とともに下書きへ添付してから公開する。
本文は `CHANGELOG.md` の該当バージョンから自動抽出する。追加のアクセストークンは不要。

6. Release の成功と公開 URL を確認する。添付 ZIP とチェックサムをダウンロードし、ZIP の SHA-256、内容、導入経路を確認する。

圧縮ライブラリが異なると、同じ収録内容でも ZIP 全体のハッシュは変わる。
公開 ZIP は同じリリースに添付した `SHA256SUMS.txt` と照合する。

公開前にアップロードが失敗した場合は下書きが残る。同じタグの Release を再実行すると、下書きの本文と添付ファイルを更新して再開する。
Actions の手動実行はタグを指定する。例: `gh workflow run release.yml --ref v0.1.0`。
公開済みリリースの上書きは拒否する。タグの付け替えや削除を行わず、新しいパッチ版で修正する。
公開後に重大な不具合が判明した場合は、利用者へ旧版またはバックアップへの復旧を案内し、修正版を新しいタグで公開する。

## インストール済みファイルの更新

README の手順で、プラグインフォルダーの該当する 2 フォルダーを新しいものに置き換える。
GIMP を再起動し、テスト用画像で欄を作成する。文字を編集して縁取りを更新し、重複しないことを確認する。

## 復旧

GIMP を終了し、新しい該当フォルダーを取り除き、バックアップした 2 フォルダーを戻す。
通常の GIMP 設定や他のプラグインは変更しない。
画像上の生成結果は「元に戻す」で取り消すか、保存した XCF を開き直す。
