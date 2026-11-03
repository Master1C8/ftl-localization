#!/usr/bin/env python3
"""Compile one approved pause-label asset across every explicit native locale.

Creates font assets at their original canvas size. Never edits screenshots or
source images. A second asset requires the previous asset's complete review.
"""
import argparse, hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_multilingual_payload import reviewed_manifest_hash
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
J=lambda x:(json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
SOURCE_ROOT=ROOT/'dist/validation/multilingual-integration-20261026/native-image-source-001'

def validate_images(folder,plan):
    rendered=json.loads((folder/'render.json').read_bytes())
    assert rendered['asset']==plan['asset'] and rendered['count']==len(plan['locales'])==21
    records={r['locale']:r for r in rendered['locales']};result={}
    for entry in plan['locales']:
        code=entry['locale'];record=records[code]
        assert record['text']==entry['text'] and record['font']==entry['font']
        image=folder/(code+'.png')
        with Image.open(image) as im:
            assert im.format=='PNG' and im.size==(256,64) and im.mode=='RGBA'
            bounds=im.getchannel('A').getbbox();assert bounds and bounds[0]>0 and bounds[1]>0 and bounds[2]<256 and bounds[3]<64,(code,'edge clipping',bounds)
            assert abs((bounds[1]+bounds[3])/2-27)<=1.5,(code,'source visual center changed',bounds)
            assert 18<=record['nativeBodyHeight']<=32.01
        result[code]={'sha256':H(image),'bytes':image.stat().st_size,'alphaBounds':bounds,
                      'bodyHeight':record['nativeBodyHeight'],'bodyWidth':record['nativeBodyWidth'],
                      'visual':'pending-blind-native-size-review','nativeAssetLoad':'not-run'}
    return result,rendered

def build(asset,destination,previous):
    assert asset in ['Text_pause1.png','Text_pause2.png']
    destination=destination.resolve();assert destination.is_relative_to(ROOT/'dist') and not destination.exists()
    config_path=ROOT/'App/multilingual-native.json';config=json.loads(config_path.read_bytes())
    if asset=='Text_pause2.png':
        assert previous and previous.is_file(),'Finish and review asset1 across all21 locales before asset2'
        accepted=json.loads(previous.read_bytes());assert accepted['asset']=='Text_pause1.png' and accepted['status']=='clean'
        assert set(accepted['locales'])==set(config['locales'])
    else:assert previous is None
    inventory_path=SOURCE_ROOT/'inventory.json';inventory=json.loads(inventory_path.read_bytes())
    source=SOURCE_ROOT/'source/base'/asset;item=next(r for r in inventory['images'] if r['path']=='img/'+asset)
    assert H(source)==item['source']['sha256'] and (item['source']['width'],item['source']['height'])==(256,64)
    audit_path=SOURCE_ROOT/('source-pause1-plan.json' if asset=='Text_pause1.png' else 'source-pause2-plan.json')
    assert audit_path.is_file()
    stable='data/text_misc.xml#/FTL[1]/text[392]/text()';locales=[]
    for code,entry in config['locales'].items():
        folder=ROOT/'localization'/code;review_path=folder/'review-result.json';review=json.loads(review_path.read_bytes())
        assert review['status']=='clean' and reviewed_manifest_hash(review,code)==H(folder/'generated/manifest.json'),code
        rows=[json.loads(x) for x in (folder/'generated/corpus.jsonl').read_text().splitlines()]
        row=next(r for r in rows if r['id']==stable);assert row['alias']=='paused' and row['source']=='PAUSED'
        text=row['translation'];assert text and '\\n' not in text and '\n' not in text
        locales.append({'locale':code,'runtimeCode':entry['runtimeCode'],'stableId':stable,'text':text,
            'font':entry['fontFaces']['bold'],'rtl':entry['paragraphDirection']=='rtl',
            'generatedManifestSha256':H(folder/'generated/manifest.json'),'independentReviewSha256':H(review_path)})
    assert len(locales)==21 and len({r['locale'] for r in locales})==21
    plan={'schemaVersion':1,'kind':'approved-wording-native-font-asset-plan','asset':asset,'locales':locales,
        'width':256,'height':64,'format':'PNG RGBA','sourceSha256':H(source),'sourceInventorySha256':H(inventory_path),
        'sourceImageAuditSha256':H(audit_path),'nativeRegistrySha256':H(config_path),
        'sourceArt':'Source and official reference independently classified text/effects only on transparency; no panel/artwork reconstructed.',
        'layout':'Original visual center128,27; one logical line; body<=236x32; source palette and cyan halo; hard text edges at native size, no resampling.',
        'readability':'Actual glyph paths and dimensions preflight only. Every final label requires blind native-size human/model review; tiny fallback rejected.',
        'nativeBinding':'ResourceControl.GetImageId first tries img/loc-<native locale>/<asset>; static disassembly evidence, real asset-load still pending.',
        'previousAssetAcceptanceSha256':H(previous) if previous else None,'runtime':'not-run','visual':'pending'}
    destination.mkdir();(destination/'plan.json').write_bytes(J(plan))
    sources=destination/'source';(sources/'tools').mkdir(parents=True);(sources/'native').mkdir()
    shutil.copyfile(ROOT/'tools/render_ftl_pause_labels.mm',sources/'tools/render_ftl_pause_labels.mm')
    shutil.copyfile(ROOT/'native/FTLCoreTextParagraph.hpp',sources/'native/FTLCoreTextParagraph.hpp')
    shutil.copyfile(Path(__file__),sources/'tools/prepare_pause_textures.py')
    binary=destination/'render-pause-labels'
    command=['clang++','-std=c++17',str(sources/'tools/render_ftl_pause_labels.mm'),'-framework','Foundation','-framework','CoreText','-framework','CoreGraphics','-framework','ImageIO','-o',str(binary)]
    subprocess.run(command,check=True)
    subprocess.run([str(binary),str(destination/'plan.json'),str(destination/'images')],check=True)
    result,rendered=validate_images(destination/'images',plan)
    fonts={Path(r['file']) for entry in rendered['locales'] for r in entry['resolvedFonts']};assert all(p.is_file() for p in fonts)
    manifest={'schemaVersion':1,'kind':'one-asset-all21-native-font-compilation','asset':asset,'locales':list(config['locales']),
        'planSha256':H(destination/'plan.json'),'sourceSha256':H(source),'nativeRegistrySha256':H(config_path),
        'sourceFiles':{str(p.relative_to(sources)):H(p) for p in sources.rglob('*') if p.is_file()},
        'binarySha256':H(binary),'compileCommand':command,'outputs':result,
        'renderReceiptSha256':H(destination/'images/render.json'),'fontFiles':{str(p):H(p) for p in sorted(fonts)},
        'static':'pass','visual':'pending-all21-blind-native-size-review','nativeAssetLoad':'not-run',
        'sourceOriginalUnchanged':H(source)==plan['sourceSha256'],'previousAssetAcceptanceSha256':plan['previousAssetAcceptanceSha256']}
    (destination/'manifest.json').write_bytes(J(manifest))
    print(json.dumps({'asset':asset,'locales':21,'static':'pass','manifestSha256':H(destination/'manifest.json'),'visual':'pending'}))

def verify(destination):
    m=json.loads((destination/'manifest.json').read_bytes());plan=json.loads((destination/'plan.json').read_bytes())
    assert H(destination/'plan.json')==m['planSha256'] and H(destination/'render-pause-labels')==m['binarySha256']
    for name,h in m['sourceFiles'].items():assert H(destination/'source'/name)==h
    for name,h in m['fontFiles'].items():assert H(Path(name))==h
    result,_=validate_images(destination/'images',plan);assert result==m['outputs']
    with tempfile.TemporaryDirectory(prefix='pause-repro-',dir=destination.parent) as temp:
        fresh=Path(temp)/'images'
        subprocess.run([str(destination/'render-pause-labels'),str(destination/'plan.json'),str(fresh)],check=True)
        validate_images(fresh,plan)
        for code in m['locales']:assert H(fresh/(code+'.png'))==m['outputs'][code]['sha256'],code
    print(json.dumps({'asset':m['asset'],'locales':21,'reproduction':'exact PNG bytes','visual':m['visual']}))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--asset',choices=['Text_pause1.png','Text_pause2.png']);p.add_argument('--output',type=Path,required=True);p.add_argument('--previous-acceptance',type=Path);p.add_argument('--verify',action='store_true');args=p.parse_args()
    if args.verify:verify(args.output.resolve())
    else:build(args.asset,args.output,args.previous_acceptance)
