#pragma once
#include <array>
#include <cstdint>
#include <cstring>

// Preserve the verified native argument calculation, call a normal C++ erase
// replacement, then continue after the original call. No relative operand from
// the displaced call is copied into executable code at a different address.
inline std::array<uint8_t,40> FTLMakeCrewEraseThunk(uintptr_t replacement,uintptr_t continuation) {
    std::array<uint8_t,40> code={
        0x48,0xff,0xce,0x48,0x29,0xce,0xba,0x01,0,0,0,0x48,0x89,0xdf,
        0x48,0xb8,0,0,0,0,0,0,0,0,0xff,0xd0,
        0xff,0x25,0,0,0,0,0,0,0,0,0,0,0,0};
    std::memcpy(code.data()+16,&replacement,8);
    std::memcpy(code.data()+32,&continuation,8);
    return code;
}
