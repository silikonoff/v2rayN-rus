"""Verify that release updates preserve stable and unrelated README content."""

import json
import unittest

from update_preview import DEB, RELEASES, render_readme, select_preview

README = """Heading
<!-- preview-buttons:start -->

Old buttons

<!-- preview-buttons:end -->
Unrelated text and release notes 8.0.6
<!-- preview-downloads:start -->

Old table

<!-- preview-downloads:end -->
Footer
"""


class PreviewTests(unittest.TestCase):
    def test_select_latest_published_preview_even_when_unordered(self):
        older = {"tag_name": "8.0.6", "published_at": "2026-12-17T11:08:24Z", "assets": []}
        newer = {"tag_name": "8.0.7", "published_at": "2026-12-25T10:00:00Z", "assets": [DEB]}
        result = select_preview("\n".join(map(json.dumps, [newer, older])))
        self.assertEqual(result, newer)
        rendered = render_readme(README, result)
        self.assertIn(f"{RELEASES}/tag/8.0.7", rendered)
        self.assertIn(f"{RELEASES}/download/8.0.7/{DEB}", rendered)
        self.assertEqual(rendered.count(f"{RELEASES}/latest"), 2)
        self.assertIn("Unrelated text and release notes 8.0.6", rendered)
        self.assertEqual(render_readme(rendered, result), rendered)

    def test_release_without_linux_deb_omits_old_download(self):
        older = render_readme(README, {"tag_name": "8.0.6", "assets": [DEB]})
        updated = render_readme(older, {"tag_name": "8.1.0-rc.1", "assets": []})
        self.assertIn(f"{RELEASES}/tag/8.1.0-rc.1", updated)
        self.assertIn("8.1.0--rc.1_PREVIEW", updated)
        self.assertNotIn(f"{RELEASES}/download/", updated)
        self.assertIn(f"{RELEASES}/latest", updated)

    def test_no_prerelease_preserves_stable_download(self):
        self.assertIsNone(select_preview(""))
        rendered = render_readme(README, None)
        self.assertNotIn(f"{RELEASES}/tag/", rendered)
        self.assertIn("Предварительных выпусков нет", rendered)
        self.assertIn(f"{RELEASES}/latest", rendered)

    def test_missing_region_fails_before_writing(self):
        with self.assertRaises(ValueError):
            render_readme(README.replace("<!-- preview-downloads:end -->", ""), None)


if __name__ == "__main__":
    unittest.main()
