/* FTL-specific adapter behind the proven installer's child-process contract.
 * No downloads, save/config writes, model calls or translated text generation.
 */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <wincrypt.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <stdarg.h>
#include "payload-identity.h"

#define PATH_CAP 4096
#define MAX_MEMBERS 32
#define MAX_PATCHES 32
typedef unsigned char Byte;
typedef struct { uint32_t index, size; char path[160], file[100]; Byte before[32], after[32]; } Member;
typedef struct { uint32_t offset, size; const Byte *before, *after; } Patch;
typedef struct {
    uint32_t count, patches, archiveCount, sourceSize[2], targetSize[3];
    Byte source[2][32], target[3][32]; Member member[MAX_MEMBERS]; Patch patch[MAX_PATCHES];
    Byte *raw; size_t length;
} Package;
typedef struct {
    char magic[8]; Byte source[2][32], target[3][32], payload[32];
} Receipt;
typedef struct {
    char magic[8]; Byte source[2][32], target[2][32], payload[32];
} LegacyReceipt;
typedef struct {
    char magic[8]; Byte before[2][32], after[2][32]; LegacyReceipt next;
} LegacyJournal;
typedef struct {
    char magic[8]; Byte before[3][32], after[3][32]; Receipt next;
} Journal;
static WCHAR statusPath[PATH_CAP], gamePathOutput[PATH_CAP], errorText[2048];
static WCHAR gameRoot[PATH_CAP], packageRoot[PATH_CAP], backupRoot[PATH_CAP];
static WCHAR targetPath[3][PATH_CAP], originalPath[2][PATH_CAP], stagedPath[3][PATH_CAP], previousPath[3][PATH_CAP];
static WCHAR receiptPath[PATH_CAP], journalPath[PATH_CAP], receiptPrevious[PATH_CAP];
static const WCHAR *fileNames[3] = { L"ftl.dat", L"FTLGame.exe", L"FTLMultilingual.dll" };
static HANDLE lockHandle = INVALID_HANDLE_VALUE;
#ifdef FTL_FAULT_TESTING
static int faultAfter, crashAfter;
#endif

