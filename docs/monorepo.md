# 共通方針の反映と監査

[共通方針の正本](../policy/development.md) ・ [反映先](../policy/target.txt) ・ [移行記録](https://github.com/Immutive/Immutive/issues/3) ・ [監査記録](https://github.com/Immutive/.github/issues/1)

4製品への適用を Immutive/Immutive の1件の更新 PR で管理する。組織側は改訂と採用状況を管理し、製品の検査・採番・配布判断は製品側で維持する。設定は `monorepo` または `legacy` を1行だけ記録する。未設定、未知の値、複数の値はエラー。監査と提案の書き込み先を同じ設定で選択する。

## 改訂を反映する

1. 共通側の main にマージされた PR で policy/development.md、.agents/skills/immutive-development/SKILL.md または quality の report.py・schema.json・test_report.py・test_origin.py が変わったとき、外部タスク「Immutive 共通方針の製品反映」が反映先の設定と変更箇所を再確認する。
2. 両方の main を全履歴付きで取得する。共通側で `python3 -B tools/monorepo.py ../Immutive --check` を実行し、方針6箇所、開発手順2組、品質報告の実装と出所2組を照合する。差分がなければ新規 PR は不要。旧版が正本の第1親の履歴になければ停止する。移行先のコードは実行しない。
3. `python3 -B tools/monorepo.py ../Immutive` で候補を読み、既存の規約・実装・試験・未完了 Issue を確認する。評価 JSON には完全な base、sha、skill、quality と design、implementation、tests、evidence、remaining、products を記録する。products に structuralview、invariants、valuecollections、immutability の各製品への影響と根拠を1行ずつ記載する。
4. 同じコマンドに `--review review.json` を指定して内容を検査する。両 main の先端と未処理 PR を再確認し、承認された連携または `--apply` のいずれか一方で、新しいブランチとドラフト PR を1件だけ作成する。評価のずれ、独自の変更、二重提出は拒否する。新規ブランチは automation/adopt- に方針・品質・開発手順の各 SHA の先頭12文字をハイフンで連結する。
5. 対象 PR の統合、実際の main の検査と残件を確認し、[製品側の追跡先](https://github.com/Immutive/Immutive/issues/3) に記録する。未完了の検査を合格扱いしない。自動同期はマージ、公開、パッケージの登録・削除、権限の変更を行わない。

## 監査

[Policy](../.github/workflows/policy.yml) は週次、main への反映、手動実行と承認済みの再監査依頼で、設定した一方だけを監査する。追跡 Issue #1 の既存の監査欄だけを更新する。未反映や未処理の更新 PR があれば要確認とする。開発サイクルはモノレポの products.yml を対象とする。人の読解時間、製品別の速度差を直接測定するものではない。

[読み取り専用の検査](../.github/workflows/monorepo-policy.yml) では、共通側の PR は移行先 main と比較して更新対象を表示する。手動実行も書き込まない。旧製品の未完了作業は[引継ぎ一覧](https://github.com/Immutive/Immutive/blob/main/docs/backlog.md)から確認する。旧リポジトリ固有の Issue 書式は新規作業に適用しない。

## 復帰

誤った反映先、二重起動、検査漏れを検出したら外部タスクを一時停止し、作成済みの更新 PR と main の差分を確認する。復帰が必要なら、監査先の設定を `legacy` に戻す PR を確認し、外部タスクの対象も元の2製品に戻してから片方の経路だけを再開する。[旧手順](operations.md)を参照する。既存の PR を自動終了せず、タグと配布済み成果物を保持する。
