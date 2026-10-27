#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

int main(int argc,char **argv) {
    assert(argc==3);
    std::string root=argv[1];bool isolated=std::string(argv[2])=="isolated";
    FILE *file=std::fopen((root+"/settings.ini").c_str(),"r");assert(file);
    char value[64]={};assert(std::fgets(value,sizeof(value),file));std::fclose(file);
    assert(std::string(value)==(isolated?"ISOLATED\n":"ORIGINAL\n"));
    struct stat status{};
    assert((::stat((root+"/continue.sav").c_str(),&status)==0)==!isolated);
    DIR *directory=::opendir(root.c_str());assert(directory);bool ownerOnly=false;
    while(auto item=::readdir(directory))if(std::string(item->d_name)=="owner-only.sav")ownerOnly=true;
    ::closedir(directory);assert(ownerOnly==!isolated);
    if(!isolated){std::puts("PASS: normal process reads the original profile unchanged.");return 0;}
    auto first=root+"/generated-one.sav",second=root+"/generated-two.sav";
    file=std::fopen(first.c_str(),"w");assert(file);std::fputs("QA ONLY\n",file);std::fclose(file);
    assert(::access(first.c_str(),F_OK)==0);
    assert(std::rename(first.c_str(),second.c_str())==0);
    assert(::access(first.c_str(),F_OK)!=0 && ::access(second.c_str(),F_OK)==0);
    assert(std::remove(second.c_str())==0);
    int fd=::open(first.c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);assert(fd>=0);
    assert(::write(fd,"QA OPEN\n",8)==8);::close(fd);assert(::unlink(first.c_str())==0);
    assert(::mkdir((root+"/qa-created-directory").c_str(),0700)==0);
    std::puts("PASS: real fopen/open/stat/access/opendir/rename/remove/unlink/mkdir route only the isolated profile.");
}
