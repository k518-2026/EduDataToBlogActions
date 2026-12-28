"""関所が、嘘の混じった論文を止めることを確かめる。"""
import copy
import json
from pathlib import Path

import pytest

from verified_paper import gate

ARTICLE = Path(__file__).parent.parent / "verified_paper" / "articles" / "001_pisa2025_gender_gap.json"


@pytest.fixture()
def good():
    article = json.loads(ARTICLE.read_text(encoding="utf-8"))
    article["review"] = {"reviewer": "test-reviewer", "basis": gate.computed_hash(article),
                         "sentences": [{"sentence": s, "supported": True} for s in gate.sentences(article)]}
    article["approval"] = {"date": "2026-01-01", "sha256": gate.content_hash(article)}
    return article


def test_good_article_passes(good):
    assert gate.run(good) == {name: [] for name, _ in gate.LAYERS}


@pytest.mark.parametrize("section,old,new", [
    ("results", "イギリス", "日本"),
    ("results", "男子の得点が高い国・地域は", "女子の得点が高い国・地域は"),
    ("results", "正の相関", "負の相関"),
    ("results", "71", "19"),
    ("abstract", "調べた。", "調べた。達成率は99.9%だった。"),
])
def test_tampered_numbers_are_stopped(good, section, old, new):
    assert old in good["sections"][section]
    good["sections"][section] = good["sections"][section].replace(old, new, 1)
    assert gate.run(good)["2 数字の節"]


@pytest.mark.parametrize("sentence", [
    "男女の差が大きい地域は半数を超える。", "日本の差は小さい。", "差は三割ほど縮まった。",
    "授業の工夫が原因である。", "この地域の差が最も大きい。", "差は12点だった。",
])
def test_unsupported_wording_is_stopped(good, sentence):
    good["sections"]["discussion"] += sentence
    assert gate.run(good)["4 文章の節"]


def test_tampered_bayes_factor_is_stopped(good):
    assert "BF10=" in good["sections"]["bayes"]
    good["sections"]["bayes"] = good["sections"]["bayes"].replace("BF10=", "BF10=9", 1)
    assert gate.run(good)["2 数字の節"]


def test_wrong_bayes_calculation_is_stopped(good, monkeypatch):
    original = gate.bayes_check
    monkeypatch.setattr(gate, "bayes_check", lambda r, n: [(a * 1.01, b) for a, b in original(r, n)])
    assert gate.run(good)["3 検算"]


def test_review_of_old_numbers_is_stopped(good):
    good["review"]["basis"] = "old"
    assert gate.run(good)["5 独立した確認"]


def test_hand_made_data_is_stopped(good, monkeypatch):
    real = gate.load_catalog

    def invented(dataset_id):
        doc = real(dataset_id)
        if "数学得点" in doc["data"][0]:
            doc["data"][0]["数学得点"] += 1
        return doc

    monkeypatch.setattr(gate, "load_catalog", invented)
    assert any("作り直した値と違います" in e for e in gate.run(good)["1 データ"])


def test_changed_url_is_stopped(good):
    good["sections"]["sources"] = good["sections"]["sources"].replace("68stqn", "xxxxxx")
    assert gate.run(good)["2 数字の節"]


def test_unofficial_source_is_stopped(monkeypatch):
    monkeypatch.setattr(gate, "OFFICIAL_HOSTS", {"www.oecd.org"})
    assert gate.check_origin("oecd_pisa2025_gender_gap")
    assert gate.check_origin("some_hand_written_data")


def test_changed_prior_claim_is_stopped(good):
    assert "Stoet" in good["sections"]["prior"]
    good["sections"]["prior"] = good["sections"]["prior"].replace("大きいと報告した", "小さいと報告した", 1)
    assert gate.run(good)["2 数字の節"]


def test_reference_without_quote_is_stopped(monkeypatch):
    works = gate.prior.references()
    works["stoet2013"] = {**works["stoet2013"], "quote": ""}
    monkeypatch.setattr(gate.prior, "references", lambda: works)
    assert gate.check_references("数学")


def test_too_few_prior_studies_are_stopped(monkeypatch):
    assert not gate.check_references("科学")
    monkeypatch.setattr(gate.prior, "keys_for", lambda subject: ["stoet2013", "else2010", "marks2008"])
    assert any("先行研究が足りません" in e for e in gate.check_references("数学"))


def test_replaced_figure_or_edited_table_is_stopped(good):
    good["figure"]["sha256"] = "0"
    assert gate.run(good)["2 数字の節"]
    good["figure"] = None
    assert "図がありません" in gate.run(good)["2 数字の節"]
    good["sections"]["table"] = good["sections"]["table"].replace("有意でない", "有意")
    assert any("table" in e for e in gate.run(good)["2 数字の節"])


def test_extra_section_is_stopped(good):
    good["sections"]["blog_summary"] = "検査を受けていない文。"
    assert gate.run(good)["2 数字の節"]


def test_unreviewed_sentence_and_self_review_are_stopped(good):
    changed = copy.deepcopy(good)
    changed["sections"]["discussion"] += "新しく足した文。"
    assert gate.run(changed)["5 独立した確認"]
    good["review"]["reviewer"] = good["writer"]
    assert gate.run(good)["5 独立した確認"]


def test_any_change_after_approval_cancels_it(good):
    good["title"] += "（改）"
    assert gate.run(good)["6 人の承認"]


def test_changed_data_is_stopped(good, monkeypatch):
    monkeypatch.setattr(gate, "file_sha", lambda path: "x")
    assert gate.run(good)["1 データ"]


def test_reviewer_that_misses_the_planted_error_is_rejected(good):
    from verified_paper.review import review

    def agree_with_everything(prompt):
        count = len(gate.sentences(good)) + 1
        return {"verdicts": [{"no": i, "supported": True} for i in range(1, count + 1)]}

    record, problems = review(good, asker=agree_with_everything)
    assert record is None and problems
