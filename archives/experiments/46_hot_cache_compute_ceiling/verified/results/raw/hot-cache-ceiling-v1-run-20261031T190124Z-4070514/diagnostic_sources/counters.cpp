// ECE-only runtime counter helper; does not modify target code.
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <cstdint>
#include <cstdlib>
struct Group{int fd[3];};
extern "C" void* group_open(uint64_t raw){
 auto*g=new Group;for(auto&f:g->fd)f=-1;
 for(int i=0;i<3;++i){perf_event_attr a{};a.size=sizeof(a);a.type=i==2?PERF_TYPE_RAW:PERF_TYPE_HARDWARE;a.config=i==2?raw:i==0?PERF_COUNT_HW_CPU_CYCLES:PERF_COUNT_HW_INSTRUCTIONS;a.exclude_kernel=1;a.exclude_hv=1;a.disabled=i==0;a.read_format=PERF_FORMAT_GROUP|PERF_FORMAT_TOTAL_TIME_ENABLED|PERF_FORMAT_TOTAL_TIME_RUNNING;
  g->fd[i]=syscall(__NR_perf_event_open,&a,0,-1,i?g->fd[0]:-1,0);
  if(g->fd[i]<0){for(int f:g->fd)if(f>=0)close(f);delete g;return nullptr;}
 }return g;
}
extern "C" int group_begin(void*p){auto*g=(Group*)p;return ioctl(g->fd[0],PERF_EVENT_IOC_RESET,PERF_IOC_FLAG_GROUP)||ioctl(g->fd[0],PERF_EVENT_IOC_ENABLE,PERF_IOC_FLAG_GROUP);}
extern "C" int group_end(void*p,uint64_t*out){auto*g=(Group*)p;if(ioctl(g->fd[0],PERF_EVENT_IOC_DISABLE,PERF_IOC_FLAG_GROUP))return -1;uint64_t d[6];if(read(g->fd[0],d,sizeof(d))!=(ssize_t)sizeof(d)||d[0]!=3)return -1;for(int i=0;i<5;++i)out[i]=d[i+1];return 0;}
extern "C" void group_close(void*p){auto*g=(Group*)p;for(int f:g->fd)close(f);delete g;}
