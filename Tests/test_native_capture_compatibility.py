import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from native_capture_compatibility import verify_config_equivalence,verify_header_equivalence,compose_proofs

class Scope(unittest.TestCase):
    def fixture(self):
        return {'locales':{'hi':{'runtimeCode':'hi-vnrevival','paragraphDirection':'ltr'},'el':{'runtimeCode':'el-vnrevival','paragraphDirection':'ltr'},'ar':{'runtimeCode':'ar-vnrevival','paragraphDirection':'rtl'}},'uiCaptionBudgets':{'crew':{'width':96,'minimumCapByRuntimeCode':{'hi-vnrevival':12},'evidence':'old'}}}
    def test_locale_only_override_retains_other_locale(self):
        a=self.fixture();b=copy.deepcopy(a);b['uiCaptionBudgets']['crew']['minimumCapByRuntimeCode']['el-vnrevival']=12;b['uiCaptionBudgets']['crew']['evidence']='new'
        verify_config_equivalence(a,b,['hi'])
        with self.assertRaisesRegex(AssertionError,'Runtime configuration changed'):verify_config_equivalence(a,b,['hi','el'])
    def test_shared_width_change_rejected(self):
        a=self.fixture();b=copy.deepcopy(a);verify_config_equivalence(a,b,['hi']);b['uiCaptionBudgets']['crew']['width']=97
        with self.assertRaisesRegex(AssertionError,'Runtime configuration changed'):verify_config_equivalence(a,b,['hi'])
    def test_affected_rtl_scope_rejected(self):
        a=self.fixture();verify_config_equivalence(a,a,['hi'])
        with self.assertRaisesRegex(AssertionError,'Affected RTL locale'):verify_config_equivalence(a,a,['ar'])
    def test_header_body_change_rejected(self):
        after=(Path(__file__).resolve().parents[1]/'native/FTLCoreTextParagraph.hpp').read_text()
        marker='inline CFAttributedStringRef FTLAttributedParagraph('
        before=after[after.index(marker):].replace('if(FTLParagraphUsesRTL(text,rtl)) {','if(rtl) {')
        verify_header_equivalence(before,after)
        changed=after.replace('CFRelease(attributes);','CFDictionaryRemoveAllValues(attributes); CFRelease(attributes);')
        with self.assertRaisesRegex(AssertionError,'Unchanged non-RTL'):verify_header_equivalence(before,changed)
    def test_chain_intersection_and_exact_boundary(self):
        first={'fromArtifacts':{'a':'old'},'toArtifacts':{'a':'middle'},'unaffectedLocales':['id','hi']}
        second={'fromArtifacts':{'a':'middle'},'toArtifacts':{'a':'new'},'unaffectedLocales':['hi','el']}
        self.assertEqual(compose_proofs([first,second]),{'fromArtifacts':{'a':'old'},'toArtifacts':{'a':'new'},'unaffectedLocales':['hi']})
        second['fromArtifacts']={'a':'different'}
        with self.assertRaisesRegex(AssertionError,'boundaries do not join'):compose_proofs([first,second])

if __name__=='__main__':unittest.main()
