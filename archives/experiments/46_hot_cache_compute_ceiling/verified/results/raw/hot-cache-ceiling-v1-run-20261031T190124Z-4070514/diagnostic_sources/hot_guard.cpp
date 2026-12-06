#include "candidate.h"
#include <sys/mman.h>
#include <unistd.h>
#include <vector>
#include <cstdio>
#include <cstring>
#include <cstdlib>
extern "C" int p5_hot_prepare(void*,const float*);
extern "C" int p5_hot_one(void*,float*,int);
extern "C" int p5_hot_run(void*,float*,int);
struct Guarded{
 void*map;size_t total,usable,page;float*data;
 Guarded(size_t n,bool end){page=sysconf(_SC_PAGESIZE);usable=((n*4+page-1)/page)*page;total=usable+2*page;map=mmap(nullptr,total,PROT_NONE,MAP_PRIVATE|MAP_ANON,-1,0);if(map==MAP_FAILED)abort();char*s=(char*)map+page;if(mprotect(s,usable,PROT_READ|PROT_WRITE))abort();data=(float*)(end?s+usable-n*4:s);}
 void protect(int p){if(mprotect((char*)map+page,usable,p))abort();}
 ~Guarded(){munmap(map,total);}
};
int main(){
 int checks=0;
 for(bool end:{false,true})for(bool bias:{false,true})for(int changed:{0,1}){
  Guarded x(256*400,end),w(256*256,end),b(256,end),y(256*400,end);
  for(int i=0;i<256*400;++i)x.data[i]=(i%17-8)*.0625f+(changed?.03125f:0);
  for(int i=0;i<256*256;++i)w.data[i]=(i%11-5)*.0625f;
  for(int i=0;i<256;++i)b.data[i]=i*.03125f;
  void*h=p5_create(256,400,256,w.data,bias?b.data:nullptr);if(!h)return 1;
  x.protect(PROT_READ);w.protect(PROT_NONE);b.protect(PROT_NONE);
  if(p5_run(h,x.data,y.data,1))return 2;
  std::vector<float>gold(y.data,y.data+256*400);
  if(p5_hot_prepare(h,x.data))return 3;x.protect(PROT_NONE);
  auto verify=[&](int group){
   for(int o=0;o<256;++o)for(int s=0;s<400;++s){
    float expected=o<6&&s<16?gold[(group*6+o)*400+s]:-1234.f;
    if(std::memcmp(y.data+o*400+s,&expected,4))return false;
   }return true;
  };
  for(int group=0;group<42;++group){
   for(int i=0;i<256*400;++i)y.data[i]=-1234.f;
   if(p5_hot_one(h,y.data,group)||!verify(group))return 4;++checks;
  }
  for(int mode=0;mode<3;++mode){
   for(int i=0;i<256*400;++i)y.data[i]=-1234.f;
   if(p5_hot_run(h,y.data,mode))return 5;
   if(mode<2){if(!verify(mode==0?0:41))return 6;}
   else for(int i=0;i<256*400;++i)if(y.data[i]!=-1234.f)return 7;
   ++checks;
  }
  if(p5_hot_run(h,y.data+1,0)!=-1||p5_hot_run(h,y.data,3)!=-1||p5_hot_one(h,y.data,42)!=-1)return 8;
  p5_destroy(h);
 }
 std::printf("PASS: %d hot-API checks, guarded/read-only/inaccessible original buffers, all42groups, bias/no-bias and changed inputs\n",checks);
}
