# 実装・検証の知見

## GIMP の実行環境

2026-12-07 確認。ローカルの `C:\Program Files\GIMP 3\bin\gimp-console-3.2.exe` は 3.2.4。
同じ bin 内の Python で Gimp / GimpUi の introspection を調査できる。
通常の Python に PyGObject を追加する必要はない。

## 最低対応版と文字の縁取り

対象は GIMP 3.x。TextLayer の組み込み outline API は 3.2 追加のため使用しない。
文字のアルファ選択を拡大し、外側・内側それぞれ別レイヤーに塗る。
文字本体は編集可能なテキストレイヤーとして残す。独立した縁取りプラグインを再実行して更新する。
根拠: https://developer.gimp.org/api/3.0/libgimp/class.TextLayer.html

## 初期実装の範囲

GIMP 標準の GTK / PyGObject と Python 標準ライブラリを使い、外部実行時依存は追加しない。
日本語と英語の辞書を用意し、未対応言語は日本語へフォールバックする。
共通規則の多言語優先順位は導入順の指針として扱い、初回は利用言語と英語を対象とする。
UI は GIMP 標準部品に合わせ、Web の CSS / DOM に関する指針は適用しない。

## 色の PDB 引数

GIMP 3.2.4 の本環境では、プラグイン内で正しく生成した Gegl.Color の既定値が、
外部から PDB 経由で取得すると RGBA がすべて 0 になる。標準の foggify の登録情報でも同じ現象を確認した。
そこで公開引数の色は検証付きの `#RRGGBB` 文字列とし、実行中に Gegl.Color へ変換する。
設定画面も同形式の入力欄を使う。Gegl は procedure 作成前に初期化する。
今後色選択ボタンを追加するときも、PDB の文字列形式は維持する。

## フォント計測と折り返し

付属 Python に PangoCairo の introspection がないため依存しない。
`Gimp.text_get_extents_font` で実際のフォントを計測し、単語境界と日本語の句読点を考慮して折り返す。
最終寸法は生成した TextLayer の実測値で決める。
一般的な結合文字・絵文字の連結は保つが、全言語の完全な組版規則は保証しない。
根拠: https://developer.gimp.org/api/3.0/libgimp/func.text_get_extents_font.html

## 縁取りの所有と保存

縁取りグループの永続 parasite に schema、対象テキストの tattoo、太さ・色を保存する。
対象を移動しても画像内を検索し、管理情報が一致するグループだけを置き換える。
新しい縁取りの生成に成功してから古い縁取りを削除する。XCF 再読込後も更新できることを統合テストで確認。
未知の schema や破損情報は削除せず、復旧方法付きのエラーを返す。

## 分離した検証とキャッシュ

`GIMP3_DIRECTORY` を `.artifacts/gimp-profile` に指定して通常の設定から分離する。
GIMP の登録キャッシュは入口の更新時刻に依存するため、補助モジュールの変更時も検証できるよう、
テスト専用 profile の pluginrc は起動前に再生成させる。利用者の profile は変更しない。
設定 UI は GTK の OffscreenWindow に内容を移して描画し、画面を表示せずに画像を確認する。
タブ間で重複する mnemonic の診断が出るが、既定ボタンとの競合は避け、Tab 操作と設定 binding を確認する。

## リリースと GitHub 運用

`VERSION` を安定版の正本とし、タグは `v<VERSION>`。`tools/release.py` は両者の一致と
日付付き CHANGELOG の対象節を検証してから、バージョン付き ZIP、SHA-256、公開本文を生成する。
ZIP 内のテキスト改行・日時・権限を固定し、実行ファイルと全 Python / JSON の収録を検証する。
Windows の CRLF と LF で同一 ZIP になることも単体テストで確認する。
ただし圧縮ライブラリが異なる環境間で ZIP 全体のバイト一致は保証しない。
0.1.0 の公開 ZIP と Windows のローカル生成物は、収録ファイルの内容・順序・権限・日時が一致し、
圧縮サイズだけが異なった（ローカルは zlib 1.3.1.zlib-ng）。
配布物の検証には、ローカル再生成物のハッシュではなく同じリリースの `SHA256SUMS.txt` を使う。

Release は同じタグの Checks を再利用し、4 環境の成功後に下書きへ添付して公開する。
アップロード失敗時は下書きから再開できる。公開済みの版は書き換えず、修正版を新しいタグで出す。
Actions は公式のリリースを確認した SHA に固定。実行時の外部 Python 依存はなく、
CI の静的検査だけ Ruff 0.17.6 を使用する（2026-12-07 確認）。

PR のラベル適用は base 側の設定だけを読み、PR のコードを実行しない。
Dependabot は GitHub Actions を毎月28日09:00（Asia/Tokyo）にまとめ、同日12時〜23時の定期処理で
全チェック成功済みの PR だけを head SHA 指定でマージする。日付をまたいだ遅延実行は何も変更しない。
失敗・未完了の PR は自動マージせず、原因修正と再検証の対象として残す。
根拠は `.github/workflows/`、`.github/dependabot.yml`。公開・復旧手順は `how-to-update.md`。

## ローカルへのインストール

2026-12-07、利用者の依頼で両プラグインを通常プロファイルへ配置した。
GIMP 3.2.4 の `Gimp.directory()` は `%APPDATA%/GIMP/3.2` を返す。
API 名や typelib の `3.0` と、実際の利用者用プロファイルの版番号を混同しない。
gimprc に独自の plug-in-path はなく、既定の利用者用 plug-ins が読み込み対象だった。
同名の既存フォルダーはなかったため、上書きやバックアップは不要だった。
Python と JSON のみをコピーし、全ファイルの SHA-256 一致を確認した。

通常プロファイルで起動した GIMP の PDB に両コマンドが登録され、
セリフ欄生成と縁取り更新を実行できることを確認した。
生成例は `.artifacts/installed-example.xcf`、確認ログは `.artifacts/installed-check.log`。
ソースコードを変更したあとは、インストール先の両フォルダーも更新して GIMP を再起動する。
