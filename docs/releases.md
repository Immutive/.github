# 製品別の採番と公開

[開発方針](../policy/development.md)の配布規則。採用状況と未確認の範囲は [#17](https://github.com/Immutive/.github/issues/17)、容量と方式比較は[評価結果](release-evaluation.md)を参照する。

| 採番・承認単位 | NuGet ID | 新方式のタグ |
|---|---|---|
| StructuralView | Immutive.StructuralView とその .Validation、.Editing、.Blazor、.WinForms、.Wpf | `structuralview/vX.Y.Z` |
| Invariants | Immutive.Invariants | `invariants/vX.Y.Z` |
| ValueCollections | Immutive.ValueCollections | `valuecollections/vX.Y.Z` |
| Immutability | Immutive.Immutability | `immutability/vX.Y.Z`（予約。下記のプレビュー1版を除きリハーサルのみ） |

同梱する生成器と Analyzer は親と同じ版にする。過去のタグを移動しない。[モノレポの台帳](https://github.com/Immutive/Immutive/blob/main/eng/products.json) で配布集合とタグを確認し、ビルド定義、実際の nuspec、配布するファイルを突き合わせる。別製品から内部型を呼び出さない。共有ソースを変更した場合は全コンパイル先を評価する。リポジトリの分割や統合で版をリセットしない。

## GitHub Releases を製品別の配布記録にする

- 安定版は製品・版ごとに1件を作る。タイトルは「製品名 X.Y.Z」、タグは上表の製品別タグを使う。旧単独リポジトリの `vX.Y.Z` は当時の記録として保持する。旧版の一覧非表示・非推奨化によって版番号を再利用しない。RC は下記の非公開経路に限定する。
- 変更点を利用者の視点で日英で記す。対象者、更新する理由、破壊的変更と移行方法、必要な依存版、既知の制約、未確認項目、版に対応するガイドと品質報告を示す。変更比較の起点には同じ製品の直前の安定版を使う。全製品の最新を表すタグや `/releases/latest` を製品の導入先にしない。
- [配布候補の準備と確認](https://github.com/Immutive/Immutive/blob/main/docs/release-route.md)で検査した原本一式、製品別の台帳、ハッシュ、パッケージごとの品質記録を対応付ける。公開前の下書きで、承認したコミット・タグ案・資産の過不足を照合する。公開後は再取得して照合する。誤った公開物を差し替えない。
- GitHub Release と NuGet.org の公開状態を別々に表示する。NuGet.org への案内は公開後の取得確認が済んだ版だけに付ける。下書きの生成、タグの作成、Release の公開、NuGet.org への送信はそれぞれ区別する。モノレポの現在の自動化は候補作成・検査まで。

### Immutability の初回プレビュー

[Immutive.Immutability 1.0.0-preview.1](https://github.com/Immutive/Immutive/issues/16) に限り、検証済みの `.nupkg` を Immutive/Immutive の GitHub Release に添付して試用向けに配布できる。初回安定版の採否と互換性の基準は別途決める。RC の非公開規則は維持し、このプレビューでは GitHub Packages、NuGet.org、Pages への公開を行わない。

1. 下記の公開前検査を行い、検証した `main` の完全なコミット SHA を `target_commitish`、タグ案 `immutability/v1.0.0-preview.1` を `tag_name` として、`draft=true`、`prerelease=true` の下書きを作る。既存の同名タグがあれば停止する。公開承認前にタグを作成しない。
2. 下書きの日英の説明、対象 SHA、タグ案、添付原本、SHA-256 と品質記録を照合し、この版の公開について明示的な承認を得る。承認後に同じ SHA でタグを作成し、同じ下書きをプレリリースとして公開する。公開後にタグの参照先と再取得した添付物を照合する。

## 更新を判断する

- 初回安定版前は 0.x 方針に従う。初回安定版の採否と以後の保証範囲・比較元を製品別に定める。安定版以降、同じグループの変更のうち最大の影響を採用する。互換性のある修正は PATCH、互換性のある機能追加は MINOR、保証する API・振る舞い・診断・対応環境の破壊的変更は MAJOR とし、移行手順を示す。バージョン更新だけの差分を次回採番の原因にしない。
- 文書や CI のみの変更で自動配布しない。同梱文書を届ける必要がある場合は配布物の変更として記録する。製品内では全 ID の同じ版を検証・配布し、変更なしの ID についても検証結果を残す。
- 依存の下限と製品の現在版を別に記録する。Validation が必要とする Invariants の最低版を独立して確認する。下限、一つ上の候補、保証対象の公開版を使い、生成、復元、再ビルド、既存バイナリ、実行結果を確認する。候補同士の組み合わせを公開版の互換性実績に含めない。単に新しい版が出たという理由で下限を上げない。
- 例えば Blazor のみの不具合修正なら6件を PATCH 更新する。単独で利用できる Invariants の修正は1件のみ更新する。Validation が新しい API を必要とするなら Invariants を先に承認・配布してから下限を更新し、StructuralView も別途検証・承認する。

## 公開前に確認する

1. 通常の PR は配布権限を持たない。隔離したローカルフィードに候補を作り、期限を設定した Actions 成果物で必要な環境へ渡す。版番号だけで候補を特定しない。外部テスターに認証付きの配布経路が必要なときだけ、[容量・アクセス条件](release-evaluation.md)を確認して承認した一意の RC を GitHub Packages に登録できる。初回送信前に、公開範囲、継承先、残枠、予算、保持数と削除担当を確認する。下記のRC保持規則に基づく版の整理以外に、削除や課金設定の変更は行わない。
2. ID、版、タグ、コミット、SHA-256、依存下限、対象環境と[品質報告](quality.md)を照合する。検査の失敗・必須証拠の欠測・対象外の混入で停止する。RC の版を正式版に書き換えて流用しない。正式版の原本を一度だけ作り、検証を通した同じファイルを保管する。
3. GitHub Release と NuGet.org への送信はそれぞれ明示的な承認が必要。公開先、製品、版と検証済みハッシュを固定する。公開ジョブで再ビルドしない。NuGet.org は Trusted Publishing を利用する。検査成功、タグ作成、GitHub Packages への登録だけでは NuGet.org へ送信しない。
4. 依存順に送信する。途中で止まったら、公開済みの各 ID の版、署名、所有者と署名以外の内容を原本と照合し、一致したものを除く。検索への反映待ちと不在を区別し、確定しない場合は中断する。古いファイルの置換や重複エラーの無条件無視は禁止。配布後に再取得して実アプリと対応する品質報告を確認し、各取得元のハッシュと結果を記録する。

## GitHub Packages の RC を直近10世代に保つ

- 製品側の `github-packages.yml` から、固定した [共通ワークフロー](../.github/workflows/rc-retention.yml) と [実装](../tools/rc_delivery.py) を呼ぶ。通常の PR と手動の既定操作では候補だけを検証する。登録する場合は対象の main、製品、`X.Y.Z-rc.N`（X と N は1以上）、使用量・予算、アクセス範囲、依存下限を確認する。手動で登録と10世代保持を承認した場合のみ `PRIVATE-RC-10` を入力する。ブランチ制限や承認者を追加する場合は環境 `github-packages-rc` を使う。NuGet.org とその認証は使わない。
- GitHub Packages の非公開 NuGet のみを対象とする。初回は[既定の非公開設定](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-nuget-registry)を前提に組織の設定を確認し、登録後に非公開・所有者・リポジトリの関連付けを再確認する。既存の対象が公開・内部限定・別所有者・別リポジトリなら停止する。通常の Actions 成果物はレジストリのアクセス制御とは別扱いで、公開リポジトリでは利用者がダウンロードできる。秘密を含めない。
- 同一の検証済み候補を依存順に登録し、再取得した全ファイルの SHA-256 を照合する。既存版の内容が異なれば停止する。成功時の全ページの一覧を次のジョブに渡し、[製品ごとに10世代](../tools/rc_retention.py)を残す。StructuralView は6件で1世代、他の2製品は各1件で1世代。揃った時刻が新しい順で、同時刻で境界を判別できない場合は停止する。対象は正規の RC 表記だけで、正式版・他のプレリリース・別製品は削除しない。保持中の Validation RC が参照する Invariants が外れる場合は、原則として新しい Invariants の登録前に停止する。Validation 側の更新と世代交代を先に行う。削除の直前にも参照を照合する。Validation の一覧が未作成または権限不足で参照できない場合も依存なしと判定せず停止する。
- 各版の削除直前にリストを再取得する。登録の一部失敗、照合不一致、権限不足、登録件数の不一致、予期しない変更では停止する。[GitHub の権限仕様](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages)を確認する。削除には対象の管理権限が必要。失敗時は一時的に10世代を超え得る。反映後、同じ実行で失敗したジョブだけを再実行する。登録では一致した原本を省き、整理では元の一覧で選んだ未削除分だけを再試行する。元の記録がなければ自動で削除対象を推測しない。
