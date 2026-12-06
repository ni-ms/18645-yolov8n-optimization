extern "C" int p5_external_initialize();
#include "candidate.h"
#include <cstddef>
#include <immintrin.h>
#include <dlfcn.h>
#include <stdexcept>
#include <cstdint>
#include <vector>
#include <cmath>
#include <algorithm>
#include <cstring>

struct P5Context {
 int C,S,O;
 std::vector<float>w,b,wp,wp6,wp8,scratch,output_scratch;
 float*output_data(){return (float*)(((uintptr_t)output_scratch.data()+63)&~(uintptr_t)63);}
 float*panel_data(){return (float*)(((uintptr_t)scratch.data()+63)&~(uintptr_t)63);}
 P5Context(int c,int s,int o,const float*ww,const float*bb):C(c),S(s),O(o),w(ww,ww+(size_t)o*c),b(o,0),wp((size_t)(o/5)*c*5),wp6((size_t)(o/6)*c*6),wp8((c==384&&s==100&&o==256)?(size_t)o*c:0),scratch((size_t)c*96+16),output_scratch(s==100?(size_t)o*112+16:0){
  if(bb)for(int j=0;j<o;++j)b[j]=bb[j];
  // Only complete groups are packed; channel tails use the owned original copy.
  for(int group=0;group<o/5;++group)for(int k=0;k<c;++k)for(int m=0;m<5;++m)
   wp[((size_t)group*c+k)*5+m]=w[(size_t)(group*5+m)*c+k];
  for(int group=0;group<o/6;++group)for(int k=0;k<c;++k)for(int m=0;m<6;++m)
   wp6[((size_t)group*c+k)*6+m]=w[(size_t)(group*6+m)*c+k];
  if(!wp8.empty())for(int group=0;group<o/8;++group)for(int k=0;k<c;++k)for(int m=0;m<8;++m)
   wp8[((size_t)group*c+k)*8+m]=w[(size_t)(group*8+m)*c+k];
 }
};
extern "C" int p5_validate_shape(int C,int S,int O){
 if(C<=0||S<=0||O<=0||O>2147483640)return -1;
 const size_t maximum=(size_t)PTRDIFF_MAX/sizeof(float);
 if((size_t)C>maximum/(size_t)O||(size_t)S>maximum/(size_t)O||
    (size_t)C>maximum/(size_t)S)return -1;
 return 0;
}
extern "C" void* p5_create(int C,int S,int O,const float*w,const float*b){
 if(!w||p5_validate_shape(C,S,O))return nullptr;
 try{if(p5_external_initialize())return nullptr;return new P5Context(C,S,O,w,b);}catch(...){return nullptr;}
}
extern "C" void p5_destroy(void*p){delete (P5Context*)p;}
extern "C" int p5_variant_count(){return 2;}
static bool overlap(const float*x,size_t nx,const float*y,size_t ny){
 const uintptr_t a=(uintptr_t)x,b=(uintptr_t)y;
 if(nx>UINTPTR_MAX/4||ny>UINTPTR_MAX/4||a>UINTPTR_MAX-nx*4||b>UINTPTR_MAX-ny*4)return true;
 return a<b+ny*4&&b<a+nx*4;
}

using Gemm=void(*)(int,int,int,int,int,int,float,const float*,int,const float*,int,float,float*,int);
struct External {
 void*blis;void*mkl;Gemm f[2];
 External(){
  blis=dlopen("/scratch/nmsharma/project2_1x1/dependencies/external_blas_v1/blis-install/lib/libblis.so",RTLD_NOW|RTLD_LOCAL);if(!blis)throw std::runtime_error(dlerror());
  mkl=dlopen("/scratch/nmsharma/project2_1x1/dependencies/external_blas_v1/mkl-2024.2.2/mkl-2024.2.2.data/data/lib/libmkl_rt.so.2",RTLD_NOW|RTLD_LOCAL);if(!mkl)throw std::runtime_error(dlerror());
  f[0]=(Gemm)dlsym(blis,"cblas_sgemm");f[1]=(Gemm)dlsym(mkl,"cblas_sgemm");
  if(!f[0]||!f[1])throw std::runtime_error("cblas_sgemm missing");
  auto set=(void(*)(int))dlsym(mkl,"MKL_Set_Num_Threads");auto get=(int(*)())dlsym(mkl,"MKL_Get_Max_Threads");
  if(!set||!get)throw std::runtime_error("MKL thread API missing");set(1);if(get()!=1)throw std::runtime_error("MKL threads !=1");
 }
};
static External& external(){static External a;return a;}
extern "C" size_t p5_packed_weight_bytes(void*p){return p?(((P5Context*)p)->wp.size()+((P5Context*)p)->wp6.size()+((P5Context*)p)->wp8.size())*sizeof(float):0;}
extern "C" size_t p5_workspace_bytes(void*p){return p?(((P5Context*)p)->scratch.size()+((P5Context*)p)->output_scratch.size())*sizeof(float):0;}
extern "C" int p5_run(void*p,const float*x,float*y,int v){
 if(!p||!x||!y||v<0||v>=2)return -1;auto&a=*(P5Context*)p;
 if(overlap(x,(size_t)a.C*a.S,y,(size_t)a.O*a.S))return -1;
 for(int o=0;o<a.O;++o)std::fill(y+(size_t)o*a.S,y+(size_t)(o+1)*a.S,a.b[o]);
 // Row-major W[O,C]*X[C,S], alpha1 beta1; library packing/allocation is in this call.
 external().f[v](101,111,111,a.O,a.S,a.C,1.0f,a.w.data(),a.C,x,a.S,1.0f,y,a.S);
 _mm_sfence();return 0;
}
extern "C" int p5_external_initialize(){try{external();return 0;}catch(...){return -1;}}
