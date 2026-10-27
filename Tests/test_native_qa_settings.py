"""Owner locale is not a prerequisite for selecting a disposable QA locale."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from run_multilingual_native_qa import localized_qa_settings


class QALocale(unittest.TestCase):
    def test_any_owner_language_preserves_every_other_byte(self):
        for owner in ['en','he-vnrevival','ru-vnrevival']:
            settings='sound=80\r\nlanguage='+owner+'\r\ncustom=preserve\r\n'
            result=localized_qa_settings(settings,'ar-vnrevival')
            self.assertEqual(result,'sound=80\r\nlanguage=ar-vnrevival\r\ncustom=preserve\r\n')

    def test_rejects_missing_or_ambiguous_language(self):
        for settings in ['sound=80\n','language=en\nlanguage=he-vnrevival\n']:
            with self.assertRaisesRegex(AssertionError,'exactly one language'):
                localized_qa_settings(settings,'ar-vnrevival')


if __name__=='__main__':unittest.main()
