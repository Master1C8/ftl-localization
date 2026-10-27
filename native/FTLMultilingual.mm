// FTL 1.6.13 macOS multilingual renderer, derived from the orientation-corrected
// frozen CoreText feasibility probe. Exact prologues reject other game versions.
// Official locales and existing Russian VN retain their original renderer.
// QA profile routing is enabled only by an explicit task-owned absolute path.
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
#include <unordered_set>
#include <new>
#include <dlfcn.h>
#include <time.h>
#include "FTLCoreTextLine.hpp"
#include "FTLLocaleGrid.hpp"
#include "FTLCoreTextFit.hpp"
#include "FTLCaptionRule.hpp"
#include "FTLCoreTextLayout.hpp"
#include "FTLCoreTextParagraph.hpp"
#include "FTLUTF8Tail.hpp"
#include "FTLUTF8TailThunk.hpp"
#include "FTLTextContrast.hpp"
#include "FTLFontFit.hpp"
#include "FTLQAInput.hpp"
#include "FTLCoreTextWrap.hpp"
#include "FTLNativeFontPlacement.hpp"

namespace {
struct FontData { float nativeSize; int id; float size, baseline, height; };
struct Point { float x, y; };
struct Color { float r, g, b, a; };
struct DriveCaption { FontData font;float x,y;int width,align;std::string text,locale;Color color; };
auto& driveCaptions(){static std::vector<DriveCaption> value;return value;}
bool collectingDrive=false,replayingDrive=false;
bool renderingNativeHangar=false;
void replayDriveCaptions();
struct Vertex { float x, y, z, u, v; };
struct Role { float cap, nativeHeight; bool bold; float topInset=0; };
struct Block { int texture=0, width=0, height=0; float advance=0, lineHeight=0, baseline=0,inkAbove=0,inkBelow=0; int lines=0; int maxAlpha=0,maxAlphaX=0,maxAlphaY=0; };
struct ButtonCaptionDraw { FontData font;float x,y;int width,align;std::string text;Color color; };
struct ButtonCaptionContext {
    double y,height,inkTop=1e20,inkBottom=-1e20;
    bool flushing=false,hasRTL=false,profileDelete=false;
    std::vector<ButtonCaptionDraw> draws;
};
ButtonCaptionContext *buttonCaptionContext=nullptr;
using Print = Point (*)(const FontData&, float, float, int, int, const std::string&);
using Init = void (*)(FontData*, const void*, int, int, int);
using Measure = Point (*)(const FontData&, int, const std::string&);
Print originalPrint;
Init originalInit;
Measure originalMeasure;
intptr_t slide;
FILE *logFile;
bool qaScenesEnabled=false;
int qaDriveState=0;
bool qaPaused=false,qaJumpCaptionPainted=false;
auto& qaJumpCaption(){static std::string value;return value;}
auto& qaScenePath(){static std::string value;return value;}
auto& qaWeaponTitle(){static std::string value;return value;}
uint64_t qaPaintCount=0,qaFrames=0;
unsigned qaSceneBits=0;
int qaInfoDepth=0;
bool qaWeaponTooltip=false;
auto& qaInputPath(){static std::string value;return value;}
template<class F> F at(uintptr_t address);
using GetText = std::string (*)(void*, const std::string&, const std::string&);
GetText originalGetText;
using ChooserOperation = void (*)(void*);
ChooserOperation originalChooserInit;
ChooserOperation originalChooserRender;
ChooserOperation originalDriveButton;
ChooserOperation originalTextButtonRender;
void textButtonRender(void *self);
using WeaponSet = void (*)(void*,const void*,int,bool,int);
WeaponSet originalWeaponSet;
void fitWeaponInfoBox(void *self);
void weaponSet(void *self,const void *blueprint,int status,bool force,int adjustment) {
    originalWeaponSet(self,blueprint,status,force,adjustment);
    fitWeaponInfoBox(self);
}
void *textLibrary = nullptr;
auto& runtimeCodes() { static std::unordered_set<std::string> value; return value; }
auto& nativeLabels() { static std::unordered_set<std::string> value; return value; }
auto& localeFaces() { static std::unordered_map<std::string,std::pair<std::string,std::string>> value; return value; }
auto& rtlLocales() { static std::unordered_set<std::string> value; return value; }
auto& smallGridLocales() { static std::unordered_set<std::string> value; return value; }
auto& boldSmallLocales() { static std::unordered_set<std::string> value; return value; }
auto& smallCapMinimums() { static std::unordered_map<std::string,double> value; return value; }
auto& smallBrightnessFloors() { static std::unordered_map<std::string,float> value; return value; }
auto& singleWordFitLocales() { static std::unordered_set<std::string> value; return value; }
struct BudgetSpec { double width; std::vector<int> nativeSizes; double height=0; bool splitLines=false; double rtlPreferredCap=0,rtlYOffset=0,alignmentBandHeight=0,minimumBrightness=0,minimumCap=0; std::unordered_map<std::string,double> minimumCapByRuntimeCode; std::vector<std::string> runtimeCodes; };
const std::string& activeLocale();
auto& captionBudgets() { static std::vector<FTLCaptionRule> value; return value; }
auto& budgetKeys() { static std::unordered_map<std::string,BudgetSpec> value; return value; }
auto& rememberedCaptions() { static std::unordered_set<std::string> value; return value; }
void rememberCaption(const std::string& key,const std::string& value) {
    auto found=budgetKeys().find(key);
    if(found==budgetKeys().end()||!rememberedCaptions().insert(key+"\n"+value).second)return;
    std::string display=value;
    for(size_t p=0;(p=display.find("\\n",p))!=std::string::npos;){display.replace(p,2,"\n");++p;}
    auto macro=display.find("\\1");
    captionBudgets().push_back({display.substr(0,macro),macro==std::string::npos?"":display.substr(macro+2),found->second.width,macro!=std::string::npos,found->second.nativeSizes,found->second.height,found->second.rtlPreferredCap,found->second.rtlYOffset,found->second.alignmentBandHeight,found->second.minimumBrightness,found->second.minimumCap,found->second.minimumCapByRuntimeCode,found->second.runtimeCodes});
    if(found->second.splitLines) {
        size_t count=1+std::count(display.begin(),display.end(),'\n');
        for(size_t start=0;start<display.size();) {
            size_t end=display.find('\n',start);if(end==std::string::npos)end=display.size();
            if(end>start)captionBudgets().push_back({display.substr(start,end-start),"",found->second.width,false,found->second.nativeSizes,found->second.height/count,found->second.rtlPreferredCap,found->second.rtlYOffset,found->second.alignmentBandHeight,found->second.minimumBrightness,found->second.minimumCap,found->second.minimumCapByRuntimeCode,found->second.runtimeCodes});
            start=end+1;
        }
    }
}
double captionBudget(const FontData& font,const std::string& value) {
    double result=nativeLabels().count(value)?244:0;
    for(const auto& entry:captionBudgets()) {
        if(entry.matches(value,int(font.nativeSize),activeLocale())&&(result==0||entry.width<result))result=entry.width;
    }
    return result;
}
double captionHeightBudget(const FontData& font,const std::string& value) {
    double result=0;
    for(const auto& entry:captionBudgets())if(entry.height>0&&entry.matches(value,int(font.nativeSize),activeLocale())&&(result==0||entry.height<result))result=entry.height;
    return result;
}
std::pair<double,double> captionPlacement(const FontData& font,const std::string& value,double lineHeight) {
    std::pair<double,double> result{0,0};
    for(const auto& rule:captionBudgets())if(rule.matches(value,int(font.nativeSize),activeLocale())) {
        if(rule.alignmentBandHeight>0)result.first=std::min(result.first,rule.alignmentBandHeight-lineHeight);
        result.second=std::max(result.second,rule.minimumBrightness);
    }
    return result;
}
const std::string& activeLocale() {
    static const std::string empty;
    return textLibrary ? *reinterpret_cast<const std::string*>(static_cast<const char*>(textLibrary)+0x30) : empty;
}
void driveButton(void *self) {
    struct Restore {bool old;~Restore(){collectingDrive=old;}} restore{collectingDrive};
    collectingDrive=runtimeCodes().count(activeLocale());
    if(collectingDrive)driveCaptions().clear();
    originalDriveButton(self);
}
std::pair<double,double> rtlCaptionMetrics(const FontData& font,const std::string& value) {
    std::pair<double,double> result{0,0};
    if(!rtlLocales().count(activeLocale()))return result;
    for(const auto& rule:captionBudgets())if(rule.matches(value,int(font.nativeSize),activeLocale())&&rule.rtlPreferredCap>result.first)result={rule.rtlPreferredCap,rule.rtlYOffset};
    return result;
}
bool useCoreText(const std::string& text) {
    return runtimeCodes().count(activeLocale()) || nativeLabels().count(text);
}
std::string getText(void *library, const std::string& key, const std::string& locale) {
    textLibrary=library;
    std::string value=originalGetText(library,key,locale);
    if(qaScenesEnabled) {
        if(key=="button_jump")qaJumpCaption()=value;
        if(collectingDrive&&key=="ftl_ready")qaDriveState=2;
        if(collectingDrive&&key=="ftl_charging")qaDriveState=1;
    }
    if(qaScenesEnabled&&(key=="weapon_MISSILES_2_title"||key=="weapon_MISSILES_2_PLAYER_title"))qaWeaponTitle()=value;
    if(runtimeCodes().count(activeLocale())||runtimeCodes().count(locale))rememberCaption(key,value);
    return value;
}
struct IntegerPoint { int x, y; };
struct ButtonVector { void **begin, **end, **capacity; };
ButtonVector& chooserButtons(void *chooser) {
    return *reinterpret_cast<ButtonVector*>(static_cast<char*>(chooser)+0x20);
}
void chooserInit(void *chooser) {
    originalChooserInit(chooser);
    auto& buttons=chooserButtons(chooser);
    auto count=buttons.end-buttons.begin;
    if(count<=16)return;
    if(count>32)std::abort();
    for(int i=0;i<count;i++) {
        auto position=FTLLocaleGridPosition(i,int(count));
        at<void(*)(void*,IntegerPoint)>(0x1000aa430)(buttons.begin[i],{position.x,position.y});
    }
}
void chooserRender(void *chooser) {
    auto& buttons=chooserButtons(chooser);
    auto count=buttons.end-buttons.begin;
    if(count<=16){originalChooserRender(chooser);return;}
    auto& codes=*at<std::vector<std::string>*>(0x10034b7a0);
    if(count>32||codes.size()!=size_t(count))std::abort();
    void *library=at<void*>(0x100347768);
    std::string saved=*reinterpret_cast<std::string*>(static_cast<char*>(library)+0x30);
    auto setLanguage=at<void(*)(void*,const std::string&)>(0x1001545f0);
    auto draw=at<void(*)(void*,const std::string&,int,int,int,Color,float,bool)>(0x10015b740);
    for(int i=0;i<count;i++) {
        auto position=FTLLocaleGridPosition(i,int(count));
        setLanguage(library,codes[i]);
        std::string part=position.row==0 ? "optionsUI/language_top.png" :
            position.row==position.rowsInColumn-1 ? "optionsUI/language_bottom.png" : "optionsUI/language_mid.png";
        int top=360-(position.rowsInColumn*37+9)/2;
        int y=position.row==0 ? top : top+46+(position.row-1)*37;
        draw(at<void*>(0x1003477b8),part,position.x-17,y,0,{1,1,1,1},1,false);
        auto table=*reinterpret_cast<void(***)(void*)>(buttons.begin[i]);
        table[7](buttons.begin[i]);
    }
    setLanguage(library,saved);
}
template<class F> F at(uintptr_t address) { return reinterpret_cast<F>(address+slide); }
auto& roles() { static std::unordered_map<int,Role> value; return value; }
struct CachedBlock { Block image; uint64_t lastUsed; };
auto& blocks() { static std::unordered_map<std::string,CachedBlock> value; return value; }

void fatal(const char *message) { std::fprintf(stderr,"FTL CoreText probe: %s\n",message); std::abort(); }
uint32_t be32(const uint8_t *p) { return uint32_t(p[0])<<24|uint32_t(p[1])<<16|uint32_t(p[2])<<8|p[3]; }

void *hook(uintptr_t address, void *replacement, const uint8_t *expected, size_t count, bool makeTrampoline=true) {
    uint8_t *target=at<uint8_t*>(address);
    if(std::memcmp(target,expected,count)) fatal("Unsupported function bytes; no hook applied");
    uint8_t *trampoline=nullptr;
    auto jump=[](uint8_t *where,void *destination) {
        const uint8_t opcode[]={0xff,0x25,0,0,0,0};
        std::memcpy(where,opcode,6);std::memcpy(where+6,&destination,8);
    };
    if(makeTrampoline) {
        trampoline=static_cast<uint8_t*>(mmap(nullptr,4096,PROT_READ|PROT_WRITE|PROT_EXEC,MAP_PRIVATE|MAP_ANON,-1,0));
        if(trampoline==MAP_FAILED) fatal("Cannot allocate bounded trampoline");
        std::memcpy(trampoline,target,count);jump(trampoline+count,target+count);
    }
    size_t page=getpagesize();vm_address_t start=reinterpret_cast<uintptr_t>(target)&~(page-1);
    if(vm_protect(mach_task_self(),start,page,false,VM_PROT_READ|VM_PROT_WRITE|VM_PROT_COPY)!=KERN_SUCCESS)
        fatal("Cannot make verified QA code page writable");
    std::memset(target,0x90,count);jump(target,replacement);
    if(vm_protect(mach_task_self(),start,page,false,VM_PROT_READ|VM_PROT_EXECUTE)!=KERN_SUCCESS)
        fatal("Cannot restore QA code page protections");
    __builtin___clear_cache(reinterpret_cast<char*>(target),reinterpret_cast<char*>(target+count));
    return trampoline;
}

std::string& eraseCrewNameTail(std::string& value,size_t position,size_t count) {
    if(runtimeCodes().count(activeLocale())&&count==1&&position+1==value.size()) {
        if(!FTLEraseFinalUTF8Grapheme(value))fatal("Crew name was not UTF-8 before native shortening");
        return value;
    }
    return value.erase(position,count);
}

void installCrewNameBoundary() {
    // CrewBlueprint::ShortenName keeps its original50px rule, preset names,
    // token selection and period suffix. Only its unsafe erase operation changes
    // for the21 new locales; official and existing RU behavior delegates exactly.
    const uint8_t expected[]={0x48,0xff,0xce,0x48,0x29,0xce,0xba,0x01,0,0,0,0x48,0x89,0xdf,0xe8,0xad,0x54,0x12,0};
    auto code=FTLMakeCrewEraseThunk(reinterpret_cast<uintptr_t>(&eraseCrewNameTail),
        reinterpret_cast<uintptr_t>(at<void*>(0x10018db99)));
    void *memory=mmap(nullptr,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
    if(memory==MAP_FAILED)fatal("Cannot allocate crew-name boundary thunk");
    std::memcpy(memory,code.data(),code.size());
    if(mprotect(memory,4096,PROT_READ|PROT_EXEC))fatal("Cannot seal crew-name boundary thunk");
    __builtin___clear_cache(static_cast<char*>(memory),static_cast<char*>(memory)+code.size());
    hook(0x10018db86,memory,expected,sizeof(expected),false);
}

void qaCrewNameRegression() {
    static bool done=false;
    if(done||!std::getenv("FTL_QA_UTF8_CREW_REGRESSION")||!runtimeCodes().count(activeLocale()))return;
    done=true;
    @autoreleasepool {
        std::string input=u8"Έλναμπναμπ";
        using Shorten=std::string(*)(std::string);
        std::string result=at<Shorten>(0x10018d5b0)(input);
        if(FTLFinalGraphemeByteStart(result)==std::string::npos)fatal("Native crew regression returned invalid UTF-8");
        using GetFont=FontData*(*)(void*,int,bool);
        FontData *font=at<GetFont>(0x10015ad40)(at<void*>(0x1003477b8),6,true);
        float originalWidth=at<Measure>(0x100151a60)(*font,1000,input).x;
        float shortenedWidth=at<Measure>(0x100151a60)(*font,1000,result).x;
        if(originalWidth<=50||shortenedWidth>50||result==input)fatal("Native crew shortening regression did not exercise the reported long-name path");
        NSDictionary *record=@{@"pid":@(getpid()),@"runtimeLocale":[NSString stringWithUTF8String:activeLocale().c_str()],
            @"input":[NSString stringWithUTF8String:input.c_str()],@"result":[NSString stringWithUTF8String:result.c_str()],
            @"inputWidth":@(originalWidth),@"resultWidth":@(shortenedWidth),@"nativeLimit":@50,
            @"validUTF8":@YES,@"boundary":@"Actual native CrewBlueprint::ShortenName and font measurement; isolated QA only"};
        NSData *bytes=[NSJSONSerialization dataWithJSONObject:record options:NSJSONWritingSortedKeys error:nullptr];
        NSString *path=[NSString stringWithUTF8String:(qaScenePath()+".crew-shortening.json").c_str()];
        if(!bytes||![bytes writeToFile:path options:NSDataWritingAtomic error:nullptr])fatal("Cannot save native crew shortening regression");
    }
}

// QA-only observation of actual native render paths. Hidden render methods
// count only if they actually print; no scene is created or selected here.
using QARender=void(*)(void*);
QARender qaOriginalFrame,qaOriginalMenu,qaOriginalOptions,qaOriginalHangar,
         qaOriginalChoice,qaOriginalEquipment,qaOriginalGameplay,qaOriginalInfo;
enum QABit { QAMenu=1,QAOptions=2,QAHangar=4,QAChoice=8,QAEquipment=16,QAGameplay=32,QAInfo=64 };
void qaObserved(QARender original,void *self,unsigned bit) {
    uint64_t before=qaPaintCount;original(self);
    if(qaPaintCount>before)qaSceneBits|=bit;
}
void qaMenu(void *self){qaObserved(qaOriginalMenu,self,QAMenu);}
void qaOptions(void *self){qaObserved(qaOriginalOptions,self,QAOptions);}
void qaHangar(void *self){
    struct Restore {bool old;~Restore(){renderingNativeHangar=old;}} restore{renderingNativeHangar};
    renderingNativeHangar=true;
    if(qaScenesEnabled)qaObserved(qaOriginalHangar,self,QAHangar);
    else qaOriginalHangar(self);
}
void qaChoice(void *self){qaObserved(qaOriginalChoice,self,QAChoice);}
void qaEquipment(void *self){qaObserved(qaOriginalEquipment,self,QAEquipment);replayDriveCaptions();}
void qaGameplay(void *self){qaPaused=at<bool(*)(void*)>(0x1000bf470)(self);qaObserved(qaOriginalGameplay,self,QAGameplay);}
void qaInfo(void *self){++qaInfoDepth;qaObserved(qaOriginalInfo,self,QAInfo);--qaInfoDepth;}
const char *qaCurrentScene() {
    return (qaSceneBits&QAOptions)?"settings":(qaSceneBits&QAEquipment)?"equipment":
        (qaSceneBits&QAHangar)?"hangar":(qaSceneBits&QAChoice)?"event":
        (qaSceneBits&QAMenu)?"menu":(qaSceneBits&QAGameplay)?"gameplay":"unknown";
}
void qaInputJSON(const std::string& path,NSDictionary *value) {
    NSData *data=[NSJSONSerialization dataWithJSONObject:value options:0 error:nil];
    std::string temporary=path+".tmp-"+std::to_string(getpid());
    if(!data||![data writeToFile:[NSString stringWithUTF8String:temporary.c_str()] options:NSDataWritingWithoutOverwriting error:nil]||
       std::rename(temporary.c_str(),path.c_str()))fatal("QA input evidence write failed");
}
void qaInputTick(void *self) {
    if(!qaScenesEnabled||qaInputPath().empty())return;
    struct State {std::string sequence,action;int x=0,y=0,phase=-1,key=0;uint64_t frame=0;double time=0;bool pointer=false;};
    static State s;
    auto now=[](){struct timespec t;clock_gettime(CLOCK_REALTIME,&t);return t.tv_sec+t.tv_nsec/1e9;};
    auto ack=[&](const std::string& sequence,const char *status,const char *reason){
        qaInputJSON(qaInputPath()+".ack.json",@{@"pid":@(getpid()),@"sequence":[NSString stringWithUTF8String:sequence.c_str()],
          @"status":[NSString stringWithUTF8String:status],@"reason":[NSString stringWithUTF8String:reason],
          @"scene":[NSString stringWithUTF8String:qaCurrentScene()],@"frame":@(qaFrames),@"timestamp":@(now())});
    };
    // Calls use the exact supported native CApp event handlers, on its render
    // thread. No OS events or other application input are posted.
    auto move=[&](){
        const char *app=static_cast<const char*>(self);
        if(app[0x4148])return; // Language chooser is outside the finite route.
        at<void(*)(void*,int,int,int,int,bool,bool,bool)>(0x100006f60)(self,s.x,s.y,0,0,false,false,false);
        // CApp::OnMouseMove sets MouseControl position only. Normally the
        // next OnLoop refreshes menu/GUI hover flags; OS input can overwrite
        // the position before that loop. Refresh the same native UI handler
        // here so a direct native click consumes this command's actual point.
        if(app[0x20])at<void(*)(void*,int,int)>(0x1000e95c0)(static_cast<char*>(self)+0x20,s.x,s.y);
        else at<void(*)(void*,int,int)>(0x1000bee20)(*reinterpret_cast<void* const*>(app+0x10),s.x,s.y);
    };
    if(s.pointer)move();
    if(s.phase<0) {
        NSURL *url=[NSURL fileURLWithPath:[NSString stringWithUTF8String:qaInputPath().c_str()]];
        NSNumber *symbolic=nil,*regular=nil,*size=nil;
        [url getResourceValue:&symbolic forKey:NSURLIsSymbolicLinkKey error:nil];
        [url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:nil];
        [url getResourceValue:&size forKey:NSURLFileSizeKey error:nil];
        if(symbolic.boolValue||!regular.boolValue||size.unsignedLongLongValue>4096)return;
        NSData *bytes=[NSData dataWithContentsOfURL:url];
        id object=bytes?[NSJSONSerialization JSONObjectWithData:bytes options:0 error:nil]:nil;
        if(![object isKindOfClass:[NSDictionary class]])return;
        NSDictionary *request=object;NSString *sequence=request[@"sequence"],*action=request[@"action"],*scene=request[@"scene"];
        if(![sequence isKindOfClass:[NSString class]]||sequence.length!=32||![action isKindOfClass:[NSString class]]||![scene isKindOfClass:[NSString class]])return;
        std::string next=sequence.UTF8String;if(next==s.sequence)return;
        s.sequence=next;
        for(NSString *key in @[@"pid",@"x",@"y",@"notAfter"])
            if(![request[key] isKindOfClass:[NSNumber class]]){ack(next,"rejected","Numeric command fields required");return;}
        int x=[request[@"x"] intValue],y=[request[@"y"] intValue];
        double expiry=[request[@"notAfter"] doubleValue],timestamp=now();
        if([request[@"pid"] doubleValue]!=getpid()||[request[@"x"] doubleValue]!=x||[request[@"y"] doubleValue]!=y||
           !std::isfinite(expiry)||expiry<timestamp||expiry>timestamp+10 ||
           std::string(scene.UTF8String)!=qaCurrentScene()||!FTLQAInputAllowed(qaCurrentScene(),action.UTF8String,x,y)) {
            ack(next,"rejected","PID, expiry, scene or finite-route guard rejected command");return;
        }
        const char *app=static_cast<const char*>(self);
        if(app[0x4148]||*reinterpret_cast<const float*>(app+0x419c)!=1||*reinterpret_cast<const float*>(app+0x41a0)!=1||
           *reinterpret_cast<const int*>(app+0x41b4)||*reinterpret_cast<const int*>(app+0x41b8)||
           *reinterpret_cast<const int*>(app+0x4188)||*reinterpret_cast<const int*>(app+0x418c)) {
            ack(next,"rejected","Native viewport transform differs from calibrated1280x720");return;
        }
        if([action isEqualToString:@"space"]&&!at<bool(*)(void*)>(0x1000bf470)(*reinterpret_cast<void* const*>(app+0x10))) {
            ack(next,"rejected","Unpause command requires actual native paused gameplay");return;
        }
        s.action=action.UTF8String;s.x=x;s.y=y;s.frame=qaFrames;s.time=timestamp;s.phase=0;
        if(s.action=="click"||s.action=="hover"){s.pointer=true;move();}
        else {s.key=s.action=="escape"?27:s.action=="1"?49:s.action=="space"?32:105;at<void(*)(void*,int)>(0x100007210)(self,s.key);}
    }
    if(qaFrames<s.frame+3||now()-s.time<0.3)return;
    if(s.action=="click"&&s.phase==0) {
        at<void(*)(void*,int,int)>(0x100006eb0)(self,s.x,s.y);s.phase=1;s.frame=qaFrames;s.time=now();return;
    }
    if(s.action=="click")at<void(*)(void*,int,int)>(0x100006e10)(self,s.x,s.y);
    else if(s.action!="hover")at<void(*)(void*,int)>(0x100007110)(self,s.key);
    ack(s.sequence,"delivered","Native event handler completed; next scene requires independent observation");s.phase=-1;
}
void qaFrame(void *self) {
    driveCaptions().clear();
    qaInputTick(self);
    if(qaScenesEnabled){qaSceneBits=0;qaWeaponTooltip=false;qaDriveState=0;qaPaused=false;qaJumpCaptionPainted=false;++qaFrames;}
    qaOriginalFrame(self);
    driveCaptions().clear();
    if(!qaScenesEnabled)return;
    qaCrewNameRegression();
    const char *scene=qaCurrentScene();
    static unsigned previousBits=~0u;static bool previousTooltip=false;static double last=0;
    struct timespec now;clock_gettime(CLOCK_REALTIME,&now);double timestamp=now.tv_sec+now.tv_nsec/1e9;
    if(previousBits==qaSceneBits&&previousTooltip==qaWeaponTooltip&&timestamp-last<1)return;
    std::string temporary=qaScenePath()+".tmp-"+std::to_string(getpid());
    FILE *file=std::fopen(temporary.c_str(),"w");if(!file)fatal("QA scene observation file unavailable");
    std::fprintf(file,"{\"pid\":%d,\"frame\":%llu,\"scene\":\"%s\",\"renderBits\":%u,\"weaponTooltip\":%s,\"runtimeLocale\":\"%s\",\"timestamp\":%.6f,\"ftlState\":%d,\"paused\":%s,\"jumpCaptionPainted\":%s,\"boundary\":\"QA-only native render observation; no visual acceptance\"}\n",getpid(),static_cast<unsigned long long>(qaFrames),scene,qaSceneBits,qaWeaponTooltip?"true":"false",activeLocale().c_str(),timestamp,qaDriveState,qaPaused?"true":"false",qaJumpCaptionPainted?"true":"false");
    bool ok=std::fclose(file)==0&&std::rename(temporary.c_str(),qaScenePath().c_str())==0;
    if(!ok)fatal("QA scene observation write failed");
    previousBits=qaSceneBits;previousTooltip=qaWeaponTooltip;last=timestamp;
}

void installNativeComposition() {
    const uint8_t frame[]={0x55,0x48,0x89,0xe5,0x41,0x56,0x53,0x48,0x83,0xec,0x40,0x48,0x89,0xfb};
    const uint8_t equipment[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x58};
    const uint8_t drive[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0x68,0x01,0,0};
    qaOriginalFrame=(QARender)hook(0x1000060d0,(void*)qaFrame,frame,sizeof(frame));
    qaOriginalEquipment=(QARender)hook(0x1000d2d80,(void*)qaEquipment,equipment,sizeof(equipment));
    qaOriginalHangar=(QARender)hook(0x1001014f0,(void*)qaHangar,equipment,sizeof(equipment));
    originalDriveButton=(ChooserOperation)hook(0x1000db0a0,(void*)driveButton,drive,sizeof(drive));
    const uint8_t textButton[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x48};
    originalTextButtonRender=(ChooserOperation)hook(0x1000a9c00,(void*)textButtonRender,textButton,sizeof(textButton));
}

void installQASceneObservation() {
    const char *state=std::getenv("FTL_QA_STATE_FILE"),*profile=std::getenv("FTL_QA_PROFILE");
    const char *input=std::getenv("FTL_QA_INPUT_FILE");
    if(input&&(!state||!profile))fatal("QA input requires isolated profile and scene observation");
    if(!state&&!profile)return;
    if(!state)return; // Older frozen QA launchers do not request observation.
    if(!profile)fatal("QA scene output needs the explicitly isolated QA profile");
    std::string root=profile;auto marker=root.find("/native/profile-home/");
    if(marker==std::string::npos||std::string(state)!=root.substr(0,marker)+"/native/scene-state.json")fatal("QA scene output outside its owned run");
    qaScenePath()=state;qaScenesEnabled=true;
    if(input) {
        const std::string prefix="/Users/antonkrutov/Desktop/FTL/dist/validation/multilingual-integration-20261026/";
        if(root.compare(0,prefix.size(),prefix)!=0||root.find("/../")!=std::string::npos||root.find("/./")!=std::string::npos ||
           root.substr(marker)!="/native/profile-home/Library/Application Support/FasterThanLight")fatal("QA input requires canonical isolated task profile");
        std::string expected=root.substr(0,marker)+"/native/input-command.json";
        if(std::string(input)!=expected)fatal("QA input path outside isolated run");
        qaInputPath()=input;
        qaInputJSON(qaInputPath()+".ready.json",@{@"pid":@(getpid()),@"backend":@"native-game-thread-bridge",@"scope":@"Finite scene-guarded QA route; isolated profile only; no OS input"});
    }
    const uint8_t menu[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0xd8,0,0,0};
    const uint8_t options[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x58};
    const uint8_t choice[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0x98,0x09,0,0};
    const uint8_t gameplay[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x38};
    const uint8_t info[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0x08,0x01,0,0};
    qaOriginalMenu=(QARender)hook(0x1000e4f50,(void*)qaMenu,menu,sizeof(menu));
    qaOriginalOptions=(QARender)hook(0x1000fcd80,(void*)qaOptions,options,sizeof(options));
    qaOriginalChoice=(QARender)hook(0x1000adc00,(void*)qaChoice,choice,sizeof(choice));
    qaOriginalGameplay=(QARender)hook(0x1000c07e0,(void*)qaGameplay,gameplay,sizeof(gameplay));
    qaOriginalInfo=(QARender)hook(0x1000e2ab0,(void*)qaInfo,info,sizeof(info));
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
            roles()[font->id]={float(record[9]),float(bytes[5]),record[9]>=11,
                float(FTLNativeLargeNameInset(font->nativeSize,font->size,font->baseline,
                    bytes[5],record[9],int8_t(record[10])))};
            if(logFile) std::fprintf(logFile,"font id=%d native=%g size=%g baseline=%g line=%g cap=%d\n",font->id,font->nativeSize,font->size,font->baseline,font->height,record[9]);
            return;
        }
    }
}

