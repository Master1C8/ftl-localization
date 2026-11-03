// Bounded macOS-only feasibility probe. Only VNPROBE-prefixed diagnostic
// strings use CoreText; all other game text follows the original renderer.
// The game file is never patched by this library. A guarded QA child loads it.
// SIL call signatures/constants are independently checked against FTL 1.6.13
// disassembly; no SIL implementation source is included here.
#import <Foundation/Foundation.h>
#import <CoreText/CoreText.h>
#import <CoreGraphics/CoreGraphics.h>
#include <mach/mach.h>
#include <mach-o/dyld.h>
#include <sys/mman.h>
#include <unistd.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
struct FontData { float nativeSize; int id; float size, baseline, height; };
struct Point { float x, y; };
struct Color { float r, g, b, a; };
struct Vertex { float x, y, z, u, v; };
struct Role { float cap, nativeHeight; bool bold; };
struct Block { int texture=0, width=0, height=0; float advance=0, lineHeight=0; int lines=0; };
using Print = Point (*)(const FontData&, float, float, int, int, const std::string&);
using Init = void (*)(FontData*, const void*, int, int, int);
using Measure = Point (*)(const FontData&, int, const std::string&);
Print originalPrint;
Init originalInit;
Measure originalMeasure;
intptr_t slide;
FILE *logFile;
template<class F> F at(uintptr_t address) { return reinterpret_cast<F>(address+slide); }
auto& roles() { static std::unordered_map<int,Role> value; return value; }
auto& blocks() { static std::unordered_map<std::string,Block> value; return value; }

void fatal(const char *message) { std::fprintf(stderr,"FTL CoreText probe: %s\n",message); std::abort(); }
uint32_t be32(const uint8_t *p) { return uint32_t(p[0])<<24|uint32_t(p[1])<<16|uint32_t(p[2])<<8|p[3]; }

void *hook(uintptr_t address, void *replacement, const uint8_t *expected, size_t count) {
    uint8_t *target=at<uint8_t*>(address);
    if(std::memcmp(target,expected,count)) fatal("Unsupported function bytes; no hook applied");
    auto trampoline=static_cast<uint8_t*>(mmap(nullptr,4096,PROT_READ|PROT_WRITE|PROT_EXEC,MAP_PRIVATE|MAP_ANON,-1,0));
    if(trampoline==MAP_FAILED) fatal("Cannot allocate bounded trampoline");
    auto jump=[](uint8_t *where,void *destination) {
        const uint8_t opcode[]={0xff,0x25,0,0,0,0};
        std::memcpy(where,opcode,6);std::memcpy(where+6,&destination,8);
    };
    std::memcpy(trampoline,target,count);jump(trampoline+count,target+count);
    size_t page=getpagesize();vm_address_t start=reinterpret_cast<uintptr_t>(target)&~(page-1);
    if(vm_protect(mach_task_self(),start,page,false,VM_PROT_READ|VM_PROT_WRITE|VM_PROT_COPY)!=KERN_SUCCESS)
        fatal("Cannot make verified QA code page writable");
    std::memset(target,0x90,count);jump(target,replacement);
    if(vm_protect(mach_task_self(),start,page,false,VM_PROT_READ|VM_PROT_EXECUTE)!=KERN_SUCCESS)
        fatal("Cannot restore QA code page protections");
    __builtin___clear_cache(reinterpret_cast<char*>(target),reinterpret_cast<char*>(target+count));
    return trampoline;
}

void initBitmap(FontData *font,const void *data,int length,int size,int spacing) {
    originalInit(font,data,length,size,spacing);
    const auto *bytes=static_cast<const uint8_t*>(data);
    if(length<24||std::memcmp(bytes,"FONT\1",5)) return;
    uint32_t offset=be32(bytes+8);unsigned count=unsigned(bytes[12])<<8|bytes[13];
    if(offset!=24||uint64_t(offset)+uint64_t(count)*16>unsigned(length)) fatal("Unknown bitmap table");
    for(unsigned i=0;i<count;i++) {
        const auto *record=bytes+offset+i*16;
        if(be32(record)==65) {
            roles()[font->id]={float(record[9]),float(bytes[5]),record[9]>=11};
            if(logFile) std::fprintf(logFile,"font id=%d native=%g size=%g baseline=%g line=%g cap=%d\n",font->id,font->nativeSize,font->size,font->baseline,font->height,record[9]);
            return;
        }
    }
}

