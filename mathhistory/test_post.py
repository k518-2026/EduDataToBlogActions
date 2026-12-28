"""python mathhistory/test_post.py で実行する。送信はしない。"""
import json
import random
import re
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
        links = 1 + (self.articles[0]["id"] in post.load_portraits())
        self.assertEqual(mail.count("<a href="), links)

    def test_every_article_has_a_prompt(self):
        prompts = json.loads((post.HERE / "prompts.json").read_text(encoding="utf-8"))
        self.assertEqual(set(prompts), {a["id"] for a in self.articles})

    def test_images_are_linked(self):
        for article in self.articles:
            images = post.used_images(article)
            mail = post.build_mail(article, "draft")
            self.assertNotIn("cid:", mail)
            portrait = post.load_portraits().get(article["id"])
            found = re.findall(r'<img src="([^"]+)"', mail)
            if portrait:
                self.assertIn(portrait["url"], found)
                found.remove(portrait["url"])
            self.assertEqual(found,
                             [post.RAW + p.relative_to(post.HERE).as_posix() + "?v=1" for p in images])
            self.assertTrue(all(p.is_file() for p in images))

    def test_every_figure_is_used(self):
        used = {p for a in self.articles for p in post.used_images(a)}
        self.assertEqual(set(post.FIGURES.glob("*.png")) - used, set())


if __name__ == "__main__":
    unittest.main()