Block raster(const FontData& font,const std::string& text,int wrap,double budget,double heightBudget=0,int fittingPass=0,bool forceSmallBold=false,bool measurementOnly=false) {
    @autoreleasepool {
        auto found=roles().find(font.id);
        Role role=found==roles().end()?Role{font.size*.7f,font.size,false}:found->second;
        double cap=role.cap*font.size/std::max(1.f,role.nativeHeight);
        NSString *string=[[NSString alloc] initWithBytes:text.data() length:text.size() encoding:NSUTF8StringEncoding];
        if(!string) fatal("Diagnostic text is not UTF-8");
        auto family=localeFaces().find(activeLocale());
        bool bold=role.bold||forceSmallBold;
        const std::string selected=family==localeFaces().end()?(bold?"Helvetica-Bold":"Helvetica"):
            (bold?family->second.second:family->second.first);
        NSString *familyName=[NSString stringWithUTF8String:selected.c_str()];
        CTFontRef face=FTLCreateFittedFont((__bridge CFStringRef)familyName,cap,(__bridge CFStringRef)string,budget);
        face=FTLFitAlphabeticCaptionWord(face,(__bridge CFStringRef)string,wrap,
            budget>0&&wrap==55&&singleWordFitLocales().count(activeLocale()));
        if(renderingNativeHangar&&role.topInset>0&&wrap==0) {
            auto attributes=FTLAttributedParagraph((__bridge CFStringRef)string,face,rtlLocales().count(activeLocale()));
            auto line=CTLineCreateWithAttributedString(attributes);
            CGRect ink=CTLineGetImageBounds(line,nullptr);
            if(ink.size.height>32) {
                auto fitted=CTFontCreateCopyWithAttributes(face,CTFontGetSize(face)*31.9/ink.size.height,nullptr,nullptr);
                CFRelease(face);face=fitted;
            }
            CFRelease(line);CFRelease(attributes);
        }
        if(logFile&&!measurementOnly&&budget>0)std::fprintf(logFile,"caption budget=%g naturalCap=%g actualCap=%g advance=%g text=%s\n",budget,cap,CTFontGetCapHeight(face),FTLTextAdvance(face,(__bridge CFStringRef)string),text.c_str());
        CFAttributedStringRef attributed=FTLAttributedParagraph((__bridge CFStringRef)string,face,rtlLocales().count(activeLocale()));
        CTTypesetterRef setter=CTTypesetterCreateWithAttributedString(attributed);
        std::vector<CTLineRef> lines;
        CFIndex position=0,length=string.length;
        double widest=0,ascent=0,descent=0,inkAbove=0,inkBelow=0;
        while(position<length) {
            CFIndex next=position;
            while(next<length&&[string characterAtIndex:next]!='\n') next++;
            CFIndex take=next-position;
            if(wrap>0) take=std::min(take,CTTypesetterSuggestLineBreak(setter,position,wrap));
            take=FTLKeepRomanTierWithWord((__bridge CFStringRef)string,setter,position,take,next,wrap,
                budget>0&&wrap==55&&int(font.nativeSize)==12&&rtlLocales().count(activeLocale()));
            if(take==0&&next!=position) fatal("Typesetter made no progress");
            CTLineRef line=FTLCreateTextLine(setter,position,take);
            double a,d,leading;
            widest=std::max(widest,CTLineGetTypographicBounds(line,&a,&d,&leading));
            ascent=std::max(ascent,a);descent=std::max(descent,d);lines.push_back(line);
            CGRect ink=CTLineGetImageBounds(line,nullptr);
            if(!CGRectIsNull(ink)) {
                inkAbove=std::max(inkAbove,double(CGRectGetMaxY(ink)));
                inkBelow=std::max(inkBelow,-double(CGRectGetMinY(ink)));
            }
            if(logFile&&!measurementOnly) {
                CFArrayRef runs=CTLineGetGlyphRuns(line);
                for(CFIndex i=0;i<CFArrayGetCount(runs);i++) {
                    CTRunRef run=static_cast<CTRunRef>(CFArrayGetValueAtIndex(runs,i));
                    CTFontRef actual=static_cast<CTFontRef>(CFDictionaryGetValue(CTRunGetAttributes(run),kCTFontAttributeName));
                    CFStringRef name=CTFontCopyPostScriptName(actual);char buffer[256]={};CFStringGetCString(name,buffer,sizeof(buffer),kCFStringEncodingUTF8);CFRelease(name);
                    std::vector<CGGlyph> glyphs(CTRunGetGlyphCount(run));CTRunGetGlyphs(run,CFRangeMake(0,0),glyphs.data());
                    std::fprintf(logFile,"run face=%s glyphs=%zu zeros=%zu rtl=%d\n",buffer,glyphs.size(),std::count(glyphs.begin(),glyphs.end(),0),bool(CTRunGetStatus(run)&kCTRunStatusRightToLeft));
                    NSRange roman=[string rangeOfString:@"II"];
                    if(roman.location!=NSNotFound) {
                        std::vector<CFIndex> indices(glyphs.size());CTRunGetStringIndices(run,CFRangeMake(0,0),indices.data());
                        std::vector<CFIndex> selected;
                        for(auto index:indices)if(index>=CFIndex(roman.location)&&index<CFIndex(NSMaxRange(roman)))selected.push_back(index);
                        if(!selected.empty()) {
                            std::fprintf(logFile,"romanII font=%d wrap=%d runRTL=%d indices=",font.id,wrap,bool(CTRunGetStatus(run)&kCTRunStatusRightToLeft));
                            for(auto index:selected)std::fprintf(logFile,"%lld,",static_cast<long long>(index));
                            std::fprintf(logFile," text=%s\n",text.c_str());
                        }
                    }
                }
            }
            position+=take;if(position==next&&position<length)position++;
        }
        bool rtlParagraph=wrap>0&&rtlLocales().count(activeLocale());
        double contentWidth=FTLParagraphWidth(widest,wrap,budget,rtlParagraph);
        double lineHeight=std::max(double(font.height),std::ceil(ascent+descent+1));
        double totalHeight=lineHeight*lines.size();
        if(measurementOnly) {
            Block measured;measured.advance=contentWidth;measured.lines=int(lines.size());measured.lineHeight=lineHeight;
            for(auto line:lines)CFRelease(line);
            CFRelease(setter);CFRelease(face);CFRelease(attributed);[string release];
            return measured;
        }
        if(heightBudget>0&&totalHeight>heightBudget+0.01) {
            if(fittingPass)fatal("Caption height fit failed its actual layout recheck");
            auto candidate=[&](double size){FontData f=font;double scale=size/font.size;f.size=size;f.baseline*=scale;f.height*=scale;return f;};
            double selected=FTLFitFontSizeByBisection(font.size,[&](double size){
                Block probe=raster(candidate(size),text,wrap,budget,0,0,forceSmallBold,true);
                return probe.lines*probe.lineHeight<=heightBudget;
            });
            FontData fitted=candidate(std::nextafter(float(selected),0.f));
            for(auto line:lines)CFRelease(line);
            CFRelease(setter);CFRelease(face);CFRelease(attributed);[string release];
            return raster(fitted,text,wrap,budget,heightBudget,1,forceSmallBold);
        }
        Block result;result.advance=contentWidth;result.lines=int(lines.size());
        result.lineHeight=lineHeight;
        result.baseline=ascent;
        result.inkAbove=inkAbove;result.inkBelow=inkBelow;
        result.width=std::max(1,int(std::ceil(contentWidth))+8);
        result.height=std::max(1,int(std::ceil(result.lineHeight*result.lines))+8);
        std::vector<uint8_t> alpha(size_t(result.width)*result.height);
        CGContextRef context=CGBitmapContextCreate(alpha.data(),result.width,result.height,8,result.width,nullptr,kCGImageAlphaOnly);
        if(!context)fatal("Cannot create diagnostic alpha bitmap");
        CGContextSetTextMatrix(context,CGAffineTransformIdentity);
        CGContextSetGrayFillColor(context,1,1);
        bool smallGrid=cap<=9.01&&smallGridLocales().count(activeLocale());
        CGContextSetShouldAntialias(context,!smallGrid);
        for(size_t i=0;i<lines.size();i++) {
            double lineY=result.height-4-ascent-i*result.lineHeight;
            if(smallGrid)lineY=std::round(lineY);
            CGContextSetTextPosition(context,4+FTLLineOffset(lines[i],contentWidth,rtlParagraph),lineY);
            CTLineDraw(lines[i],context);CFRelease(lines[i]);
        }
        CGContextRelease(context);CFRelease(setter);CFRelease(face);CFRelease(attributed);[string release];
        if(qaScenesEnabled&&logFile)for(size_t i=0;i<alpha.size();++i)if(alpha[i]>result.maxAlpha) {
            result.maxAlpha=alpha[i];result.maxAlphaX=int(i%result.width);result.maxAlphaY=int(i/result.width);
        }
        result.texture=at<int(*)(int,int,const void*,int,int,int,int)>(0x1002053a0)(result.width,result.height,alpha.data(),0x40,result.width,0,0);
        if(!result.texture)fatal("Native texture creation rejected probe");
        at<void(*)(int,int,int)>(0x100206b40)(result.texture,0,0);
        if(logFile){std::fprintf(logFile,"block font=%d cap=%g inputWrap=%d width=%d height=%d lines=%d advance=%g text=%s\n",font.id,cap,wrap,result.width,result.height,result.lines,result.advance,text.c_str());std::fflush(logFile);}
        return result;
    }
}

