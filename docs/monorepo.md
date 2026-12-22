# モノレポ移行時の共通方針の反映

[移行計画](https://github.com/Immutive/Immutive/issues/3) の P7。移行前は従来の2製品への自動反映を継続する。移行用の PR では固定したモノレポのコミットと照合する。組織の共通実装と更新対象を分離し、製品コードを実行しない。

## 試行と切替

1. 共通方針側の main の全履歴と移行先を別々に取得し、共通側で `python3 tools/monorepo.py ../Immutive --check` を実行する。現行の方針6箇所と品質実装2組を原典と照合。差分ゼロなら新規PRは不要。週次の外部照合は `IMMUTIVE_POLICY_TARGET` が `monorepo` の場合だけ稼働する。
2. 正式切替では旧反映タスクの新規受付を止め、進行中 PR と main の状態を確定する。旧監査の対象と反映トリガーを同時に移行する。共通側の policy/development.md または quality の4ファイル変更が main へ統合されたときのみ、1つの更新案を作る。両製品を別々の時期に移す場合は切替前に対象単位で新旧を分割し、重複する対象を有効にしない。
3. `python3 tools/monorepo.py ../Immutive` の差分、既存仕様、試験と未完了 Issue を確認する。自動化から受け取る評価 JSON には完全な base、sha、quality と design、implementation、tests、evidence、remaining、products を含める。products には structuralview、invariants、valuecollections、immutability への影響根拠をそれぞれ1行で記録する。
4. `--review review.json` で画面確認。正式切替と書き込み先の承認後のみ、同じ引数に `--apply` を加えると1件のドラフトを作る。再計算した差分だけを使用し、二重提出、古い評価、既存ファイルの独自変更を拒否する。組織側の main、移行先の main、既存ブランチ、既存 PR を照合。統合や配布は行わない。
5. CI、4製品の影響評価、統合コミットと週次監査を確認し、[追跡 Issue](https://github.com/Immutive/.github/issues/1) に記録する。障害時は新規受付を止め、未完了の更新を確認してから以前の対象に戻す。PR を無条件で閉じない。

## 対象外

共通の RC 発行処理は従来のリポジトリに限定されている。移行先による既存パッケージの利用権限、依存最低版の保護と承認環境を確認するまで、公開・削除は引き続き禁止する。GitHub Packages への登録可否と方針同期の稼働可否を分けて判定する。
