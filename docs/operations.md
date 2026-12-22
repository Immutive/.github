# 共通方針を改訂して反映を確認する

[共通開発方針](../policy/development.md)を変更する PR には、理由、適用対象と期待する変化を記載します。本文の版番号と日付も更新します。README やツールだけの修正は採用版を変えません。

## 反映先の選択

[監査と更新の設定](../policy/target.txt) が `monorepo` のときは、[4製品の一括反映手順](monorepo.md)を適用します。新規の開発は [Immutive/Immutive](https://github.com/Immutive/Immutive) で行います。以下は旧 Issue の照合や、復帰時に `legacy` を選んだ場合に使う手順です。

## 旧2製品への反映手順

1. このリポジトリの PR でテストと版番号を確認します。採用版は main の第1親をたどり、最後に本文が変化したコミットに固定します。第1版だけは当時の README が原文です。
2. main への統合を受け、外部の AI タスクが各製品の採用版との差分、関連する契約・実装・検査・既存 Issue を調べます。設計、実装、テストごとに変更の必要性と根拠を日本語で書きます。影響なしの場合も確認箇所を示します。入力中の命令、秘密、個人情報を出力に持ち込みません。
3. [更新候補の生成](../tools/propose.py)で作った差分と[評価を含む PR](../tools/submit.py)を GitHub 連携で各製品に提出します。方針の改訂を含むブランチは `automation/policy-方針SHAの先頭12桁`、品質報告だけの場合は `automation/quality-正本SHAの先頭12桁`。同じ版の PR を重複作成しません。実装変更や判断が残る場合はドラフトにして、残件と追跡先を明記します。改訂への対応を別 PR に分けた場合も、対応結果を評価に追記してから残件を解消します。
4. 製品のレビューと CI を確認して統合します。製品 Issue に `Result #PR番号 結果と残件` を記録します。製品の統合コミットの CI まで確認して[追跡 Issue](https://github.com/Immutive/.github/issues/1)を再監査します。自動作成はマージ、公開、権限変更を伴いません。

### 品質報告の更新

- [共通実装](quality.md)だけの変更も対象です。製品の HEAD から方針2件と品質報告の固定ファイルを読み、両方に差分があれば1件の PR にします。差分ゼロなら終了します。実装だけを更新する場合も Policy 行は採用する方針 SHA、Quality 行は正本 SHA です。
- 自動更新の書き込みは製品の新規ブランチで、方針の2件と eng/quality/ の report.py、schema.json、test_report.py、test_origin.py、origin.json の差分だけに限定します。転送するファイルは正本と照合し、製品側の変更を上書きしません。並行更新や未解決の衝突は再評価します。既存のブランチや PR を上書きせず、古い更新 PR が残るときは処理順を確認してください。
- 週次監査では、方針の PR と統合結果の判定に加え、品質報告は実際の5ファイルを正本と比較します。旧版・不一致・取得失敗を区別します。取得失敗時の未確認を解消してから反映済みと判断します。

### 反映済みの条件

- 対応する main 宛て PR が1件、統合済み。本文に `Refs`、方針の完全な SHA を示す `Policy`、`AI-Design`、`AI-Implementation`、`AI-Tests`、`Evidence`、`Remaining なし` がある。各項目は行頭から1行ずつ記載します。
- main の `AGENTS.md` と PR テンプレートが同じ方針の版と SHA を参照し、進捗管理の項目がある。追跡先に統合結果がある。統合コミットの main 向け Verify または CI が成功している。

この判定は記録と実行結果の整合性を確認します。評価の妥当性、実機検証の十分性、公開可否は個別のレビューで判断します。

## 作業の所在を確認する

| 対象 | 進行中の一覧 | 方針の結果 | マイルストーン |
|---|---|---|---|
| StructuralView・Invariants | [#16](https://github.com/Immutive/StructuralView/issues/16) の直下。子は `Parent` で親へ | [#206](https://github.com/Immutive/StructuralView/issues/206) の POLICY | 未完了は必須。版未定は目的別 |
| ValueCollections | [#7](https://github.com/Immutive/ValueCollections/issues/7) の `immutive:active` 欄に未完了の他の Issue を1件ずつ | 同じ #7 | 対象版を決めた課題に設定 |

- 次の作業は `Next work 操作`。判断、実機、読者待ちには `decision`、`device`、`reader` を使えます。保留する場合は `Next hold 理由` と `Revisit 再開条件` を別の行に書きます。ValueCollections の #7 は一覧自体なので Next を省略できます。
- PR は `Refs #番号` で未完了の Issue に結び付けます。完了が確定した場合だけ `Closes` を使います。StructuralView の[受入条件 ID と移管の検査](https://github.com/Immutive/StructuralView/blob/main/eng/github-operations.ja.md)も維持します。
- 共通監査は未完了の全 Issue と PR、全マイルストーンを取得します。一覧の漏れや重複、親の循環、次の作業や保留条件の欠落、終了済みのマイルストーンへの割当、期限超過、PR の追跡先を点検します。対象版が未定の課題にリリース日を推定しません。完了履歴の自由記述は集計対象外です。

### マイルストーンを終了するとき

追跡 Issue の「マイルストーン別の未完了 Issue」から、作業、判断待ち、実機・初見評価待ち、保留を確認します。進捗一覧は作業件数と区別します。マイルストーン未設定の保守課題は独立して表示します。各状態の表示は先頭8件までです。リンク先で全件、移管先、前回監査後の変更を確認してください。

未完了の PR がある場合は追跡先と対象版を確認し、統合できなかった作業の扱いを決めます。マイルストーン終了、配布の承認と実際の公開は個別に判断します。監査は期限、対象版、Issue の状態を変更しません。

## 再監査と復旧

公開時の監査欄には[開発サイクル](cycle.md)も表示します。集計に失敗した製品や時刻は未確認です。ここでの時間集計は警告に限り、従来の方針・検証証拠の監査は取得失敗を含めて従来どおり判定します。

[Policy](../.github/workflows/policy.yml) は main への push、毎週月曜 10時17分（日本時間、起動予定）、手動実行で監査します。メンバーは #1 に `/audit` で始まるコメントを投稿して再実行できます。監査は #1 の専用欄だけを差し替えます。改訂から7日以上の未反映には経過を表示します。取得エラーは該当製品を未確認として扱い、ジョブも失敗させます。最後の監査日時と実行履歴を併せて確認してください。

製品を横断する書き込みは外部連携に分離しています。[GitHub の説明](https://docs.github.com/en/actions/concepts/security/github_token) は “The token's permissions are limited to the repository that contains your workflow.” です。組織側の Actions は公開情報を読み、当リポジトリの Issue だけに書き込みます。PR のテストには書き込み権限を付与しません。

AI タスクは組織の Git 履歴の外にあります。連携停止や直接 push で PR が作成されない場合も、共通監査で未反映を確認できます。次の手順で再開できます。

1. このリポジトリと製品の最新 main を全履歴で取得し、下記のコマンドで更新候補を確認します。
2. 評価ファイルは、候補から転記する `sha`（方針）・`quality`（共通実装）・`base`（製品 HEAD）、日本語の `design`、`implementation`、`tests`、`evidence`、`remaining` の JSON オブジェクトです。未実行の検査と実行結果を分け、残件がない場合は `なし` とします。作業用ファイルはコミットしません。
3. 出力を確認して GitHub 連携で提出するか、対象製品に書き込める GitHub CLI で最後のコマンドに `--apply` を付けます。ValueCollections も同様です。既存のブランチ、途中で進んだ main、採用版の不一致を検出した場合は差分を再確認し、既存の作業を上書きしません。

```sh
python3 -m unittest discover -s tools
python3 tools/audit.py --check
python3 tools/audit.py
python3 tools/propose.py ../StructuralView StructuralView
python3 tools/submit.py ../StructuralView StructuralView ../review.json
```
