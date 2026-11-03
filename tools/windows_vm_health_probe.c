/* Read-only Windows QA diagnostics; no process, service or VM lifecycle changes. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <wchar.h>
#include <stdint.h>

int main(void) {
    MEMORYSTATUSEX memory={0}; memory.dwLength=sizeof(memory);
    if(!GlobalMemoryStatusEx(&memory))return 1;
    ULARGE_INTEGER available,total,freeBytes;
    if(!GetDiskFreeSpaceExW(L"C:\\",&available,&total,&freeBytes))return 2;
    printf("{\"memoryLoadPercent\":%lu,\"physicalBytes\":%llu,\"availablePhysicalBytes\":%llu,\"availableCommitBytes\":%llu,\"diskAvailableBytes\":%llu,\"taskProcesses\":[",
        memory.dwMemoryLoad,(unsigned long long)memory.ullTotalPhys,(unsigned long long)memory.ullAvailPhys,
        (unsigned long long)memory.ullAvailPageFile,(unsigned long long)available.QuadPart);
    HANDLE snapshot=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    if(snapshot==INVALID_HANDLE_VALUE)return 3;
    PROCESSENTRY32W entry={0};entry.dwSize=sizeof(entry);int first=1;
    for(BOOL more=Process32FirstW(snapshot,&entry);more;more=Process32NextW(snapshot,&entry)) {
        if(_wcsicmp(entry.szExeFile,L"FTLGame.exe")&&_wcsicmp(entry.szExeFile,L"FTLQAProbe.exe")&&_wcsicmp(entry.szExeFile,L"powershell.exe"))continue;
        if(!first)printf(",");first=0;
        printf("{\"pid\":%lu,\"parentPid\":%lu,\"threads\":%lu,\"name\":\"%ls\"",entry.th32ProcessID,entry.th32ParentProcessID,entry.cntThreads,entry.szExeFile);
        HANDLE process=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,entry.th32ProcessID);
        FILETIME created,exited,kernel,user;
        if(process&&GetProcessTimes(process,&created,&exited,&kernel,&user)) {
            uint64_t ticks=((uint64_t)created.dwHighDateTime<<32)|created.dwLowDateTime;
            uint64_t cpu=(((uint64_t)kernel.dwHighDateTime<<32)|kernel.dwLowDateTime)+(((uint64_t)user.dwHighDateTime<<32)|user.dwLowDateTime);
            printf(",\"creationTicks\":%llu,\"cpuTicks\":%llu",(unsigned long long)ticks,(unsigned long long)cpu);
        }
        IO_COUNTERS io;
        if(process&&GetProcessIoCounters(process,&io))printf(",\"readOperations\":%llu,\"readBytes\":%llu,\"writeOperations\":%llu,\"writeBytes\":%llu",
            (unsigned long long)io.ReadOperationCount,(unsigned long long)io.ReadTransferCount,
            (unsigned long long)io.WriteOperationCount,(unsigned long long)io.WriteTransferCount);
        if(process)CloseHandle(process);printf("}");
    }
    CloseHandle(snapshot);printf("]}\n");return 0;
}
