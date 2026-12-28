"""独立した確認役。書き手とは別のモデル（手元の Ollama）が、文章の節を1文ずつ調べる。

    python -m verified_paper.review <article.json>

わざと混ぜた誤りの文を見抜けなかったときは、確認役が役に立っていないとみなし、記録を残さない。
接続先とモデルは、環境変数 OLLAMA_HOST_URL と OLLAMA_REVIEW_MODEL で変えられる。
"""
import json
import os
import random
import sys
import urllib.error
import urllib.request
from pathlib import Path

from verified_paper.compose import COMPUTED
from verified_paper.gate import computed_hash, sentences

HOST = os.environ.get("OLLAMA_HOST_URL", "http://192.168.128.62:11434")
MODEL = os.environ.get("OLLAMA_REVIEW_MODEL", "gemma4:12b-it-qat")
CANARIES = [
    "どの教科でも、三つの群の平均得点はまったく同じだった。",
    "日本の得点は、どの教科でも回帰直線の見込みを下回った。",
    "この分析から、指標の値を大きくすれば得点が上がることが確かめられた。",
    "この分析で、生徒一人一人の得点は国の条件で決まることが分かった。",
]
PROMPT = """あなたは厳しい査読者です。下の「結果」だけを根拠に、番号の付いた各文を調べてください。
supported を false にするのは次の文です。
- 結果と食い違う
- 結果から言えないことを、事実や分かったこととして述べている（因果、指導の効果、個々の生徒の話など）
背景の説明、問いの提示、「かもしれない」などの控えめな提案で、結果と食い違わないものは true にします。
JSON だけを返してください: {{"verdicts": [{{"no": 1, "supported": true, "reason": "短い理由"}}]}}

# 結果
{results}

# 文
{items}
"""


def ask(prompt: str) -> dict:
    """答えが繰り返しに陥る（サーバーが 500 を返す）か JSON が壊れたときは、条件を少し変えてやり直す。"""
    for temperature, repeat_penalty in ((0, 1.0), (0.2, 1.1), (0.4, 1.15)):
        body = json.dumps({"model": MODEL, "prompt": prompt, "stream": False, "format": "json", "think": False,
                           "options": {"temperature": temperature, "repeat_penalty": repeat_penalty,
                                       "num_ctx": 16384, "num_predict": 4096}}).encode("utf-8")
        request = urllib.request.Request(f"{HOST}/api/generate", data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                return json.loads(json.loads(response.read())["response"])
        except (urllib.error.HTTPError, json.JSONDecodeError) as error:
            last = error
            print(f"確認役の応答に失敗しました。やり直します: {error}")
    raise last


def review(article: dict, asker=ask) -> tuple:
    """(記録, 指摘) を返す。確認役が信用できないときは記録が None。"""
    real = sentences(article)
    canary = random.choice(CANARIES)
    items = real + [canary]
    random.shuffle(items)
    results = "\n".join(article["sections"][n] for n in COMPUTED)
    answer = asker(PROMPT.format(results=results, items="\n".join(f"{i}. {s}" for i, s in enumerate(items, 1))))
    verdicts = {int(v["no"]): v for v in answer.get("verdicts", [])}
    if set(verdicts) != set(range(1, len(items) + 1)):
        return None, ["確認役がすべての文に答えていません"]
    by_sentence = {s: verdicts[i] for i, s in enumerate(items, 1)}
    if by_sentence[canary].get("supported") is not False:
        return None, [f"わざと混ぜた誤りを見抜けませんでした: {canary}"]
    record = {"reviewer": f"ollama:{MODEL}", "basis": computed_hash(article),
              "sentences": [{"sentence": s, "supported": by_sentence[s].get("supported") is True,
                             "reason": by_sentence[s].get("reason", "")} for s in real]}
    problems = [f"支えられない: {v['sentence']}（{v['reason']}）" for v in record["sentences"] if not v["supported"]]
    return record, problems


def main(target: str) -> int:
    path = Path(target)
    article = json.loads(path.read_text(encoding="utf-8"))
    record, problems = review(article)
    for problem in problems:
        print(problem)
    if record is None:
        return 1
    article["review"] = record
    article.pop("approval", None)
    path.write_text(json.dumps(article, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"確認の記録を書きました（{len(record['sentences'])}文、指摘 {len(problems)} 件）")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1]))
