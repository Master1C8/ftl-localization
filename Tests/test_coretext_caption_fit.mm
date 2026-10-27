#include "../native/FTLCoreTextFit.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>

int main() {
    auto shortFace=FTLCreateFittedFont(CFSTR("Helvetica-Bold"),11,CFSTR("Sound"),138);
    assert(std::abs(CTFontGetCapHeight(shortFace)-11)<0.01);
    CFRelease(shortFace);
    const CFStringRef labels[]={CFSTR("Volumen del sonido"),CFSTR("Volumen de la música"),
        CFSTR("Pausa automática al cambiar de ventana: Activado"),CFSTR("الصوت Sonic 12/34"),CFSTR("ध्वनि की मात्रा")};
    for(auto text:labels) {
        auto natural=FTLCreateFittedFont(CFSTR("Helvetica-Bold"),11,text,0);
        double before=FTLTextAdvance(natural,text);
        double budget=before*.8;
        auto fitted=FTLCreateFittedFont(CFSTR("Helvetica-Bold"),11,text,budget);
        assert(FTLTextAdvance(fitted,text)<=budget+0.1);
        assert(CTFontGetCapHeight(fitted)<CTFontGetCapHeight(natural));
        CFRelease(natural);CFRelease(fitted);
    }
    auto traditional=FTLCreateFittedFont(CFSTR("PingFangTC-Regular"),24,CFSTR("繁體中文：遊戲暫停"),160);
    auto traditionalName=CTFontCopyPostScriptName(traditional);
    assert(CFEqual(traditionalName,CFSTR("PingFangTC-Regular")));
    assert(FTLTextAdvance(traditional,CFSTR("繁體中文：遊戲暫停"))<=160.1);
    CFRelease(traditionalName);CFRelease(traditional);
    std::puts("PASS: real CoreText preserves fitting captions and fits complete Latin, RTL and Indic labels.");
}