const Block& getBlock(const FontData& font,int width,const std::string& text) {
    double budget=captionBudget(font,text);
    if(buttonCaptionContext && buttonCaptionContext->profileDelete)
        budget=budget>0?std::min(budget,120.0):120.0;
    double heightBudget=captionHeightBudget(font,text);
    auto preferred=rtlCaptionMetrics(font,text);
    for(const auto& rule:captionBudgets())if(rule.matches(text,int(font.nativeSize),activeLocale())) {
        preferred.first=std::max(preferred.first,rule.minimumCap);
        auto minimum=rule.minimumCapByRuntimeCode.find(activeLocale());
        if(minimum!=rule.minimumCapByRuntimeCode.end())preferred.first=std::max(preferred.first,minimum->second);
    }
    std::string content=text,key=activeLocale()+":"+std::to_string(font.id)+":"+std::to_string(font.size)+":"+std::to_string(width)+":"+std::to_string(budget)+":"+std::to_string(heightBudget)+":"+std::to_string(preferred.first)+":"+content;
    auto nativeRole=roles().find(font.id);
    if(renderingNativeHangar&&nativeRole!=roles().end()&&nativeRole->second.topInset>0)key+=":native-name-field";
    auto& cache=blocks();
    static uint64_t useSequence=0;
    ++useSequence;
    if(!cache.count(key)) {
        if(cache.size()>=256) {
            auto victim=std::min_element(cache.begin(),cache.end(),[](const auto& a,const auto& b){return a.second.lastUsed<b.second.lastUsed;});
            at<void(*)(int)>(0x100206030)(victim->second.image.texture);
            cache.erase(victim);
        }
        FontData selectedFont=font;
        auto found=roles().find(font.id);
        Role role=found==roles().end()?Role{font.size*.7f,font.size,false}:found->second;
        double nativeCap=role.cap*font.size/std::max(1.f,role.nativeHeight);
        bool small=nativeCap<=9.01;
        double selectedCap=preferred.first;
        auto minimum=smallCapMinimums().find(activeLocale());
        if(small&&minimum!=smallCapMinimums().end())selectedCap=std::max(selectedCap,minimum->second);
        if(selectedCap>nativeCap)selectedFont.size*=selectedCap/nativeCap;
        cache.emplace(key,CachedBlock{raster(selectedFont,content,width,budget,heightBudget,0,small&&boldSmallLocales().count(activeLocale())),useSequence});
    }
    auto& selected=cache.at(key);selected.lastUsed=useSequence;
    return selected.image;
}

