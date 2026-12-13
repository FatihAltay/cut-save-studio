"""Subtitle translation grouping: punctuated sources and balanced blocks."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subtitle_translate as st


class PunctuatedSource(unittest.TestCase):
    # Uploaded TED captions: a 1.3 s pause after "So in college," is not a
    # sentence end; splitting there lost the subject of the next part.
    CUES = [(12.6, 14.0, 'So in college,'), (15.3, 16.9, 'I was a government major,'),
            (16.9, 18.4, 'which means I had to write'), (18.4, 19.4, 'a lot of papers.'),
            (19.4, 21.0, 'Now, when a normal student writes a paper,')]

    def test_detects_punctuation(self):
        self.assertTrue(st.punctuated(self.CUES))
        self.assertFalse(st.punctuated([(0, 1, 'so in'), (1, 2, 'college I was a government major which')]))

    def test_pause_inside_punctuated_sentence_does_not_split(self):
        units = st.sentences(self.CUES)
        self.assertEqual(units[0][:2], (0, 4))
        self.assertTrue(units[0][2].startswith('So in college, I was a government major,'))

    def test_unpunctuated_pause_still_splits(self):
        cues = [(0.0, 1.0, 'so in'), (2.5, 3.5, 'college I was a government major')]
        self.assertEqual([u[:2] for u in st.sentences(cues)], [(0, 0), (1, 1)])

    def test_translate_cues_sends_whole_sentence(self):
        seen = []
        original = st.translate
        st.translate = lambda texts, s, t, p=None: seen.extend(texts) or list(texts)
        try:
            st.translate_cues(self.CUES, 'en', 'tr')
        finally:
            st.translate = original
        self.assertEqual(seen[0], 'So in college, I was a government major, which means I had to write a lot of papers.')


class BalancedBlocks(unittest.TestCase):
    TEXT = 'Bir hükümet büyükiydi, bu da çok fazla makale yazmak zorunda olduğum anlamına geliyordu.'

    def test_no_lone_word_block(self):
        out = st.blocks(self.TEXT, 15.3, 19.4)
        self.assertEqual(len(out), 2)
        self.assertTrue(all(len(t.replace('\n', ' ')) >= 30 for _, _, t in out), out)
        self.assertTrue(all(len(line) <= st.LINE_CHARS for _, _, t in out for line in t.split('\n')))
        self.assertTrue(all(t.count('\n') <= 1 for _, _, t in out), out)
        self.assertEqual((out[0][0], out[-1][1]), (15.3, 19.4))
        self.assertEqual(' '.join(t.replace('\n', ' ') for _, _, t in out), self.TEXT)

    def test_never_three_lines(self):
        # 81 characters that wrap into three 42-character lines.
        text = 'Şimdi, normal bir öğrenci bir kağıt yazarken, bu gibi işleri biraz yayabilirler.'
        out = st.blocks(text, 19.4, 23.9)
        self.assertTrue(all(t.count('\n') <= 1 for _, _, t in out), out)
        self.assertEqual(' '.join(t.replace('\n', ' ') for _, _, t in out), text)

    def test_short_text_is_one_block(self):
        self.assertEqual(st.blocks('Yani kolejde,', 1.0, 2.0), [(1.0, 2.0, 'Yani kolejde,')])

    def test_long_text_keeps_every_word(self):
        text = ' '.join(['kelime'] * 60)
        out = st.blocks(text, 0.0, 30.0)
        self.assertEqual(' '.join(t.replace('\n', ' ') for _, _, t in out), text)
        self.assertTrue(all(len(line) <= st.LINE_CHARS for _, _, t in out for line in t.split('\n')))
        self.assertTrue(all(t.count('\n') <= 1 for _, _, t in out), out)


if __name__ == '__main__':
    unittest.main(verbosity=2)
