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
`dist/gimp-serif-plugins.zip` に 2 つのプラグインと必要な辞書・利用説明が入る。
既定値や利用方法を変えたら README、要件、CHANGELOG、検証記録も更新する。

## インストール済みファイルの更新

README の手順で、プラグインフォルダーの該当する 2 フォルダーを新しいものに置き換える。
GIMP を再起動し、テスト用画像で欄を作成する。文字を編集して縁取りを更新し、重複しないことを確認する。

## 復旧

GIMP を終了し、新しい該当フォルダーを取り除き、バックアップした 2 フォルダーを戻す。
通常の GIMP 設定や他のプラグインは変更しない。
画像上の生成結果は「元に戻す」で取り消すか、保存した XCF を開き直す。
