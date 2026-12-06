// ECE-only observer: verify group IDs and export effective requested attributes.
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <cstdint>
struct Group{int fd[3];uint64_t id[3];perf_event_attr attr[3];};
extern "C" void* group_open(uint64_t raw){
 auto*g=new Group{};for(auto&f:g->fd)f=-1;
 for(int i=0;i<3;++i){auto&a=g->attr[i];a.size=sizeof(a);a.type=i==2?PERF_TYPE_RAW:PERF_TYPE_HARDWARE;a.config=i==2?raw:i==0?PERF_COUNT_HW_CPU_CYCLES:PERF_COUNT_HW_INSTRUCTIONS;a.exclude_kernel=1;a.exclude_hv=1;a.disabled=i==0;a.read_format=PERF_FORMAT_GROUP|PERF_FORMAT_TOTAL_TIME_ENABLED|PERF_FORMAT_TOTAL_TIME_RUNNING|PERF_FORMAT_ID;
  g->fd[i]=syscall(__NR_perf_event_open,&a,0,-1,i?g->fd[0]:-1,0);
  if(g->fd[i]<0||ioctl(g->fd[i],PERF_EVENT_IOC_ID,&g->id[i])){for(int f:g->fd)if(f>=0)close(f);delete g;return nullptr;}
 }return g;
}
extern "C" int group_info(void*p,uint64_t*out){auto*g=(Group*)p;for(int i=0;i<3;++i){out[2*i]=g->attr[i].type;out[2*i+1]=g->attr[i].config;}out[6]=g->attr[0].exclude_kernel;out[7]=g->attr[0].exclude_hv;out[8]=g->attr[0].read_format;out[9]=3;for(int i=0;i<3;++i)out[10+i]=g->id[i];return 0;}
extern "C" int group_begin(void*p){auto*g=(Group*)p;return ioctl(g->fd[0],PERF_EVENT_IOC_RESET,PERF_IOC_FLAG_GROUP)||ioctl(g->fd[0],PERF_EVENT_IOC_ENABLE,PERF_IOC_FLAG_GROUP);}
extern "C" int group_end(void*p,uint64_t*out){auto*g=(Group*)p;if(ioctl(g->fd[0],PERF_EVENT_IOC_DISABLE,PERF_IOC_FLAG_GROUP))return -1;uint64_t d[9];if(read(g->fd[0],d,sizeof(d))!=(ssize_t)sizeof(d)||d[0]!=3)return -1;out[0]=d[1];out[1]=d[2];bool seen[3]={};for(int j=0;j<3;++j){int i=0;for(;i<3&&g->id[i]!=d[4+2*j];++i){}if(i==3||seen[i])return -1;seen[i]=true;out[2+i]=d[3+2*j];}return 0;}
extern "C" void group_close(void*p){auto*g=(Group*)p;for(int f:g->fd)close(f);delete g;}