Point measure(const FontData& font,int width,const std::string& text) {
    if(!useCoreText(text))return originalMeasure(font,width,text);
    const Block& image=getBlock(font,width,text);
    return {image.advance,image.lines*image.lineHeight};
}

void fitWeaponInfoBox(void *self) {
    if(!runtimeCodes().count(activeLocale()))return;
    auto bytes=static_cast<char*>(self);
    auto& width=*reinterpret_cast<int*>(bytes+0xd8);
    auto& height=*reinterpret_cast<int*>(bytes+0xdc);
    if(width!=305||height!=266)fatal("Unsupported native weapon tooltip geometry");
    // Native SetBlueprint hardcodes a323x252 frame, independent of the body.
    // OnRender starts title at(18,13), adds15px before the complete body and
    // uses a separate307px tip at x20. The frame has7px borders: using297/299
    // retains actual right padding for both bodies, including RTL line starts.
    width=297;
    auto resolve=[&](size_t offset)->std::string {
        const auto& value=*reinterpret_cast<const std::string*>(bytes+offset);
        return bytes[offset+24] ? value : getText(at<void*>(0x100347768),value,activeLocale());
    };
    using GetFont=FontData*(*)(void*,int,bool);
    auto heightOf=[&](int role,const std::string& value)->double {
        auto font=at<GetFont>(0x10015ad40)(at<void*>(0x1003477b8),role,false);
        return measure(*font,width,value).y;
    };
    std::string title=resolve(0x10),body=resolve(0x50);
    const auto& explicitWarning=*reinterpret_cast<const std::string*>(bytes+0xe8);
    int type=*reinterpret_cast<int*>(bytes+0xc4),status=*reinterpret_cast<int*>(bytes+0xcc);
    bool hasWarning=!explicitWarning.empty()||(type==1&&(status==0||status==3));
    double titleHeight=std::ceil(heightOf(16,title)),bodyHeight=heightOf(10,body);
    double needed=13+titleHeight+15+bodyHeight+14;
    if(hasWarning) {
        std::string warning=explicitWarning.empty()?getText(at<void*>(0x100347768),"weak_warning",activeLocale()):explicitWarning;
        needed+=10+heightOf(10,warning);
    }
    int frameHeight=std::max(252,int(std::ceil(needed)));
    void *replacement=::operator new(0x28);
    at<void(*)(void*,int,int,int,int)>(0x100175df0)(replacement,7,7,323,frameHeight);
    auto& frame=*reinterpret_cast<void**>(bytes+0x138);
    if(frame){at<void(*)(void*)>(0x100175e30)(frame);::operator delete(frame);}
    frame=replacement;height=frameHeight+14;
    // Reuse the native secondary-box measurement/constructor with the revised
    // width and primary height; its strings and native render path are retained.
    at<void(*)(void*)>(0x1000e0d40)(self);
    if(logFile) {
        static std::unordered_set<std::string> logged;
        if(logged.insert(activeLocale()+"\n"+title+"\n"+body).second)
            std::fprintf(logFile,"weapon-layout width=%d oldFrameHeight=252 titleHeight=%g bodyHeight=%g frameHeight=%d title=%s\n",width,titleHeight,bodyHeight,frameHeight,title.c_str());
    }
}

