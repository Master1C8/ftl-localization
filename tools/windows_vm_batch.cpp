// Reuse the exact single-scene ownership, profile, capture and restoration code.
#define wmain singleSceneMain
#define wWinMain singleSceneWinMain
#include "windows_vm_probe.cpp"
#undef wmain
#undef wWinMain
#include <sstream>
#include <set>

namespace {
struct Step {std::string locale,scene,filename;int x=0,y=0;bool nativeChoice=false;};
std::string readText(const std::wstring& path,DWORD maximum){
    HANDLE file=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(file==INVALID_HANDLE_VALUE)return {};
    LARGE_INTEGER size{};DWORD read=0;std::string text;
    if(GetFileSizeEx(file,&size)&&size.QuadPart>=0&&size.QuadPart<=maximum){text.resize(size_t(size.QuadPart));if(size.QuadPart&&(!ReadFile(file,&text[0],DWORD(text.size()),&read,nullptr)||read!=text.size()))text.clear();}
    CloseHandle(file);return text;
}
std::vector<Step> plan(){
    std::string data=readText(runRoot+L"\\batch-plan.txt",32768);if(data.empty())throw std::string("Missing bounded batch plan");
    std::istringstream lines(data);std::string line;std::vector<Step> steps;std::set<std::string> filenames;bool eventStarted=false;
    while(std::getline(lines,line)){
        if(line.empty())continue;std::istringstream fields(line);Step step;std::string extra;
        if(!(fields>>step.locale>>step.scene>>step.filename))throw std::string("Incomplete batch step");
        if(step.scene=="tooltip"&&!(fields>>step.x>>step.y))throw std::string("Tooltip requires explicit native coordinates");
        if(step.scene=="hud"){
            if(fields>>step.x){if(!(fields>>step.y))throw std::string("Incomplete continuation point");}
            else{fields.clear();step.nativeChoice=true;}
        }
        if(fields>>extra)throw std::string("Unexpected batch fields");
        if(step.locale.size()>48||step.locale.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")!=std::string::npos||step.filename.size()>120||step.filename.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")!=std::string::npos||step.filename.find("..")!=std::string::npos||step.filename.size()<5||step.filename.substr(step.filename.size()-4)!=".png")throw std::string("Unsafe batch identity");
        if(step.scene!="settings"&&step.scene!="hangar"&&step.scene!="chooser"&&step.scene!="tooltip"&&step.scene!="event"&&step.scene!="hud")throw std::string("Unsupported batch scene");
        if(step.x<0||step.x>=1280||step.y<0||step.y>=720)throw std::string("Unsafe hover bounds");
        if(eventStarted&&step.scene!="event"&&step.scene!="hud")throw std::string("Non-event steps must precede the active run");
        eventStarted|=step.scene=="event";
        if(!filenames.insert(step.filename).second)throw std::string("Duplicate native output");
        steps.push_back(step);if(steps.size()>128)throw std::string("Batch exceeds its bounded scope");
    }
    if(steps.empty())throw std::string("Empty native workload");return steps;
}
void command(unsigned serial,const Step& step){
    std::string text=std::to_string(serial)+" "+step.locale+" "+step.scene;
    if(step.scene=="tooltip"||(step.scene=="hud"&&!step.nativeChoice))text+=" "+std::to_string(step.x)+" "+std::to_string(step.y);text+="\n";
    std::wstring path=ownedPersonal+L"\\qa-batch-command.txt",temporary=path+L".next";
    HANDLE file=CreateFileW(temporary.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);DWORD written=0;
    bool ok=file!=INVALID_HANDLE_VALUE&&WriteFile(file,text.data(),DWORD(text.size()),&written,nullptr)&&written==text.size()&&FlushFileBuffers(file);
    if(file!=INVALID_HANDLE_VALUE)CloseHandle(file);
    if(!ok||!MoveFileExW(temporary.c_str(),path.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))throw std::string("Cannot publish owned native command");
}
bool waitFor(HANDLE child,const std::string& marker,DWORD milliseconds){
    ULONGLONG start=GetTickCount64();
    do{
        DWORD state=WaitForSingleObject(child,200);
        if(state==WAIT_OBJECT_0){DWORD code;GetExitCodeProcess(child,&code);throw std::string("Owned game exited during batch: ")+std::to_string(code);}
        if(state!=WAIT_TIMEOUT)throw std::string("Cannot observe owned native process");
        if(readText(runRoot+L"\\native\\renderer.log",16*1024*1024).find(marker)!=std::string::npos)return true;
    }while(GetTickCount64()-start<milliseconds);
    return false;
}
struct BatchCapture {DWORD pid;std::wstring filename;std::string error;};
DWORD WINAPI batchCapture(void* raw){
    auto& item=*static_cast<BatchCapture*>(raw);
    try{capture(item.pid,item.filename,item.filename+L".capture.json");return 0;}
    catch(const std::string& error){item.error=error;return 1;}
}
}

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,PWSTR arguments,int show){
    (void)instance;(void)previous;(void)arguments;(void)show;SetProcessDPIAware();
    int argc=0;LPWSTR* argv=CommandLineToArgvW(GetCommandLineW(),&argc);if(!argv||argc!=5)return 2;
    std::wstring executable=argv[1];runRoot=argv[2];std::wstring selected=argv[3];int seconds=_wtoi(argv[4]);LocalFree(argv);
    std::wstring allowed=L"C:\\Mac\\Home\\Desktop\\FTL\\dist\\validation\\installer-site-update-20261027\\windows-vm-";
    if(runRoot.rfind(allowed,0)!=0||runRoot.find(L"..")!=std::wstring::npos||executable!=runRoot+L"\\game\\FTLGame.exe"||selected!=L"settings"||seconds<60||seconds>300)return 3;
    requestedScene=L"batch";PROCESS_INFORMATION child{};bool started=false,stopped=false,captureTimedOut=false;int result=1;unsigned completed=0,total=0;
    BatchCapture task{};HANDLE thread=nullptr;
    try{
        record(L"native-helper-status.json","{\"state\":\"preflight\"}\n");
        if(anyGame())throw std::string("Existing FTL process; preserve it");
        auto steps=plan();total=unsigned(steps.size());
        record(L"batch-plan-native.json","{\"sha256\":\""+fileDigest(runRoot+L"\\batch-plan.txt")+"\",\"commands\":"+std::to_string(total)+"}\n");
        prepareOwnedProfile();prepareOwnedGame();executable=ownedExecutable;
        auto env=environment(ownedPersonal,L"settings");std::wstring launch=L"\""+executable+L"\"",cwd=executable.substr(0,executable.find_last_of(L'\\'));
        STARTUPINFOW startup{};startup.cb=sizeof(startup);
        if(!CreateProcessW(executable.c_str(),&launch[0],nullptr,nullptr,FALSE,CREATE_UNICODE_ENVIRONMENT,env.data(),cwd.c_str(),&startup,&child))throw std::string("Cannot launch owned game: ")+std::to_string(GetLastError());
        started=true;FILETIME created,exit,kernel,user;GetProcessTimes(child.hProcess,&created,&exit,&kernel,&user);
        record(L"launch-native.json","{\"pid\":"+std::to_string(child.dwProcessId)+",\"ownedProcessHandle\":true,\"creationTicks\":"+std::to_string((uint64_t(created.dwHighDateTime)<<32)|created.dwLowDateTime)+"}\n");
        record(L"native-helper-status.json","{\"state\":\"running\",\"pid\":"+std::to_string(child.dwProcessId)+"}\n");
        if(!waitFor(child.hProcess,"qa-batch-idle menu=1",DWORD(seconds)*1000))throw std::string("Native workload never reached the main menu");
        for(const auto& step:steps){
            unsigned serial=completed+1;command(serial,step);
            std::string marker="qa-batch-ready serial="+std::to_string(serial)+" locale="+step.locale+" scene="+step.scene+" nativeState=1 sourceTextPainted=1";
            if(!waitFor(child.hProcess,marker,45000)){
                // Preserve an owned, explicitly diagnostic frame at the first
                // unknown state; it never increments completed/accepted scope.
                task={child.dwProcessId,L"diagnostic-"+std::to_wstring(serial)+L".png",{}};
                thread=CreateThread(nullptr,0,batchCapture,&task,0,nullptr);
                if(thread){
                    if(WaitForSingleObject(thread,20000)!=WAIT_OBJECT_0)captureTimedOut=true;
                    else{DWORD diagnosticCode;GetExitCodeThread(thread,&diagnosticCode);CloseHandle(thread);thread=nullptr;if(diagnosticCode)record(L"diagnostic-capture-error.txt",task.error+"\n");}
                }
                throw std::string("Native scene did not complete: ")+step.locale+" "+step.scene;
            }
            if(WaitForSingleObject(child.hProcess,1000)!=WAIT_TIMEOUT)throw std::string("Owned game exited before capture");
            task={child.dwProcessId,std::wstring(step.filename.begin(),step.filename.end()),{}};
            thread=CreateThread(nullptr,0,batchCapture,&task,0,nullptr);if(!thread)throw std::string("Cannot create owned capture worker");
            if(WaitForSingleObject(thread,20000)!=WAIT_OBJECT_0){captureTimedOut=true;throw std::string("Owned capture exceeded20second deadline");}
            DWORD code;GetExitCodeThread(thread,&code);CloseHandle(thread);thread=nullptr;if(code)throw task.error;
            ++completed;
            record(L"batch-progress.json","{\"completed\":"+std::to_string(completed)+",\"total\":"+std::to_string(total)+",\"locale\":\""+step.locale+"\",\"scene\":\""+step.scene+"\",\"filename\":\""+step.filename+"\",\"sha256\":\""+fileDigest(runRoot+L"\\native\\"+task.filename)+"\",\"nativeStateAndSourceTextVerified\":true}\n");
        }
        result=0;
    }catch(const std::string& error){try{record(L"native-helper-error.txt",error+"\n");}catch(...){};}
    if(started){
        bool posted=false,forced=false;
        if(WaitForSingleObject(child.hProcess,0)==WAIT_TIMEOUT){
            WindowSearch search{child.dwProcessId};EnumWindows(findWindow,reinterpret_cast<LPARAM>(&search));DWORD pid=0;if(search.count==1)GetWindowThreadProcessId(search.window,&pid);
            if(pid==child.dwProcessId)posted=PostMessageW(search.window,WM_CLOSE,0,0)!=FALSE;
            if(!posted||WaitForSingleObject(child.hProcess,15000)!=WAIT_OBJECT_0){forced=true;TerminateProcess(child.hProcess,0);WaitForSingleObject(child.hProcess,15000);}
        }
        stopped=WaitForSingleObject(child.hProcess,0)==WAIT_OBJECT_0;DWORD code;GetExitCodeProcess(child.hProcess,&code);bool clean=posted&&stopped&&!forced&&code==0;
        record(L"native-close.json","{\"postedCloseToOwnedWindow\":"+std::string(posted?"true":"false")+",\"forcedTermination\":"+(forced?"true":"false")+",\"exitCode\":"+std::to_string(code)+",\"cleanExit\":"+(clean?"true":"false")+"}\n");
        if(result==0&&!clean)result=10;CloseHandle(child.hThread);CloseHandle(child.hProcess);
        if(stopped)try{exportOwnedProfile();}catch(const std::string& error){record(L"qa-profile-export-error.txt",error+"\n");result=9;}
    }
    record(L"native-helper-status.json","{\"state\":\"finished\",\"exitCode\":"+std::to_string(result)+",\"completed\":"+std::to_string(completed)+",\"total\":"+std::to_string(total)+",\"ownedGameStopped\":"+(started?(stopped?"true":"false"):"null")+",\"captureTimedOut\":"+(captureTimedOut?"true":"false")+"}\n");
    if(thread)CloseHandle(thread);if(captureTimedOut)ExitProcess(result);return result;
}
