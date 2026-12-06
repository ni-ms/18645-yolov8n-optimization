// ECE-only diagnostic counters. Does not change any kernel or baseline.
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <cstdint>
#include <cstring>
#include <cerrno>
#include <cstdlib>
struct Counters { int fd[5]; };
extern "C" void* profile_open(){
 auto*p=new Counters;for(int&i:p->fd)i=-1;
 const uint32_t types[]={PERF_TYPE_HARDWARE,PERF_TYPE_HARDWARE,PERF_TYPE_HW_CACHE,PERF_TYPE_HW_CACHE,PERF_TYPE_HW_CACHE};
 const uint64_t conf[]={PERF_COUNT_HW_CPU_CYCLES,PERF_COUNT_HW_INSTRUCTIONS,
   PERF_COUNT_HW_CACHE_L1D | (PERF_COUNT_HW_CACHE_OP_READ<<8) | (PERF_COUNT_HW_CACHE_RESULT_MISS<<16),
   PERF_COUNT_HW_CACHE_LL | (PERF_COUNT_HW_CACHE_OP_READ<<8) | (PERF_COUNT_HW_CACHE_RESULT_MISS<<16),
   PERF_COUNT_HW_CACHE_DTLB | (PERF_COUNT_HW_CACHE_OP_READ<<8) | (PERF_COUNT_HW_CACHE_RESULT_MISS<<16)};
 for(int i=0;i<5;++i){
  perf_event_attr a{};a.size=sizeof(a);a.type=types[i];a.config=conf[i];
  a.disabled=i==0;a.exclude_kernel=1;a.exclude_hv=1;
  a.read_format=PERF_FORMAT_GROUP|PERF_FORMAT_TOTAL_TIME_ENABLED|PERF_FORMAT_TOTAL_TIME_RUNNING;
  p->fd[i]=(int)syscall(__NR_perf_event_open,&a,0,-1,i?p->fd[0]:-1,0);
  if(p->fd[i]<0){for(int f:p->fd)if(f>=0)close(f);delete p;return nullptr;}
 }
 return p;
}
extern "C" int profile_begin(void*v){
 auto*p=(Counters*)v;
 return ioctl(p->fd[0],PERF_EVENT_IOC_RESET,PERF_IOC_FLAG_GROUP) || ioctl(p->fd[0],PERF_EVENT_IOC_ENABLE,PERF_IOC_FLAG_GROUP);
}
extern "C" int profile_end(void*v,uint64_t*out){
 auto*p=(Counters*)v;
 if(ioctl(p->fd[0],PERF_EVENT_IOC_DISABLE,PERF_IOC_FLAG_GROUP))return -1;
 uint64_t data[8];if(read(p->fd[0],data,sizeof(data))!=(ssize_t)sizeof(data)||data[0]!=5)return -1;
 for(int i=0;i<7;++i)out[i]=data[i+1];return 0;
}
extern "C" void profile_close(void*v){auto*p=(Counters*)v;for(int f:p->fd)close(f);delete p;}
