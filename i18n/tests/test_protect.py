import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common import english_pages, read, split_frontmatter
from protect import protect, restore


class Roundtrip(unittest.TestCase):
    def test_all_english_pages_roundtrip(self):
        bad = 0
        for p in english_pages():
            _, body = split_frontmatter(read(p))
            for line in body.split('\n'):
                t, m = protect(line, keep_terms=['Stress Components'])
                self.assertEqual(restore(t, m), line, p)
                bad += 0
        self.assertGreater(len(english_pages()), 200)

    def test_menu_path_and_lead_word(self):
        t, m = protect('Select Plot > Stress > S1 Major Principal Stress to activate it.')
        self.assertTrue(t.startswith('Select '))
        self.assertIn('Plot > Stress > S1 Major Principal Stress', m)

    def test_link_text_stays_translatable(self):
        t, m = protect('See [Zoom](/menu-commands/view-menu/zoom) now.')
        self.assertIn('[Zoom]', t)
        self.assertEqual(m, ['(/menu-commands/view-menu/zoom)'])

    def test_missing_token_raises(self):
        t, m = protect('Use `x` and `y`.')
        with self.assertRaises(ValueError):
            restore(t.replace('⟦P0⟧', ''), m)


if __name__ == '__main__':
    unittest.main()
