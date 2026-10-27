import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from native_hangar_placement_compatibility import verify_sources,verify_configs
from native_capture_compatibility import compose_proofs

class HangarBoundary(unittest.TestCase):
    def test_exact_scoped_source_and_unscoped_rejection(self):
        old=ROOT/'Tests/Fixtures/renderer041-compatibility'
        verify_sources(old,ROOT/'native')
        with tempfile.TemporaryDirectory() as tmp:
            new=Path(tmp)
            for name in ['FTLMultilingual.mm','FTLNativeFontPlacement.hpp']:shutil.copyfile(ROOT/'native'/name,new/name)
            p=new/'FTLMultilingual.mm';p.write_text(p.read_text().replace('!renderingNativeHangar||nativeRole==roles().end()','nativeRole==roles().end()'))
            with self.assertRaisesRegex(AssertionError,'hangar-only source boundary'):verify_sources(old,new)
    def test_configuration_scope_includes_serbian_change(self):
        old=json.loads((ROOT/'Tests/Fixtures/renderer041-runtime-config.json').read_bytes());new=copy.deepcopy(old)
        new['locales']['sr']['fitSingleWordCaptions']=True
        verify_configs(old,new,[x for x in new['locales'] if x!='sr'])
        with self.assertRaisesRegex(AssertionError,'Configuration changed'):verify_configs(old,new,['sr'])
    def test_scene_scope_survives_composition(self):
        one={'fromArtifacts':{'a':'old'},'toArtifacts':{'a':'middle'},'unaffectedLocales':['id','bg']}
        two={'fromArtifacts':{'a':'middle'},'toArtifacts':{'a':'new'},'unaffectedLocales':['id','bg'],'unaffectedScenes':['event','equipment','settings']}
        result=compose_proofs([one,two])
        self.assertEqual(result['unaffectedScenes'],['equipment','event','settings'])
        self.assertNotIn('hangar',result['unaffectedScenes'])

if __name__=='__main__':unittest.main()
