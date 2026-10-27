import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from native_single_word_compatibility import verify_sources,verify_configs

class SingleWordBoundary(unittest.TestCase):
    def test_exact_disabled_path_and_unrelated_render_mutation(self):
        old=ROOT/'Tests/Fixtures/renderer040-compatibility';verify_sources(old,ROOT/'Tests/Fixtures/renderer041-compatibility')
        with tempfile.TemporaryDirectory() as tmp:
            new=Path(tmp)
            for name in ['FTLMultilingual.mm','FTLCoreTextWrap.hpp']:shutil.copyfile(ROOT/'Tests/Fixtures/renderer041-compatibility'/name,new/name)
            p=new/'FTLMultilingual.mm';p.write_text(p.read_text().replace('float left=x-4;','float left=x-5;'))
            with self.assertRaisesRegex(AssertionError,'Unexplained renderer041'):verify_sources(old,new)
    def test_affected_locale_cannot_inherit(self):
        current=json.loads((ROOT/'Tests/Fixtures/renderer041-runtime-config.json').read_bytes());old=copy.deepcopy(current);old['locales']['bg'].pop('fitSingleWordCaptions')
        verify_configs(old,current,[locale for locale in current['locales'] if locale!='bg'])
        with self.assertRaises(AssertionError):verify_configs(old,current,['bg'])

if __name__=='__main__':unittest.main()
