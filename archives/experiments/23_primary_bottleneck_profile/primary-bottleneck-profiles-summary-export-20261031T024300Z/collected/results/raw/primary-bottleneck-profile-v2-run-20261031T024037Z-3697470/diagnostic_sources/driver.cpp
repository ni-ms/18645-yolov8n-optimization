// Profiling harness only. Compile and execute exclusively on ECE.
#include <sys/mman.h>
#include <sys/prctl.h>
#include <linux/prctl.h>
#include <unistd.h>
#include <dlfcn.h>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>
static std::vector<float> load(const std::string&p,size_t n){std::vector<float>a(n);std::ifstream f(p,std::ios::binary);if(!f.read((char*)a.data(),n*4)||f.peek()!=EOF)std::abort();return a;}
int main(int argc,char**argv){
 prctl(PR_TASK_PERF_EVENTS_DISABLE);if(argc!=6)return 2;
 const std::string root=argv[1];int n=std::atoi(argv[3]),slot=std::atoi(argv[4]);if(n<=0||slot<0||slot>1)return 3;
 const int C=256,S=400,O=256;const size_t bytes=C*S*4;
 auto input=load(root+"/input.bin",C*S),w=load(root+"/weights.bin",O*C),b=load(root+"/bias.bin",O),ref=load(root+"/reference.bin",O*S);
 float*x[2],*y;for(auto&v:x){v=(float*)mmap(nullptr,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);if(v==MAP_FAILED)return 4;std::memcpy(v,input.data(),bytes);}
 y=(float*)mmap(nullptr,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);if(y==MAP_FAILED)return 4;
 void*lib=dlopen(argv[2],RTLD_NOW|RTLD_LOCAL);if(!lib){std::fprintf(stderr,"%s\n",dlerror());return 5;}
 auto create=(void*(*)(int,int,int,const float*,const float*))dlsym(lib,"p5_create");auto run=(int(*)(void*,const float*,float*,int))dlsym(lib,"p5_run");auto destroy=(void(*)(void*))dlsym(lib,"p5_destroy");
 if(!create||!run||!destroy)return 6;void*h=create(C,S,O,w.data(),b.data());if(!h)return 7;
 for(int i=0;i<16;++i)if(run(h,x[slot],y,0))return 8;
 double max_abs=0;for(int i=0;i<O*S;++i){if(!std::isfinite(y[i])||std::abs(y[i]-ref[i])>1e-4+1e-3*std::abs(ref[i]))return 9;max_abs=std::max(max_abs,std::abs((double)y[i]-ref[i]));}
 const auto begin=std::chrono::steady_clock::now();prctl(PR_TASK_PERF_EVENTS_ENABLE);
 for(int i=0;i<n;++i)if(run(h,x[slot],y,0))return 10;
 prctl(PR_TASK_PERF_EVENTS_DISABLE);const auto end=std::chrono::steady_clock::now();
 for(int i=0;i<O*S;++i)if(!std::isfinite(y[i])||std::abs(y[i]-ref[i])>1e-4+1e-3*std::abs(ref[i]))return 11;
 std::ofstream out(argv[5]);out<<"{\"passed\":true,\"calls\":"<<n<<",\"slot\":"<<slot<<",\"elapsed_ns\":"<<std::chrono::duration_cast<std::chrono::nanoseconds>(end-begin).count()<<",\"input0\":\""<<(void*)x[0]<<"\",\"input1\":\""<<(void*)x[1]<<"\",\"output\":\""<<(void*)y<<"\",\"context\":\""<<h<<"\",\"max_abs_vs_capture\":"<<max_abs<<"}\n";
 destroy(h);for(auto v:x)munmap(v,bytes);munmap(y,bytes);dlclose(lib);return 0;
}