Block raster(const FontData& font,const std::string& text,int wrap) {
    @autoreleasepool {
        auto found=roles().find(font.id);
        Role role=found==roles().end()?Role{font.size*.7f,font.size,false}:found->second;
        CTFontRef unit=CTFontCreateWithName(role.bold?CFSTR("Helvetica-Bold"):CFSTR("Helvetica"),1,nullptr);
        double cap=role.cap*font.size/std::max(1.f,role.nativeHeight);
        CTFontRef face=CTFontCreateCopyWithAttributes(unit,cap/CTFontGetCapHeight(unit),nullptr,nullptr);
        CFRelease(unit);
        NSString *string=[[NSString alloc] initWithBytes:text.data() length:text.size() encoding:NSUTF8StringEncoding];
        if(!string) fatal("Diagnostic text is not UTF-8");
        NSDictionary *attributes=@{(__bridge NSString*)kCTFontAttributeName:(__bridge id)face};
        NSAttributedString *attributed=[[NSAttributedString alloc] initWithString:string attributes:attributes];
        CTTypesetterRef setter=CTTypesetterCreateWithAttributedString((__bridge CFAttributedStringRef)attributed);
        std::vector<CTLineRef> lines;
        CFIndex position=0,length=string.length;
        double widest=0,ascent=0,descent=0;
        while(position<length) {
            CFIndex next=position;
            while(next<length&&[string characterAtIndex:next]!='\n') next++;
            CFIndex take=next-position;
            if(wrap>0) take=std::min(take,CTTypesetterSuggestLineBreak(setter,position,wrap));
            if(take==0&&next!=position) fatal("Typesetter made no progress");
            CTLineRef line=CTTypesetterCreateLine(setter,CFRangeMake(position,take));
            double a,d,leading;
            widest=std::max(widest,CTLineGetTypographicBounds(line,&a,&d,&leading));
            ascent=std::max(ascent,a);descent=std::max(descent,d);lines.push_back(line);
            if(logFile) {
                CFArrayRef runs=CTLineGetGlyphRuns(line);
                for(CFIndex i=0;i<CFArrayGetCount(runs);i++) {
                    CTRunRef run=static_cast<CTRunRef>(CFArrayGetValueAtIndex(runs,i));
                    CTFontRef actual=static_cast<CTFontRef>(CFDictionaryGetValue(CTRunGetAttributes(run),kCTFontAttributeName));
                    CFStringRef name=CTFontCopyPostScriptName(actual);char buffer[256]={};CFStringGetCString(name,buffer,sizeof(buffer),kCFStringEncodingUTF8);CFRelease(name);
                    std::vector<CGGlyph> glyphs(CTRunGetGlyphCount(run));CTRunGetGlyphs(run,CFRangeMake(0,0),glyphs.data());
                    std::fprintf(logFile,"run face=%s glyphs=%zu zeros=%zu rtl=%d\n",buffer,glyphs.size(),std::count(glyphs.begin(),glyphs.end(),0),bool(CTRunGetStatus(run)&kCTRunStatusRightToLeft));
                }
            }
            position+=take;if(position==next&&position<length)position++;
        }
        Block result;result.advance=widest;result.lines=int(lines.size());
        result.lineHeight=std::max(double(font.height),std::ceil(ascent+descent+1));
        result.width=std::max(1,int(std::ceil(widest))+8);
        result.height=std::max(1,int(std::ceil(result.lineHeight*result.lines))+8);
        std::vector<uint8_t> alpha(size_t(result.width)*result.height);
        CGContextRef context=CGBitmapContextCreate(alpha.data(),result.width,result.height,8,result.width,nullptr,kCGImageAlphaOnly);
        if(!context)fatal("Cannot create diagnostic alpha bitmap");
        CGContextSetTextMatrix(context,CGAffineTransformIdentity);
        CGContextSetGrayFillColor(context,1,1);
        CGContextSetShouldAntialias(context,true);
        for(size_t i=0;i<lines.size();i++) {
            CGContextSetTextPosition(context,4,result.height-4-ascent-i*result.lineHeight);
            CTLineDraw(lines[i],context);CFRelease(lines[i]);
        }
        CGContextRelease(context);CFRelease(setter);CFRelease(face);[attributed release];[string release];
        result.texture=at<int(*)(int,int,const void*,int,int,int,int)>(0x1002053a0)(result.width,result.height,alpha.data(),0x40,result.width,0,0);
        if(!result.texture)fatal("Native texture creation rejected probe");
        at<void(*)(int,int,int)>(0x100206b40)(result.texture,0,0);
        if(logFile){std::fprintf(logFile,"block font=%d cap=%g width=%d height=%d lines=%d advance=%g text=%s\n",font.id,cap,result.width,result.height,result.lines,result.advance,text.c_str());std::fflush(logFile);}
        return result;
    }
}

