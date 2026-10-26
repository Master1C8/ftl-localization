/* Read-only known-folder probe for the existing CrossOver user. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
int main(void) {
    WCHAR folder[4096];char utf8[16384];
    if(SHGetFolderPathW(NULL,CSIDL_PERSONAL,NULL,SHGFP_TYPE_CURRENT,folder)!=S_OK)return 1;
    if(!WideCharToMultiByte(CP_UTF8,0,folder,-1,utf8,sizeof(utf8),NULL,NULL))return 2;
    printf("FTL_QA_PERSONAL=%s\n",utf8);
    return 0;
}
