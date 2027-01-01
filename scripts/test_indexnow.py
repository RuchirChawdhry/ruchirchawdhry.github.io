import unittest
from indexnow import changes, sitemap_urls, ORIGIN


class IndexNowTests(unittest.TestCase):
    def test_initial_does_not_submit_old_project_pages(self):
        old = {ORIGIN + "/old/"}
        root = {ORIGIN + "/": "a"}
        urls, state = changes({}, root, old)
        self.assertEqual(urls, [ORIGIN + "/"])
        self.assertEqual(changes(state, root, old)[0], [])

    def test_changes_and_new_paths(self):
        root = {ORIGIN + "/": "a"}
        old = {ORIGIN + "/old/"}
        _, state = changes({}, root, old)
        new = ORIGIN + "/new/"
        urls, next_state = changes(state, {ORIGIN + "/": "b"}, {new})
        self.assertEqual(urls, [ORIGIN + "/", new])
        self.assertEqual(changes(next_state, {ORIGIN + "/": "b"}, old | {new})[0], [])

    def test_sitemap_excludes_foreign_hosts(self):
        xml = b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://ruchirchawdhry.github.io/a/</loc></url><url><loc>https://example.org/</loc></url></urlset>'
        self.assertEqual(sitemap_urls(xml), {ORIGIN + "/a/"})


if __name__ == "__main__":
    unittest.main()
