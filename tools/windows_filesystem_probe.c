/* Read-only, unprivileged target-volume and temporary-directory inventory. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>

static void jsonString(const WCHAR *text) {
    char utf8[4096];int count=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,text,-1,utf8,sizeof(utf8),NULL,NULL);
    if(!count)ExitProcess(3);
    putchar('"');for(const char *p=utf8;*p;p++){if(*p=='\\'||*p=='"')putchar('\\');putchar(*p);}putchar('"');
}
int main(int argc,char **argv) {
    if(argc>1){DWORD flags=GetFileAttributesA(argv[1]);printf("{\"attributes\":%lu,\"error\":%lu}\n",flags,flags==INVALID_FILE_ATTRIBUTES?GetLastError():0);return flags==INVALID_FILE_ATTRIBUTES?4:0;}
    WCHAR temporary[MAX_PATH],volume[MAX_PATH],filesystem[MAX_PATH];
    DWORD count=GetTempPathW(MAX_PATH,temporary);
    if(!count||count>=MAX_PATH||!GetVolumePathNameW(temporary,volume,MAX_PATH)||!GetVolumeInformationW(volume,NULL,0,NULL,NULL,NULL,filesystem,MAX_PATH)) {
        fprintf(stderr,"Read-only volume query failed: %lu\n",GetLastError());return 2;
    }
    printf("{\"temporary\":");jsonString(temporary);printf(",\"volume\":");jsonString(volume);printf(",\"filesystem\":");jsonString(filesystem);puts("}");return 0;
}
