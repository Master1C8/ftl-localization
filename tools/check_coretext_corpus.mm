// Exercise the actual CoreText fallback/shaping path over every logical unit.
// This checks missing glyphs and resolved faces, not visual readability/layout.
#import <Foundation/Foundation.h>
#import <CoreText/CoreText.h>
#include <fstream>
#include <iostream>
#include <set>
#include <vector>

int main(int argc,char **argv) {
    if(argc!=3)return 2;
    std::ifstream input(argv[1]);if(!input)return 3;
    std::string line;
    NSMutableArray *failures=[NSMutableArray array];
    NSMutableDictionary *faces=[NSMutableDictionary dictionary];
    NSMutableDictionary *counts=[NSMutableDictionary dictionary];
    size_t units=0,runs=0,glyphs=0,ignored=0;
    while(std::getline(input,line)) {
        @autoreleasepool {
            NSData *data=[NSData dataWithBytes:line.data() length:line.size()];
            NSError *error=nil;NSDictionary *row=[NSJSONSerialization JSONObjectWithData:data options:0 error:&error];
            if(error||![row[@"text"] isKindOfClass:[NSString class]])return 4;
            NSString *text=row[@"text"],*locale=row[@"locale"];
            counts[locale]=@([counts[locale] unsignedLongLongValue]+1);++units;
            NSArray *families=row[@"fontFamilies"]?:@[@"Helvetica",@"Helvetica-Bold"];
            for(NSString *family in families) {
                CTFontRef font=CTFontCreateWithName((__bridge CFStringRef)family,14,nullptr);
                NSAttributedString *attributed=[[NSAttributedString alloc] initWithString:text attributes:@{(__bridge NSString*)kCTFontAttributeName:(__bridge id)font}];
                CTLineRef shaped=CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)attributed);
                CFArrayRef actualRuns=CTLineGetGlyphRuns(shaped);
                for(CFIndex i=0;i<CFArrayGetCount(actualRuns);++i) {
                    CTRunRef run=(CTRunRef)CFArrayGetValueAtIndex(actualRuns,i);++runs;
                    CTFontRef actual=(CTFontRef)CFDictionaryGetValue(CTRunGetAttributes(run),kCTFontAttributeName);
                    CFStringRef postscript=CTFontCopyPostScriptName(actual);
                    bool lastResort=CFStringFind(postscript,CFSTR("LastResort"),kCFCompareCaseInsensitive).location!=kCFNotFound;
                    CFURLRef url=(CFURLRef)CTFontCopyAttribute(actual,kCTFontURLAttribute);
                    faces[(__bridge NSString*)postscript]=url?[(NSURL*)url path]:@"unavailable";
                    CFIndex count=CTRunGetGlyphCount(run);glyphs+=count;
                    std::vector<CGGlyph> values(count);std::vector<CFIndex> indices(count);
                    CTRunGetGlyphs(run,CFRangeMake(0,0),values.data());
                    CTRunGetStringIndices(run,CFRangeMake(0,0),indices.data());
                    for(CFIndex j=0;j<count;++j)if(values[j]==0||lastResort) {
                        CFIndex index=indices[j];unichar c=index>=0&&index<text.length?[text characterAtIndex:index]:0;
                        bool invisible=[[NSCharacterSet whitespaceAndNewlineCharacterSet] characterIsMember:c]
                            ||[[NSCharacterSet controlCharacterSet] characterIsMember:c];
                        if(invisible){++ignored;continue;}
                        [failures addObject:@{@"locale":locale,@"id":row[@"id"],@"family":family,
                            @"actualFace":(__bridge NSString*)postscript,@"utf16Index":@(index),@"codeUnit":@(c),
                            @"reason":lastResort?@"LastResort substitute glyph":@"zero glyph"}];
                    }
                    if(url)CFRelease(url);CFRelease(postscript);
                }
                CFRelease(shaped);[attributed release];CFRelease(font);
            }
        }
    }
    NSDictionary *result=@{@"kind":@"complete-actual-CoreText-corpus-glyph-check",@"units":@(units),
        @"stylesPerUnit":@2,@"localeUnits":counts,@"runs":@(runs),@"glyphs":@(glyphs),
        @"zeroGlyphsForInvisibleControls":@(ignored),@"missingGlyphs":failures,@"resolvedFaces":faces,
        @"boundary":@"Actual system CoreText shaping/fallback, regular and bold, over complete logical units. No screenshot/readability/line-layout acceptance."};
    NSData *encoded=[NSJSONSerialization dataWithJSONObject:result options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
    if(![encoded writeToFile:[NSString stringWithUTF8String:argv[2]] options:NSDataWritingWithoutOverwriting error:nil])return 5;
    std::cout<<"units="<<units<<" glyphs="<<glyphs<<" missing="<<failures.count<<"\n";
    return failures.count?1:0;
}
