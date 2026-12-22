# Immutive の開発

[共通開発方針](policy/development.md)で、版ごとの保証範囲、設計と検証、作業の追跡方法を定めています。

| やりたいこと | 参照先 |
|---|---|
| 配布対象と採番を決め、公開前に試す | [製品別の公開方針](docs/releases.md) ・ [履歴・容量評価](docs/release-evaluation.md) ・ [適用状況 #17](https://github.com/Immutive/.github/issues/17) |
| 開発サイクルと検査の待ち時間を見直す | [改善の進め方](docs/cycle.md) ・ [40件の基準](docs/cycle/history.md) ・ [評価と採否 #14](https://github.com/Immutive/.github/issues/14) |
| 仕様の根拠を点検し、見逃しと負担を測る | [判別例とレビューの手順](docs/development.md#仕様の妥当性を確かめる) ・ [履歴比較](docs/review/README.md) ・ [追跡 #12](https://github.com/Immutive/.github/issues/12) |
| 作業を再開して要求から検証結果をたどる | [開発スキル](.agents/skills/immutive-development/SKILL.md) ・ [製品での使い方と更新](docs/development.md) ・ [改善の追跡](https://github.com/Immutive/.github/issues/5) |
| 4製品の開発・新規 Issue | [Immutive/Immutive](https://github.com/Immutive/Immutive) ・ [引継ぎ](https://github.com/Immutive/Immutive/blob/main/docs/backlog.md) |
| StructuralView・Invariants の開発を始める | [開発手順](https://github.com/Immutive/Immutive/blob/main/products/StructuralView/AGENTS.md) ・ [旧ロードマップ](https://github.com/Immutive/StructuralView/issues/16) |
| ValueCollections の開発を始める | [開発手順](https://github.com/Immutive/Immutive/blob/main/products/ValueCollections/AGENTS.md) ・ [旧進捗](https://github.com/Immutive/ValueCollections/issues/7) |
| 品質報告書の検査と共通実装を更新する | [品質保証・実装の正本](docs/quality.md) ・ [適用計画と試行結果](https://github.com/Immutive/.github/issues/8) |
| 方針を改訂し、製品への影響を確認する | [改訂・監査の手順](docs/monorepo.md) ・ [更新 PR の生成](tools/monorepo.py) |
| 未反映や管理漏れを調べる | [共通の追跡 Issue](https://github.com/Immutive/.github/issues/1) ・ [監査の実行履歴](https://github.com/Immutive/.github/actions/workflows/policy.yml) |

採用版はモノレポの開発手順と PR テンプレートで固定します。製品別の検査・採番・配布判断を維持します。
