import unittest

from slug import slugify


class SlugTests(unittest.TestCase):
    def test_english(self):
        self.assertEqual(slugify("Hello Seirei"), "hello-seirei")
        self.assertEqual(slugify("Python 3"), "python-3")

    def test_unicode(self):
        self.assertEqual(slugify("你好，世界！"), "你好-世界")
        self.assertEqual(slugify("Café ☕ API"), "café-api")

    def test_edges(self):
        self.assertEqual(slugify("  a__b---c ! "), "a-b-c")
        self.assertEqual(slugify("..."), "")
        self.assertEqual(slugify(""), "")
