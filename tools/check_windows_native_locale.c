/* Read-only runtime inspection: actual PE module and native vector, no UI input. */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <tlhelp32.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

int main(void) {
    DWORD pid=0;unsigned found=0;
    HANDLE list=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    PROCESSENTRY32W entry={0};entry.dwSize=sizeof(entry);
    for(BOOL more=Process32FirstW(list,&entry);more;more=Process32NextW(list,&entry))
        if(!_wcsicmp(entry.szExeFile,L"FTLGame.exe")){pid=entry.th32ProcessID;found++;}
    CloseHandle(list);if(found!=1)return 2;
    HANDLE process=OpenProcess(PROCESS_QUERY_INFORMATION|PROCESS_VM_READ,FALSE,pid);if(!process)return 3;
    HANDLE modules=CreateToolhelp32Snapshot(TH32CS_SNAPMODULE|TH32CS_SNAPMODULE32,pid);
    MODULEENTRY32W module={0};module.dwSize=sizeof(module);uintptr_t base=0;
    for(BOOL more=Module32FirstW(modules,&module);more;more=Module32NextW(modules,&module))
        if(!_wcsicmp(module.szModule,L"FTLGame.exe")){base=(uintptr_t)module.modBaseAddr;break;}
    CloseHandle(modules);if(!base){CloseHandle(process);return 4;}
    uint32_t pointers[3];SIZE_T count=0;
    if(!ReadProcessMemory(process,(void*)(base+0x516840),pointers,sizeof(pointers),&count)||count!=sizeof(pointers)){CloseHandle(process);return 5;}
    if(pointers[1]<pointers[0]||pointers[2]<pointers[1]||pointers[1]-pointers[0]!=11*24||pointers[2]-pointers[0]!=11*24){CloseHandle(process);return 6;}
    const char *expected[]={"","de","es","fr","it","pl","pt","ru","ja","zh-Hans","ru-vnrevival"};
    printf("{\"windowsPid\":%lu,\"moduleBase\":\"0x%llx\",\"size\":11,\"capacity\":11,\"nativeLocales\":[",pid,(unsigned long long)base);
    for(unsigned i=0;i<11;i++) {
        uint32_t slot[6];char text[32]={0};
        if(!ReadProcessMemory(process,(void*)(uintptr_t)(pointers[0]+i*24),slot,sizeof(slot),&count)||count!=sizeof(slot)||slot[1]>=sizeof(text)){CloseHandle(process);return 7;}
        if(slot[1]&&(!ReadProcessMemory(process,(void*)(uintptr_t)slot[0],text,slot[1],&count)||count!=slot[1])){CloseHandle(process);return 8;}
        if(strcmp(text,expected[i])){CloseHandle(process);return 9;}
        printf("%s\"%s\"",i?",":"",text);
    }
    puts("],\"result\":\"pass\",\"boundary\":\"ReadProcessMemory on the actual running Windows FTL vector; no UI selection or rendering assertion\"}");
    CloseHandle(process);return 0;
}
