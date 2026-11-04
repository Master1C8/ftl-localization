// Native, finite QA launcher for one task-owned FTL fixture. No shell/module
// autoloading, global environment changes, input synthesis or unrelated processes.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <tlhelp32.h>
#include <wincodec.h>
#include <wincrypt.h>
#include <shellapi.h>
#include <cstdio>
#include <cwchar>
#include <string>
#include <vector>
#include <cstdint>
#include <algorithm>

namespace {
std::wstring runRoot;
std::wstring requestedScene;
std::wstring selectedLocale;
std::wstring ownedPersonal;
std::wstring ownedExecutable;
void record(const wchar_t* name,const std::string& text) {
    std::wstring path=runRoot+L"\\"+name;
    HANDLE file=CreateFileW(path.c_str(),GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(file==INVALID_HANDLE_VALUE)throw std::string("Cannot write QA evidence");
    DWORD written=0;bool ok=WriteFile(file,text.data(),DWORD(text.size()),&written,nullptr)&&written==text.size();FlushFileBuffers(file);CloseHandle(file);
    if(!ok)throw std::string("Cannot complete QA evidence");
}
bool anyGame() {
    HANDLE snapshot=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);if(snapshot==INVALID_HANDLE_VALUE)throw std::string("Cannot inventory game processes");
    PROCESSENTRY32W entry{};entry.dwSize=sizeof(entry);bool found=false;
    if(Process32FirstW(snapshot,&entry))do{if(!_wcsicmp(entry.szExeFile,L"FTLGame.exe"))found=true;}while(Process32NextW(snapshot,&entry));
    CloseHandle(snapshot);return found;
}
void directory(const std::wstring& path,bool exclusive=true){
    if(CreateDirectoryW(path.c_str(),nullptr))return;
    DWORD error=GetLastError(),flags=GetFileAttributesW(path.c_str());
    if(exclusive||error!=ERROR_ALREADY_EXISTS||flags==INVALID_FILE_ATTRIBUTES||!(flags&FILE_ATTRIBUTE_DIRECTORY)||(flags&FILE_ATTRIBUTE_REPARSE_POINT))throw std::string("Unsafe or existing QA directory");
}
std::string fileDigest(const std::wstring& path){
    HANDLE file=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
    if(file==INVALID_HANDLE_VALUE)throw std::string("Cannot read owned QA profile");
    HCRYPTPROV provider=0;HCRYPTHASH hash=0;unsigned char buffer[65536],digest[32];DWORD count=0,size=32;
    bool ok=CryptAcquireContextW(&provider,nullptr,nullptr,PROV_RSA_AES,CRYPT_VERIFYCONTEXT)&&CryptCreateHash(provider,CALG_SHA_256,0,0,&hash);
    while(ok){ok=ReadFile(file,buffer,sizeof(buffer),&count,nullptr);if(!ok||!count)break;ok=CryptHashData(hash,buffer,count,0);}
    if(ok)ok=CryptGetHashParam(hash,HP_HASHVAL,digest,&size,0)&&size==32;
    if(hash)CryptDestroyHash(hash);if(provider)CryptReleaseContext(provider,0);CloseHandle(file);
    if(!ok)throw std::string("Cannot hash owned QA profile");
    std::string result;const char* hex="0123456789abcdef";for(unsigned char byte:digest){result+=hex[byte>>4];result+=hex[byte&15];}return result;
}
std::string copyProfile(const std::wstring& source,const std::wstring& target,bool writable){
    WIN32_FIND_DATAW entry{};HANDLE files=FindFirstFileW((source+L"\\*").c_str(),&entry);
    if(files==INVALID_HANDLE_VALUE)throw std::string("Owned QA profile input is missing");
    std::string rows="[";unsigned count=0;bool settings=false,progress=false;
    try{do{
        if(!wcscmp(entry.cFileName,L".")||!wcscmp(entry.cFileName,L".."))continue;
        if((entry.dwFileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))||entry.nFileSizeHigh||entry.nFileSizeLow>32*1024*1024||++count>32)throw std::string("Unexpected QA profile member");
        std::wstring from=source+L"\\"+entry.cFileName,to=target+L"\\"+entry.cFileName;
        auto digest=fileDigest(from);
        if(!CopyFileW(from.c_str(),to.c_str(),TRUE))throw std::string("Cannot copy owned QA profile");
        DWORD flags=GetFileAttributesW(to.c_str());
        if(flags==INVALID_FILE_ATTRIBUTES)throw std::string("Cannot inspect QA profile copy");
        // Only the new NTFS copy is made writable; shared inputs remain exact.
        if(writable&&(flags&FILE_ATTRIBUTE_READONLY)&&!SetFileAttributesW(to.c_str(),flags&~FILE_ATTRIBUTE_READONLY))throw std::string("Cannot prepare writable QA profile copy");
        if(fileDigest(to)!=digest||fileDigest(from)!=digest)throw std::string("QA profile copy changed bytes");
        if(count>1)rows+=",";
        std::string name(entry.cFileName,entry.cFileName+wcslen(entry.cFileName));
        if(name.find_first_of("\"\\")!=std::string::npos)throw std::string("Unsafe QA profile filename");
        rows+="{\"file\":\""+name+"\",\"sha256\":\""+digest+"\"}";
        settings|=!wcscmp(entry.cFileName,L"settings.ini");progress|=!wcscmp(entry.cFileName,L"ae_prof.sav");
    }while(FindNextFileW(files,&entry));}catch(...){FindClose(files);throw;}
    FindClose(files);if(!settings||!progress)throw std::string("Required QA settings/progress copy missing");return rows+"]";
}
void prepareOwnedProfile(){
    wchar_t temporary[MAX_PATH],volume[MAX_PATH],filesystem[MAX_PATH];DWORD length=GetTempPathW(MAX_PATH,temporary);
    if(!length||length>=MAX_PATH||!GetVolumePathNameW(temporary,volume,MAX_PATH)||!GetVolumeInformationW(volume,nullptr,0,nullptr,nullptr,nullptr,filesystem,MAX_PATH)||wcscmp(filesystem,L"NTFS"))throw std::string("QA personal directory requires local NTFS");
    std::wstring base=std::wstring(temporary)+L"VNRevival-FTL-QA";directory(base,false);
    std::wstring name=runRoot.substr(runRoot.find_last_of(L'\\')+1),local=base+L"\\"+name;directory(local);
    ownedPersonal=local+L"\\profile-home";directory(ownedPersonal);directory(ownedPersonal+L"\\My Games");
    std::wstring profile=ownedPersonal+L"\\My Games\\FasterThanLight";directory(profile);
    std::wstring marker=ownedPersonal+L"\\qa-owner.bin";
    HANDLE file=CreateFileW(marker.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);DWORD written=0;
    bool marked=file!=INVALID_HANDLE_VALUE&&WriteFile(file,runRoot.data(),DWORD(runRoot.size()*sizeof(wchar_t)),&written,nullptr)&&written==runRoot.size()*sizeof(wchar_t)&&FlushFileBuffers(file);
    if(file!=INVALID_HANDLE_VALUE)CloseHandle(file);if(!marked)throw std::string("Cannot bind owned NTFS QA profile");
    auto rows=copyProfile(runRoot+L"\\native\\profile-home\\My Games\\FasterThanLight",profile,true);
    record(L"qa-profile-copy-in.json","{\"filesystem\":\"NTFS\",\"inputBytesVerified\":true,\"files\":"+rows+"}\n");
}
void exportOwnedProfile(){
    std::wstring output=runRoot+L"\\native\\profile-home-final";directory(output);directory(output+L"\\My Games");
    std::wstring profile=output+L"\\My Games\\FasterThanLight";directory(profile);
    auto rows=copyProfile(ownedPersonal+L"\\My Games\\FasterThanLight",profile,false);
    record(L"qa-profile-copy-out.json","{\"ownedChildStopped\":true,\"exportBytesVerified\":true,\"files\":"+rows+"}\n");
    std::wstring settings=ownedExecutable.substr(0,ownedExecutable.find_last_of(L'\\'))+L"\\settings.ini";
    DWORD attributes=GetFileAttributesW(settings.c_str());
    if(attributes!=INVALID_FILE_ATTRIBUTES){
        if(attributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))throw std::string("Unsafe owned game settings output");
        auto digest=fileDigest(settings);std::wstring target=runRoot+L"\\native\\game-settings-final.ini";
        if(!CopyFileW(settings.c_str(),target.c_str(),TRUE)||fileDigest(target)!=digest)throw std::string("Cannot export owned game settings output");
        record(L"qa-game-settings-out.json","{\"present\":true,\"sha256\":\""+digest+"\"}\n");
    }else record(L"qa-game-settings-out.json","{\"present\":false}\n");
}
void prepareOwnedGame(){
    // Shared-folder game I/O can block the native loader and PrintWindow.
    // Run the same verified bytes on local NTFS, beside this run's QA profile.
    std::wstring target=ownedPersonal.substr(0,ownedPersonal.find_last_of(L'\\'))+L"\\game";
    directory(target);
    const wchar_t* names[]={L"FTLGame.exe",L"FTLMultilingual.dll",L"ftl.dat",L"steam_api.dll",L"steam_wrapper.dll",L"bass.dll",L"bassmix.dll"};
    std::string rows="[";bool first=true;
    for(const wchar_t* name:names){
        std::wstring source=runRoot+L"\\game\\"+name,destination=target+L"\\"+name;
        DWORD flags=GetFileAttributesW(source.c_str());
        if(flags==INVALID_FILE_ATTRIBUTES||(flags&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)))throw std::string("Unsafe QA game input");
        auto digest=fileDigest(source);
        if(!CopyFileW(source.c_str(),destination.c_str(),TRUE)||fileDigest(destination)!=digest||fileDigest(source)!=digest)throw std::string("QA game copy changed bytes");
        if(!first)rows+=",";first=false;
        rows+="{\"file\":\""+std::string(name,name+wcslen(name))+"\",\"sha256\":\""+digest+"\"}";
    }
    record(L"qa-game-copy-in.json","{\"filesystem\":\"NTFS\",\"inputBytesVerified\":true,\"files\":"+rows+"]}\n");
    ownedExecutable=target+L"\\FTLGame.exe";
}
struct WindowSearch{DWORD pid;HWND window=nullptr;int count=0;};
BOOL CALLBACK findWindow(HWND window,LPARAM value){
    auto& search=*reinterpret_cast<WindowSearch*>(value);DWORD pid=0;GetWindowThreadProcessId(window,&pid);
    RECT rect{};if(pid==search.pid&&IsWindowVisible(window)&&GetClientRect(window,&rect)&&rect.right>=640&&rect.bottom>=360){search.window=window;search.count++;}return TRUE;
}
template<class T>struct Com {T* value=nullptr;~Com(){if(value)value->Release();}T** output(){return &value;}T* operator->(){return value;}};
void checked(HRESULT code){if(FAILED(code))throw std::string("Windows capture API rejected operation: ")+std::to_string(uint32_t(code));}
void capture(DWORD pid,const std::wstring& filename=L"window.png",const std::wstring& receipt=L"capture-native.json"){
    WindowSearch search{pid};EnumWindows(findWindow,reinterpret_cast<LPARAM>(&search));
    if(search.count!=1)throw std::string("Expected one visible task-owned game window");
    // Raise only the owned game during capture. Do not manipulate an owner's
    // foreground browser or depend on Windows granting foreground activation.
    struct Layer {
        HWND window;bool originalTopmost,active=true;
        ~Layer(){if(active)SetWindowPos(window,originalTopmost?HWND_TOPMOST:HWND_NOTOPMOST,0,0,0,0,SWP_NOMOVE|SWP_NOSIZE|SWP_NOACTIVATE);}
        void restore(){BOOL ok=SetWindowPos(window,originalTopmost?HWND_TOPMOST:HWND_NOTOPMOST,0,0,0,0,SWP_NOMOVE|SWP_NOSIZE|SWP_NOACTIVATE);active=false;if(!ok||bool(GetWindowLongPtrW(window,GWL_EXSTYLE)&WS_EX_TOPMOST)!=originalTopmost)throw std::string("Cannot restore owned window layer");}
    } layer{search.window,bool(GetWindowLongPtrW(search.window,GWL_EXSTYLE)&WS_EX_TOPMOST)};
    if(!SetWindowPos(search.window,HWND_TOPMOST,0,0,0,0,SWP_NOMOVE|SWP_NOSIZE|SWP_SHOWWINDOW|SWP_NOACTIVATE))throw std::string("Cannot raise owned game client");
    Sleep(1500);
    RECT rect{};if(!GetClientRect(search.window,&rect)||rect.right<640||rect.bottom<360||rect.right>4096||rect.bottom>2160)throw std::string("Unexpected game client bounds");
    int width=rect.right,height=rect.bottom;
    if(IsIconic(search.window))throw std::string("Owned game window is minimized");
    const POINT corners[]={{2,2},{width-3,2},{2,height-3},{width-3,height-3},{width/2,height/2}};
    for(POINT point:corners){
        if(!ClientToScreen(search.window,&point))throw std::string("Cannot map owned game client point");
        HWND covering=GetAncestor(WindowFromPoint(point),GA_ROOT);
        if(covering!=search.window){DWORD coveringPid=0;GetWindowThreadProcessId(covering,&coveringPid);char kind[128]={0};GetClassNameA(covering,kind,sizeof(kind));throw std::string("Owned game client is obscured by PID ")+std::to_string(coveringPid)+" class="+kind+"; preserve other windows";}
    }
    HDC source=GetDC(search.window),memory=CreateCompatibleDC(source);HBITMAP bitmap=CreateCompatibleBitmap(source,width,height);HGDIOBJ old=SelectObject(memory,bitmap);
    // PrintWindow sends a synchronous paint request to OpenGL applications and
    // can block their render thread. Copy only this verified unobscured client.
    bool printed=BitBlt(memory,0,0,width,height,source,0,0,SRCCOPY|CAPTUREBLT);GdiFlush();SelectObject(memory,old);DeleteDC(memory);ReleaseDC(search.window,source);
    if(!printed){DeleteObject(bitmap);throw std::string("Owned window capture failed");}
    try {
        checked(CoInitializeEx(nullptr,COINIT_APARTMENTTHREADED));
        Com<IWICImagingFactory> factory;checked(CoCreateInstance(CLSID_WICImagingFactory,nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(factory.output())));
        Com<IWICBitmap> original;checked(factory->CreateBitmapFromHBITMAP(bitmap,nullptr,WICBitmapIgnoreAlpha,original.output()));
        Com<IWICFormatConverter> pixels;checked(factory->CreateFormatConverter(pixels.output()));checked(pixels->Initialize(original.value,GUID_WICPixelFormat24bppBGR,WICBitmapDitherTypeNone,nullptr,0,WICBitmapPaletteTypeCustom));
        Com<IWICStream> stream;checked(factory->CreateStream(stream.output()));std::wstring path=runRoot+L"\\native\\"+filename;checked(stream->InitializeFromFilename(path.c_str(),GENERIC_WRITE));
        Com<IWICBitmapEncoder> encoder;checked(factory->CreateEncoder(GUID_ContainerFormatPng,nullptr,encoder.output()));checked(encoder->Initialize(stream.value,WICBitmapEncoderNoCache));
        Com<IWICBitmapFrameEncode> frame;Com<IPropertyBag2> options;checked(encoder->CreateNewFrame(frame.output(),options.output()));checked(frame->Initialize(options.value));checked(frame->SetSize(width,height));WICPixelFormatGUID format=GUID_WICPixelFormat24bppBGR;checked(frame->SetPixelFormat(&format));checked(frame->WriteSource(pixels.value,nullptr));checked(frame->Commit());checked(encoder->Commit());
    }catch(...){DeleteObject(bitmap);throw;}
    DeleteObject(bitmap);
    layer.restore();
    record(receipt.c_str(),"{\"pid\":"+std::to_string(pid)+",\"width\":"+std::to_string(width)+",\"height\":"+std::to_string(height)+",\"windowDpi\":"+std::to_string(GetDpiForWindow(search.window))+",\"savedFrameResized\":false,\"temporaryTopmostUsed\":true,\"windowLayerRestored\":true,\"method\":\"BitBlt exact owned PID unobscured physical client, WIC PNG; visual judgment pending\"}\n");
}
struct CaptureTask {DWORD pid;std::string error;};
bool nativeSceneReady(){
    HANDLE file=CreateFileW((runRoot+L"\\native\\renderer.log").c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(file==INVALID_HANDLE_VALUE)return false;
    LARGE_INTEGER size{};DWORD bytes=0;std::string text;
    if(GetFileSizeEx(file,&size)&&size.QuadPart>0&&size.QuadPart<=4*1024*1024){text.resize(size_t(size.QuadPart));if(!ReadFile(file,&text[0],DWORD(text.size()),&bytes,nullptr)||bytes!=text.size())text.clear();}
    CloseHandle(file);
    if(requestedScene==L"event")return text.find("qa-native-event ready menu=0 exactBodyPainted=1")!=std::string::npos&&text.find("qa-native-crew trial=7 passed=1 nativeOwnedSource=1 movedSourceEmpty=1 dllInputPreserved=1 ")!=std::string::npos;
    if(requestedScene==L"select-locale"){
        std::string code(selectedLocale.begin(),selectedLocale.end());
        return text.find("qa-native-selection target="+code+" ")!=std::string::npos&&text.find("qa-native-frame locale="+code+" menu=1 chooser=0")!=std::string::npos;
    }
    if(requestedScene==L"settings"||requestedScene==L"hangar"){
        const char* marker=requestedScene==L"settings"?"qa-native-options Open(true) invoked":"qa-native-hangar OpenShipBuilder invoked";
        return text.find(marker)!=std::string::npos&&text.find("qa-native-crew trial=7 passed=1 nativeOwnedSource=1 movedSourceEmpty=1 dllInputPreserved=1 ")!=std::string::npos;
    }
    return text.find("chooser-init two-column count=32")!=std::string::npos&&text.find(" chooser=1 ")!=std::string::npos;
}
DWORD WINAPI captureWorker(void* raw){
    auto& task=*static_cast<CaptureTask*>(raw);
    try{capture(task.pid);return 0;}catch(const std::string& error){task.error=error;return 1;}
}
std::vector<wchar_t> environment(const std::wstring& personal,const std::wstring& locale){
    std::vector<std::wstring> entries;wchar_t* original=GetEnvironmentStringsW();if(!original)throw std::string("Cannot inherit guest environment");
    for(const wchar_t* item=original;*item;item+=wcslen(item)+1){if(_wcsnicmp(item,L"FTL_QA_",7))entries.emplace_back(item);}FreeEnvironmentStringsW(original);
    entries.push_back(L"FTL_QA_PERSONAL="+personal);entries.push_back(L"FTL_QA_LOG="+runRoot+L"\\native\\renderer.log");
    if(locale!=L"settings")entries.push_back(L"FTL_QA_LOCALE="+locale);
    if(!requestedScene.empty())entries.push_back(L"FTL_QA_SCENE="+requestedScene);
    if(!selectedLocale.empty())entries.push_back(L"FTL_QA_SELECT="+selectedLocale);
    std::sort(entries.begin(),entries.end(),[](const std::wstring& a,const std::wstring& b){return _wcsicmp(a.c_str(),b.c_str())<0;});
    std::vector<wchar_t> block;for(const auto& item:entries){block.insert(block.end(),item.begin(),item.end());block.push_back(0);}block.push_back(0);return block;
}
}
int wmain(int argc,wchar_t** argv){
    if(argc<5||argc>7)return 2;
    if(argc>=6){requestedScene=argv[5];if(requestedScene!=L"settings"&&requestedScene!=L"hangar"&&requestedScene!=L"event"&&requestedScene!=L"select-locale")return 6;}
    if(requestedScene==L"select-locale"){if(argc!=7)return 7;selectedLocale=argv[6];}
    else if(argc==7)return 8;
    SetProcessDPIAware(); // Capture physical client pixels; never rescale a frame.
    std::wstring executable=argv[1],locale=argv[3];runRoot=argv[2];int seconds=_wtoi(argv[4]);
    std::wstring allowed=L"C:\\Mac\\Home\\Desktop\\FTL\\dist\\validation\\installer-site-update-20261027\\windows-vm-";
    if(runRoot.rfind(allowed,0)!=0||runRoot.find(L"..")!=std::wstring::npos||executable!=runRoot+L"\\game\\FTLGame.exe"||seconds<60||seconds>300)return 3;
    PROCESS_INFORMATION child{};bool started=false,stopped=false,captureTimedOut=false;int result=1;
    CaptureTask task{};HANDLE captureThread=nullptr;
    try{
        record(L"native-helper-status.json","{\"state\":\"preflight\"}\n");
        if(anyGame())throw std::string("An existing FTL process is running; preserve it");
        prepareOwnedProfile();
        prepareOwnedGame();
        executable=ownedExecutable;
        auto env=environment(ownedPersonal,locale);std::wstring command=L"\""+executable+L"\"";std::wstring cwd=executable.substr(0,executable.find_last_of(L'\\'));
        STARTUPINFOW startup{};startup.cb=sizeof(startup);
        if(!CreateProcessW(executable.c_str(),&command[0],nullptr,nullptr,FALSE,CREATE_UNICODE_ENVIRONMENT,env.data(),cwd.c_str(),&startup,&child))throw std::string("CreateProcess failed: ")+std::to_string(GetLastError());
        started=true;
        FILETIME created,exit,kernel,user;GetProcessTimes(child.hProcess,&created,&exit,&kernel,&user);
        record(L"launch-native.json","{\"pid\":"+std::to_string(child.dwProcessId)+",\"ownedProcessHandle\":true,\"creationTicks\":"+std::to_string((uint64_t(created.dwHighDateTime)<<32)|created.dwLowDateTime)+"}\n");
        record(L"native-helper-status.json","{\"state\":\"running\",\"pid\":"+std::to_string(child.dwProcessId)+"}\n");
        ULONGLONG observationStarted=GetTickCount64();DWORD waited=WAIT_TIMEOUT;bool ready=false;
        while(GetTickCount64()-observationStarted<ULONGLONG(seconds)*1000){
            waited=WaitForSingleObject(child.hProcess,1000);if(waited!=WAIT_TIMEOUT)break;
            if(nativeSceneReady()){ready=true;waited=WaitForSingleObject(child.hProcess,2500);break;}
        }
        record(L"native-readiness.json","{\"nativeScenarioReady\":"+std::string(ready?"true":"false")+",\"observedMilliseconds\":"+std::to_string(GetTickCount64()-observationStarted)+",\"threadSuspensionUsed\":false}\n");
        if(waited==WAIT_OBJECT_0){DWORD code;GetExitCodeProcess(child.hProcess,&code);throw std::string("Game exited before capture: ")+std::to_string(code);}
        if(waited!=WAIT_TIMEOUT)throw std::string("Cannot observe the owned game");
        task.pid=child.dwProcessId;captureThread=CreateThread(nullptr,0,captureWorker,&task,0,nullptr);
        if(!captureThread)throw std::string("Cannot create owned capture worker");
        DWORD captured=WaitForSingleObject(captureThread,20000);
        if(captured!=WAIT_OBJECT_0){captureTimedOut=true;throw std::string("Owned capture exceeded20second deadline");}
        DWORD captureCode;GetExitCodeThread(captureThread,&captureCode);
        if(captureCode)throw task.error;
        result=0;
    }catch(const std::string& error){try{record(L"native-helper-error.txt",error+"\n");}catch(...){};std::fprintf(stderr,"%s\n",error.c_str());}
    if(started){
        bool closePosted=false,forced=false;
        if(WaitForSingleObject(child.hProcess,0)==WAIT_TIMEOUT){
            WindowSearch search{child.dwProcessId};EnumWindows(findWindow,reinterpret_cast<LPARAM>(&search));
            DWORD windowPid=0;if(search.count==1)GetWindowThreadProcessId(search.window,&windowPid);
            if(windowPid==child.dwProcessId)closePosted=PostMessageW(search.window,WM_CLOSE,0,0)!=FALSE;
            if(!closePosted||WaitForSingleObject(child.hProcess,15000)!=WAIT_OBJECT_0){
                forced=true;TerminateProcess(child.hProcess,0);if(WaitForSingleObject(child.hProcess,15000)!=WAIT_OBJECT_0)result=4;
            }
        }
        stopped=WaitForSingleObject(child.hProcess,0)==WAIT_OBJECT_0;
        DWORD exitCode=STILL_ACTIVE;GetExitCodeProcess(child.hProcess,&exitCode);
        bool clean=closePosted&&stopped&&!forced&&exitCode==0;
        record(L"native-close.json","{\"postedCloseToOwnedWindow\":"+std::string(closePosted?"true":"false")+",\"forcedTermination\":"+(forced?"true":"false")+",\"exitCode\":"+std::to_string(exitCode)+",\"cleanExit\":"+(clean?"true":"false")+"}\n");
        if(result==0&&!clean){record(L"native-helper-error.txt","Owned game did not complete normal close\n");result=10;}
        CloseHandle(child.hThread);
        CloseHandle(child.hProcess);
        if(stopped&&!ownedPersonal.empty())try{exportOwnedProfile();}catch(const std::string& error){record(L"qa-profile-export-error.txt",error+"\n");result=9;}
    }
    try{record(L"native-helper-status.json","{\"state\":\"finished\",\"exitCode\":"+std::to_string(result)+",\"captureTimedOut\":"+(captureTimedOut?"true":"false")+",\"ownedGameStopped\":"+(started?(stopped?"true":"false"):"null")+"}\n");}catch(...){if(captureTimedOut)ExitProcess(5);return 5;}
    if(captureThread)CloseHandle(captureThread);
    // A blocked capture thread belongs exclusively to this helper. Process
    // exit releases it after the exact owned game handle has been reconciled.
    if(captureTimedOut)ExitProcess(result);
    return result;
}

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,PWSTR command,int show){
    (void)instance;(void)previous;(void)command;(void)show;
    int argc=0;LPWSTR* argv=CommandLineToArgvW(GetCommandLineW(),&argc);
    if(!argv)return 11;int result=wmain(argc,argv);LocalFree(argv);return result;
}
