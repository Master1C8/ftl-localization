// QA-only I/O isolation for callers that bypass FTL's public path accessor.
// With no explicit source AND destination environment, every operation uses
// its original path. The real profile's independent ACL guard remains active.
#include "FTLProfileRouting.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <dirent.h>
#include <limits.h>

namespace {
const char *route(const char *path,char (&storage)[PATH_MAX]) {
    if(!path)return path;
    const char *original=std::getenv("FTL_QA_REAL_PROFILE");
    const char *isolated=std::getenv("FTL_QA_PROFILE");
    if(!original||!isolated)return path;
    if(original[0]!='/'||isolated[0]!='/')std::abort();
    const char *selected=FTLRouteProfilePathBuffer(path,original,isolated,storage,sizeof(storage));
    if(!selected)std::abort();
    if(selected==path)return path;
    std::fprintf(stderr,"FTL_QA_IO %s -> %s\n",path,selected);
    return selected;
}
FILE *qa_fopen(const char *path,const char *mode) {
    char mapped[PATH_MAX];return std::fopen(route(path,mapped),mode);
}
extern "C" FILE *original_fopen_ext(const char*,const char*) __asm("_fopen$DARWIN_EXTSN");
FILE *qa_fopen_ext(const char *path,const char *mode) {
    char mapped[PATH_MAX];return original_fopen_ext(route(path,mapped),mode);
}
int qa_open(const char *path,int flags,...) {
    char mapped[PATH_MAX];const char *selected=route(path,mapped);
    if(flags&O_CREAT){va_list arguments;va_start(arguments,flags);int mode=va_arg(arguments,int);va_end(arguments);return ::open(selected,flags,mode);}
    return ::open(selected,flags);
}
int qa_stat(const char *path,struct stat *value) {char mapped[PATH_MAX];return ::stat(route(path,mapped),value);}
int qa_access(const char *path,int mode) {char mapped[PATH_MAX];return ::access(route(path,mapped),mode);}
int qa_unlink(const char *path) {char mapped[PATH_MAX];return ::unlink(route(path,mapped));}
int qa_remove(const char *path) {char mapped[PATH_MAX];return std::remove(route(path,mapped));}
int qa_mkdir(const char *path,mode_t mode) {char mapped[PATH_MAX];return ::mkdir(route(path,mapped),mode);}
int qa_rename(const char *from,const char *to) {char a[PATH_MAX],b[PATH_MAX];const char *selectedFrom=route(from,a);const char *selectedTo=route(to,b);return std::rename(selectedFrom,selectedTo);}
DIR *qa_opendir(const char *path) {char mapped[PATH_MAX];return ::opendir(route(path,mapped));}
}

#define FTL_INTERPOSE(replacement,original) \
    __attribute__((used)) static const struct {const void *newFunction;const void *oldFunction;} interpose_##replacement \
    __attribute__((section("__DATA,__interpose"))) = {reinterpret_cast<const void*>(replacement),reinterpret_cast<const void*>(original)};
FTL_INTERPOSE(qa_fopen,fopen)
FTL_INTERPOSE(qa_fopen_ext,original_fopen_ext)
FTL_INTERPOSE(qa_open,open)
FTL_INTERPOSE(qa_stat,stat)
FTL_INTERPOSE(qa_access,access)
FTL_INTERPOSE(qa_unlink,unlink)
FTL_INTERPOSE(qa_remove,remove)
FTL_INTERPOSE(qa_mkdir,mkdir)
FTL_INTERPOSE(qa_rename,rename)
FTL_INTERPOSE(qa_opendir,opendir)
