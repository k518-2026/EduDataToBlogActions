"""承認していない論文が送られないことを確かめる。"""
from verified_paper import gate, post


def _paths():
    return list(post.ARTICLES.glob("*.json"))


def test_nothing_unapproved_is_sent(monkeypatch):
    monkeypatch.setattr(gate, "run", lambda article: {"6 人の承認": ["今の中身に対する人の承認がありません"]})
    ready, stopped = post.candidates(_paths(), [])
    assert ready == [] and len(stopped) == len(_paths())


def test_approved_article_is_sent_once(monkeypatch):
    monkeypatch.setattr(gate, "run", lambda article: {})
    ready, _ = post.candidates(_paths(), [])
    first = ready[0][1]
    again, _ = post.candidates(_paths(), [{"dataset_id": first["dataset_id"], "status": "publish", "sha256": "x"}])
    assert first["dataset_id"] not in [a["dataset_id"] for _, a in again]


def test_mail_is_a_draft_with_all_sections_and_links():
    article = {"sections": {key: "本文" for key, _ in post.ORDER}, "figure": {"file": "figures/a.png"}}
    article["sections"]["figure_note"] = "図の説明"
    article["sections"]["table"] = "項目|A\nr|.31\n注"
    article["sections"]["sources"] = "データ: https://stat.link/files/73451bc5-en/mrq53f.xlsx"
    mail = post.build_mail(article, "draft")
    assert mail.startswith("[status draft]")
    assert '<a href="https://stat.link/files/73451bc5-en/mrq53f.xlsx">' in mail
    assert "本研究の新規性" in mail and "引用文献" in mail
    assert "<table" in mail and "<td" in mail and "figures/a.png" in mail
    assert mail.index("<h2>結果</h2>") < mail.index("<img") < mail.index("<h2>ベイズ統計の結果</h2>")


def test_subject_is_not_split_inside_ascii_words():
    import io
    from email import message_from_bytes
    from email.generator import BytesGenerator
    from email.header import decode_header, make_header

    from mathhistory.post import build_message

    title = "数学の平均得点が高い国や地域ほど、男女の差は小さいのか（PISA 2025）"
    buffer = io.BytesIO()
    BytesGenerator(buffer).flatten(build_message(post.subject_header(title), "x"), linesep="\r\n")
    sent = buffer.getvalue()
    assert max(len(line) for line in sent.split(b"\r\n")) <= 90
    assert str(make_header(decode_header(message_from_bytes(sent)["Subject"]))) == title
    words = [decode_header(w)[0][0].decode("utf-8") for w in post.subject_header(title).split(" ")]
    assert any("PISA 2025" in w for w in words)
    assert all(ord(a[-1]) > 127 and ord(b[0]) > 127 for a, b in zip(words, words[1:]))
