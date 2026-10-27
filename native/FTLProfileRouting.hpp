#pragma once
#include <string>
#include <cstring>
#include <cerrno>
#include <stdexcept>

// Match the complete owned profile root, never a similarly named sibling.
// Interposition can run before libc++ initialization: this boundary must not
// allocate C++ objects or invoke typed operator new, even for unrelated paths.
inline const char *FTLRouteProfilePathBuffer(const char *path,const char *original,const char *isolated,char *output,size_t capacity) {
    if(!path||!original||!isolated)return path;
    size_t from=std::strlen(original),to=std::strlen(isolated),length=std::strlen(path);
    while(from>1&&original[from-1]=='/')from--;
    while(to>1&&isolated[to-1]=='/')to--;
    if(!from||!to||length<from||std::memcmp(path,original,from)!=0
        ||(length>from&&path[from]!='/'))return path;
    size_t suffix=length-from;
    if(to+suffix+1>capacity){errno=ENAMETOOLONG;return nullptr;}
    std::memcpy(output,isolated,to);std::memcpy(output+to,path+from,suffix+1);
    return output;
}
inline std::string FTLRouteProfilePath(const std::string& path,const std::string& original,const std::string& isolated) {
    char output[4096];
    const char *result=FTLRouteProfilePathBuffer(path.c_str(),original.c_str(),isolated.c_str(),output,sizeof(output));
    if(!result)throw std::length_error("Isolated profile path exceeds the guarded buffer");
    return result;
}
