# 製品の開発を引き継ぐ

作業中の製品で `AGENTS.md` を開く。担当が変わるときや複数の記録を照合するときは、製品内の [共通開発手順](../.agents/skills/immutive-development/SKILL.md)を使う。現在地は GitHub に一度だけ記録する。

| 判断すること | 正本と確認方法 |
|---|---|
| 何を、どの範囲で変更できるか | 人が承認した目的・制約・権限の範囲で、製品が固定した[共通方針](../policy/development.md)を適用する。製品の契約・検査はその上に具体的な条件を加える。手順は判断を補助する。矛盾した箇所の作業だけを止め、例外の対象・根拠・期限または再検討条件と承認を該当 Issue に残す。 |
| 何が残っているか | [製品の現行一覧と親子関係](operations.md#作業の所在を確認する)、未統合 PR、対象版の履歴を照合する。継続的な設計判断は既存の設計文書、検討経緯は Issue・PR に置く。採否・保留や試作と実装済みの差を確認する。 |
| 何が保証されているか | 対象版の利用例・契約・実装・検査から実際の CI ジョブと配布物に戻る。開発スキルの更新だけで製品契約・必須検査・公開権限は変わらない。 |

## 製品ごとの入口

- **StructuralView と独立パッケージ Invariants** は [#16](https://github.com/Immutive/StructuralView/issues/16) と `python3 eng/dev.py resume --github` から始める。概念設計、利用場面、受入 ID を対象の実装・実行例に結び、`context --base origin/main` で逆引きする。人向けの一覧が必要なら `trace`、参照の区別が必要なら対象プロジェクトを確認して `trace --roslyn` を使う。文書の差分・静的参照・実行を区別する。Invariants の生成・診断・単独利用は実際のテストと配布対象で確認する。最後に `python3 eng/dev.py check handoff`。
- **ValueCollections** は [#7](https://github.com/Immutive/ValueCollections/issues/7) の現行欄、対象 Issue、契約と `python3 eng/validate.py --check` から始める。変更に応じて実パッケージの consumer、Analyzer の正常・誤用例、1.x と公開 1.0.0 の照合、性能証拠や Source Link を製品の手順で確認する。軽量検査だけではこれらを確認できない。

### PR の結果が見つからないとき

中央のチェックアウトで Python 3.10 以降と GitHub CLI の読み取りアクセスを使う。必要な PR だけを指定する。

```sh
python3 tools/evidence.py StructuralView 254
python3 tools/evidence.py ValueCollections 65 88
```

1件1行の JSON で、既存の `Refs`・`Closes` 行の番号、PR 作成から統合までの秒数、最終 head の `pull_request` と統合 SHA の main `push` を返す。対象は Verify または CI。添付の検証や公開ワークフローは別に確認する。未統合の push は null。再試行の経過はその試行の開始から run 更新までで、課金時間・全ジョブの延べ時間とは異なる。

`linked` は本文に当該 run の直接 URL があるかを示す。古い本文に参照行や URL がなければ Issue やコメントと突き合わせる。番号の対応は run から、欠ける場合はコミットに対応する PR から確かめる。番号を特定できない候補は保留する。取得失敗・競合・未確認・成功以外は終了値が非ゼロになる。新しい head、再試行、権限、通信を確認して再実行する。成功時も個別条件の充足・レビュー・統合可否は判定しない。

## 配置と更新

中央の `.agents/skills/immutive-development/SKILL.md` が正本。製品には同一内容の1ファイルと `AGENTS.md` の固定リンクを置く。利用者に配布する `skills/` と分離し、製品固有の拡張は製品の `AGENTS.md` からたどる。製品ビルド・検証・公開は中央への接続もスキルの読込みも必要としない。

| 経路 | 発見と障害時の扱い |
|---|---|
| リポジトリのスキルを読む Codex | 製品を開いた新規セッションで `immutive-development` を探す。中央だけの設置では別の製品に伝わらない。検出しなければ固定版を直接開く。 |
| GitHub Copilot、ChatGPT など | 製品内の固定ファイルをパス指定で読み、または対象コミットのファイルをコンテキストに渡す。自動検出や GitHub 接続は環境ごとに検証する。 |
| オフライン | 手元の製品版とそのコピーで対応範囲を確認する。未取得の方針・最新の進捗・CI は未確認。復旧後に main と未完了項目を再取得する。 |

更新時は中央の全履歴で次を実行する。採用済みとの本文差分と製品への影響を確認し、対象の版と配置を製品の通常 PR で一緒にレビューする。

```sh
path=.agents/skills/immutive-development/SKILL.md
rev=$(git log -1 --first-parent --format=%H origin/main -- "$path")
git show "$rev:$path"
git show "$rev:$path" | diff -u ../StructuralView/"$path" -
```

`AGENTS.md` の行頭を `[共通開発手順](https://github.com/Immutive/.github/blob/完全なSHA/.agents/skills/immutive-development/SKILL.md)` とする。差分がある場合は製品側の変更を確認してから更新する。古い版に戻すときも両方を同じ PR で戻す。既存監査はリンク、変更履歴、同一の製品 main コミットでの内容を照合する。未採用・旧版・不一致は調査対象。取得失敗は未確認として監査を失敗させる。[方針の採用判定と外部タスク](operations.md)は独立しており、スキルだけの変更で方針 PR は生成しない。

新製品もまず手元でこの手順を試し、製品側の進捗・検証入口と保証境界を定める。横断監査を加える時点で対象・進捗一覧・実際の workflow と方針反映先を確認する。外部タスクの対象・権限を暗黙に広げない。

## 改善を採用する根拠

[共通基盤の Issue](https://github.com/Immutive/.github/issues/5) または原因に近い製品 Issue で、過去の見逃し・指摘を修正前後で再現する。期待結果と対象 SHA を先に固定し、別の事例と隣接する正常例でも比較する。検出数・誤警告・所要時間・追加の保守を分母と欠測込みで残す。承認・新規要求・変更と、既存要求の不履行による再作業を区別する。コメント数や追加コミット数から人の介入や AI の過失を推定しない。観測のためだけに入力を求めない。

効果と維持費をレビューし、根拠が弱ければ任意に留める。重複や悪化が判明したら旧手順に戻す。製品固有の対策は製品に、繰り返す判断は手順に、決定的な検査は既存ツールに戻す。方針・権限・品質ゲートの変更は人の承認範囲を確認する。独立配布の必要と維持費に見合う効果が確認できた場合にリポジトリを分ける。
