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

## 初回の GitHub 設定の範囲

共通規則の初期 GitHub 整備に対する今回の範囲は、構文・単体テスト・配布物検証の CI と投稿テンプレートとする。
未リリースで外部 Python 依存がないため、リリース・ラベル適用・依存更新の自動運用は今回追加しない。
公開・運用開始時に必要性を確認する。自動化から参照されない設定ファイルは置かない。
新規 runtime 依存はなく、ローカル Ruff 0.17.1 で静的検査した。CI は標準ライブラリだけで実行可能。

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
