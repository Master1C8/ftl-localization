#include "../native/FTLCoreTextParagraph.hpp"
#include <cassert>
#include <cstdio>
#include <vector>

double meanPosition(CTLineRef line,CFRange selected) {
    auto runs=CTLineGetGlyphRuns(line);double total=0;int count=0;
    for(CFIndex n=0;n<CFArrayGetCount(runs);++n) {
        auto run=(CTRunRef)CFArrayGetValueAtIndex(runs,n);
        std::vector<CFIndex> indices(CTRunGetGlyphCount(run));
        std::vector<CGPoint> positions(indices.size());
        CTRunGetStringIndices(run,CFRangeMake(0,0),indices.data());
        CTRunGetPositions(run,CFRangeMake(0,0),positions.data());
        for(size_t i=0;i<indices.size();++i)if(indices[i]>=selected.location&&indices[i]<selected.location+selected.length) {
            if(selected.location==0)assert(!(CTRunGetStatus(run)&kCTRunStatusRightToLeft));
            total+=positions[i].x;++count;
        }
    }
    assert(count>0);return total/count;
}
double characterPosition(CTLineRef line,CFIndex selected) {
    auto runs=CTLineGetGlyphRuns(line);
    for(CFIndex n=0;n<CFArrayGetCount(runs);++n) {
        auto run=(CTRunRef)CFArrayGetValueAtIndex(runs,n);
        std::vector<CFIndex> indices(CTRunGetGlyphCount(run));std::vector<CGPoint> positions(indices.size());
        CTRunGetStringIndices(run,CFRangeMake(0,0),indices.data());CTRunGetPositions(run,CFRangeMake(0,0),positions.data());
        for(size_t i=0;i<indices.size();++i)if(indices[i]==selected)return positions[i].x;
    }
    assert(false);return 0;
}
int main() {
    CTFontRef font=CTFontCreateWithName(CFSTR("Helvetica"),18,nullptr);
    for(CFStringRef text:{CFSTR("FTL (123) العربية"),CFSTR("FTL (123) فارسی"),CFSTR("FTL (123) עברית")}) {
        CFIndex length=CFStringGetLength(text);
        for(bool rtl:{false,true}) {
            auto attributed=FTLAttributedParagraph(text,font,rtl);
            auto setter=CTTypesetterCreateWithAttributedString(attributed);
            auto line=CTTypesetterCreateLine(setter,CFRangeMake(0,length));
            auto latin=meanPosition(line,CFRangeMake(0,3));
            auto script=meanPosition(line,CFRangeMake(10,length-10));
            // Matching control differs only in paragraph direction. A Latin
            // prefix must not force an Arabic/Persian/Hebrew paragraph to LTR.
            assert(rtl ? latin>script : latin<script);
            CFRelease(line);CFRelease(setter);CFRelease(attributed);
        }
    }
    for(CFStringRef text:{CFSTR("Markan."),CFSTR("Jon."),CFSTR("Έλναμ."),CFSTR("1/4.")}) {
        for(bool rtl:{false,true}) {
            assert(!FTLParagraphUsesRTL(text,rtl));
            auto attributed=FTLAttributedParagraph(text,font,rtl);auto line=CTLineCreateWithAttributedString(attributed);
            auto length=CFStringGetLength(text);
            assert(characterPosition(line,length-1)>characterPosition(line,length-2));
            CFRelease(line);CFRelease(attributed);
        }
    }
    for(CFStringRef text:{CFSTR("مراد."),CFSTR("משה.")}) {
        assert(FTLParagraphUsesRTL(text,true));
        auto attributed=FTLAttributedParagraph(text,font,true);auto line=CTLineCreateWithAttributedString(attributed);
        assert(characterPosition(line,CFStringGetLength(text)-1)<characterPosition(line,0));
        CFRelease(line);CFRelease(attributed);
    }
    CFRelease(font);
    std::puts("PASS: Latin-leading RTL paragraphs retain locale direction; pure Latin/Greek names and numbers retain their LTR suffix; actual RTL names retain RTL punctuation.");
}