Point print(const FontData& font,float x,float y,int width,int align,const std::string& text) {
    if(qaScenesEnabled) {
        ++qaPaintCount;
        if(collectingDrive&&!qaJumpCaption().empty()&&text==qaJumpCaption())qaJumpCaptionPainted=true;
        if(qaInfoDepth&& !qaWeaponTitle().empty()&&text==qaWeaponTitle())qaWeaponTooltip=true;
    }
    if(!useCoreText(text))return originalPrint(font,x,y,width,align,text);
    const Block& image=getBlock(font,width,text);
    auto placement=captionPlacement(font,text,image.lines*image.lineHeight);
    float left=x-4;if(align==1)left-=image.advance/2;else if(align==2)left-=image.advance;
    auto nativeRole=roles().find(font.id);
    float nativeInset=!renderingNativeHangar||nativeRole==roles().end()||nativeRole->second.topInset==0?0:
        FTLNativeNameBaseline(font.baseline,image.inkAbove,image.inkBelow)-image.baseline;
    float top=y-4+nativeInset+rtlCaptionMetrics(font,text).second+placement.first,right=left+image.width,bottom=top+image.height;
    if(buttonCaptionContext && !buttonCaptionContext->flushing) {
        auto& context=*buttonCaptionContext;
        NSString *value=[NSString stringWithUTF8String:text.c_str()];
        context.hasRTL=context.hasRTL||FTLParagraphUsesRTL((__bridge CFStringRef)value,true);
        context.inkTop=std::min(context.inkTop,double(top+4+image.baseline-image.inkAbove));
        context.inkBottom=std::max(context.inkBottom,double(top+4+image.baseline+(image.lines-1)*image.lineHeight+image.inkBelow));
        context.draws.push_back({font,x,y,width,align,text,at<Color(*)()>(0x100146f40)()});
        return {x+image.advance,y+image.lines*image.lineHeight};
    }
    Vertex vertices[]={{left,top,0,0,0},{right,top,0,1,0},{right,bottom,0,1,1},{left,bottom,0,0,1}};
    const uint32_t format[]={0x00a30000,0x10a2000c,0};
    int primitive=at<int(*)(int,const void*,const uint32_t*,int,int)>(0x100203b90)(6,vertices,format,sizeof(Vertex),4);
    if(!primitive)fatal("Native geometry creation rejected probe");
    Color color=at<Color(*)()>(0x100146f40)(),tint=at<Color(*)()>(0x100147010)();
    Color combined={color.r*tint.r,color.g*tint.g,color.b*tint.b,color.a*tint.a};
    auto role=roles().find(font.id);
    double nativeCap=role==roles().end()?font.size*.7:role->second.cap*font.size/std::max(1.f,role->second.nativeHeight);
    auto floor=smallBrightnessFloors().find(activeLocale());
    if(floor!=smallBrightnessFloors().end()) {
        auto adjusted=FTLReadableSmallTextColor({combined.r,combined.g,combined.b,combined.a},std::max(double(floor->second),placement.second),nativeCap<=9.01);
        if(logFile&&nativeCap<=9.01) {
            static std::unordered_set<std::string> logged;
            if(logged.insert(activeLocale()+":"+std::to_string(font.id)+":"+std::to_string(combined.r)+":"+std::to_string(combined.a)+":"+text).second)
                std::fprintf(logFile,"small-color font=%d nativeCap=%g before=%g,%g,%g,%g after=%g,%g,%g,%g text=%s\n",font.id,nativeCap,combined.r,combined.g,combined.b,combined.a,adjusted[0],adjusted[1],adjusted[2],adjusted[3],text.c_str());
        }
        combined={adjusted[0],adjusted[1],adjusted[2],adjusted[3]};
    }
    if(qaScenesEnabled&&logFile&&placement.second>0) {
        static std::unordered_set<std::string> logged;
        std::string key=activeLocale()+":"+text+":"+std::to_string(tint.r)+":"+std::to_string(x)+":"+std::to_string(y);
        if(logged.insert(key).second)std::fprintf(logFile,"drive-paint frame=%llu x=%g y=%g align=%d left=%g top=%g width=%d height=%d maxAlpha=%d maxAlphaXY=%d,%d color=%g,%g,%g,%g text=%s\n",static_cast<unsigned long long>(qaFrames),x,y,align,left,top,image.width,image.height,image.maxAlpha,image.maxAlphaX,image.maxAlphaY,combined.r,combined.g,combined.b,combined.a,text.c_str());
    }
    at<void(*)(const Color*)>(0x100205130)(&combined);
    at<void(*)(int,int)>(0x100206c00)(0,image.texture);
    float offset[]={0,0};at<void(*)(const float*)>(0x1002052a0)(offset);
    at<void(*)(int)>(0x100203cb0)(primitive);
    at<void(*)(int)>(0x100203e70)(primitive);
    at<void(*)(const Color*)>(0x100205130)(&color);
    if(collectingDrive&&!replayingDrive&&placement.second>0)
        driveCaptions().push_back({font,x,y,width,align,text,activeLocale(),combined});
    return {x+image.advance,y+image.lines*image.lineHeight};
}

