// Standalone Windows x86 ABI control, not a mock game-renderer test.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <string>
#include <vector>
#include "ftl_native_body.h"

int main() {
    assert(sizeof(void*)==4 && sizeof(std::string)==24 && sizeof(std::vector<std::string>)==12);
    const std::vector<std::string> original={"","de","es","fr","it","pl","pt","ru","ja","zh-Hans"};
    void *blocks[3]={};
    for(int run=0;run<3;run++) {
        std::vector<std::string> languages=original;
        languages.reserve(11);
        auto **fields=reinterpret_cast<std::string**>(&languages);
        assert(fields[0]==languages.data() && fields[1]==languages.data()+10 && fields[2]==languages.data()+11);
        auto *code=static_cast<unsigned char*>(VirtualAlloc(nullptr,4096,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE));
        assert(code);blocks[run]=code;
        std::memcpy(code,ftl_body,sizeof(ftl_body));
        const auto destination=reinterpret_cast<std::uint32_t>(&fields[1]);
        const auto pc=reinterpret_cast<std::uint32_t>(code)+ftl_pop_pc_offset;
        const std::uint32_t delta=destination-pc;
        std::memcpy(code+ftl_global_delta_offset,&delta,4);
        DWORD previous=0;assert(VirtualProtect(code,4096,PAGE_EXECUTE_READ,&previous));
        auto *end=fields[1];
        __asm__ __volatile__("pushl %%ebx\n\tmovl %%esi,%%ebx\n\tcall *%%edi\n\tpopl %%ebx"
                             : : "S"(end),"D"(code) : "eax","ecx","edx","cc","memory");
        assert(languages.size()==11 && languages.capacity()==11 && languages[10]=="ru-vnrevival");
        for(unsigned i=0;i<original.size();i++)assert(languages[i]==original[i]);
        std::printf("PASS x86 SSO append/PIC placement %d: size 11, originals preserved, native destructors follow\n",run+1);
    }
    for(void *p:blocks)assert(VirtualFree(p,0,MEM_RELEASE));
    return 0;
}
