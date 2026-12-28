# 検査つきの論文づくり（週1本の再開用）

数字と結果の文はプログラムがデータから作り、言語モデルや人は「背景」と「考察」だけを書く。
投稿してよいのは、6つの層を全部通った論文だけ。**自動投稿はまだつないでいない。**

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

## できないこと

- 公表元の表そのものの誤りや、データの作り方の誤りは、指紋では分からない（作り直しの検査は `tests/test_catalog_from_source.py`）。
- 「何と何を比べるか」という問いの立て方の誤りは、機械では止まらない。最初の見本では、
  男女差の符号つきの値の相関を「差の大きさ」の話にしかけて、人（作成者）が直した。
- 文章の節の確認役も言語モデルで、見落とす。最後は人が読む。
- 型は「国・地域の得点差」の1つだけ。参考文献と図は、まだ入れていない。