void textButtonRender(void *self) {
    if(!rtlLocales().count(activeLocale())) {originalTextButtonRender(self);return;}
    // Supported native TextButton: Button position at8/12, dimensions at196/200.
    // OnRender splits multiline captions itself; collect its complete ink block
    // and replay only those text draws after its single background render.
    const char *bytes=static_cast<const char*>(self);
    int y=*reinterpret_cast<const int*>(bytes+0xc),height=*reinterpret_cast<const int*>(bytes+0xc8);
    if(height<=0||height>720) {originalTextButtonRender(self);return;}
    ButtonCaptionContext context{double(y),double(height)};
    context.profileDelete=*reinterpret_cast<const std::string*>(bytes+0xe0)=="button_delete_profile";
    struct Restore {ButtonCaptionContext *old;~Restore(){buttonCaptionContext=old;}} restore{buttonCaptionContext};
    buttonCaptionContext=&context;
    originalTextButtonRender(self);
    context.flushing=true;
    double shift=context.hasRTL?FTLButtonCaptionShift(context.y,context.height,context.inkTop,context.inkBottom):0;
    Color saved=at<Color(*)()>(0x100146f40)();
    for(const auto& draw:context.draws) {
        at<void(*)(Color)>(0x100146f00)(draw.color);
        print(draw.font,draw.x,draw.y+shift,draw.width,draw.align,draw.text);
    }
    at<void(*)(Color)>(0x100146f00)(saved);
    if(qaScenesEnabled&&logFile&&!context.draws.empty()) {
        static std::unordered_set<std::string> logged;
        const auto& key=*reinterpret_cast<const std::string*>(bytes+0xe0);
        if(logged.insert(activeLocale()+":"+key).second)
            std::fprintf(logFile,"button-caption key=%s y=%d height=%d ink=%g:%g shift=%g rtl=%d draws=%zu\n",key.c_str(),y,height,context.inkTop,context.inkBottom,shift,context.hasRTL,context.draws.size());
    }
}

