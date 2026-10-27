import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from native_renderer_compatibility import verify_sources,verify_configs

class RendererBoundary(unittest.TestCase):
    def test_exact_declared_source_delta_and_unknown_draw_change(self):
        old=ROOT/'Tests/Fixtures/renderer038-compatibility'
        candidate=ROOT/'Tests/Fixtures/renderer040-compatibility'
        verify_sources(old,candidate)
        with tempfile.TemporaryDirectory() as tmp:
            new=Path(tmp)
            for name in ['FTLMultilingual.mm','FTLCaptionRule.hpp','FTLQAInput.hpp','FTLCoreTextWrap.hpp']:
                shutil.copyfile(candidate/name,new/name)
            path=new/'FTLMultilingual.mm';text=path.read_text()
            assert text.count('float left=x-4;')==1
            path.write_text(text.replace('float left=x-4;','float left=x-5;'))
            with self.assertRaisesRegex(AssertionError,'unexplained source change'):verify_sources(old,new)
    def test_locale_scope_and_rtl_changes_cannot_be_reused(self):
        old={'locales':{'bg':{'runtimeCode':'bg-vnrevival','paragraphDirection':'ltr'},'hi':{'runtimeCode':'hi-vnrevival','paragraphDirection':'ltr'},'he':{'runtimeCode':'he-vnrevival','paragraphDirection':'rtl'}},'uiCaptionBudgets':{}}
        new=copy.deepcopy(old);new['uiCaptionBudgets']['weapons_label']={'width':88,'nativeSizes':[24],'runtimeCodes':['bg-vnrevival']}
        verify_configs(old,new,['hi'])
        with self.assertRaisesRegex(AssertionError,'effective configuration changed'):verify_configs(old,new,['bg'])
        with self.assertRaisesRegex(AssertionError,'RTL wrap change'):verify_configs(old,new,['he'])

if __name__=='__main__':unittest.main()
