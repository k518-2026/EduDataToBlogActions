# 検査つきの論文づくり（週1本の再開用）

数字と結果の文はプログラムがデータから作り、言語モデルや人は「背景」と「考察」だけを書く。
投稿してよいのは、6つの層を全部通った論文だけ。**週1回の定期実行は止めてある**（手動実行のみ）。

## 過去の仕組みの穴（2026-12-28 に確認）

旧 `tools/check_numbers.py` は、数字が事実ファイルのどこかにあれば合格にしていた。次の6つの改変が全部素通りした。
国名の入れ替え、男女の逆転、数値の取り違え、相関の正負の反転、要約への架空の数値、ブログ本文への架空の数値。
投稿の前に検査を走らせる仕組みもなかった。

## 使い方

```
python -m verified_paper.gate lock <dataset_id>        # データを検証した後に1回
python -m verified_paper.gate build <article.json>     # 数字の節を作る
python -m verified_paper.review <article.json>         # 別のモデル（Ollama）の確認
python -m verified_paper.gate check <article.json>     # 6層の結果を見る
python -m verified_paper.gate approve <article.json>   # 利用者が読んでから
```

## 先行研究と新規性

- 文献は `references.json`（書誌と、要旨や本文からの引用文）。本文に書く文は `prior.py` の固定文だけで、言語モデルは書かない。
- どの論文にも海外3本以上、日本1本以上が必要。足りないと第1層で止まる。
- `python -m verified_paper.gate verify-refs x` で、海外は Crossref の記録、日本は公開ページと照合する（通信が必要。自動実行には入っていない）。
- 「本研究の新規性」の節はプログラムが作る。引いた文献と比べた範囲の新しさであり、ほかに研究がないことは確認していない。

## 図と比較表

- 散布図（回帰直線と95%信用区間の帯、男女差と差の大きさの2枚組）は `figure.py` が作り `figures/` に置く。
  帯は情報のない事前分布を置いた回帰の計算で、相関係数の事前分布とは別（図の説明にも書く）。
- 図は `gate build` で作り直す。データと合わない図、記録と違うファイルは第2層で止まる。
- 頻度論とベイズの比較表は `table` の節（数字の節）。

## 投稿

```
python -m verified_paper.post --dry-run   # 次に送る論文を表示するだけ
python -m verified_paper.post --preview 001_pisa2025_gender_gap.json   # 承認前の確認用。必ず下書き、台帳に記録しない
python -m verified_paper.post             # 承認済みで未投稿の1本を送り、posted.json に記録
```

GitHub では `.github/workflows/verified_paper.yml` を手で実行する（dry run が初期値）。
投稿状態はリポジトリ変数 `PAPER_POST_STATUS`（未設定は下書き）。定期実行は、了承後に `schedule` のコメントを外す。

## ベイズ分析

- 相関係数のベイズファクター。事前分布は -1〜1 に引き伸ばした Beta(1/κ, 1/κ)。主分析は κ=1、頑健性は κ=1/3、1/2、1.5、2。
- 計算は `bayes.py`（Hotelling の正確な分布）。検算は `gate.py`（Jeffreys の積分表示、標準ライブラリのみ）。
- 2026-12-28 に JASP 同梱の R（BayesFactor 0.9.12.4.8 の correlationBF）とも比べ、2組×5つの κ の両側・片側が一致した（この比較は自動検査には入っていない）。
- 旧 `src/analyzer.py` のベイズファクターは別の近似式で、値が違う（符号つきの差で 5.91、今回は 8.90）。使わない。

## データの出どころ

- 取得元の URL は `sources.json`。論文の「データの取得元」の節はここから作る。
- 公表元の原本からプログラムで作り直せないデータ、公式サイトでない URL のデータは、第1層で止まる。
- 新しいデータを足すときは、作り直す関数を `gate.py` の `BUILDERS` に登録する。

## できないこと

- 公表元の表そのものの誤りや、データの作り方の誤りは、指紋では分からない（作り直しの検査は `tests/test_catalog_from_source.py`）。
- 「何と何を比べるか」という問いの立て方の誤りは、機械では止まらない。最初の見本では、
  男女差の符号つきの値の相関を「差の大きさ」の話にしかけて、人（作成者）が直した。
- 文章の節の確認役も言語モデルで、見落とす。最後は人が読む。
- 型は「国・地域の得点差」の1つだけ。
