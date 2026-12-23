# 製品別の採番と公開

[開発方針](../policy/development.md)の配布規則。採用状況と未確認の範囲は [#17](https://github.com/Immutive/.github/issues/17)、容量と方式比較は[評価結果](release-evaluation.md)を参照する。

**製品別の新しいタグを push することで、その製品・版の GitHub Release 公開を承認する。** 対象は Immutive/Immutive の `main` に取り込んだコミットに限る。CI が検証後に自動公開する。NuGet.org への送信は別途承認する。

| 採番・承認単位 | NuGet ID | タグ |
|---|---|---|
| StructuralView | Immutive.StructuralView とその .Validation、.Editing、.Blazor、.WinForms、.Wpf | `structuralview/vX.Y.Z` |
| Invariants | Immutive.Invariants | `invariants/vX.Y.Z` |
| ValueCollections | Immutive.ValueCollections | `valuecollections/vX.Y.Z` |
| Immutability | Immutive.Immutability | 現在は `immutability/v1.0.0-preview.1` のみ |

同梱する生成器と Analyzer は親と同じ版にする。別製品から内部型を呼び出さない。共有ソースを変更した場合は全コンパイル先を評価する。既存タグは移動しない。旧単独リポジトリの `vX.Y.Z` は当時の記録として残し、移行や一覧非表示・非推奨化を理由に版番号を再利用しない。

## タグから GitHub Release を公開する

1. [製品台帳](https://github.com/Immutive/Immutive/blob/main/eng/products.json)で対象の ID とタグ形式を確認し、版と日英の変更点を `main` に反映してからタグを push する。製品・版ごとに Release は1件とし、タイトルは「製品名 版番号」とする。
2. CI がタグのコミットからパッケージを作り、Linux と Windows で製品を検証する。ビルド定義、nuspec、実際の ID・版・依存下限・対象環境を照合し、独立した利用側で復元して動作を確認する。原本の SHA-256、コミットと[品質記録](quality.md)を対応付ける。
3. 全検査の合格後、[公開処理](https://github.com/Immutive/Immutive/blob/main/docs/release-route.md)が一時的な下書きに検証済みのファイルを添付する。タグの参照先と添付物の過不足を確認し、全件を再取得して SHA-256 が原本と一致したら、その下書きを自動公開する。再ビルドしない。
4. 公開後に配布元から再取得して照合し、結果を記録する。プレリリースを含む公開版のドキュメントを GitHub Pages に掲載する。導入先には製品別の Release を使い、全製品共通の `/releases/latest` は使わない。

通常の PR と候補の検査には配布権限を与えない。必須検査の失敗、証拠の欠測、対象外のファイルや不一致があれば公開を止める。公開済みのファイルは差し替えない。

リリースノートには対象者、更新する理由、破壊的変更と移行方法、必要な依存版、既知の制約、未確認項目、版に対応するガイドと品質報告を示す。比較の起点には同じ製品の直前の安定版を使う。

[Immutive.Immutability 1.0.0-preview.1](https://github.com/Immutive/Immutive/issues/16) はプレリリースとして公開する。`.nupkg` は GitHub Release の添付でのみ配布し、GitHub Packages と NuGet.org には送信しない。初回安定版の採否と互換性の基準は別途決める。

## 更新を判断する

- 初回安定版前は 0.x 方針に従う。初回安定版の採否と以後の保証範囲・比較元を製品別に定める。安定版以降、同じグループの変更のうち最大の影響を採用する。互換性のある修正は PATCH、互換性のある機能追加は MINOR、保証する API・振る舞い・診断・対応環境の破壊的変更は MAJOR とし、移行手順を示す。バージョン更新だけの差分を次回採番の原因にしない。
- 文書や CI のみの変更で自動配布しない。同梱文書を届ける必要がある場合は配布物の変更として記録する。製品内では全 ID の同じ版を検証・配布し、変更なしの ID についても検証結果を残す。
- 依存の下限と製品の現在版を別に記録する。Validation が必要とする Invariants の最低版を独立して確認する。下限、一つ上の候補、保証対象の公開版を使い、生成、復元、再ビルド、既存バイナリ、実行結果を確認する。候補同士の組み合わせを公開版の互換性実績に含めない。単に新しい版が出たという理由で下限を上げない。
- 例えば Blazor のみの不具合修正なら6件を PATCH 更新する。単独で利用できる Invariants の修正は1件のみ更新する。Validation が新しい API を必要とするなら Invariants を先に承認・配布してから下限を更新し、StructuralView も別途検証・承認する。

## NuGet.org に送信する

1. 送信先、製品、版、検証済み原本の SHA-256 を指定して明示的な承認を得る。GitHub Release の公開だけでは送信しない。再ビルドせず、Trusted Publishing で依存順に送信する。
2. 途中で止まったら、公開済みの各 ID の版、署名、所有者と署名以外の内容を原本と照合し、一致したものを除く。検索への反映待ちと不在を区別し、確定しない場合は中断する。重複エラーを無条件に無視しない。
3. 再取得して実アプリと対応する品質報告を確認し、取得元のハッシュと結果を記録する。GitHub Release と NuGet.org の公開状態は別々に表示し、NuGet.org での取得を確認した版だけに導入先を案内する。

## GitHub Packages の RC を直近10世代に保つ

- 外部テスターに認証付きの配布が必要な場合だけ、一意の RC を非公開で登録する。初回送信前に[容量・アクセス条件](release-evaluation.md)、権限の継承先、予算、保持数と削除担当を確認する。下記の保持規則以外の削除や課金設定の変更は行わない。RC の版を書き換えて正式版に流用しない。
- 製品側の `github-packages.yml` から、固定した [共通ワークフロー](../.github/workflows/rc-retention.yml) と [実装](../tools/rc_delivery.py) を呼ぶ。通常の PR と手動の既定操作では候補だけを検証する。登録する場合は対象の main、製品、`X.Y.Z-rc.N`（X と N は1以上）、使用量・予算、アクセス範囲、依存下限を確認する。手動で登録と10世代保持を承認した場合のみ `PRIVATE-RC-10` を入力する。ブランチ制限や承認者を追加する場合は環境 `github-packages-rc` を使う。NuGet.org とその認証は使わない。
- GitHub Packages の非公開 NuGet のみを対象とする。初回は[既定の非公開設定](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-nuget-registry)を前提に組織の設定を確認し、登録後に非公開・所有者・リポジトリの関連付けを再確認する。既存の対象が公開・内部限定・別所有者・別リポジトリなら停止する。通常の Actions 成果物はレジストリのアクセス制御とは別扱いで、公開リポジトリでは利用者がダウンロードできる。秘密を含めない。
- 同一の検証済み候補を依存順に登録し、再取得した全ファイルの SHA-256 を照合する。既存版の内容が異なれば停止する。成功時の全ページの一覧を次のジョブに渡し、[製品ごとに10世代](../tools/rc_retention.py)を残す。StructuralView は6件で1世代、他の2製品は各1件で1世代。揃った時刻が新しい順で、同時刻で境界を判別できない場合は停止する。対象は正規の RC 表記だけで、正式版・他のプレリリース・別製品は削除しない。保持中の Validation RC が参照する Invariants が外れる場合は、原則として新しい Invariants の登録前に停止する。Validation 側の更新と世代交代を先に行う。削除の直前にも参照を照合する。Validation の一覧が未作成または権限不足で参照できない場合も依存なしと判定せず停止する。
- 各版の削除直前にリストを再取得する。登録の一部失敗、照合不一致、権限不足、登録件数の不一致、予期しない変更では停止する。[GitHub の権限仕様](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages)を確認する。削除には対象の管理権限が必要。失敗時は一時的に10世代を超え得る。反映後、同じ実行で失敗したジョブだけを再実行する。登録では一致した原本を省き、整理では元の一覧で選んだ未削除分だけを再試行する。元の記録がなければ自動で削除対象を推測しない。