static BOOL fail(const WCHAR *format, ...) {
    va_list args; va_start(args,format);
    vswprintf(errorText,sizeof(errorText)/sizeof(*errorText),format,args); va_end(args);
    return FALSE;
}
static void pathJoin(WCHAR *out, const WCHAR *parent, const WCHAR *name) {
    swprintf(out,PATH_CAP,L"%ls\\%ls",parent,name);
}
static BOOL exists(const WCHAR *p) { return GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES; }
static BOOL regular(const WCHAR *p) {
    DWORD flags=GetFileAttributesW(p);
    return flags!=INVALID_FILE_ATTRIBUTES && !(flags&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT));
}
static BOOL plainDirectory(const WCHAR *p) {
    DWORD f=GetFileAttributesW(p); return f!=INVALID_FILE_ATTRIBUTES && (f&FILE_ATTRIBUTE_DIRECTORY) && !(f&FILE_ATTRIBUTE_REPARSE_POINT);
}
static BOOL equal(const Byte *a,const Byte *b) { return memcmp(a,b,32)==0; }
static BOOL hashBytes(const Byte *b,DWORD length,Byte out[32]) {
    HCRYPTPROV provider=0; HCRYPTHASH hash=0; DWORD size=32;
    BOOL ok=CryptAcquireContextW(&provider,NULL,NULL,PROV_RSA_AES,CRYPT_VERIFYCONTEXT)
        && CryptCreateHash(provider,CALG_SHA_256,0,0,&hash)
        && CryptHashData(hash,b,length,0) && CryptGetHashParam(hash,HP_HASHVAL,out,&size,0);
    if(hash) CryptDestroyHash(hash);
    if(provider) CryptReleaseContext(provider,0);
    return ok && size==32;
}
static BOOL fileHash(const WCHAR *p,Byte out[32]) {
    if(!regular(p)) return fail(L"Unsafe or missing file: %ls",p);
    HANDLE f=CreateFileW(p,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE) return fail(L"Could not read %ls (Windows error %lu).",p,GetLastError());
    HCRYPTPROV provider=0; HCRYPTHASH hash=0; Byte buffer[65536]; DWORD n=0,size=32;
    BOOL ok=CryptAcquireContextW(&provider,NULL,NULL,PROV_RSA_AES,CRYPT_VERIFYCONTEXT) && CryptCreateHash(provider,CALG_SHA_256,0,0,&hash);
    while(ok) {
        ok=ReadFile(f,buffer,sizeof(buffer),&n,NULL);
        if(!ok || !n) break;
        ok=CryptHashData(hash,buffer,n,0);
    }
    if(ok) ok=CryptGetHashParam(hash,HP_HASHVAL,out,&size,0);
    if(hash) CryptDestroyHash(hash);
    if(provider) CryptReleaseContext(provider,0);
    CloseHandle(f);
    return ok && size==32 ? TRUE : fail(L"SHA-256 verification failed: %ls",p);
}
static BOOL hasHash(const WCHAR *p,const Byte expected[32]) {
    Byte value[32]; return fileHash(p,value) && equal(value,expected);
}
static BOOL zeroHash(const Byte hash[32]) {static const Byte zero[32]={0};return equal(hash,zero);}
static BOOL fileState(const WCHAR *path,Byte hash[32],BOOL absentAllowed) {
    DWORD attributes=GetFileAttributesW(path);
    if(attributes==INVALID_FILE_ATTRIBUTES) {
        DWORD error=GetLastError();
        if(absentAllowed&&(error==ERROR_FILE_NOT_FOUND||error==ERROR_PATH_NOT_FOUND)){memset(hash,0,32);return TRUE;}
        return fail(L"Could not inspect FTL component (Windows error %lu): %ls",error,path);
    }
    return fileHash(path,hash);
}
static BOOL hasState(const WCHAR *path,const Byte expected[32],BOOL absentAllowed) {
    Byte actual[32];return fileState(path,actual,absentAllowed)&&equal(actual,expected);
}
static BOOL writableStage(const WCHAR *path) {
    if(!regular(path))return fail(L"Unsafe staged FTL component.");
    DWORD flags=GetFileAttributesW(path);
    if((flags&FILE_ATTRIBUTE_READONLY)&&!SetFileAttributesW(path,flags&~FILE_ATTRIBUTE_READONLY))return fail(L"Could not make our staging copy writable (Windows error %lu).",GetLastError());
    return TRUE;
}
static Byte *readFile(const WCHAR *p,size_t *length) {
    if(!regular(p)) { fail(L"Unsafe or missing file: %ls",p); return NULL; }
    FILE *f=_wfopen(p,L"rb"); if(!f) { fail(L"Could not read %ls",p); return NULL; }
    if(_fseeki64(f,0,SEEK_END)) { fclose(f); return NULL; }
    __int64 size=_ftelli64(f); rewind(f);
    if(size<0 || size>128*1024*1024) { fclose(f); fail(L"Invalid component size: %ls",p); return NULL; }
    Byte *b=malloc((size_t)size+1);
    if(!b || fread(b,1,(size_t)size,f)!=(size_t)size) { free(b); fclose(f); fail(L"Could not read component."); return NULL; }
    fclose(f); b[size]=0; *length=(size_t)size; return b;
}
static BOOL atomicWrite(const WCHAR *path,const void *data,DWORD length) {
    WCHAR temporary[PATH_CAP]; swprintf(temporary,PATH_CAP,L"%ls.%lu.tmp",path,GetCurrentProcessId());
    HANDLE f=CreateFileW(temporary,GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    if(f==INVALID_HANDLE_VALUE) return fail(L"Could not create staging file (Windows error %lu).",GetLastError());
    DWORD written=0; BOOL ok=WriteFile(f,data,length,&written,NULL) && written==length && FlushFileBuffers(f);
    CloseHandle(f);
    if(ok) ok=MoveFileExW(temporary,path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
    if(!ok) { DWORD code=GetLastError(); DeleteFileW(temporary); return fail(L"Could not replace metadata (Windows error %lu).",code); }
    return TRUE;
}
static void writeText(const WCHAR *p,const WCHAR *text) {
    if(!p[0]) return;
    int count=WideCharToMultiByte(CP_UTF8,0,text,-1,NULL,0,NULL,NULL); if(count<=0) return;
    char *bytes=malloc((size_t)count); if(!bytes) return;
    WideCharToMultiByte(CP_UTF8,0,text,-1,bytes,count,NULL,NULL);
    FILE *f=_wfopen(p,L"wb"); if(f) { fwrite(bytes,1,(size_t)count-1,f); fclose(f); } free(bytes);
}
static uint32_t u32(const Byte *b) { return (uint32_t)b[0]|(uint32_t)b[1]<<8|(uint32_t)b[2]<<16|(uint32_t)b[3]<<24; }
static uint32_t be32(const Byte *b) { return (uint32_t)b[3]|(uint32_t)b[2]<<8|(uint32_t)b[1]<<16|(uint32_t)b[0]<<24; }
static void putBE(Byte *p,uint32_t value) { for(int n=0;n<4;n++) p[n]=(Byte)(value>>(24-8*n)); }
static BOOL asciiPath(const char *s,BOOL member) {
    if(!s[0] || s[0]=='.' || strstr(s,"..")) return FALSE;
    for(;*s;s++) if(!((*s>='A'&&*s<='Z')||(*s>='a'&&*s<='z')||(*s>='0'&&*s<='9')||strchr("_-.",*s)||(member&&*s=='/'))) return FALSE;
    return TRUE;
}
static void payloadFile(WCHAR *out,const Member *m) {
    WCHAR name[100]; MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,m->file,-1,name,100); pathJoin(out,packageRoot,name);
}
static BOOL fontMember(const char *path) {
    static const char *allowed[]={"fonts/HL1.font","fonts/HL2.font","fonts/JustinFont10.font","fonts/JustinFont11Bold.font",
        "fonts/JustinFont12Bold.font","fonts/JustinFont8.font","fonts/c&c.font","fonts/c&cnew.font","fonts/num_font.font"};
    for(size_t i=0;i<sizeof(allowed)/sizeof(*allowed);i++)if(!strcmp(path,allowed[i]))return TRUE;
    return FALSE;
}
static BOOL loadPackage(Package *p) {
    WCHAR path[PATH_CAP]; pathJoin(path,packageRoot,L"manifest.bin");
    p->raw=readFile(path,&p->length); if(!p->raw) return FALSE;
    Byte digest[32];
    if(p->length>1024*1024 || !hashBytes(p->raw,(DWORD)p->length,digest) || !equal(digest,expected_manifest_sha)) return fail(L"Bundled manifest checksum failed. Extract the entire original installer archive.");
    const Byte *b=p->raw; size_t at=208;
    if(p->length<at || memcmp(b,"FTLVNW3\0",8) || u32(b+8)!=3) return fail(L"Unsupported FTL payload manifest.");
    p->count=u32(b+12);p->patches=u32(b+16);p->archiveCount=u32(b+20);
    for(int i=0;i<2;i++) { p->sourceSize[i]=u32(b+24+4*i);p->targetSize[i]=u32(b+32+4*i);memcpy(p->source[i],b+40+32*i,32);memcpy(p->target[i],b+104+32*i,32); }
    p->targetSize[2]=u32(b+168);memcpy(p->target[2],b+172,32);
    uint32_t runtimeNameLength=u32(b+204);const char runtimeName[]="FTLMultilingual.dll";
    if(runtimeNameLength!=sizeof(runtimeName)-1||at+runtimeNameLength>p->length||memcmp(b+at,runtimeName,runtimeNameLength)||!p->targetSize[2]||p->targetSize[2]>128*1024*1024||zeroHash(p->target[2]))return fail(L"Invalid multilingual runtime metadata.");
    at+=runtimeNameLength;
    pathJoin(path,packageRoot,L"FTLMultilingual.dll");
    WIN32_FILE_ATTRIBUTE_DATA runtimeData;
    if(!hasHash(path,p->target[2])||!GetFileAttributesExW(path,GetFileExInfoStandard,&runtimeData)||runtimeData.nFileSizeHigh||runtimeData.nFileSizeLow!=p->targetSize[2])return fail(L"Multilingual runtime checksum or size failed.");
    if(!p->count || p->count>MAX_MEMBERS || !p->patches || p->patches>MAX_PATCHES) return fail(L"Invalid FTL payload counts.");
    for(uint32_t i=0;i<p->count;i++) {
        if(at+80>p->length) return fail(L"Truncated member manifest.");
        Member *m=&p->member[i];m->index=u32(b+at);m->size=u32(b+at+4);uint32_t nameLength=u32(b+at+8),fileLength=u32(b+at+12);
        if(!nameLength || nameLength>=sizeof(m->path)||!fileLength||fileLength>=sizeof(m->file)||at+80+nameLength+fileLength>p->length||m->index>=p->archiveCount||!m->size) return fail(L"Unsafe FTL member metadata.");
        memcpy(m->before,b+at+16,32);memcpy(m->after,b+at+48,32);at+=80;
        memcpy(m->path,b+at,nameLength);at+=nameLength;memcpy(m->file,b+at,fileLength);at+=fileLength;
        BOOL font=fontMember(m->path);
        if((!font&&!asciiPath(m->path,TRUE))||!asciiPath(m->file,FALSE)||(!font&&strncmp(m->path,"data/",5))||strstr(m->path,"data/text-")) return fail(L"Unsafe FTL payload path or official overlay replacement.");
        for(uint32_t j=0;j<i;j++)if(p->member[j].index==m->index||!strcmp(p->member[j].file,m->file))return fail(L"Duplicate FTL payload member.");
        payloadFile(path,m);
        if(!hasHash(path,m->after)) return fail(L"Translation payload checksum failed: %hs",m->file);
        WIN32_FILE_ATTRIBUTE_DATA data;
        if(!GetFileAttributesExW(path,GetFileExInfoStandard,&data)||data.nFileSizeHigh||data.nFileSizeLow!=m->size) return fail(L"Translation payload size mismatch.");
    }
    for(uint32_t i=0;i<p->patches;i++) {
        if(at+8>p->length) return fail(L"Truncated native patch.");
        Patch *r=&p->patch[i];r->offset=u32(b+at);r->size=u32(b+at+4);at+=8;
        if(!r->size||at+2*(uint64_t)r->size>p->length||(uint64_t)r->offset+r->size>p->sourceSize[1]) return fail(L"Native patch bounds are invalid.");
        r->before=b+at;r->after=b+at+r->size;at+=2*r->size;
    }
    return at==p->length ? TRUE : fail(L"Unexpected manifest trailing bytes.");
}
static BOOL resolveGame(const WCHAR *candidate,WCHAR *out) {
    WCHAR full[PATH_CAP],check[PATH_CAP]; if(!candidate[0] || !GetFullPathNameW(candidate,PATH_CAP,full,NULL) || !plainDirectory(full)) return FALSE;
    pathJoin(check,full,L"FTLGame.exe");if(!regular(check)) return FALSE;
    pathJoin(check,full,L"ftl.dat");if(!regular(check)) return FALSE;
    wcscpy(out,full); return TRUE;
}
static BOOL libraryGame(const WCHAR *library) {
    WCHAR candidate[PATH_CAP];pathJoin(candidate,library,L"steamapps\\common\\FTL Faster Than Light");return resolveGame(candidate,gameRoot);
}
static BOOL steamRoot(const WCHAR *root) {
    if(libraryGame(root)) return TRUE;
    WCHAR path[PATH_CAP];pathJoin(path,root,L"steamapps\\libraryfolders.vdf");size_t size=0;Byte *data=readFile(path,&size);
    if(!data) {errorText[0]=0;return FALSE;}
    char *cursor=(char *)data;
    while((cursor=strstr(cursor,"\"path\""))) {
        cursor+=6;while(*cursor==' '||*cursor=='\t') cursor++;
        if(*cursor!='\"') continue;
        cursor++;char utf8[PATH_CAP];size_t n=0;
        while(*cursor && *cursor!='\"' && n<sizeof(utf8)-1) { if(*cursor=='\\'&&cursor[1]=='\\')cursor++;utf8[n++]=*cursor++; }
        utf8[n]=0;WCHAR library[PATH_CAP];
        if(MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,utf8,-1,library,PATH_CAP) && libraryGame(library)) { free(data);return TRUE; }
    }
    free(data);return FALSE;
}
static BOOL findGame(const WCHAR *requested) {
    if(requested[0]) return resolveGame(requested,gameRoot) ? TRUE : fail(L"The selected folder does not contain FTLGame.exe and ftl.dat.");
    const WCHAR *keys[]={L"Software\\Valve\\Steam",L"SOFTWARE\\WOW6432Node\\Valve\\Steam",L"SOFTWARE\\Valve\\Steam"};
    for(int i=0;i<3;i++) {
        HKEY key; if(RegOpenKeyExW(i?HKEY_LOCAL_MACHINE:HKEY_CURRENT_USER,keys[i],0,KEY_READ,&key)!=ERROR_SUCCESS)continue;
        for(int j=0;j<2;j++) {
            WCHAR value[PATH_CAP];DWORD type=0,size=sizeof(value);
            if(RegQueryValueExW(key,j?L"InstallPath":L"SteamPath",NULL,&type,(Byte*)value,&size)==ERROR_SUCCESS && (type==REG_SZ||type==REG_EXPAND_SZ) && size<sizeof(value)) {
                value[size/sizeof(WCHAR)]=0;
                if(steamRoot(value)){RegCloseKey(key);return TRUE;}
            }
        }
        RegCloseKey(key);
    }
    for(int i=0;i<2;i++) {WCHAR base[PATH_CAP],path[PATH_CAP];if(GetEnvironmentVariableW(i?L"ProgramFiles":L"ProgramFiles(x86)",base,PATH_CAP)) {pathJoin(path,base,L"Steam");if(steamRoot(path))return TRUE;}}
    return fail(L"FTL was not found. Choose the game folder.");
}
static BOOL refuseRunning(void) {
    HANDLE snapshot=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);if(snapshot==INVALID_HANDLE_VALUE)return fail(L"Could not check whether FTL is closed.");
    PROCESSENTRY32W entry={0};entry.dwSize=sizeof(entry);BOOL ok=TRUE;
    for(BOOL more=Process32FirstW(snapshot,&entry);more;more=Process32NextW(snapshot,&entry)) {
        if(_wcsicmp(entry.szExeFile,L"FTLGame.exe"))continue;
        HANDLE proc=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,entry.th32ProcessID);WCHAR path[PATH_CAP];DWORD length=PATH_CAP;
        if(!proc || !QueryFullProcessImageNameW(proc,0,path,&length) || !_wcsicmp(path,targetPath[1]))ok=FALSE;
        if(proc)CloseHandle(proc);
    }
    CloseHandle(snapshot);return ok?TRUE:fail(L"Close FTL before installing the translation.");
}
static BOOL supportedWindows(void) {
    typedef LONG (WINAPI *Version)(OSVERSIONINFOW*);
    FARPROC address=GetProcAddress(GetModuleHandleW(L"ntdll.dll"),"RtlGetVersion");
    Version version=NULL;
    _Static_assert(sizeof(version)==sizeof(address),"Windows function pointer size");
    memcpy(&version,&address,sizeof(version));
    OSVERSIONINFOW info={0};info.dwOSVersionInfoSize=sizeof(info);
    if(!version||version(&info)<0)return fail(L"Could not verify the Windows version; game files are preserved.");
    if(info.dwMajorVersion<10||(info.dwMajorVersion==10&&info.dwBuildNumber<18362))return fail(L"This language pack requires Windows10 version1903 or later, or Windows11.");
    return TRUE;
}
static BOOL decodeReceipt(const Byte *bytes,size_t length,Receipt *receipt) {
    memset(receipt,0,sizeof(*receipt));
    if(length==sizeof(*receipt)&&!memcmp(bytes,"FTLRNW3\0",8)) {
        memcpy(receipt,bytes,length);return TRUE;
    }
    if(length==sizeof(LegacyReceipt)&&!memcmp(bytes,"FTLRNW2\0",8)) {
        const LegacyReceipt *old=(const LegacyReceipt*)bytes;
        memcpy(receipt->magic,"FTLRNW3\0",8);memcpy(receipt->source,old->source,sizeof(old->source));
        memcpy(receipt->target,old->target,sizeof(old->target));memcpy(receipt->payload,old->payload,32);return TRUE;
    }
    return fail(L"Invalid owned FTL receipt; preserve it for inspection.");
}
static BOOL readReceipt(const WCHAR *path,Receipt *receipt,Byte *raw,size_t *rawLength) {
    size_t length=0;Byte *bytes=readFile(path,&length);if(!bytes)return FALSE;
    BOOL ok=decodeReceipt(bytes,length,receipt);
    if(ok&&raw){memcpy(raw,bytes,length);*rawLength=length;}free(bytes);return ok;
}
static BOOL readJournal(Journal *journal) {
    size_t length=0;Byte *bytes=readFile(journalPath,&length);if(!bytes)return FALSE;
    memset(journal,0,sizeof(*journal));BOOL ok=FALSE;
    if(length==sizeof(*journal)&&!memcmp(bytes,"FTLJNW3\0",8)){memcpy(journal,bytes,length);ok=TRUE;}
    else if(length==sizeof(LegacyJournal)&&!memcmp(bytes,"FTLJNW2\0",8)) {
        const LegacyJournal *old=(const LegacyJournal*)bytes;
        memcpy(journal->magic,"FTLJNW3\0",8);memcpy(journal->before,old->before,sizeof(old->before));memcpy(journal->after,old->after,sizeof(old->after));
        ok=decodeReceipt((const Byte*)&old->next,sizeof(old->next),&journal->next);
    }
    free(bytes);return ok?TRUE:fail(L"Invalid owned FTL recovery journal.");
}
static BOOL recover(const Package *p) {
    if(!exists(journalPath))return TRUE;
    Journal journal={0};if(!readJournal(&journal))return FALSE;
    if(memcmp(journal.next.magic,"FTLRNW3\0",8) || memcmp(journal.next.source,p->source,sizeof(p->source))
       || memcmp(journal.after,journal.next.target,sizeof(journal.after)))return fail(L"Invalid prepared receipt or original-version binding.");
    Byte oldBytes[sizeof(Receipt)];size_t oldLength=0;Receipt old={0};BOOL hadReceipt=exists(receiptPrevious);
    if(hadReceipt&&(!readReceipt(receiptPrevious,&old,oldBytes,&oldLength)||memcmp(old.source,p->source,sizeof(p->source))))return fail(L"Invalid previous receipt; recovery withheld.");
    if(exists(receiptPath)) {
        Receipt current;if(!readReceipt(receiptPath,&current,NULL,NULL))return FALSE;
        if(memcmp(&current,&journal.next,sizeof(current))&&(!hadReceipt||memcmp(&current,&old,sizeof(current))))return fail(L"Unexpected receipt during recovery; retained for inspection.");
    }
    // Validate all three components and prior metadata before any rollback.
    BOOL changed[3]={0};
    for(int i=0;i<3;i++) {
        Byte current[32];if(!fileState(targetPath[i],current,i==2))return FALSE;
        if(equal(current,journal.before[i]))continue;
        if(!equal(current,journal.after[i]) || (!(i==2&&zeroHash(journal.before[i]))&&!hasHash(previousPath[i],journal.before[i])))return fail(L"FTL changed externally during an interrupted installation. Backups retained; automatic recovery withheld.");
        changed[i]=TRUE;
    }
    const int rollbackOrder[]={1,0,2};
    for(int n=0;n<3;n++){int i=rollbackOrder[n];if(!changed[i])continue;
        BOOL ok=i==2&&zeroHash(journal.before[i])?DeleteFileW(targetPath[i]):MoveFileExW(previousPath[i],targetPath[i],MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
        if(!ok)return fail(L"Could not restore the previous FTL component; recovery journal retained.");
    }
    if(hadReceipt) {
        if(!atomicWrite(receiptPath,oldBytes,(DWORD)oldLength))return FALSE;
    } else if(exists(receiptPath)) {
        if(!DeleteFileW(receiptPath))return fail(L"Could not restore the prior receipt state.");
    }
    // Only after verified rollback and metadata restoration is the journal retired.
    if(!DeleteFileW(journalPath))return fail(L"Could not retire the recovered journal.");
    for(int i=0;i<3;i++){if(exists(previousPath[i]))DeleteFileW(previousPath[i]);if(exists(stagedPath[i]))DeleteFileW(stagedPath[i]);}
    if(exists(receiptPrevious))DeleteFileW(receiptPrevious);
    return TRUE;
}
static BOOL stageArchive(const Package *p) {
    if(!CopyFileW(originalPath[0],stagedPath[0],TRUE))return fail(L"Could not stage FTL resources (Windows error %lu).",GetLastError());
    if(!writableStage(stagedPath[0]))return FALSE;
    FILE *f=_wfopen(stagedPath[0],L"r+b");if(!f)return fail(L"Could not open staged FTL resources.");
    Byte head[16];BOOL ok=fread(head,1,16,f)==16 && !memcmp(head,"PKG\n\0\x10\0\x14",8) && be32(head+8)==p->archiveCount;
    uint32_t namesLength=ok?be32(head+12):0;size_t tableSize=ok?(size_t)p->archiveCount*20:0;
    Byte *table=ok?malloc(tableSize):NULL;char *names=ok?malloc((size_t)namesLength+1):NULL;
    if(!table||!names)ok=FALSE;
    if(ok)ok=fread(table,1,tableSize,f)==tableSize && fread(names,1,namesLength,f)==namesLength;
    if(ok)names[namesLength]=0;
    for(uint32_t i=0;ok && i<p->count;i++) {
        const Member *m=&p->member[i];Byte *record=table+20*m->index;uint32_t flags=be32(record+4),namePos=flags&0xffffff;
        if(flags>>24 || namePos>=namesLength || !memchr(names+namePos,0,namesLength-namePos) || strcmp(names+namePos,m->path)) {ok=FALSE;break;}
        WCHAR payload[PATH_CAP];payloadFile(payload,m);size_t length=0;Byte *bytes=readFile(payload,&length);
        if(!bytes||length!=m->size){free(bytes);ok=FALSE;break;}
        if(_fseeki64(f,0,SEEK_END)){free(bytes);ok=FALSE;break;}
        __int64 end=_ftelli64(f);while(end%4){if(fputc(0,f)==EOF){ok=FALSE;break;}end++;}
        if(end<0||(uint64_t)end+m->size>UINT32_MAX||fwrite(bytes,1,length,f)!=length)ok=FALSE;
        free(bytes);putBE(record+8,(uint32_t)end);putBE(record+12,m->size);putBE(record+16,m->size);
    }
    if(ok)ok=!_fseeki64(f,16,SEEK_SET) && fwrite(table,1,tableSize,f)==tableSize && fflush(f)==0;
    free(table);free(names);if(fclose(f))ok=FALSE;
    if(ok) {
        HANDLE flush=CreateFileW(stagedPath[0],GENERIC_WRITE,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
        ok=flush!=INVALID_HANDLE_VALUE && FlushFileBuffers(flush);
        if(flush!=INVALID_HANDLE_VALUE)CloseHandle(flush);
    }
    return ok&&hasHash(stagedPath[0],p->target[0]) ? TRUE:fail(L"Staged FTL archive checksum failed; original files are preserved.");
}
static BOOL stageExecutable(const Package *p) {
    size_t size=0;Byte *bytes=readFile(originalPath[1],&size);if(!bytes)return FALSE;
    BOOL ok=size==p->sourceSize[1];
    for(uint32_t i=0;ok&&i<p->patches;i++) {const Patch *r=&p->patch[i];if(memcmp(bytes+r->offset,r->before,r->size)){ok=FALSE;break;}memcpy(bytes+r->offset,r->after,r->size);}
    Byte hash[32];if(ok)ok=hashBytes(bytes,(DWORD)size,hash)&&equal(hash,p->target[1]);
    if(ok)ok=atomicWrite(stagedPath[1],bytes,(DWORD)size);
    free(bytes);
    return ok&&hasHash(stagedPath[1],p->target[1]) ? TRUE:fail(L"Staged FTL executable checksum failed; original files are preserved.");
}
static BOOL stageRuntime(const Package *p) {
    WCHAR source[PATH_CAP];pathJoin(source,packageRoot,L"FTLMultilingual.dll");
    if(!CopyFileW(source,stagedPath[2],TRUE))return fail(L"Could not stage multilingual runtime.");
    if(!writableStage(stagedPath[2]))return FALSE;
    HANDLE file=CreateFileW(stagedPath[2],GENERIC_WRITE,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    BOOL ok=file!=INVALID_HANDLE_VALUE&&FlushFileBuffers(file);if(file!=INVALID_HANDLE_VALUE)CloseHandle(file);
    if(!ok)return fail(L"Could not flush our staged multilingual runtime (Windows error %lu).",GetLastError());
    if(!hasHash(stagedPath[2],p->target[2]))return fail(L"Staged multilingual runtime checksum failed.");
    return TRUE;
}
static BOOL install(Package *p) {
    for(int i=0;i<3;i++)pathJoin(targetPath[i],gameRoot,fileNames[i]);
    if(!refuseRunning())return FALSE;
    pathJoin(backupRoot,gameRoot,L".vnrevival-ftl-ru");BOOL fresh=!exists(backupRoot);
    if(!fresh&&!plainDirectory(backupRoot))return fail(L"Unsafe FTL backup directory.");
    for(int i=0;i<2;i++) {
        pathJoin(originalPath[i],backupRoot,i?L"original-FTLGame.exe":L"original-ftl.dat");
    }
    for(int i=0;i<3;i++) {
        WCHAR name[100];swprintf(name,100,L"new-%ls",fileNames[i]);pathJoin(stagedPath[i],backupRoot,name);
        swprintf(name,100,L"previous-%ls",fileNames[i]);pathJoin(previousPath[i],backupRoot,name);
    }
    pathJoin(receiptPath,backupRoot,L"receipt.bin");pathJoin(journalPath,backupRoot,L"journal.bin");pathJoin(receiptPrevious,backupRoot,L"previous-receipt.bin");
    WCHAR markerPath[PATH_CAP];pathJoin(markerPath,backupRoot,L"owner.txt");
    const char marker[]="VNRevival.FTL.Russian.Windows/2\n";
    if(fresh) {
        for(int i=0;i<2;i++)if(!hasHash(targetPath[i],p->source[i]))return fail(L"Unsupported or modified FTL %ls. Other mods will not be overwritten.",fileNames[i]);
        Byte runtime[32];if(!fileState(targetPath[2],runtime,TRUE)||!zeroHash(runtime))return fail(L"An unowned multilingual runtime exists; it will not be overwritten.");
        if(!CreateDirectoryW(backupRoot,NULL))return fail(L"Could not create the original FTL backup folder.");
        if(!atomicWrite(markerPath,marker,sizeof(marker)-1))return FALSE;
    } else {
        size_t length=0;Byte *bytes=readFile(markerPath,&length);BOOL own=bytes&&length==sizeof(marker)-1&&!memcmp(bytes,marker,length);free(bytes);
        if(!own)return fail(L"The existing FTL backup folder is not owned by this installer.");
    }
    WCHAR lockPath[PATH_CAP];pathJoin(lockPath,backupRoot,L"install.lock");
    if(exists(lockPath)&&!regular(lockPath))return fail(L"Unsafe FTL lock file.");
    lockHandle=CreateFileW(lockPath,GENERIC_READ|GENERIC_WRITE,0,NULL,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL|FILE_FLAG_DELETE_ON_CLOSE,NULL);
    if(lockHandle==INVALID_HANDLE_VALUE)return fail(L"Another FTL installation is running.");
    if(!recover(p))return FALSE;
    Receipt prior={0};Byte priorBytes[sizeof(Receipt)];size_t priorLength=0;BOOL hasReceipt=exists(receiptPath);
    if(hasReceipt && !readReceipt(receiptPath,&prior,priorBytes,&priorLength))return FALSE;
    Byte before[3][32];
    for(int i=0;i<2;i++) {
        if(!fileHash(targetPath[i],before[i]))return FALSE;
        if(hasReceipt&&!equal(prior.source[i],p->source[i]))return fail(L"The recorded FTL original version differs from this installer.");
        if(!equal(before[i],p->source[i])&&!(hasReceipt&&equal(before[i],prior.target[i])))return fail(L"FTL %ls differs from the supported original or our recorded installation. Other mods will not be overwritten.",fileNames[i]);
        if(exists(originalPath[i])) {if(!hasHash(originalPath[i],p->source[i]))return fail(L"Original FTL backup checksum failed.");}
        else if(!equal(before[i],p->source[i])||!CopyFileW(targetPath[i],originalPath[i],TRUE)||!hasHash(originalPath[i],p->source[i]))return fail(L"Original FTL backup is missing or could not be verified.");
    }
    if(!fileState(targetPath[2],before[2],TRUE))return FALSE;
    if(!equal(before[2],prior.target[2])||(!hasReceipt&&!zeroHash(before[2])))return fail(L"The multilingual runtime differs from our receipt or is unowned; nothing will be overwritten.");
    if(hasReceipt&&equal(before[0],p->target[0])&&equal(before[1],p->target[1])&&equal(before[2],p->target[2])&&equal(prior.payload,expected_manifest_sha))return TRUE;
    for(int i=0;i<3;i++)if(exists(stagedPath[i])||exists(previousPath[i]))return fail(L"Unexpected staging files without a journal; retained for inspection.");
    if(exists(receiptPrevious))return fail(L"Unexpected previous receipt without a journal; retained for inspection.");
    writeText(statusPath,L"Preparing32 FTL language choices…");
    if(!stageRuntime(p)||!stageArchive(p)||!stageExecutable(p)) {for(int i=0;i<3;i++)DeleteFileW(stagedPath[i]);return FALSE;}
    Journal journal={0};memcpy(journal.magic,"FTLJNW3\0",8);memcpy(journal.before,before,sizeof(before));memcpy(journal.after,p->target,sizeof(p->target));
    memcpy(journal.next.magic,"FTLRNW3\0",8);memcpy(journal.next.source,p->source,sizeof(p->source));memcpy(journal.next.target,p->target,sizeof(p->target));memcpy(journal.next.payload,expected_manifest_sha,32);
    if(hasReceipt&&!atomicWrite(receiptPrevious,priorBytes,(DWORD)priorLength))return FALSE;
    if(!atomicWrite(journalPath,&journal,sizeof(journal)))return FALSE;
    if(!refuseRunning())return FALSE;
    for(int i=0;i<3;i++)if(!hasState(targetPath[i],before[i],i==2))return fail(L"FTL changed during staging; prepared journal retained.");
    BOOL ok=TRUE;
    const int commitOrder[]={2,0,1};
    for(int n=0;n<3&&ok;n++) {int i=commitOrder[n];
        if(!equal(before[i],p->target[i])) {
            ok=i==2&&zeroHash(before[i])?MoveFileExW(stagedPath[i],targetPath[i],MOVEFILE_WRITE_THROUGH):ReplaceFileW(targetPath[i],stagedPath[i],previousPath[i],0,NULL,NULL);
            if(!ok)fail(L"Could not replace FTL %ls (Windows error %lu).",fileNames[i],GetLastError());
        }
#ifdef FTL_FAULT_TESTING
        if(ok&&crashAfter==n+1)TerminateProcess(GetCurrentProcess(),71);
        if(ok&&faultAfter==n+1) {ok=FALSE;fail(L"Injected test failure after replacement %d.",n+1);}
#endif
    }
    for(int i=0;i<3&&ok;i++)if(!hasHash(targetPath[i],p->target[i]))ok=fail(L"Installed FTL checksum failed.");
    if(ok)ok=atomicWrite(receiptPath,&journal.next,sizeof(journal.next));
#ifdef FTL_FAULT_TESTING
    if(ok&&crashAfter==4)TerminateProcess(GetCurrentProcess(),71);
    if(ok&&faultAfter==4)ok=fail(L"Injected failure after durable receipt commit.");
#endif
    if(!ok) {WCHAR cause[2048];wcscpy(cause,errorText);if(!recover(p))return FALSE;wcscpy(errorText,cause);return FALSE;}
    // The durable installed receipt is committed before deleting the journal.
    if(!DeleteFileW(journalPath))return fail(L"Installed bytes verified, but the journal could not be finalized. Retry safely.");
    for(int i=0;i<3;i++){if(exists(previousPath[i]))DeleteFileW(previousPath[i]);if(exists(stagedPath[i]))DeleteFileW(stagedPath[i]);}
    if(exists(receiptPrevious))DeleteFileW(receiptPrevious);
    return TRUE;
}
int wmain(int argc,WCHAR **argv) {
    WCHAR base[PATH_CAP]=L"",requested[PATH_CAP]=L"";
    for(int i=1;i<argc;i++) {
        if(i+1>=argc){fail(L"Missing installer argument.");break;}
        const WCHAR *key=argv[i++],*value=argv[i];
        if(!wcscmp(key,L"--base"))wcsncpy(base,value,PATH_CAP-1);
        else if(!wcscmp(key,L"--status"))wcsncpy(statusPath,value,PATH_CAP-1);
        else if(!wcscmp(key,L"--game-path-file"))wcsncpy(gamePathOutput,value,PATH_CAP-1);
        else if(!wcscmp(key,L"--game"))wcsncpy(requested,value,PATH_CAP-1);
#ifdef FTL_FAULT_TESTING
        else if(!wcscmp(key,L"--test-fail-after"))faultAfter=_wtoi(value);
        else if(!wcscmp(key,L"--test-crash-after"))crashAfter=_wtoi(value);
#endif
        else {fail(L"Unknown installer argument.");break;}
    }
    BOOL ok=FALSE;Package p={0};
    if(!errorText[0] && base[0]) {
        WCHAR resources[PATH_CAP];pathJoin(resources,base,L"Resources");pathJoin(packageRoot,resources,L"ModPayload");
        if(supportedWindows()&&loadPackage(&p)&&findGame(requested))ok=install(&p);
    } else if(!errorText[0])fail(L"Installer resources were not specified.");
    if(ok){writeText(gamePathOutput,gameRoot);writeText(statusPath,L"FTL language pack installed");}
    else {if(!errorText[0])fail(L"Installation did not finish. The original game is preserved. Retry safely.");writeText(statusPath,errorText);fwprintf(stderr,L"%ls\n",errorText);}
    if(lockHandle!=INVALID_HANDLE_VALUE)CloseHandle(lockHandle);
    free(p.raw);return ok?0:1;
}
