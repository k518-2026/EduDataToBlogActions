# EduDataToBlogActions

kouynu のサイト（WordPress.com）へ、次の2つを GitHub Actions から投稿するリポジトリです。
投稿のときに言語モデルは呼びません。書き溜めて検査したものを、順に送るだけです。

| 投稿するもの | いつ | 今の状態 | ワークフロー | 説明 |
|---|---|---|---|---|
| 数学史の記事（1日1本） | 毎朝 07:17（日本時間） | **公開** | `math_history.yml` | [mathhistory/README.md](mathhistory/README.md) |
| 公開データの論文（週1本） | 毎週金曜 07:23（日本時間） | **下書き** | `verified_paper.yml` | [verified_paper/README.md](verified_paper/README.md) |

GitHub の定期実行は、混み具合で遅れることがあります。

## 公開データの論文（`verified_paper/`）

以前の仕組みは、誤った内容の論文を作ってしまいました。今の仕組みは次の6層を全部通った論文だけを送ります。

1. データ：公表元の原本から作り直せて、指紋が一致する。先行研究は海外3本以上と日本1本以上
2. 数字の節：データからプログラムが作った文と完全に一致する
3. 検算：別の計算方法でも同じ値になる
4. 文章の節（背景・考察）：数値、国名、言い切り、因果の言葉がない
5. 独立した確認：書き手とは別の言語モデルが1文ずつ調べる（わざと混ぜた誤りを見抜けることも確かめる）
6. 人の承認：承認したあとで中身が変わると無効になる

承認されていない論文は送りません。承認済みで未投稿のものがなければ、何も送りません。

今ある論文は、PISA 2025 の平均得点を国・地域の次の特徴と比べたものです（3群の比較と相関・回帰、頻度論とベイズ統計）。

| ファイル | 比べる特徴 |
|---|---|
| `004_pisa2025_gdp.json` | 一人当たりGDP |
| `005_pisa2025_escs.json` | 家庭の社会・経済・文化的背景（ESCS）の平均 |
| `006_pisa2025_statehistory.json` | 国家の歴史の長さ |
| `007_pisa2025_escslink.json` | 家庭背景と得点の結びつきの強さ |
| `008_pisa2025_inclusion.json` | 学校の社会的な混ざり具合 |
| `009_pisa2025_escsvar.json` | 家庭背景のばらつき |

国・地域の集計値の分析なので、因果関係も、生徒一人一人のことも分かりません。

### 論文の形の PDF と査読レポート

手元の PC（LuaLaTeX が必要）で作ります。公開はしません。出力先の `verified_paper/pdf/` はリポジトリに入れません。

```powershell
python -m verified_paper.factcheck
```

```powershell
python -m verified_paper.pdf
```

査読レポートは自動の検査と AI の確認をまとめたもので、人の研究者による査読ではありません。

## 投稿の設定

| 種類 | 名前 | 内容 |
|---|---|---|
| Secret | `WP_POST_EMAIL` | WordPress の「メールで投稿」のアドレス |
| Secret | `SMTP_USER`、`SMTP_PASS` | 送信用のメールアカウントとアプリ パスワード |
| Secret（任意） | `SMTP_HOST`、`SMTP_PORT` | 未設定なら Gmail |
| 変数 | `MATH_POST_STATUS` | 数学史。`publish` で公開、未設定は下書き |
| 変数 | `PAPER_POST_STATUS` | 論文。`publish` で公開、未設定は下書き |

## 使っていないもの

次のコードは以前の「公開データの報告・論文の自動作成」のものです。定期実行は止めてあり、今の投稿には使いません。

- `src/`、`queue/`、`reports/`、`data/posted_reports.json`、`tools/check_numbers.py`
- `.github/workflows/daily_report.yml`（手動実行のみ。`WP_PUBLISHING_PAUSED` が `true` のあいだは送らない）

`data/source/` の原本と `tools/build_*.py` は、今の論文のデータづくりにも使います。原本の取得元は [data/source/README.md](data/source/README.md) にあります。
国家の歴史の原本は再配布の条件が書かれていないためリポジトリに入れず、実行のたびに公開元から取得して指紋を照合します。

## テスト

```powershell
python -m pytest -q tests
```

```powershell
python mathhistory/test_post.py
```

## ライセンスと利用条件

コードは MIT ライセンスです。データの利用は、各提供元（OECD、IEA、文部科学省、UNESCO、世界銀行、Borcan・Olsson・Putterman）の条件に従ってください。
