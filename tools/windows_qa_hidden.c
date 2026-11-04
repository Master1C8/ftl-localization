/* Keep QA subprocesses out of the interactive game's window stack. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <wchar.h>
#include <stdlib.h>
#include <stdio.h>

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,PWSTR arguments,int show) {
    (void)instance;(void)previous;(void)arguments;(void)show;
    int count=0;LPWSTR* values=CommandLineToArgvW(GetCommandLineW(),&count);
    if(!values||count<3)return 240;
    const WCHAR* root=L"C:\\Mac\\Home\\Desktop\\FTL\\dist\\validation\\";
    if(wcsncmp(values[1],root,wcslen(root))||wcsstr(values[1],L"..")||wcslen(values[1])>2048){LocalFree(values);return 245;}
    size_t capacity=4;
    for(int i=2;i<count;i++)capacity+=wcslen(values[i])*2+4;
    if(capacity>32767){LocalFree(values);return 241;}
    WCHAR* command=calloc(capacity,sizeof(WCHAR));
    if(!command){LocalFree(values);return 242;}
    WCHAR* out=command;
    for(int i=2;i<count;i++) {
        if(i>2)*out++=L' ';
        if(values[i][0]&&!wcspbrk(values[i],L" \t\"&|<>()^")){
            size_t length=wcslen(values[i]);wmemcpy(out,values[i],length);out+=length;continue;
        }
        *out++=L'"';size_t slashes=0;
        for(const WCHAR* p=values[i];;p++) {
            if(*p==L'\\'){slashes++;continue;}
            if(*p==L'"'||!*p){for(size_t j=0;j<slashes*2;j++)*out++=L'\\';if(*p==L'"')*out++=L'\\';}
            else for(size_t j=0;j<slashes;j++)*out++=L'\\';
            slashes=0;if(!*p)break;*out++=*p;
        }
        *out++=L'"';
    }
    *out=0;
    WCHAR path[2100];SECURITY_ATTRIBUTES attributes={sizeof(attributes),NULL,TRUE};
    swprintf(path,2100,L"%ls.stdout",values[1]);
    HANDLE output=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,&attributes,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    swprintf(path,2100,L"%ls.stderr",values[1]);
    HANDLE errors=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,&attributes,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    HANDLE input=CreateFileW(L"NUL",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,&attributes,OPEN_EXISTING,0,NULL);
    if(output==INVALID_HANDLE_VALUE||errors==INVALID_HANDLE_VALUE||input==INVALID_HANDLE_VALUE){free(command);LocalFree(values);return 246;}
    STARTUPINFOW startup={0};PROCESS_INFORMATION child={0};startup.cb=sizeof(startup);
    startup.dwFlags=STARTF_USESTDHANDLES|STARTF_USESHOWWINDOW;startup.wShowWindow=SW_HIDE;
    startup.hStdInput=input;startup.hStdOutput=output;startup.hStdError=errors;
    BOOL started=CreateProcessW(NULL,command,NULL,NULL,TRUE,CREATE_NO_WINDOW,NULL,NULL,&startup,&child);
    DWORD createError=started?0:GetLastError();free(command);
    DWORD code=243;char receipt[256];DWORD written;
    if(started){
        FILETIME created,exit,kernel,user;GetProcessTimes(child.hProcess,&created,&exit,&kernel,&user);
        swprintf(path,2100,L"%ls.launch.json",values[1]);
        HANDLE launch=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
        int length=snprintf(receipt,sizeof(receipt),"{\"pid\":%lu,\"creationTicks\":%llu,\"hidden\":true}\n",child.dwProcessId,((unsigned long long)created.dwHighDateTime<<32)|created.dwLowDateTime);
        if(launch!=INVALID_HANDLE_VALUE){WriteFile(launch,receipt,(DWORD)length,&written,NULL);FlushFileBuffers(launch);CloseHandle(launch);}
        code=244;if(WaitForSingleObject(child.hProcess,INFINITE)==WAIT_OBJECT_0)GetExitCodeProcess(child.hProcess,&code);
        CloseHandle(child.hThread);CloseHandle(child.hProcess);
    }
    FlushFileBuffers(output);FlushFileBuffers(errors);CloseHandle(output);CloseHandle(errors);CloseHandle(input);
    WCHAR finalPath[2100];swprintf(finalPath,2100,L"%ls.result.json",values[1]);
    swprintf(path,2100,L"%ls.result.json.pending",values[1]);
    HANDLE result=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    LocalFree(values);if(result==INVALID_HANDLE_VALUE)return 247;
    int length=snprintf(receipt,sizeof(receipt),"{\"exitCode\":%lu,\"createError\":%lu,\"hidden\":true}\n",code,createError);
    BOOL saved=WriteFile(result,receipt,(DWORD)length,&written,NULL)&&written==(DWORD)length&&FlushFileBuffers(result);
    CloseHandle(result);if(saved)saved=MoveFileExW(path,finalPath,MOVEFILE_WRITE_THROUGH);
    return saved?(int)code:248;
}
