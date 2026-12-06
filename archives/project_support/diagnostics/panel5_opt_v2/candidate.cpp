#include "candidate.h"
#include <cstddef>
#include <cstdint>
#include <vector>
#include <cmath>
#include <algorithm>
#include "tiles.h"

struct P5Context {
 int C,S,O;
 std::vector<float>w,b,wp;
 P5Context(int c,int s,int o,const float*ww,const float*bb):C(c),S(s),O(o),w(ww,ww+(size_t)o*c),b(o,0),wp((size_t)(o/5)*c*5){
  if(bb)for(int j=0;j<o;++j)b[j]=bb[j];
  // Only complete groups are packed; channel tails use the owned original copy.
  for(int group=0;group<o/5;++group)for(int k=0;k<c;++k)for(int m=0;m<5;++m)
   wp[((size_t)group*c+k)*5+m]=w[(size_t)(group*5+m)*c+k];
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
 try{return new P5Context(C,S,O,w,b);}catch(...){return nullptr;}
}
extern "C" void p5_destroy(void*p){delete (P5Context*)p;}
extern "C" int p5_variant_count(){return 11;}
static bool overlap(const float*x,size_t nx,const float*y,size_t ny){
 const uintptr_t a=(uintptr_t)x,b=(uintptr_t)y;
 if(nx>UINTPTR_MAX/4||ny>UINTPTR_MAX/4||a>UINTPTR_MAX-nx*4||b>UINTPTR_MAX-ny*4)return true;
 return a<b+ny*4&&b<a+nx*4;
}
extern "C" __attribute__((noinline)) void p5_tile5_noinline(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first){
 tile_5_2(x,w,b,y,C,S,kb,ke,first);
}
extern "C" __attribute__((noinline)) void p5_tile1_noinline(const float*x,const float*w,const float*b,float*y,int C,int S,int kb,int ke,bool first){
 tile_1_1(x,w,b,y,C,S,kb,ke,first);
}
static __attribute__((always_inline)) inline void scalar(P5Context&a,const float*x,float*y,int o,int start,int end,int kb,int ke,bool first){
 for(int s=start;s<end;++s){
  float z=first?a.b[o]:y[(size_t)o*a.S+s];
  for(int k=kb;k<ke;++k)z=std::fma(a.w[(size_t)o*a.C+k],x[(size_t)k*a.S+s],z);
  y[(size_t)o*a.S+s]=z;
 }
}
template<int M,bool Masked> static __attribute__((always_inline)) inline void remainder(P5Context&a,const float*x,float*y,int o,int start,int end,int kb,int ke,bool first){
 int s=start;const float*w=a.w.data()+(size_t)o*a.C;const float*b=a.b.data()+o;float*out=y+(size_t)o*a.S;
 for(;s<=end-16;s+=16){
  if constexpr(M==1)tile_1_2(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
  if constexpr(M==2)tile_2_2(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
  if constexpr(M==3)tile_3_2(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
  if constexpr(M==4)tile_4_2(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
 }
 for(;s<=end-8;s+=8){
  if constexpr(M==1)tile_1_1(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
  if constexpr(M==2)tile_2_1(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
  if constexpr(M==3)tile_3_1(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
  if constexpr(M==4)tile_4_1(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
 }
 if constexpr(Masked)if(s<end){
  if constexpr(M==1)masked_1(x+s,w,b,out+s,a.C,a.S,kb,ke,first,end-s);
  if constexpr(M==2)masked_2(x+s,w,b,out+s,a.C,a.S,kb,ke,first,end-s);
  if constexpr(M==3)masked_3(x+s,w,b,out+s,a.C,a.S,kb,ke,first,end-s);
  if constexpr(M==4)masked_4(x+s,w,b,out+s,a.C,a.S,kb,ke,first,end-s);
  s=end;
 }
 for(int m=0;m<M;++m)scalar(a,x,y,o+m,s,end,kb,ke,first);
}
template<bool Inline,bool VectorTails,int KC,int Panel,bool Masked,int Course=0>
static __attribute__((always_inline)) inline void driver(P5Context&a,const float*x,float*y){
 for(int p0=0;p0<a.S;){
  const int end=p0+std::min(Panel,a.S-p0);
  for(int kb=0;kb<a.C;){
   const int ke=KC==0?a.C:kb+std::min(KC,a.C-kb);
   const bool first=kb==0;
   int o=0;
   for(;o<=a.O-5;o+=5){
    int s=p0;const float*w=a.w.data()+(size_t)o*a.C;const float*b=a.b.data()+o;float*out=y+(size_t)o*a.S;
    for(;s<=end-16;s+=16){
     if constexpr(Course>0){
      constexpr int U=Course==2||Course==5?2:Course==3?4:1;
      constexpr bool Packed=Course>=4;
      const float*ww=Packed?a.wp.data()+(size_t)(o/5)*a.C*5:w;
      course_tile5<U,Packed>(x+s,ww,b,out+s,a.C,a.S,kb,ke,first);
     }else if constexpr(Inline)tile_5_2(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
     else p5_tile5_noinline(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
    }
    if constexpr(VectorTails)for(;s<=end-8;s+=8)tile_5_1(x+s,w,b,out+s,a.C,a.S,kb,ke,first);
    if constexpr(Masked)if(s<end){masked_5(x+s,w,b,out+s,a.C,a.S,kb,ke,first,end-s);s=end;}
    for(int m=0;m<5;++m)scalar(a,x,y,o+m,s,end,kb,ke,first);
   }
   if constexpr(VectorTails){
    switch(a.O-o){
     case 1:remainder<1,Masked>(a,x,y,o,p0,end,kb,ke,first);break;
     case 2:remainder<2,Masked>(a,x,y,o,p0,end,kb,ke,first);break;
     case 3:remainder<3,Masked>(a,x,y,o,p0,end,kb,ke,first);break;
     case 4:remainder<4,Masked>(a,x,y,o,p0,end,kb,ke,first);break;
    }
   }else{
    for(;o<a.O;++o){
     int s=p0;
     for(;s<=end-8;s+=8)p5_tile1_noinline(x+s,a.w.data()+(size_t)o*a.C,a.b.data()+o,y+(size_t)o*a.S+s,a.C,a.S,kb,ke,first);
     scalar(a,x,y,o,s,end,kb,ke,first);
    }
   }
   kb=ke;
  }
  p0=end;
 }
}
#define P5_ENTRY(Name,Inline,Tails,KC,Panel,Mask) \
 extern "C" __attribute__((noinline)) void Name(P5Context&a,const float*x,float*y){driver<Inline,Tails,KC,Panel,Mask>(a,x,y);}
P5_ENTRY(p5_control_noinline,false,false,0,64,false)
P5_ENTRY(p5_inline_panel64,true,false,0,64,false)
P5_ENTRY(p5_vector_tails_panel64,true,true,0,64,false)
P5_ENTRY(p5_kc64_panel64,true,true,64,64,false)
P5_ENTRY(p5_kc128_panel64,true,true,128,64,false)
P5_ENTRY(p5_masked_tails_panel64,true,true,0,64,true)
extern "C" size_t p5_packed_weight_bytes(void*p){return p?((P5Context*)p)->wp.size()*sizeof(float):0;}
#define COURSE_ENTRY(Name,Kind) \
 extern "C" __attribute__((noinline)) void Name(P5Context&a,const float*x,float*y){driver<true,true,0,64,false,Kind>(a,x,y);}
COURSE_ENTRY(p5_pointer_u1_panel64,1)
COURSE_ENTRY(p5_pointer_u2_panel64,2)
COURSE_ENTRY(p5_pointer_u4_panel64,3)
COURSE_ENTRY(p5_packed5_u1_panel64,4)
COURSE_ENTRY(p5_packed5_u2_panel64,5)
extern "C" int p5_run(void*p,const float*x,float*y,int variant){
 if(!p||!x||!y||variant<0||variant>=11)return -1;
 auto&a=*(P5Context*)p;
 if(overlap(x,(size_t)a.C*a.S,y,(size_t)a.O*a.S))return -1;
 switch(variant){
  case 0:p5_control_noinline(a,x,y);break;
  case 1:p5_inline_panel64(a,x,y);break;
  case 2:p5_vector_tails_panel64(a,x,y);break;
  case 3:p5_kc64_panel64(a,x,y);break;
  case 4:p5_kc128_panel64(a,x,y);break;
  case 5:p5_masked_tails_panel64(a,x,y);break;
  case 6:p5_pointer_u1_panel64(a,x,y);break;
  case 7:p5_pointer_u2_panel64(a,x,y);break;
  case 8:p5_pointer_u4_panel64(a,x,y);break;
  case 9:p5_packed5_u1_panel64(a,x,y);break;
  case 10:p5_packed5_u2_panel64(a,x,y);break;
 }
 return 0;
}
