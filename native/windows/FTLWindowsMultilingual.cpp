// FTL Windows 1.6.14 i386: bounded native text adapter feasibility probe.
// Original game image assets are never opened for writing. GDI/Uniscribe text
// rasterization enters the existing SIL bitmap-font drawing path in memory.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <usp10.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>
#include "FTLWindowsLocaleCodes.hpp"
#include "FTLLocaleGrid.hpp"
#include "FTLWindowsCaptions.hpp"
#include "FTLWindowsUTF8Tail.hpp"
#include "FTLTextContrast.hpp"

namespace {
struct Font { float nativeSize; int id; float size, baseline, height; };
struct Point { float x, y; };
struct GameString { const char *data; uint32_t length; char local[16]; };
struct Role { float cap, nativeHeight; };
using Print = Point (__cdecl *)(const Font*, float, float, int, int, const GameString*);
using Measure = Point (__cdecl *)(const Font*, int, const GameString*);
using Init = void (__attribute__((thiscall)) *)(Font*, const void*, int, int, int);
Print originalPrint;
Measure originalMeasure;
Init originalInit;
using Chooser = void (__attribute__((thiscall)) *)(void*);
Chooser originalChooserInit,originalChooserRender;
Chooser originalChoiceRender;
Chooser originalTextButtonRender;
Chooser originalQAFrame;
uintptr_t imageBase;
bool internalDraw = false;
std::unordered_map<int, Role> roles;
std::wstring qaPersonal, qaLog;
std::string qaLocale;
std::wstring qaScene;
std::string qaSelect;
unsigned qaCrewTailCalls=0;
bool qaLocaleApplied = false;
HANDLE logFile = INVALID_HANDLE_VALUE;
HINSTANCE ownModule;
struct ChoicePlacement {float x,y,shift;};
std::vector<ChoicePlacement>* choicePlacements=nullptr;
unsigned char* nativeApp=nullptr;
struct TextColor {float r,g,b,a;};
using NativeSetTextColor=void (__cdecl *)(TextColor);
struct ButtonDraw {Font font;float x,y;int width,align;std::string text;TextColor color;};
struct ButtonCaptionContext {bool flushing=false;float top=0,height=0,inkTop=0,inkBottom=0;bool hasInk=false;std::vector<ButtonDraw> draws;};
ButtonCaptionContext* buttonCaptionContext=nullptr;
#ifdef FTL_BATCH_QA
void* qaChoiceBoundWindow=nullptr;
bool qaChoiceGeometryBound=false;
#endif
LONG CALLBACK qaException(EXCEPTION_POINTERS* exception){
    if(!exception||exception->ExceptionRecord->ExceptionCode!=EXCEPTION_ACCESS_VIOLATION)return EXCEPTION_CONTINUE_SEARCH;
    static LONG count=0;if(InterlockedIncrement(&count)>4||logFile==INVALID_HANDLE_VALUE)return EXCEPTION_CONTINUE_SEARCH;
    char buffer[384];auto* record=exception->ExceptionRecord;auto* context=exception->ContextRecord;
    int length=std::snprintf(buffer,sizeof(buffer),"qa-access-violation ip=%08lx gameBase=%08lx runtimeBase=%08lx operation=%lu address=%08lx esp=%08lx ebp=%08lx\r\n",
        context->Eip,DWORD(imageBase),DWORD(uintptr_t(ownModule)),record->NumberParameters?DWORD(record->ExceptionInformation[0]):DWORD(-1),record->NumberParameters>1?DWORD(record->ExceptionInformation[1]):0,context->Esp,context->Ebp);
    DWORD written=0;if(length>0&&size_t(length)<sizeof(buffer))WriteFile(logFile,buffer,DWORD(length),&written,nullptr);
    auto codeRange=[](uintptr_t base){auto* dos=reinterpret_cast<IMAGE_DOS_HEADER*>(base);auto* pe=reinterpret_cast<IMAGE_NT_HEADERS*>(base+dos->e_lfanew);return std::pair<uintptr_t,uintptr_t>{base+pe->OptionalHeader.BaseOfCode,base+pe->OptionalHeader.BaseOfCode+pe->OptionalHeader.SizeOfCode};};
    auto gameCode=codeRange(imageBase),runtimeCode=codeRange(uintptr_t(ownModule));
    DWORD words[2048];SIZE_T bytes=0;ReadProcessMemory(GetCurrentProcess(),reinterpret_cast<void*>(uintptr_t(context->Esp)),words,sizeof(words),&bytes);
    unsigned candidates=0;
    for(size_t i=0;i<bytes/sizeof(DWORD)&&candidates<64;++i){auto address=uintptr_t(words[i]);
        if((address>=gameCode.first&&address<gameCode.second)||(address>=runtimeCode.first&&address<runtimeCode.second)){
            length=std::snprintf(buffer,sizeof(buffer),"qa-fault-stack offset=%lu address=%08lx\r\n",DWORD(i*sizeof(DWORD)),words[i]);
            if(length>0&&size_t(length)<sizeof(buffer))WriteFile(logFile,buffer,DWORD(length),&written,nullptr);++candidates;
        }
    }
    // Observe only. Preserve native exception dispatch and crash behavior.
    return EXCEPTION_CONTINUE_SEARCH;
}
std::string locale();
void ensurePrivateFonts(){
    static bool loaded=false;if(loaded)return;
    for(int id=bundledFontFirst;id<bundledFontFirst+bundledFontCount;++id){
        HRSRC resource=FindResourceW(ownModule,MAKEINTRESOURCEW(id),MAKEINTRESOURCEW(10));
        HGLOBAL bytes=resource?LoadResource(ownModule,resource):nullptr;
        DWORD size=resource?SizeofResource(ownModule,resource):0,count=0;
        if(!bytes||!size||!AddFontMemResourceEx(LockResource(bytes),size,nullptr,&count)||!count)ExitProcess(185);
    }
    loaded=true;
}
const wchar_t* selectedFace(){
    auto code=locale();
    if(code=="ar-vnrevival"||code=="fa-vnrevival")return L"Noto Sans Arabic UI";
    if(code=="he-vnrevival")return L"Noto Sans Hebrew";
    if(code=="hi-vnrevival")return L"Noto Sans Devanagari";
    if(code=="th-vnrevival")return L"Noto Sans Thai";
    if(code=="ko-vnrevival")return L"Noto Sans CJK KR";
    if(code=="zh-TW-vnrevival")return L"Noto Sans CJK TC";
    return L"Noto Sans";
}
template<class F> F at(uintptr_t va) { return reinterpret_cast<F>(imageBase + va - 0x400000); }
void log(const std::string& value) {
    if (qaLog.empty()) return;
    if (logFile == INVALID_HANDLE_VALUE) logFile = CreateFileW(qaLog.c_str(), GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (logFile != INVALID_HANDLE_VALUE) { DWORD written; std::string line = value + "\r\n"; WriteFile(logFile, line.data(), DWORD(line.size()), &written, nullptr); FlushFileBuffers(logFile); }
}
[[noreturn]] void fatal(const char* message) { log(std::string("FATAL ") + message); ExitProcess(181); }
std::wstring env(const wchar_t* name) {
    wchar_t value[4096]; DWORD n = GetEnvironmentVariableW(name, value, 4096);
    return n && n < 4096 ? std::wstring(value, n) : std::wstring();
}
void* hook(uintptr_t va, void* replacement, const unsigned char* expected, size_t count) {
    auto target = at<unsigned char*>(va);
    if (std::memcmp(target, expected, count)) fatal("Unsupported function prologue");
    auto trampoline = static_cast<unsigned char*>(VirtualAlloc(nullptr, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE));
    if (!trampoline) fatal("Cannot allocate native trampoline");
    std::memcpy(trampoline, target, count); trampoline[count] = 0xe9;
    *reinterpret_cast<int32_t*>(trampoline + count + 1) = int32_t(target + count - (trampoline + count + 5));
    DWORD old; if (!VirtualProtect(target, count, PAGE_EXECUTE_READWRITE, &old)) fatal("Cannot install native hook");
    target[0] = 0xe9; *reinterpret_cast<int32_t*>(target + 1) = int32_t(static_cast<unsigned char*>(replacement) - (target + 5));
    for (size_t i = 5; i < count; ++i) target[i] = 0x90;
    DWORD ignored; VirtualProtect(target, count, old, &ignored); FlushInstructionCache(GetCurrentProcess(), target, count);
    return trampoline;
}
std::string locale() {
    const auto* value = at<const GameString*>(0x9198b0);
    return value->data && value->length < 64 ? std::string(value->data, value->length) : std::string();
}
bool enabled() {
    auto code = locale();
    for (size_t i = 1; i < sizeof(localeCodes)/sizeof(*localeCodes); ++i) if (code == localeCodes[i]) return true;
    return false;
}
void __cdecl eraseCrewTail(GameString* value){
    if(!value||!value->data||!value->length)fatal("Invalid native crew suffix");
    size_t boundary=value->length-1;
    if(enabled()){
        ++qaCrewTailCalls;
        boundary=FTLWindowsFinalGraphemeByteStart(std::string(value->data,value->length));
        if(boundary==std::string::npos)fatal("Cannot preserve complete crew-name grapheme");
    }
    value->length=uint32_t(boundary);const_cast<char*>(value->data)[boundary]=0;
}
void verifyNativeCrewName(){
#ifdef FTL_BATCH_QA
    static std::unordered_map<std::string,bool> done;if(done[locale()]||!enabled())return;done[locale()]=true;
#else
    static bool done=false;if(done||!enabled())return;done=true;
#endif
    log("qa-native-crew begin");
    std::string cluster=locale()=="he-vnrevival"?"שׁ":locale()=="ar-vnrevival"||locale()=="fa-vnrevival"?"عَ":locale()=="hi-vnrevival"?"क्षि":locale()=="th-vnrevival"?"ก้":"é";
    std::string input;for(int i=0;i<24;++i)input+=cluster;
    const std::string expectedInput=input;
    for(int trial=0;trial<8;++trial){
    GameString source{},output{};
    using Construct=void (__attribute__((thiscall)) *)(GameString*,const char*);
    at<Construct>(0x582bf0)(&source,input.c_str());
    if(source.data==input.c_str())fatal("Native crew test borrowed a DLL-owned buffer");
    // The supported function receives an owned by-value string through an
    // invisible pointer. It mutates that string, then moves it into its return
    // object (0x60a670 -> native move constructor0x823540). A borrowed DLL
    // std::string buffer would consequently be freed twice by this test.
    using Shorten=GameString* (__cdecl *)(GameString*,GameString*);
    unsigned before=qaCrewTailCalls;auto* returned=at<Shorten>(0x60a1e0)(&output,&source);
    log("qa-native-crew native-returned");
    if(source.data!=source.local||source.length!=0||input!=expectedInput)fatal("Native crew test string ownership differs");
    if(returned!=&output||!output.data||output.length>input.size()+1)fatal("Native crew-name return ABI differs");
    std::string result(output.data,output.length),body=result;
    if(!body.empty()&&body.back()=='.')body.pop_back();
    bool boundary=body==input;
    for(std::string prefix=input;!prefix.empty();){
        size_t last=FTLWindowsFinalGraphemeByteStart(prefix);if(last==std::string::npos)fatal("Invalid native crew regression prefix");
        prefix.resize(last);if(prefix==body)boundary=true;
    }
    using GetFont=Font* (__attribute__((thiscall)) *)(void*,int,bool);
    bool latin=true;for(unsigned char byte:input)if(byte>0xd1)latin=false;
    auto* font=at<GetFont>(0x5c3690)(at<void*>(0x919720),6,latin);
    Point measured=at<Measure>(0x595dc0)(font,1000,&output);
    float limit=*at<const float*>(0x884844);
    bool valid=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,result.data(),int(result.size()),nullptr,0)>0;
    bool passed=valid&&boundary&&qaCrewTailCalls>before&&measured.x<=limit+.01f;
    log("qa-native-crew trial="+std::to_string(trial)+" passed="+std::to_string(passed)+" nativeOwnedSource=1 movedSourceEmpty=1 dllInputPreserved=1 eraseCalls="+std::to_string(qaCrewTailCalls-before)+" width="+std::to_string(measured.x)+" nativeLimit="+std::to_string(limit)+" input="+input+" result="+result);
    if(output.data!=output.local)at<void (__cdecl *)(void*)>(0x865db0)(const_cast<char*>(output.data));
    if(!passed)fatal("Actual native crew shortening regression failed");
    }
}
void installCrewTail(){
    const unsigned char expected[]={0x8b,0x4d,0xa0,0x8b,0x55,0xa4,0x01,0xca,0x8d,0x42,0xff,0x29,0xc8,0x89,0x45,0xa4,0x8d,0x85,0x74,0xff,0xff,0xff,0xc6,0x42,0xff,0x00};
    auto* stub=static_cast<unsigned char*>(VirtualAlloc(nullptr,4096,MEM_COMMIT|MEM_RESERVE,PAGE_EXECUTE_READWRITE));
    if(!stub)fatal("Cannot allocate crew grapheme thunk");
    // Preserve native registers/flags; only the original stack-local string's
    // byte length/terminator change. Recreate the displaced font-pointer LEA.
    const unsigned char code[]={0x9c,0x60,0x8d,0x45,0xa0,0x50,0xb8,0,0,0,0,0xff,0xd0,0x83,0xc4,0x04,0x61,0x9d,0x8d,0x85,0x74,0xff,0xff,0xff,0xe9,0,0,0,0};
    std::memcpy(stub,code,sizeof(code));*reinterpret_cast<uint32_t*>(stub+7)=reinterpret_cast<uintptr_t>(eraseCrewTail);
    *reinterpret_cast<int32_t*>(stub+25)=int32_t(at<unsigned char*>(0x60a5f1)-(stub+29));
    FlushInstructionCache(GetCurrentProcess(),stub,sizeof(code));
    hook(0x60a5d7,stub,expected,sizeof(expected));
}
bool qaEventPainted=false;
#ifdef FTL_BATCH_QA
#include "FTLWindowsBatchQA.hpp"
#endif
void __attribute__((thiscall)) qaFrame(void* self){
    nativeApp=static_cast<unsigned char*>(self);
    originalQAFrame(self);
    if(qaPersonal.empty())return;
    auto* app=static_cast<unsigned char*>(self);
    static std::string previous;static bool opened=false,startedGame=false,eventReady=false;static ULONGLONG started=GetTickCount64(),openedAt=0;
    std::string state="qa-native-frame locale="+locale()+" menu="+std::to_string(app[0x10])+" chooser="+std::to_string(app[0x35b4])+" options="+std::to_string(app[0x2060]);
    if(state!=previous){log(state);previous=state;}
#ifdef FTL_BATCH_QA
    if(qaScene==L"batch"){qaBatchFrame(self);return;}
#endif
    if(!opened&&GetTickCount64()-started>5000&&app[0x10]&&!app[0x35b4]&&(qaScene==L"settings"||qaScene==L"hangar"||qaScene==L"event")){
        verifyNativeCrewName();
        // Exact supported MainMenu::MouseClick options branch calls this native
        // OptionsScreen::Open(true). No OS events or owner process are touched.
        using OpenOptions=void (__attribute__((thiscall)) *)(void*,bool);
        if(qaScene==L"settings"){at<OpenOptions>(0x584f50)(app+0x205c,true);log("qa-native-options Open(true) invoked");}
        else {at<Chooser>(0x4ca160)(app+0x10);log("qa-native-hangar OpenShipBuilder invoked");}
        opened=true;openedAt=GetTickCount64();
    }
    if(qaScene==L"event"&&opened&&!startedGame&&GetTickCount64()-openedAt>2000){
        // Supported MainMenu::MouseClick forwards its 0x12bc-open branch to
        // ShipBuilder. Use the same logical start control as the native route.
        if(!app[0x10]||!app[0x12cc]||app[0x35b4])fatal("QA start requires the owned native hangar");
        using Pointer=void (__attribute__((thiscall)) *)(void*,int,int);
        at<Pointer>(0x4d1a00)(app+0x10,1160,52);at<Pointer>(0x4d48c0)(app+0x10,1160,52);
        log("qa-native-start native hangar control invoked");startedGame=true;
    }
    if(qaScene==L"event"&&startedGame&&!eventReady&&!app[0x10]&&!app[0x35b4]&&qaEventPainted){
        log("qa-native-event ready menu=0 exactBodyPainted=1");eventReady=true;
    }
    if(qaScene==L"select-locale"&&!opened&&GetTickCount64()-started>5000&&app[0x35b4]){
        void* chooser=app+0x35b0;
        auto* begin=*at<GameString**>(0x916840);auto* end=*at<GameString**>(0x916844);
        if(end-begin!=32)fatal("QA selection requires verified32-entry vector");
        int index=-1;for(int i=0;i<32;++i)if(std::string(begin[i].data,begin[i].length)==qaSelect)index=i;
        if(index<0)fatal("QA selection code absent from native vector");
        auto position=FTLLocaleGridPosition(index,32);int x=position.x+128,y=position.y+13;
        using Pointer=void (__attribute__((thiscall)) *)(void*,int,int);
        at<Pointer>(0x582690)(chooser,x,y);at<Pointer>(0x582700)(chooser,x,y);
        int choice=*reinterpret_cast<int*>(static_cast<char*>(chooser)+0x28);
        log("qa-native-selection target="+qaSelect+" index="+std::to_string(index)+" immediateChoice="+std::to_string(choice));
        if(choice!=index)fatal("Native chooser hitbox selected a different index");opened=true;
    }
}
struct IntegerPoint {int x,y;};
struct ButtonVector {void** begin;void** end;void** capacity;};
ButtonVector& chooserButtons(void* self){return *reinterpret_cast<ButtonVector*>(static_cast<char*>(self)+0x1c);}
void __attribute__((thiscall)) chooserInit(void* self){
    originalChooserInit(self);auto& buttons=chooserButtons(self);int count=int(buttons.end-buttons.begin);
    if(count<=16)return;if(count>32)fatal("Unsupported native chooser count");
    using Move=void (__attribute__((thiscall)) *)(void*,IntegerPoint);
    for(int i=0;i<count;++i){auto position=FTLLocaleGridPosition(i,count);at<Move>(0x58dcf0)(buttons.begin[i],{position.x,position.y});}
    log("chooser-init two-column count="+std::to_string(count));
}
void __attribute__((thiscall)) chooserRender(void* self){
    auto& buttons=chooserButtons(self);int count=int(buttons.end-buttons.begin);
    if(count<=16){originalChooserRender(self);return;}if(count>32)fatal("Unsupported native chooser count");
    auto* codes=*at<GameString**>(0x916840);auto* end=*at<GameString**>(0x916844);
    if(end-codes!=count)fatal("Chooser and native locale vector differ");
    std::string saved=locale();
    using SetLanguage=void (__attribute__((thiscall)) *)(void*,const GameString*);
    struct Color{float r,g,b,a;};
    using Draw=void (__attribute__((thiscall)) *)(void*,const GameString*,int,int,int,Color,float,bool);
    for(int i=0;i<count;++i){
        auto position=FTLLocaleGridPosition(i,count);at<SetLanguage>(0x5ca1f0)(at<void*>(0x919880),codes+i);
        std::string path=position.row==0?"optionsUI/language_top.png":position.row==position.rowsInColumn-1?"optionsUI/language_bottom.png":"optionsUI/language_mid.png";
        GameString image{path.c_str(),uint32_t(path.size()),{}};int top=360-(position.rowsInColumn*37+9)/2;int y=position.row==0?top:top+46+(position.row-1)*37;
        at<Draw>(0x5c1890)(at<void*>(0x919720),&image,position.x-17,y,0,{1,1,1,1},1,false);
        auto table=*reinterpret_cast<void***>(buttons.begin[i]);reinterpret_cast<Chooser>(table[7])(buttons.begin[i]);
    }
    GameString restore{saved.c_str(),uint32_t(saved.size()),{}};at<SetLanguage>(0x5ca1f0)(at<void*>(0x919880),&restore);
}
uint16_t be16(const unsigned char* p) { return uint16_t(p[0]) * 256 + p[1]; }
uint32_t be32(const unsigned char* p) { return uint32_t(be16(p)) * 65536 + be16(p + 2); }
void put16(std::vector<unsigned char>& b, size_t p, unsigned n) { b[p] = n >> 8; b[p+1] = n; }
void put32(std::vector<unsigned char>& b, size_t p, uint32_t n) { put16(b, p, n >> 16); put16(b, p+2, n); }
void __attribute__((thiscall)) init(Font* font, const void* buffer, int bytes, int size, int h) {
    originalInit(font, buffer, bytes, size, h);
    if (!qaLocale.empty() && !qaLocaleApplied) {
        GameString code{qaLocale.c_str(),uint32_t(qaLocale.size()),{}};
        using SetLanguage = void (__attribute__((thiscall)) *)(void*,const GameString*);
        at<SetLanguage>(0x5ca1f0)(at<void*>(0x919880),&code);
        qaLocaleApplied = true;
        log("qa-native-locale applied=" + locale());
        if (locale() != qaLocale) fatal("Native locale read-back differs");
    }
    const auto* raw = static_cast<const unsigned char*>(buffer);
    if (bytes < 24 || std::memcmp(raw, "FONT\1", 5)) return;
    unsigned offset = be32(raw + 8), count = be16(raw + 12);
    if (offset + count * 16 > unsigned(bytes)) fatal("Invalid original bitmap font");
    for (unsigned i = 0; i < count; ++i) {
        const auto* r = raw + offset + i * 16;
        if (be32(r) == 'H') { roles[font->id] = {float(r[9]), float(raw[5])}; break; }
    }
}
std::wstring wide(const std::string& text) {
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text.data(), int(text.size()), nullptr, 0);
    if (!n && !text.empty()) fatal("Invalid UTF-8 received from native game");
    std::wstring result(n, 0); if (n) MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text.data(), int(text.size()), &result[0], n);
    return result;
}
struct Block {
    Font font{}; int width = 0, height = 0, advance = 0, lineHeight = 0, columns = 0, rows = 0;
    int inkTop=0,inkBottom=0,baseline=0;bool hasInk=false;
    std::vector<unsigned char> raw;
};
std::unordered_map<std::string, std::unique_ptr<Block>> blocks;
using Clean = void (__attribute__((thiscall)) *)(Font*);
void releaseBlocks() {
    at<void (__cdecl *)()>(0x594820)();
    for (auto& entry : blocks) at<Clean>(0x594a90)(&entry.second->font);
    blocks.clear();
}
struct DC {
    HDC value = CreateCompatibleDC(nullptr);
    ~DC() { if (value) DeleteDC(value); }
};
struct Analysis {
    SCRIPT_STRING_ANALYSIS value = nullptr;
    ~Analysis() { if (value) ScriptStringFree(&value); }
};
std::unique_ptr<Block> raster(const Font& native, const std::string& text, int wrap, bool measurementOnly=false, bool measureInk=false, bool compactLines=false) {
    auto result = std::make_unique<Block>();
    std::wstring input = wide(text);
    if (input.empty()) return result;
    DC dc; if (!dc.value) fatal("Cannot create text DC");
    ensurePrivateFonts();
    Role role = roles.count(native.id) ? roles.at(native.id) : Role{native.size * .7f, native.size};
    float cap = role.cap * native.size / std::max(1.f, role.nativeHeight);
    int pixels = std::max(5, int(std::ceil(cap * 1.4f)));
    HFONT face = CreateFontW(-pixels, 0, 0, 0, cap <= 11 ? FW_BOLD : FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, selectedFace());
    if (!face) fatal("Cannot select a text font");
    HGDIOBJ previousFont = SelectObject(dc.value, face);
    wchar_t actualFace[LF_FACESIZE]={};
    if(!GetTextFaceW(dc.value,LF_FACESIZE,actualFace)||_wcsicmp(actualFace,selectedFace()))fatal("Bundled font face was substituted");
    TEXTMETRICW metrics; GetTextMetricsW(dc.value, &metrics);
    result->baseline=metrics.tmAscent;
    result->lineHeight = std::max(int(std::ceil(native.height)), int(metrics.tmHeight));
    bool rtlLocale=locale()=="ar-vnrevival"||locale()=="fa-vnrevival"||locale()=="he-vnrevival";
    std::vector<WORD> bidi(input.size());
    if(!GetStringTypeW(CT_CTYPE2,input.data(),int(input.size()),bidi.data()))fatal("Cannot classify paragraph direction");
    bool rtl=rtlLocale&&std::find(bidi.begin(),bidi.end(),C2_RIGHTTOLEFT)!=bidi.end();
    struct Line { size_t start, length; int width; };
    std::vector<Line> lines;
    auto analyse = [&](const std::wstring& value, Analysis& analysis) {
        SCRIPT_CONTROL control{}; SCRIPT_STATE state{};
        DWORD flags = SSA_GLYPHS | SSA_FALLBACK | SSA_LINK | SSA_BREAK;
        if (rtl) flags |= SSA_RTL;
        HRESULT code = ScriptStringAnalyse(dc.value, value.data(), int(value.size()), 0, -1, flags, 0, &control, &state, nullptr, nullptr, nullptr, &analysis.value);
        if (FAILED(code) || !analysis.value) fatal("Uniscribe cannot shape the requested caption");
        return ScriptString_pSize(analysis.value)->cx;
    };
    size_t start = 0;
    while (start < input.size()) {
        size_t end = input.find(L'\n', start); if (end == std::wstring::npos) end = input.size();
        if (end == start) { lines.push_back({start, 0, 0}); ++start; continue; }
        size_t take = end - start;
        Analysis full; int measured = analyse(input.substr(start, take), full);
        if (wrap > 0 && measured > wrap) {
            const auto* attrs = ScriptString_pLogAttr(full.value);
            size_t wordBoundary = 0, charBoundary = 0, firstCluster = 0;
            for (size_t count = 1; count < take; ++count) {
                if (!attrs[count].fCharStop) continue;
                if (!firstCluster) firstCluster = count;
                Analysis probe; int width = analyse(input.substr(start, count), probe);
                if (width > wrap) break;
                charBoundary = count;
                if (attrs[count].fSoftBreak || input[start+count-1] == L' ') wordBoundary = count;
            }
            take = wordBoundary ? wordBoundary : charBoundary ? charBoundary : firstCluster ? firstCluster : take;
            Analysis line; measured = analyse(input.substr(start, take), line);
        }
        lines.push_back({start, take, measured}); result->advance = std::max(result->advance, measured);
        start += take; if (start < input.size() && input[start] == L'\n') ++start;
    }
    // Native maxWidth is a wrapping ceiling, often9999, not the paragraph's
    // painted width. Align RTL lines within the actual longest-line advance.
    result->width = result->advance + 8; result->height = int(lines.size()) * result->lineHeight + 8;
    if (measurementOnly&&!measureInk&&!(compactLines&&lines.size()>1)) { SelectObject(dc.value,previousFont); DeleteObject(face); return result; }
    if (result->width > 4096 || result->height > 4096) fatal("Native text block exceeds bounded atlas");
    BITMAPINFO info{}; info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER); info.bmiHeader.biWidth = result->width; info.bmiHeader.biHeight = -result->height; info.bmiHeader.biPlanes = 1; info.bmiHeader.biBitCount = 32; info.bmiHeader.biCompression = BI_RGB;
    void* pixelsRaw = nullptr; HBITMAP bitmap = CreateDIBSection(dc.value, &info, DIB_RGB_COLORS, &pixelsRaw, nullptr, 0);
    if (!bitmap || !pixelsRaw) fatal("Cannot allocate alpha raster");
    HGDIOBJ previousBitmap = SelectObject(dc.value, bitmap);
    std::memset(pixelsRaw, 0, size_t(result->width) * result->height * 4);
    SetBkMode(dc.value, TRANSPARENT); SetTextColor(dc.value, RGB(255,255,255));
    for (size_t i = 0; i < lines.size(); ++i) {
        auto& line = lines[i]; if (!line.length) continue;
        Analysis analysis; analyse(input.substr(line.start, line.length), analysis);
        int x = 4 + (rtl ? result->advance - line.width : 0);
        if (FAILED(ScriptStringOut(analysis.value, x, 4 + int(i) * result->lineHeight, 0, nullptr, 0, 0, FALSE))) fatal("Uniscribe draw failed");
    }
    GdiFlush();
    if(compactLines&&lines.size()>1){
        // Bounded native weapon cards cannot spend most of their30px text
        // field on GDI leading. Measure the actual script ink before packing
        // baselines; retain every stroke and one clear pixel between lines.
        auto* pixels=static_cast<unsigned char*>(pixelsRaw);
        int first=result->lineHeight,last=0;
        for(int yy=4;yy<result->height-4;++yy)for(int xx=0;xx<result->width;++xx){
            size_t at=size_t(yy*result->width+xx)*4;
            if(std::max({pixels[at],pixels[at+1],pixels[at+2]})){
                int row=(yy-4)%result->lineHeight;first=std::min(first,row);last=std::max(last,row+1);
            }
        }
        int spacing=last-first+1;
        if(last>first&&spacing<result->lineHeight){
            int allocatedHeight=result->height;
            int oldSpacing=result->lineHeight,inkRows=last-first;
            size_t rowBytes=size_t(result->width)*4;
            std::vector<unsigned char> originalInk(lines.size()*inkRows*rowBytes);
            for(size_t i=0;i<lines.size();++i)
                std::memcpy(originalInk.data()+i*inkRows*rowBytes,pixels+(4+i*oldSpacing+first)*rowBytes,inkRows*rowBytes);
            std::memset(pixelsRaw,0,size_t(result->width)*allocatedHeight*4);
            result->lineHeight=spacing;result->height=int(lines.size())*spacing+8;
            result->baseline-=first;
            for(size_t i=0;i<lines.size();++i){
                auto& line=lines[i];if(!line.length)continue;
                Analysis analysis;analyse(input.substr(line.start,line.length),analysis);
                int x=4+(rtl?result->advance-line.width:0);
                if(FAILED(ScriptStringOut(analysis.value,x,4-first+int(i)*spacing,0,nullptr,0,0,FALSE)))fatal("Compact caption draw failed");
            }
            GdiFlush();
            for(size_t i=0;i<lines.size();++i)
                if(std::memcmp(originalInk.data()+i*inkRows*rowBytes,pixels+(4+i*spacing)*rowBytes,inkRows*rowBytes))fatal("Compact caption changed glyph ink");
            if(!measurementOnly)log("qa-caption-leading lines="+std::to_string(lines.size())+" oldSpacing="+std::to_string(oldSpacing)+" spacing="+std::to_string(spacing)+" glyphInkExact=1 text="+text);
        }
    }
    constexpr int tile = 240;
    result->columns = (result->width + tile - 1) / tile; result->rows = (result->height + tile - 1) / tile;
    int glyphs = result->columns * result->rows;
    int atlasColumns = std::min(8, glyphs), atlasRows = (glyphs + atlasColumns - 1) / atlasColumns;
    int atlasWidth = atlasColumns * 242, atlasHeight = atlasRows * 242;
    if (atlasHeight > 4096) fatal("Text atlas height exceeds limit");
    size_t texOffset = (24 + glyphs * 16 + 63) & ~size_t(63), texBytes = 32 + atlasWidth * atlasHeight;
    result->raw.assign(texOffset + texBytes, 0);
    auto& raw = result->raw; std::memcpy(raw.data(), "FONT\1", 5); raw[5] = 240; raw[6] = 0;
    put32(raw, 8, 24); put16(raw, 12, glyphs); put16(raw, 14, 16); put32(raw, 16, texOffset); put32(raw, 20, texBytes);
    std::memcpy(raw.data() + texOffset, "TEX\n\2\x40\0\0", 8); put16(raw, texOffset+8, atlasWidth); put16(raw, texOffset+10, atlasHeight);
    // Native TEX v2 stores a required 16.16 scale of 1 at bytes12..15.
    // Zero-filled reserved fields are not a valid substitute for this value.
    put32(raw, texOffset+12, 0x00010000); put32(raw, texOffset+16, 32); put32(raw, texOffset+20, atlasWidth * atlasHeight);
    auto* source = static_cast<unsigned char*>(pixelsRaw);
    for (int i = 0; i < glyphs; ++i) {
        int sx = (i % result->columns) * tile, sy = (i / result->columns) * tile;
        int width = std::min(tile, result->width-sx), height = std::min(tile, result->height-sy);
        int x = (i % atlasColumns) * 242 + 1, y = (i / atlasColumns) * 242 + 1;
        size_t r = 24 + i * 16; put32(raw, r, 0xe000+i); put16(raw, r+4, x); put16(raw, r+6, y); raw[r+8] = width; raw[r+9] = height;
        for (int yy = 0; yy < height; ++yy) for (int xx = 0; xx < width; ++xx) {
            size_t at = size_t((sy+yy) * result->width + sx+xx) * 4;
            auto alpha=std::max({source[at],source[at+1],source[at+2]});
            raw[texOffset + 32 + (y+yy) * atlasWidth + x+xx] = alpha;
            if(alpha){int top=sy+yy-4;if(!result->hasInk){result->inkTop=top;result->inkBottom=top+1;result->hasInk=true;}else{result->inkTop=std::min(result->inkTop,top);result->inkBottom=std::max(result->inkBottom,top+1);}}
        }
    }
    SelectObject(dc.value, previousBitmap); DeleteObject(bitmap); SelectObject(dc.value, previousFont); DeleteObject(face);
    if(measurementOnly)return result;
    log("raster-before-native-init locale=" + locale() + " atlas=" + std::to_string(atlasWidth) + "x" + std::to_string(atlasHeight) + " glyphs=" + std::to_string(glyphs) + " text=" + text);
    originalInit(&result->font, raw.data(), int(raw.size()), 240, 240);
    if (!result->font.id) fatal("Native engine rejected in-memory font");
    log("raster locale=" + locale() + " font=" + std::to_string(native.id) + " cap=" + std::to_string(cap) + " block=" + std::to_string(result->width) + "x" + std::to_string(result->height) + " text=" + text);
    return result;
}
Font fitCaption(const Font& font,const std::string& text,int wrap){
    double budget=0,height=0,preferred=0,labelInkHeight=0;
    Role originalRole=roles.count(font.id)?roles.at(font.id):Role{font.size*.7f,font.size};
    float nativeCap=originalRole.cap*font.size/std::max(1.f,originalRole.nativeHeight);
    if(nativeCap<=9.01f)for(const auto& style:localeStyles)if(locale()==style.code)preferred=style.minimumCap;
    for(const char* value:nativeLabels)if(text==value){budget=244;labelInkHeight=22;break;}
    for(const auto& entry:compiledCaptions())if(locale()==entry.locale&&entry.rule.matches(text,int(font.nativeSize),locale())){
        const auto& rule=entry.rule;
        if(budget==0||rule.width<budget)budget=rule.width;
        if(rule.height>0&&(height==0||rule.height<height))height=rule.height;
        preferred=std::max(preferred,rule.minimumCap);
        auto minimum=rule.minimumCapByRuntimeCode.find(locale());
        if(minimum!=rule.minimumCapByRuntimeCode.end())preferred=std::max(preferred,minimum->second);
    }
    Font fitted=font;
    if(preferred>0){
        Role role=roles.count(font.id)?roles.at(font.id):Role{font.size*.7f,font.size};
        float cap=role.cap*font.size/std::max(1.f,role.nativeHeight);
        if(cap<preferred){float scale=preferred/std::max(1.f,cap);fitted.size*=scale;fitted.height*=scale;fitted.baseline*=scale;}
    }
    if(!budget&&!height)return fitted;
    for(int pass=0;pass<24;++pass){
        auto measured=raster(fitted,text,0,true,labelInkHeight>0);float factor=1;
        if(budget>0&&measured->advance>budget)factor=std::min(factor,float((budget-.25)/measured->advance));
        if(labelInkHeight>0&&measured->hasInk&&measured->inkBottom-measured->inkTop>labelInkHeight)
            factor=std::min(factor,float((labelInkHeight-.25)/(measured->inkBottom-measured->inkTop)));
        if(height>0){
            // A bounded weapon card must not strand the last letter of a
            // Latin/Greek/Cyrillic word on another line. Fit each such token
            // to the actual native wrap field; other scripts retain native
            // cluster/word breaking and their existing source-bound budgets.
            if(int(font.nativeSize)==12&&wrap>0){
                size_t start=0;
                while(start<text.size()){
                    size_t end=text.find_first_of(" \t\r\n",start);if(end==std::string::npos)end=text.size();
                    std::string token=text.substr(start,end-start);auto word=wide(token);
                    bool alphabetic=!word.empty();
                    for(wchar_t c:word)if(!((c>=0x21&&c<=0x052f)||(c>=0x1e00&&c<=0x1eff)))alphabetic=false;
                    if(alphabetic){auto part=raster(fitted,token,0,true);if(part->advance>wrap)factor=std::min(factor,float((wrap-.25)/part->advance));}
                    start=end+1;
                }
            }
            bool weaponHud=int(font.nativeSize)==12&&wrap==55;
            auto wrapped=raster(fitted,text,wrap,true,weaponHud,int(font.nativeSize)==12);
            float actualHeight=weaponHud&&wrapped->hasInk?wrapped->inkBottom-wrapped->inkTop:wrapped->height-8;
            float limit=weaponHud?std::min(height,23.0):height;
            if(actualHeight>limit)factor=std::min(factor,float((limit-.25)/actualHeight));
        }
        if(factor>=1)return fitted;
        fitted.size*=factor;fitted.height*=factor;fitted.baseline*=factor;
    }
    fatal("Native caption cannot fit its source-bound field");
}
Block& block(const Font& font, int width, const GameString& value) {
    std::string text(value.data, value.length);
    for (size_t p = 0; (p = text.find("\\n", p)) != std::string::npos;) { text.replace(p, 2, "\n"); ++p; }
    std::string key = locale() + ":" + std::to_string(font.id) + ":" + std::to_string(font.size) + ":" + std::to_string(width) + ":" + text;
    auto found = blocks.find(key); if (found != blocks.end()) return *found->second;
    if (blocks.size() >= 256) releaseBlocks();
    bool compact=false;
    if(int(font.nativeSize)==12)for(const auto& entry:compiledCaptions())
        if(locale()==entry.locale&&entry.rule.height>0&&entry.rule.matches(text,12,locale())){compact=true;break;}
    auto fitted=fitCaption(font,text,width);auto image = raster(fitted, text, width,false,false,compact); auto* pointer = image.get(); blocks.emplace(std::move(key), std::move(image)); return *pointer;
}
Point __cdecl print(const Font* font, float x, float y, int width, int align, const GameString* value) {
    // This source-key-bound heading is painted by the parent before chooser
    // panels. Keep it in the free top band for the shared32-choice layout.
    if(!internalDraw&&value->data)for(const char* heading:chooserHeadings)
        if(value->length==std::strlen(heading)&&!std::memcmp(value->data,heading,value->length)){y=24;break;}
    if (internalDraw || !enabled() || !value->length) return originalPrint(font,x,y,width,align,value);
    internalDraw = true;
    auto& image = block(*font, width, *value);
    // GDI ascent is not the game's bitmap-font baseline. Preserve the native
    // baseline when replacing its glyphs, including descenders and marks.
    float placement=font->baseline-image.baseline,band=0,minimumBrightness=0;bool sourceBoundCaption=false;std::string text(value->data,value->length);
    Role nativeRole=roles.count(font->id)?roles.at(font->id):Role{font->size*.7f,font->size};
    bool smallText=nativeRole.cap*font->size/std::max(1.f,nativeRole.nativeHeight)<=9.01f;
    if(smallText)
        for(const auto& style:localeStyles)if(locale()==style.code)minimumBrightness=style.minimumBrightness;
#ifdef FTL_BATCH_QA
    if(qaScene==L"batch"){
        qaBatchObserveText(text,int(font->nativeSize));
        if(qaBatchView=="event"){
            static std::unordered_map<std::string,bool> seen;
            auto key=locale()+":"+text+":"+std::to_string(x)+":"+std::to_string(y);
            if(!seen[key]){seen[key]=true;log("qa-event-layout x="+std::to_string(x)+" y="+std::to_string(y)+" wrap="+std::to_string(width)+" align="+std::to_string(align)+" advance="+std::to_string(image.advance)+" nativeSize="+std::to_string(font->nativeSize)+" text="+text);}
        }
    }
#endif
    for(const auto& entry:compiledCaptions())if(locale()==entry.locale&&entry.rule.matches(text,int(font->nativeSize),locale())){
        sourceBoundCaption=true;
        minimumBrightness=std::max(minimumBrightness,float(entry.rule.minimumBrightness));
        if(entry.rule.alignmentBandHeight>0&&(!band||entry.rule.alignmentBandHeight<band))band=entry.rule.alignmentBandHeight;
    }
    if(band&&image.hasInk){
        // The declared band is the caption's actual cell, not a bitmap-font
        // baseline. Center the measured ink inside that cell; if ink exceeds
        // the band, keep its bottom clear and extend only upward.
        placement=std::min((band-image.inkTop-image.inkBottom)/2.f,band-image.inkBottom);
        static std::unordered_map<std::string,bool> recorded;auto key=locale()+":"+text+":"+std::to_string(font->nativeSize);
        if(!qaLog.empty()&&!recorded[key]){recorded[key]=true;log("caption-placement x="+std::to_string(x)+" y="+std::to_string(y)+" nativeHeight="+std::to_string(font->height)+" nativeBaseline="+std::to_string(font->baseline)+" rasterBaseline="+std::to_string(image.baseline)+" band="+std::to_string(band)+" ink="+std::to_string(image.inkTop)+":"+std::to_string(image.inkBottom)+" offset="+std::to_string(placement)+" text="+text);}
    }
    // Native weapon names start at y19 and slot numerals at y41. The actual
    // name ink band is y15..38, between the upper border and slot origin41.
    // print below already subtracts the4px raster inset: do not subtract it
    // twice. Fit and center ink in that23px band; moving a two-line block
    // upward alone crosses the border. Hangar and tooltip roles are separate.
    if(sourceBoundCaption&&int(font->nativeSize)==12&&width==55&&image.hasInk)
        placement=(23-image.inkBottom+image.inkTop)/2.f-image.inkTop;
    float left = x - 4; if (align == 1) left -= image.advance/2.f; else if (align == 2) left -= image.advance;
    // A real bounded paragraph has a right content edge distinct from the
    // natural ink advance. Preserve native measurement/pen endpoints and
    // centered/right-anchored captions; shift only left-anchored RTL paragraphs.
    // Native1000/9999 ceilings are unbounded and must never move short captions.
    if(choicePlacements&&nativeApp&&!nativeApp[0x10]&&!sourceBoundCaption&&align==0&&width>0&&width<1000&&
       (locale()=="ar-vnrevival"||locale()=="fa-vnrevival"||locale()=="he-vnrevival")){
        auto input=wide(text);std::vector<WORD> bidi(input.size());
        if(!GetStringTypeW(CT_CTYPE2,input.data(),int(input.size()),bidi.data()))fatal("Cannot classify paragraph placement");
        if(std::find(bidi.begin(),bidi.end(),C2_RIGHTTOLEFT)!=bidi.end()){
            float shift=std::max(0,width-image.advance);left+=shift;
            choicePlacements->push_back({x,y,shift});
        }
    }
    if(buttonCaptionContext&&!buttonCaptionContext->flushing){
        auto& context=*buttonCaptionContext;
        context.draws.push_back({*font,x,y,width,align,text,*at<TextColor*>(0x9191f0)});
        if(image.hasInk){
            float top=y+placement+image.inkTop,bottom=y+placement+image.inkBottom;
            if(!context.hasInk){context.inkTop=top;context.inkBottom=bottom;context.hasInk=true;}
            else{context.inkTop=std::min(context.inkTop,top);context.inkBottom=std::max(context.inkBottom,bottom);}
        }
        internalDraw=false;return {x+float(image.advance),y+float(image.rows?image.height-8:0)};
    }
    auto savedColor=*at<TextColor*>(0x9191f0);
    std::array<float,4> inputColor{savedColor.r,savedColor.g,savedColor.b,savedColor.a};
    auto readable=FTLReadableSmallTextColor(inputColor,minimumBrightness,smallText);
    bool adjusted=readable!=inputColor;
    if(adjusted)at<NativeSetTextColor>(0x5b2030)({readable[0],readable[1],readable[2],readable[3]});
    for (int row = 0; row < image.rows; ++row) for (int col = 0; col < image.columns; ++col) {
        unsigned cp = 0xe000 + row * image.columns + col;
        char utf8[] = {char(0xe0 | (cp>>12)), char(0x80 | ((cp>>6)&63)), char(0x80 | (cp&63)), 0};
        GameString glyph{utf8,3,{}};
        originalPrint(&image.font, left+col*240, y-4+placement+row*240, 8192, 0, &glyph);
    }
    if(adjusted)at<NativeSetTextColor>(0x5b2030)(savedColor);
    bool eventProbe=qaScene==L"event";
#ifdef FTL_BATCH_QA
    eventProbe=eventProbe||(qaScene==L"batch"&&qaBatchView=="event");
#endif
    if(eventProbe&&!qaEventPainted)for(const auto& expected:qaEventExpected){
        if(locale()!=expected.locale)continue;
        std::string prefix=std::string(expected.text)+" \n \n";
        if(text.compare(0,prefix.size(),prefix))continue;
        for(const auto& tip:qaEventTips)if(locale()==tip.locale&&text==prefix+tip.text){
            qaEventPainted=true;log("qa-native-event exact source-bound body and native tip drawn width="+std::to_string(width)+" tileRows="+std::to_string(image.rows));break;
        }
        if(qaEventPainted)break;
    }
    // Native print returns the absolute pen endpoint. Callers chain option rows
    // and text fragments from that point; measurement returns dimensions only.
    internalDraw = false; return {x+float(image.advance),y+float(image.rows ? image.height-8 : 0)};
}
Point __cdecl measure(const Font* font, int width, const GameString* value) {
    if (internalDraw || !enabled() || !value->length) return originalMeasure(font,width,value);
    internalDraw = true;
    std::string text(value->data,value->length);
    for(size_t p=0;(p=text.find("\\n",p))!=std::string::npos;){text.replace(p,2,"\n");++p;}
    bool compact=false;
    if(int(font->nativeSize)==12)for(const auto& entry:compiledCaptions())
        if(locale()==entry.locale&&entry.rule.height>0&&entry.rule.matches(text,12,locale())){compact=true;break;}
    auto fitted=fitCaption(*font,text,width);auto image = raster(fitted,text,width,true,false,compact); internalDraw = false;
    return {float(image->advance), float(image->height-8)};
}
void __attribute__((thiscall)) textButtonRender(void* self){
    if(!enabled()){originalTextButtonRender(self);return;}
    auto* bytes=static_cast<unsigned char*>(self);
    // TextButton::OnRender0x5920a7..f8 centers its lines using position.y+8
    // and height+0xac. Keep that real native rectangle and center actual ink.
    ButtonCaptionContext context;context.top=*reinterpret_cast<int*>(bytes+8);
    context.height=*reinterpret_cast<int*>(bytes+0xac);
    if(context.height<=0||context.height>720){originalTextButtonRender(self);return;}
    auto* previous=buttonCaptionContext;buttonCaptionContext=&context;
    originalTextButtonRender(self);context.flushing=true;
    float shift=context.hasInk?context.top+(context.height-context.inkBottom+context.inkTop)/2.f-context.inkTop:0;
    auto restore=*at<TextColor*>(0x9191f0);
    using SetColor=void (__cdecl *)(TextColor);
    for(const auto& draw:context.draws){
        at<SetColor>(0x5b2030)(draw.color);
        GameString value{draw.text.c_str(),uint32_t(draw.text.size()),{}};
        print(&draw.font,draw.x,draw.y+shift,draw.width,draw.align,&value);
    }
    at<SetColor>(0x5b2030)(restore);buttonCaptionContext=previous;
}
void __attribute__((thiscall)) choiceRender(void* self){
    std::vector<ChoicePlacement> placements;auto* previous=choicePlacements;
    choicePlacements=enabled()?&placements:nullptr;
    originalChoiceRender(self);choicePlacements=previous;
    if(placements.empty())return;
    // ChoiceBox::OnRender rebuilds these native rectangles every frame at
    // 0x4fcb0c..29. MouseMove0x4f6ab0 uses the same16-byte rectangle vector.
    // Move the existing hitbox with its painted choice; do not fake selection
    // or expand a short choice across unrelated dialog content.
    struct Rectangle {int x,y,width,height;};
    auto* bytes=static_cast<unsigned char*>(self);
    auto* begin=*reinterpret_cast<Rectangle**>(bytes+0x4c);
    auto* end=*reinterpret_cast<Rectangle**>(bytes+0x50);
    if(end<begin||end-begin>128)fatal("Unsupported native choice rectangle vector");
    unsigned matched=0;
    for(auto* rect=begin;rect!=end;++rect){
        const ChoicePlacement* found=nullptr;
        // Native choice rectangles include10px above the print origin.
        for(const auto& draw:placements)if(std::abs(rect->x-draw.x)<=2&&std::abs(rect->y+10-draw.y)<=2){
            if(found)fatal("Ambiguous native choice placement");found=&draw;
        }
        if(found){
            ++matched;
            int before=rect->x;rect->x+=int(std::lround(found->shift));
            if(!qaLog.empty()){
                static std::unordered_map<std::string,bool> seen;
                auto key=locale()+":"+std::to_string(before)+":"+std::to_string(rect->y)+":"+std::to_string(rect->width);
                if(!seen[key]){seen[key]=true;log("qa-choice-hitbox oldX="+std::to_string(before)+" x="+std::to_string(rect->x)+" y="+std::to_string(rect->y)+" width="+std::to_string(rect->width)+" height="+std::to_string(rect->height));}
            }
        }else if(!qaLog.empty()){
            static std::unordered_map<std::string,bool> seen;auto key=locale()+":"+std::to_string(rect->x)+":"+std::to_string(rect->y)+":"+std::to_string(rect->width);
            if(!seen[key]){seen[key]=true;log("qa-choice-unmatched x="+std::to_string(rect->x)+" y="+std::to_string(rect->y)+" width="+std::to_string(rect->width)+" height="+std::to_string(rect->height));
                for(const auto& draw:placements)log("qa-choice-draw x="+std::to_string(draw.x)+" y="+std::to_string(draw.y)+" shift="+std::to_string(draw.shift));}
        }
    }
#ifdef FTL_BATCH_QA
    qaChoiceBoundWindow=self;qaChoiceGeometryBound=matched>0&&matched==unsigned(end-begin);
#endif
}
using Folder = HRESULT (WINAPI *)(HWND, int, HANDLE, DWORD, LPWSTR);
Folder originalFolder;
using OpenFile = void* (__cdecl *)(const char*, const char*);
OpenFile originalOpenFile;
using CreateWide = HANDLE (WINAPI *)(LPCWSTR,DWORD,DWORD,LPSECURITY_ATTRIBUTES,DWORD,DWORD,HANDLE);
using AttributesWide = DWORD (WINAPI *)(LPCWSTR);
using MoveWide = BOOL (WINAPI *)(LPCWSTR,LPCWSTR,DWORD);
using DeleteWide = BOOL (WINAPI *)(LPCWSTR);
CreateWide originalCreateWide;
AttributesWide originalAttributesWide;
MoveWide originalMoveWide;
DeleteWide originalDeleteWide;
using SaveSettings = void (__cdecl *)();
SaveSettings originalSaveSettings;
bool settingsPath(const wchar_t* path) {
    if(!path)return false;
    const wchar_t* a=std::wcsrchr(path,L'/');const wchar_t* b=std::wcsrchr(path,L'\\');
    const wchar_t* slash=!a?b:!b?a:std::max(a,b);
    const wchar_t* name=slash?slash+1:path;
    return !_wcsicmp(name,L"settings.ini")||!_wcsicmp(name,L"settings.ini~");
}
std::wstring qaSettings(const wchar_t* path){
    std::wstring target=qaPersonal+L"\\My Games\\FasterThanLight\\settings.ini";
    size_t length=std::wcslen(path);if(length&&path[length-1]==L'~')target+=L'~';return target;
}
HANDLE WINAPI createWide(LPCWSTR path,DWORD access,DWORD sharing,LPSECURITY_ATTRIBUTES security,DWORD creation,DWORD flags,HANDLE templateFile){
    if(settingsPath(path)) {log("qa-settings CreateFileW temporary="+std::to_string(path[std::wcslen(path)-1]==L'~')+" access="+std::to_string(access)+" creation="+std::to_string(creation));return originalCreateWide(qaSettings(path).c_str(),access,sharing,security,creation,flags,templateFile);}
    return originalCreateWide(path,access,sharing,security,creation,flags,templateFile);
}
DWORD WINAPI attributesWide(LPCWSTR path){return originalAttributesWide(settingsPath(path)?qaSettings(path).c_str():path);}
BOOL WINAPI moveWide(LPCWSTR from,LPCWSTR to,DWORD flags){
    bool source=settingsPath(from),target=settingsPath(to);
    if(source!=target)fatal("QA settings rename crosses isolated ownership boundary");
    if(source){log("qa-settings MoveFileExW");return originalMoveWide(qaSettings(from).c_str(),qaSettings(to).c_str(),flags);}
    return originalMoveWide(from,to,flags);
}
BOOL WINAPI deleteWide(LPCWSTR path){return originalDeleteWide(settingsPath(path)?qaSettings(path).c_str():path);}
void __cdecl saveSettings(){log("qa-settings native-save entered locale="+locale());originalSaveSettings();log("qa-settings native-save returned");}
void* __cdecl openFile(const char* path, const char* mode) {
    if (path) {
        const char* a=std::strrchr(path,'/');const char* b=std::strrchr(path,'\\');
        const char* slash = !a?b:!b?a:std::max(a,b);
        const char* name = slash ? slash+1 : path;
        if (!std::strcmp(name,"settings.ini")) {
            std::wstring selected = qaPersonal + L"\\My Games\\FasterThanLight\\settings.ini";
            int count = WideCharToMultiByte(CP_UTF8,0,selected.c_str(),-1,nullptr,0,nullptr,nullptr);
            std::string target(count,0); WideCharToMultiByte(CP_UTF8,0,selected.c_str(),-1,&target[0],count,nullptr,nullptr);
            log(std::string("qa-settings fopen ") + path + " -> " + target.c_str() + " mode=" + mode);
            return originalOpenFile(target.c_str(),mode);
        }
    }
    return originalOpenFile(path,mode);
}
HRESULT WINAPI folder(HWND window, int id, HANDLE token, DWORD flags, LPWSTR output) {
    if ((id & 0xff) != CSIDL_PERSONAL) return originalFolder(window,id,token,flags,output);
    if (qaPersonal.size() >= MAX_PATH) return E_FAIL;
    std::wcscpy(output, qaPersonal.c_str());static bool recorded=false;if(!recorded){log("qa-personal redirected");recorded=true;}return S_OK;
}
void installProfileRouting() {
    if (qaPersonal.empty()) return;
    const std::wstring prefix=L"C:\\Mac\\Home\\Desktop\\FTL\\dist\\validation\\installer-site-update-20261027\\",suffix=L"\\native\\renderer.log";
    if(qaLog.rfind(prefix,0)!=0||qaLog.size()<=prefix.size()+suffix.size()||qaLog.substr(qaLog.size()-suffix.size())!=suffix)fatal("Unsafe QA log binding");
    std::wstring run=qaLog.substr(0,qaLog.size()-suffix.size()),name=run.substr(prefix.size());
    if(name.rfind(L"windows-vm-",0)!=0||name.size()>100||name.find_first_not_of(L"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")!=std::wstring::npos)fatal("Unsafe QA run identity");
    if(qaPersonal!=run+L"\\native\\profile-home"){
        wchar_t temporary[MAX_PATH];DWORD count=GetTempPathW(MAX_PATH,temporary);
        if(!count||count>=MAX_PATH||qaPersonal!=std::wstring(temporary)+L"VNRevival-FTL-QA\\"+name+L"\\profile-home")fatal("QA personal path is not the owned local fixture");
        std::wstring marker=qaPersonal+L"\\qa-owner.bin";DWORD flags=GetFileAttributesW(marker.c_str());
        if(flags==INVALID_FILE_ATTRIBUTES||(flags&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)))fatal("QA profile ownership marker missing");
        HANDLE file=CreateFileW(marker.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
        std::vector<wchar_t> stored(run.size());DWORD bytes=0;LARGE_INTEGER size{};
        bool owned=file!=INVALID_HANDLE_VALUE&&GetFileSizeEx(file,&size)&&size.QuadPart==LONGLONG(run.size()*sizeof(wchar_t))&&ReadFile(file,stored.data(),DWORD(size.QuadPart),&bytes,nullptr)&&bytes==size.QuadPart&&std::wstring(stored.begin(),stored.end())==run;
        if(file!=INVALID_HANDLE_VALUE)CloseHandle(file);if(!owned)fatal("QA profile ownership binding differs");
    }
    auto* dos = reinterpret_cast<IMAGE_DOS_HEADER*>(imageBase);
    auto* nt = reinterpret_cast<IMAGE_NT_HEADERS*>(imageBase + dos->e_lfanew);
    auto* desc = reinterpret_cast<IMAGE_IMPORT_DESCRIPTOR*>(imageBase + nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    bool found = false;
    for (; desc->Name; ++desc) {
        auto* names = reinterpret_cast<IMAGE_THUNK_DATA*>(imageBase+desc->OriginalFirstThunk);
        auto* addresses = reinterpret_cast<IMAGE_THUNK_DATA*>(imageBase+desc->FirstThunk);
        for (; names->u1.AddressOfData; ++names,++addresses) {
            if (IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal)) continue;
            auto* name = reinterpret_cast<IMAGE_IMPORT_BY_NAME*>(imageBase+names->u1.AddressOfData);
            void* replacement = nullptr;
            if (!std::strcmp(reinterpret_cast<char*>(name->Name), "SHGetFolderPathW")) {
                originalFolder = reinterpret_cast<Folder>(addresses->u1.Function); replacement = reinterpret_cast<void*>(folder); found = true;
            } else if (!std::strcmp(reinterpret_cast<char*>(name->Name), "fopen")) {
                originalOpenFile = reinterpret_cast<OpenFile>(addresses->u1.Function); replacement = reinterpret_cast<void*>(openFile);
            } else if (!std::strcmp(reinterpret_cast<char*>(name->Name), "CreateFileW")) {
                originalCreateWide=reinterpret_cast<CreateWide>(addresses->u1.Function);replacement=reinterpret_cast<void*>(createWide);
            } else if (!std::strcmp(reinterpret_cast<char*>(name->Name), "GetFileAttributesW")) {
                originalAttributesWide=reinterpret_cast<AttributesWide>(addresses->u1.Function);replacement=reinterpret_cast<void*>(attributesWide);
            } else if (!std::strcmp(reinterpret_cast<char*>(name->Name), "MoveFileExW")) {
                originalMoveWide=reinterpret_cast<MoveWide>(addresses->u1.Function);replacement=reinterpret_cast<void*>(moveWide);
            } else if (!std::strcmp(reinterpret_cast<char*>(name->Name), "DeleteFileW")) {
                originalDeleteWide=reinterpret_cast<DeleteWide>(addresses->u1.Function);replacement=reinterpret_cast<void*>(deleteWide);
            }
            if (!replacement) continue;
            DWORD old; VirtualProtect(&addresses->u1.Function,4,PAGE_READWRITE,&old);
            addresses->u1.Function = reinterpret_cast<uintptr_t>(replacement);
            DWORD ignored; VirtualProtect(&addresses->u1.Function,4,old,&ignored);
        }
    }
    if (!found || !originalOpenFile || !originalCreateWide || !originalAttributesWide || !originalMoveWide || !originalDeleteWide) fatal("QA folder/settings import not found");
    // The supported native writer creates settings.ini~, then atomically renames
    // it. Isolate both endpoints; routing only the read path cannot test persistence.
    const unsigned char alignedSave[]={0x8d,0x4c,0x24,0x04,0x83,0xe4,0xf0};
    originalSaveSettings=reinterpret_cast<SaveSettings>(hook(0x59ee70,reinterpret_cast<void*>(saveSettings),alignedSave,sizeof(alignedSave)));
}
}

