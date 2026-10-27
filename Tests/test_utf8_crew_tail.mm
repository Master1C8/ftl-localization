#import <CoreText/CoreText.h>
#include "../native/FTLUTF8Tail.hpp"
#include "../native/FTLUTF8TailThunk.hpp"
#include <cassert>
#include <iostream>
#include <sys/mman.h>
#include <vector>

extern "C" void invokeCrewThunk(void*,std::string*,const char*,const char*);
extern "C" void crewThunkContinue();
__asm__(".text\n.globl _invokeCrewThunk\n_invokeCrewThunk:\n"
 "pushq %rbp\nmovq %rsp,%rbp\npushq %rbx\nsubq $8,%rsp\n"
 "movq %rdi,%r11\nmovq %rsi,%rbx\nmovq %rcx,%rsi\nmovq %rdx,%rcx\njmpq *%r11\n"
 ".globl _crewThunkContinue\n_crewThunkContinue:\naddq $8,%rsp\npopq %rbx\npopq %rbp\nretq\n");
bool enabled=true;
size_t calls=0;
std::string& eraseTarget(std::string& value,size_t position,size_t count) {
 assert(position+1==value.size()&&count==1);++calls;
 if(enabled){assert(FTLEraseFinalUTF8Grapheme(value));return value;}
 return value.erase(position,count);
}

double width(CTFontRef font,const std::string& value) {
 CFStringRef string=CFStringCreateWithBytes(nullptr,reinterpret_cast<const UInt8*>(value.data()),value.size(),kCFStringEncodingUTF8,false);
 assert(string);
 const void *keys[]={kCTFontAttributeName};const void *values[]={font};
 CFDictionaryRef attributes=CFDictionaryCreate(nullptr,keys,values,1,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
 CFAttributedStringRef attributed=CFAttributedStringCreate(nullptr,string,attributes);
 CTLineRef line=CTLineCreateWithAttributedString(attributed);
 double result=CTLineGetTypographicBounds(line,nullptr,nullptr,nullptr);
 CFRelease(line);CFRelease(attributed);CFRelease(attributes);CFRelease(string);return result;
}
int main() {
 @autoreleasepool {
  auto code=FTLMakeCrewEraseThunk(reinterpret_cast<uintptr_t>(&eraseTarget),reinterpret_cast<uintptr_t>(&crewThunkContinue));
  void *memory=mmap(nullptr,4096,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(memory!=MAP_FAILED);
  std::memcpy(memory,code.data(),code.size());assert(mprotect(memory,4096,PROT_READ|PROT_EXEC)==0);
  std::vector<std::pair<std::string,std::string>> cases={{"AB","A"},{u8"ÁB",u8"Á"},{u8"Á",""},{u8"Έλναμπναμπ",u8"Έλναμπναμ"},{u8"A👨‍👩‍👧‍👦","A"},{u8"אבּ",u8"א"},{u8"عَرَبِيّ",u8"عَرَبِ"},{u8"कि",""}};
  for(auto item:cases){std::string value=item.first;invokeCrewThunk(memory,&value,value.data(),value.data()+value.size());assert(value==item.second);}
  enabled=false;std::string ascii="ABCDE";invokeCrewThunk(memory,&ascii,ascii.data(),ascii.data()+ascii.size());assert(ascii=="ABCD");enabled=true;
  std::string bad=u8"Έλναμπναμπ";bad.erase(bad.size()-1,1);assert(FTLFinalGraphemeByteStart(bad)==std::string::npos);
  CTFontRef unit=CTFontCreateWithName(CFSTR("Helvetica"),1000,nullptr);
  CTFontRef font=CTFontCreateCopyWithAttributes(unit,8000/CTFontGetCapHeight(unit),nullptr,nullptr);CFRelease(unit);
  std::string value=u8"Έλναμπναμπ";double original=width(font,value);assert(original>50);
  const double limit=50-width(font,"..")+width(font,".");
  while(width(font,value)>limit){invokeCrewThunk(memory,&value,value.data(),value.data()+value.size());}
  value+='.';assert(FTLFinalGraphemeByteStart(value)!=std::string::npos&&width(font,value)<=50);
  std::cout<<"PASS: original byte erase reproduces invalid UTF-8; exact x86_64 native argument thunk preserves complete graphemes and ASCII behavior; Greek width "<<original<<" -> "<<width(font,value)<<" within50px. Calls="<<calls<<"\n";
  CFRelease(font);munmap(memory,4096);
 }
}