void replayDriveCaptions() {
    if(driveCaptions().empty()||!runtimeCodes().count(activeLocale()))return;
    // Equipment's native modal wash is painted after the HUD. Repaint only
    // these current-frame captions inside the uncovered top HUD strip; the
    // equipment panel beginning at y85 is protected by the native scissor.
    auto captured=std::move(driveCaptions());driveCaptions().clear();
    Color saved=at<Color(*)()>(0x100146f40)();
    at<void(*)(int,int,int,int)>(0x1001462b0)(0,0,1280,84);
    at<void(*)(Color)>(0x100146f80)({1,1,1,1});
    replayingDrive=true;
    for(const auto& entry:captured)if(entry.locale==activeLocale()) {
        at<void(*)(Color)>(0x100146f00)(entry.color);
        print(entry.font,entry.x,entry.y,entry.width,entry.align,entry.text);
    }
    replayingDrive=false;
    at<void(*)()>(0x100146fe0)();
    at<void(*)(Color)>(0x100146f00)(saved);
    at<void(*)()>(0x100146350)();
    if(logFile){static bool logged=false;if(!logged){std::fprintf(logFile,"drive-composition replayed=%zu after-equipment inside native1280x84 HUD strip; panel pixels untouched\n",captured.size());logged=true;}}
}