extern "C" __declspec(dllexport) void __cdecl FTLAppendLocales(void* end) {
    auto* pointer = static_cast<GameString*>(end);
    using Construct = void (__attribute__((thiscall)) *)(GameString*, const char*);
    for (const char* code : localeCodes) { at<Construct>(0x582bf0)(pointer, code); ++pointer; }
    *at<GameString**>(0x916844) = pointer;
    log("native-locale-vector published:32");
}
BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID) {
    if (reason != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(instance);ownModule=instance; imageBase = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    qaPersonal = env(L"FTL_QA_PERSONAL"); qaLog = env(L"FTL_QA_LOG");
    qaScene=env(L"FTL_QA_SCENE");
#ifdef FTL_BATCH_QA
    bool batchScene=qaScene==L"batch";
#else
    bool batchScene=false;
#endif
    std::wstring selection=env(L"FTL_QA_SELECT");qaSelect.assign(selection.begin(),selection.end());
    if(!qaScene.empty()&&(qaPersonal.empty()||(!batchScene&&qaScene!=L"settings"&&qaScene!=L"hangar"&&qaScene!=L"event"&&qaScene!=L"select-locale")))ExitProcess(186);
    if(qaScene==L"select-locale"){bool found=false;for(const char* code:localeCodes)if(qaSelect==code)found=true;if(!found)ExitProcess(187);}
    std::wstring selected = env(L"FTL_QA_LOCALE");
    if (!selected.empty()) {
        if (qaPersonal.empty()) ExitProcess(183);
        qaLocale.assign(selected.begin(),selected.end());
        bool found = false; for (const char* code : localeCodes) if (qaLocale == code) found = true;
        if (!found) ExitProcess(184);
    }
    if (!qaLog.empty() && (qaLog.find(L"\\Desktop\\FTL\\dist\\validation\\") == std::wstring::npos || qaPersonal.empty())) ExitProcess(182);
    installProfileRouting();
    if(!qaPersonal.empty()&&!AddVectoredExceptionHandler(1,qaException))fatal("Cannot observe owned QA exceptions");
    installCrewTail();
    const unsigned char initBytes[] = {0x55,0x89,0xe5,0x53,0x89,0xcb};
    const unsigned char aligned[] = {0x8d,0x4c,0x24,0x04,0x83,0xe4,0xf0};
    originalInit = reinterpret_cast<Init>(hook(0x5949b0,reinterpret_cast<void*>(init),initBytes,sizeof(initBytes)));
    originalPrint = reinterpret_cast<Print>(hook(0x596150,reinterpret_cast<void*>(print),aligned,sizeof(aligned)));
    originalMeasure = reinterpret_cast<Measure>(hook(0x595dc0,reinterpret_cast<void*>(measure),aligned,sizeof(aligned)));
    const unsigned char chooserAligned[]={0x57,0x8d,0x7c,0x24,0x08,0x83,0xe4,0xf0};
    originalChooserInit=reinterpret_cast<Chooser>(hook(0x584c90,reinterpret_cast<void*>(chooserInit),chooserAligned,sizeof(chooserAligned)));
    originalChooserRender=reinterpret_cast<Chooser>(hook(0x582c90,reinterpret_cast<void*>(chooserRender),chooserAligned,sizeof(chooserAligned)));
    originalChoiceRender=reinterpret_cast<Chooser>(hook(0x4fc0f0,reinterpret_cast<void*>(choiceRender),chooserAligned,sizeof(chooserAligned)));
    originalTextButtonRender=reinterpret_cast<Chooser>(hook(0x591f00,reinterpret_cast<void*>(textButtonRender),chooserAligned,sizeof(chooserAligned)));
    originalQAFrame=reinterpret_cast<Chooser>(hook(0x403120,reinterpret_cast<void*>(qaFrame),chooserAligned,sizeof(chooserAligned)));
    log("native hooks installed; early probe only");
    return TRUE;
}
