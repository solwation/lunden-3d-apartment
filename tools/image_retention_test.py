#!/usr/bin/env python3
"""Tests for tools/image_retention.py (#1879)."""
from datetime import datetime, timedelta, timezone
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import image_retention as m  # noqa: E402

NOW = datetime(2026, 11, 6, tzinfo=timezone.utc)
GRACE = timedelta(days=30)


class IssueNumbers(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(m.issue_numbers('docs/verification/1848/a.png'), (1848,))
        self.assertEqual(m.issue_numbers('docs/verification/1848-ui/diagnostics/a.png'), (1848,))
        self.assertEqual(m.issue_numbers('docs/validation/issue-1500-1503/a.png'), (1500, 1503))
        self.assertEqual(m.issue_numbers('docs/verification/1823/after/entrance.png'), (1823,))
        self.assertEqual(m.issue_numbers('docs/sekretar-bang-oppen.png'), ())
        self.assertEqual(m.issue_numbers('docs/references/karpvagen/a.jpg'), ())


class Classify(unittest.TestCase):
    FILES = [
        'docs/peab/flygbild-render.jpg',
        'docs/ingame-reports/abc.jpg',
        'docs/sekretar-bang-oppen.png',
        'docs/verification/100/open.png',
        'docs/verification/200/recent.png',
        'docs/verification/300/old.png',
        'docs/verification/300/README.md',
        'docs/verification/300/linked.png',
        'docs/validation/issue-400-401/half-open.png',
        'docs/verification/500/unknown.png',
    ]
    CLOSED = {200: NOW - timedelta(days=3), 300: NOW - timedelta(days=90), 400: NOW - timedelta(days=90)}

    def test_split(self):
        long_term, kept, loose, prunable = m.classify(self.FILES, {'linked.png'}, self.CLOSED, NOW, GRACE)
        self.assertEqual(long_term, ['docs/peab/flygbild-render.jpg', 'docs/ingame-reports/abc.jpg'])
        self.assertEqual(loose, ['docs/sekretar-bang-oppen.png'])
        self.assertEqual(prunable, ['docs/verification/300/old.png'])
        self.assertEqual(kept, ['docs/verification/100/open.png', 'docs/verification/200/recent.png',
                                'docs/verification/300/linked.png',
                                'docs/validation/issue-400-401/half-open.png',
                                'docs/verification/500/unknown.png'])

    def test_zero_grace_prunes_recent_closures(self):
        _, kept, _, prunable = m.classify(self.FILES, set(), self.CLOSED, NOW, timedelta(0))
        self.assertIn('docs/verification/200/recent.png', prunable)
        self.assertIn('docs/verification/300/linked.png', prunable)
        self.assertNotIn('docs/verification/100/open.png', prunable)


class ClosedIssues(unittest.TestCase):
    @staticmethod
    def item(number, **extra):
        return {'number': number, 'closed_at': '2026-11-01T00:00:00Z', **extra}

    def test_reads_every_page_and_skips_pull_requests(self):
        items = [self.item(n) for n in range(1, 851)]
        items[4]['pull_request'] = {}
        closed = m.closed_issues('.', lambda root, page: items[(page - 1) * m.PAGE:page * m.PAGE])
        self.assertEqual(sorted(closed), [n for n in range(1, 851) if n != 5])
        self.assertEqual(closed[1], datetime(2026, 11, 1, tzinfo=timezone.utc))

    def test_a_failed_page_stops_the_run(self):
        def fetch(root, page):
            if page == 2:
                raise RuntimeError('HTTP 502')
            return [self.item(page)]
        with self.assertRaises(RuntimeError):
            m.closed_issues('.', fetch)


class PinLinks(unittest.TestCase):
    RAW = 'https://raw.githubusercontent.com/solwation/lunden-3d-apartment/abc/docs/verification/'
    BLOB = 'https://github.com/solwation/lunden-3d-apartment/blob/abc/docs/verification/'
    GONE = {'docs/verification/1/a.png', 'docs/verification/1/å b.png', 'docs/verification/2/c.jpg', 'docs/verification/1/before'}

    def pin(self, text):
        return m.pin_links(text, 'docs/verification/1/README.md', lambda p: p.endswith(('kept.png', '.md')),
                           lambda p: 'abc' if p in self.GONE else None)

    def test_images_links_and_other_folders(self):
        text = 'x ![a [1]](a.png "t") [a](../2/c.jpg)\n![b](<å b.png>) [f](before/) ![k](kept.png) [d](README.md#x) [w](https://e.se/a.png) [h](#a)\n'
        new, pinned, unresolved = self.pin(text)
        self.assertEqual(new, f'x ![a [1]]({self.RAW}1/a.png "t") [a]({self.BLOB}2/c.jpg)\n'
                              f'![b]({self.RAW}1/%C3%A5%20b.png) '
                              '[f](https://github.com/solwation/lunden-3d-apartment/tree/abc/docs/verification/1/before)'
                              ' ![k](kept.png) [d](README.md#x) [w](https://e.se/a.png) [h](#a)\n')
        self.assertEqual((len(pinned), unresolved), (4, []))

    def test_a_linked_image_pins_both_targets(self):
        self.assertEqual(self.pin('[![a](a.png)](a.png)')[0], f'[![a]({self.RAW}1/a.png)]({self.BLOB}1/a.png)')

    def test_an_unknown_file_is_reported_and_left(self):
        self.assertEqual(self.pin('![z](z.png)'), ('![z](z.png)', [], ['docs/verification/1/z.png']))


if __name__ == '__main__':
    unittest.main()
