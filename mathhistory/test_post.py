"""python mathhistory/test_post.py で実行する。送信はしない。"""
import json
import random
import unittest

import post


class PostTest(unittest.TestCase):
    def setUp(self):
        self.articles = post.load_articles()

    def test_articles_pass_check(self):
        self.assertEqual(post.check(self.articles), [])

    def test_never_repeats_until_empty(self):
        ledger, rng = [], random.Random(1)
        while candidates := post.remaining(self.articles, ledger):
            article = post.pick(candidates, rng)
            ledger.append({k: article[k] for k in post.KEYS})
        self.assertEqual(len(ledger), len(self.articles))
        for key in ("id", "topic", "title"):
            self.assertEqual(len({e[key] for e in ledger}), len(ledger))

    def test_same_topic_is_excluded(self):
        first = self.articles[0]
        ledger = [{"id": "other", "topic": first["topic"], "title": "other"}]
        self.assertNotIn(first, post.remaining(self.articles, ledger))

    def test_every_era_can_be_picked(self):
        rng = random.Random(2)
        self.assertEqual({post.pick(self.articles, rng)["era"] for _ in range(200)}, set(post.ERAS))

    def test_mail(self):
        mail = post.build_mail(self.articles[0], "draft")
        self.assertTrue(mail.startswith("[status draft]\n[category 数学史]"))
        self.assertEqual(mail.count("<a href="), 1)

    def test_every_article_has_a_prompt(self):
        prompts = json.loads((post.HERE / "prompts.json").read_text(encoding="utf-8"))
        self.assertEqual(set(prompts), {a["id"] for a in self.articles})

    def test_image_is_attached(self):
        picture = post.HERE / "test_post.py"  # 中身は問わない
        message = post.build_message("t", "<p>x</p>", picture)
        self.assertEqual(message.get_payload()[1]["Content-ID"], "<illust>")
        self.assertEqual(post.build_message("t", "<p>x</p>", None).get_content_type(), "text/html")


if __name__ == "__main__":
    unittest.main()
