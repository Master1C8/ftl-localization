#pragma once
#import <Foundation/Foundation.h>
#include <string>

// Return the byte boundary before the final complete grapheme. The native
// crew-name shortening loop otherwise erases one byte from a UTF-8 suffix.
inline size_t FTLFinalGraphemeByteStart(const std::string& value) {
    if(value.empty())return std::string::npos;
    @autoreleasepool {
        CFStringRef decoded=CFStringCreateWithBytes(kCFAllocatorDefault,
            reinterpret_cast<const UInt8*>(value.data()),value.size(),kCFStringEncodingUTF8,false);
        if(!decoded)return std::string::npos;
        NSString *text=(__bridge NSString*)decoded;
        NSRange last=[text rangeOfComposedCharacterSequenceAtIndex:text.length-1];
        size_t boundary=[[text substringToIndex:last.location] lengthOfBytesUsingEncoding:NSUTF8StringEncoding];
        CFRelease(decoded);
        return boundary;
    }
}

inline bool FTLEraseFinalUTF8Grapheme(std::string& value) {
    size_t boundary=FTLFinalGraphemeByteStart(value);
    if(boundary==std::string::npos)return false;
    value.erase(boundary,value.size()-boundary);
    return true;
}