__attribute__((constructor)) void initialize() {
    const char *logPath=std::getenv("FTL_VN_RENDER_LOG");
    logFile=logPath ? std::fopen(logPath,"wx") : nullptr;
    if(logPath&&!logFile)fatal("Requested private renderer log already exists or cannot be created");
    @autoreleasepool {
        Dl_info info{};
        if(!dladdr(reinterpret_cast<void*>(initialize),&info)||!info.dli_fname)fatal("Cannot locate renderer configuration");
        NSString *directory=[[NSString stringWithUTF8String:info.dli_fname] stringByDeletingLastPathComponent];
        NSData *bytes=[NSData dataWithContentsOfFile:[directory stringByAppendingPathComponent:@"multilingual-native.json"]];
        NSError *error=nil;
        NSDictionary *configuration=bytes ? [NSJSONSerialization JSONObjectWithData:bytes options:0 error:&error] : nil;
        NSDictionary *locales=configuration[@"locales"];
        if(error||![locales isKindOfClass:[NSDictionary class]]||locales.count!=21)fatal("Missing explicit 21-locale configuration");
        for(NSString *key in locales) {
            NSDictionary *entry=locales[key];
            runtimeCodes().insert([entry[@"runtimeCode"] UTF8String]);
            nativeLabels().insert([entry[@"nativeDisplayName"] UTF8String]);
            NSDictionary *faces=entry[@"fontFaces"];
            if(![faces[@"regular"] isKindOfClass:[NSString class]]||![faces[@"bold"] isKindOfClass:[NSString class]])fatal("Missing explicit locale font faces");
            localeFaces()[[entry[@"runtimeCode"] UTF8String]]={[faces[@"regular"] UTF8String],[faces[@"bold"] UTF8String]};
            if([entry[@"fitSingleWordCaptions"] boolValue])singleWordFitLocales().insert([entry[@"runtimeCode"] UTF8String]);
            if([entry[@"paragraphDirection"] isEqual:@"rtl"])rtlLocales().insert([entry[@"runtimeCode"] UTF8String]);
            NSString *smallRaster=entry[@"smallTextRaster"];
            if([smallRaster isEqual:@"grid"])smallGridLocales().insert([entry[@"runtimeCode"] UTF8String]);
            else if(![smallRaster isEqual:@"antialiased"])fatal("Missing explicit small-text raster policy");
            NSString *smallWeight=entry[@"smallTextWeight"];
            if([smallWeight isEqual:@"bold"])boldSmallLocales().insert([entry[@"runtimeCode"] UTF8String]);
            else if(smallWeight&&![smallWeight isEqual:@"regular"])fatal("Unsupported small-text weight policy");
            double minimum=[entry[@"smallTextMinimumCap"] doubleValue];
            if(minimum<0||minimum>14)fatal("Unbounded small-text minimum cap");
            smallCapMinimums()[[entry[@"runtimeCode"] UTF8String]]=minimum;
            float brightness=[entry[@"smallTextMinimumBrightness"] floatValue];
            if(brightness<0||brightness>1)fatal("Unbounded small-text brightness policy");
            smallBrightnessFloors()[[entry[@"runtimeCode"] UTF8String]]=brightness;
        }
        NSDictionary *budgets=configuration[@"settingsCaptionBudgets"];
        for(NSString *key in budgets)budgetKeys()[key.UTF8String]={[budgets[key] doubleValue],{}};
        NSDictionary *uiBudgets=configuration[@"uiCaptionBudgets"];
        for(NSString *key in uiBudgets) {
            NSDictionary *entry=uiBudgets[key];
            BudgetSpec spec{[entry[@"width"] doubleValue],{}};
            spec.height=[entry[@"height"] doubleValue];
            spec.splitLines=[entry[@"splitLines"] boolValue];
            spec.rtlPreferredCap=[entry[@"rtlPreferredCap"] doubleValue];
            spec.rtlYOffset=[entry[@"rtlYOffset"] doubleValue];
            spec.alignmentBandHeight=[entry[@"alignmentBandHeight"] doubleValue];
            spec.minimumBrightness=[entry[@"minimumBrightness"] doubleValue];
            spec.minimumCap=[entry[@"minimumCap"] doubleValue];
            NSDictionary *minimums=entry[@"minimumCapByRuntimeCode"];
            for(NSString *code in minimums) {
                double cap=[minimums[code] doubleValue];
                if(!runtimeCodes().count(code.UTF8String)||cap<=0||cap>14)fatal("Invalid locale caption minimum");
                spec.minimumCapByRuntimeCode[code.UTF8String]=cap;
            }
            if(spec.alignmentBandHeight<0||spec.minimumBrightness<0||spec.minimumBrightness>1)fatal("Unbounded caption placement policy");
            for(NSNumber *size in entry[@"nativeSizes"])spec.nativeSizes.push_back(size.intValue);
            for(NSString *code in entry[@"runtimeCodes"]) {
                if(!runtimeCodes().count(code.UTF8String))fatal("Invalid caption locale scope");
                spec.runtimeCodes.push_back(code.UTF8String);
            }
            if(spec.width<=0||spec.nativeSizes.empty())fatal("Unbounded UI caption rule");
            budgetKeys()[key.UTF8String]=spec;
        }
    }
    slide=_dyld_get_image_vmaddr_slide(0);
    // Both displaced prologues have complete instructions and no relative
    // operands. Their independently checked trampolines need no relocation.
    const uint8_t printBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0xc8,0,0,0};
    const uint8_t initBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x53,0x50,0x45,0x89,0xc6,0x41,0x89,0xcf};
    const uint8_t measureBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x53,0x48,0x83,0xec,0x28,0x49,0x89,0xff};
    originalInit=reinterpret_cast<Init>(hook(0x10014fe60,reinterpret_cast<void*>(initBitmap),initBytes,sizeof(initBytes)));
    originalPrint=reinterpret_cast<Print>(hook(0x10014ff10,reinterpret_cast<void*>(print),printBytes,sizeof(printBytes)));
    originalMeasure=reinterpret_cast<Measure>(hook(0x100151a60,reinterpret_cast<void*>(measure),measureBytes,sizeof(measureBytes)));
    const uint8_t textBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x18};
    originalGetText=reinterpret_cast<GetText>(hook(0x100154460,reinterpret_cast<void*>(getText),textBytes,sizeof(textBytes)));
    const uint8_t chooserInitBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x81,0xec,0x88,0x00,0x00,0x00};
    const uint8_t chooserRenderBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x48};
    originalChooserInit=reinterpret_cast<ChooserOperation>(hook(0x1000f4590,reinterpret_cast<void*>(chooserInit),chooserInitBytes,sizeof(chooserInitBytes)));
    originalChooserRender=reinterpret_cast<ChooserOperation>(hook(0x1000f49f0,reinterpret_cast<void*>(chooserRender),chooserRenderBytes,sizeof(chooserRenderBytes)));
    const uint8_t weaponSetBytes[]={0x55,0x48,0x89,0xe5,0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x53,0x48,0x83,0xec,0x78};
    originalWeaponSet=reinterpret_cast<WeaponSet>(hook(0x1000e09a0,reinterpret_cast<void*>(weaponSet),weaponSetBytes,sizeof(weaponSetBytes)));
    installCrewNameBoundary();
    installNativeComposition();
    installQASceneObservation();
    if(logFile){std::fprintf(logFile,"installed multilingual renderer; locales=%zu slide=%lld\n",runtimeCodes().size(),static_cast<long long>(slide));std::fflush(logFile);}
}
}
