#pragma once
#include <windows.h>
#include <cstdint>
#include <string>
#include <limits>

// Use the system ICU extended-grapheme iterator, never byte/codepoint deletion.
// Windows10 version1903+ provides the combined C ABI without COM initialization.
inline size_t FTLWindowsFinalGraphemeByteStart(const std::string& value){
    if(value.empty())return std::string::npos;
    int length=MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,value.data(),int(value.size()),nullptr,0);
    if(length<=0)return std::string::npos;
    std::wstring text(length,0);
    if(MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,value.data(),int(value.size()),&text[0],length)!=length)return std::string::npos;
    using Open=void* (__cdecl *)(int,const char*,const wchar_t*,int32_t,int32_t*);
    using Step=int32_t (__cdecl *)(void*);
    using Close=void (__cdecl *)(void*);
    static HMODULE library=LoadLibraryExW(L"icu.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if(!library)return std::string::npos;
    static auto open=reinterpret_cast<Open>(GetProcAddress(library,"ubrk_open"));
    static auto last=reinterpret_cast<Step>(GetProcAddress(library,"ubrk_last"));
    static auto previous=reinterpret_cast<Step>(GetProcAddress(library,"ubrk_previous"));
    static auto close=reinterpret_cast<Close>(GetProcAddress(library,"ubrk_close"));
    if(!open||!last||!previous||!close)return std::string::npos;
    int32_t error=0;void* iterator=open(0,"root",text.data(),length,&error);
    if(!iterator||error>0){if(iterator)close(iterator);return std::string::npos;}
    int32_t end=last(iterator),start=previous(iterator);close(iterator);
    if(end!=length||start<0||start>=length)return std::string::npos;
    if(!start)return 0;
    int bytes=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,text.data(),start,nullptr,0,nullptr,nullptr);
    return bytes>0?size_t(bytes):std::string::npos;
}