const Block& getBlock(const FontData& font,int width,const std::string& text) {
    std::string content=text.substr(8),key=std::to_string(font.id)+":"+std::to_string(font.size)+":"+std::to_string(width)+":"+content;
    auto& cache=blocks();if(!cache.count(key))cache.emplace(key,raster(font,content,width));
    return cache.at(key);
}

Point measure(const FontData& font,int width,const std::string& text) {
    if(text.compare(0,8,"VNPROBE:"))return originalMeasure(font,width,text);
    const Block& image=getBlock(font,width,text);
    return {image.advance,image.lines*image.lineHeight};
}

Point print(const FontData& font,float x,float y,int width,int align,const std::string& text) {
    if(text.compare(0,8,"VNPROBE:"))return originalPrint(font,x,y,width,align,text);
    const Block& image=getBlock(font,width,text);
    float left=x-4;if(align==1)left-=image.advance/2;else if(align==2)left-=image.advance;
    float top=y-4,right=left+image.width,bottom=top+image.height;
    Vertex vertices[]={{left,top,0,0,1},{right,top,0,1,1},{right,bottom,0,1,0},{left,bottom,0,0,0}};
    const uint32_t format[]={0x00a30000,0x10a2000c,0};
    int primitive=at<int(*)(int,const void*,const uint32_t*,int,int)>(0x100203b90)(6,vertices,format,sizeof(Vertex),4);
    if(!primitive)fatal("Native geometry creation rejected probe");
    Color color=at<Color(*)()>(0x100146f40)(),tint=at<Color(*)()>(0x100147010)();
    Color combined={color.r*tint.r,color.g*tint.g,color.b*tint.b,color.a*tint.a};
    at<void(*)(const Color*)>(0x100205130)(&combined);
    at<void(*)(int,int)>(0x100206c00)(0,image.texture);
    float offset[]={0,0};at<void(*)(const float*)>(0x1002052a0)(offset);
    at<void(*)(int)>(0x100203cb0)(primitive);
    at<void(*)(int)>(0x100203e70)(primitive);
    at<void(*)(const Color*)>(0x100205130)(&color);
    return {x+image.advance,y+image.lines*image.lineHeight};
}

__attribute__((constructor)) void initialize() {
    if(!std::getenv("FTL_QA_CORETEXT_PROBE"))fatal("Explicit guarded probe environment missing");
    const char *path=std::getenv("FTL_QA_CORETEXT_LOG");if(!path)fatal("Missing private probe log");
    logFile=std::fopen(path,"wx");if(!logFile)fatal("Probe log already exists or is inaccessible");
    slide=_dyld_get_image_vmaddr_slide(0);
    // Both displaced prologues have complete instructions and no relative
    // operands. Their independently checked trampolines need no relocation.
    const uint8_t printBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0xc8,0,0,0};
    const uint8_t initBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x53,0x50,0x45,0x89,0xc6,0x41,0x89,0xcf};
    const uint8_t measureBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x53,0x48,0x83,0xec,0x28,0x49,0x89,0xff};
    originalInit=reinterpret_cast<Init>(hook(0x10014fe60,reinterpret_cast<void*>(initBitmap),initBytes,sizeof(initBytes)));
    originalPrint=reinterpret_cast<Print>(hook(0x10014ff10,reinterpret_cast<void*>(print),printBytes,sizeof(printBytes)));
    originalMeasure=reinterpret_cast<Measure>(hook(0x100151a60,reinterpret_cast<void*>(measure),measureBytes,sizeof(measureBytes)));
    std::fprintf(logFile,"installed bounded in-memory probe; slide=%lld\n",static_cast<long long>(slide));std::fflush(logFile);
}
}
