#include "candidate.h"
#include <cstddef>
#include <cstdint>
#include <vector>
#include <cmath>
#include <algorithm>
#include "tiles.h"
#include "tuned_tiles.h"
#include <cstring>

struct P5Context {
 int C,S,O;
 std::vector<float>w,b,wp,scratch;
 float*panel_data(){return (float*)(((uintptr_t)scratch.data()+63)&~(uintptr_t)63);}
 P5Context(int c,int s,int o,const float*ww,const float*bb):C(c),S(s),O(o),w(ww,ww+(size_t)o*c),b(o,0),wp((size_t)(o/5)*c*5),scratch((size_t)c*80+16){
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
extern "C" int p5_variant_count(){return 29;}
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

template<int M,int V> static __attribute__((always_inline)) inline void apply_fresh(const float*x,const float*w,const float*b,float*y,int C,int XS,int YS,int kb,int ke,bool first){
 if(first)fresh_tile<M,V,false,true>(x,w,b,y,C,XS,YS,kb,ke);
 else fresh_tile<M,V,false,false>(x,w,b,y,C,XS,YS,kb,ke);
}
template<int R> static __attribute__((always_inline)) inline void tuned_remainder(const float*x,const float*w,const float*b,float*y,int C,int XS,int YS,int width,int kb,int ke,bool first){
 int s=0;
 for(;s<=width-16;s+=16)apply_fresh<R,2>(x+s,w,b,y+s,C,XS,YS,kb,ke,first);
 for(;s<=width-8;s+=8)apply_fresh<R,1>(x+s,w,b,y+s,C,XS,YS,kb,ke,first);
}
template<int R> static __attribute__((always_inline)) inline void apply_mask(const float*x,const float*w,const float*b,float*y,int C,int XS,int YS,int kb,int ke,bool first,int valid){
 if(first)fresh_mask<R,true>(x,w,b,y,C,XS,YS,kb,ke,valid);
 else fresh_mask<R,false>(x,w,b,y,C,XS,YS,kb,ke,valid);
}
template<int M,int KC,int Panel,int PackStride,bool PackedW>
static __attribute__((always_inline)) inline void tuned_driver(P5Context&a,const float*x,float*y){
 static_assert(!PackedW||M==5,"packed weights match five-channel groups");
 static_assert(PackStride==0||PackStride>=Panel,"input-panel extent");
 for(int p0=0;p0<a.S;){
  const int width=std::min(Panel,a.S-p0);const float*in=x+p0;int XS=a.S;
  if constexpr(PackStride>0){
   float*packed=a.panel_data();
   for(int k=0;k<a.C;++k){
    const float*from=x+(size_t)k*a.S+p0;float*to=packed+(size_t)k*PackStride;
    int s=0;for(;s<=width-8;s+=8)_mm256_store_ps(to+s,_mm256_loadu_ps(from+s));
    for(;s<width;++s)to[s]=from[s];
   }
   in=packed;XS=PackStride;
  }
  for(int kb=0;kb<a.C;){
   const int ke=KC==0?a.C:kb+std::min(KC,a.C-kb);const bool first=kb==0;
   int o=0;
   for(;o<=a.O-M;o+=M){
    const float*w=PackedW?a.wp.data()+(size_t)(o/5)*a.C*5:a.w.data()+(size_t)o*a.C;
    const float*b=a.b.data()+o;float*out=y+(size_t)o*a.S+p0;
    int s=0;for(;s<=width-16;s+=16){
     if(first)fresh_tile<M,2,PackedW,true>(in+s,w,b,out+s,a.C,XS,a.S,kb,ke);
     else fresh_tile<M,2,PackedW,false>(in+s,w,b,out+s,a.C,XS,a.S,kb,ke);
    }
    // The 8-position cleanup uses original weights even with packed full tiles.
    for(;s<=width-8;s+=8)apply_fresh<M,1>(in+s,a.w.data()+(size_t)o*a.C,b,out+s,a.C,XS,a.S,kb,ke,first);
   }
   if(o<a.O){
   const float*wr=a.w.data()+(size_t)o*a.C;const float*br=a.b.data()+o;float*yr=y+(size_t)o*a.S+p0;
   switch(a.O-o){
    case 1:tuned_remainder<1>(in,wr,br,yr,a.C,XS,a.S,width,kb,ke,first);break;
    case 2:tuned_remainder<2>(in,wr,br,yr,a.C,XS,a.S,width,kb,ke,first);break;
    case 3:tuned_remainder<3>(in,wr,br,yr,a.C,XS,a.S,width,kb,ke,first);break;
    case 4:tuned_remainder<4>(in,wr,br,yr,a.C,XS,a.S,width,kb,ke,first);break;
    case 5:tuned_remainder<5>(in,wr,br,yr,a.C,XS,a.S,width,kb,ke,first);break;
   }
   }
   const int tail=width%8;
   if(tail){
    const int s=width-tail;int channel=0;
    for(;channel<=a.O-10;channel+=10)apply_mask<10>(in+s,a.w.data()+(size_t)channel*a.C,a.b.data()+channel,y+(size_t)channel*a.S+p0+s,a.C,XS,a.S,kb,ke,first,tail);
    if(channel<a.O){
    const float*w=a.w.data()+(size_t)channel*a.C;const float*b=a.b.data()+channel;float*yy=y+(size_t)channel*a.S+p0+s;
    switch(a.O-channel){
     case 1:apply_mask<1>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 2:apply_mask<2>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 3:apply_mask<3>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 4:apply_mask<4>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 5:apply_mask<5>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 6:apply_mask<6>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 7:apply_mask<7>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 8:apply_mask<8>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
     case 9:apply_mask<9>(in+s,w,b,yy,a.C,XS,a.S,kb,ke,first,tail);break;
    }
   }
   }
   kb=ke;
  }
  p0+=width;
 }
}
extern "C" size_t p5_workspace_bytes(void*p){return p?((P5Context*)p)->scratch.size()*sizeof(float):0;}
#define TUNE_ENTRY(Name,M,KC,P,PS,WP) \
 extern "C" __attribute__((noinline)) void Name(P5Context&a,const float*x,float*y){tuned_driver<M,KC,P,PS,WP>(a,x,y);}
TUNE_ENTRY(p5_direct5_kc96_mask10,5,96,64,0,false)
TUNE_ENTRY(p5_direct5_kc128_mask10,5,128,64,0,false)
TUNE_ENTRY(p5_direct5_kc64_mask10,5,64,64,0,false)
TUNE_ENTRY(p5_pack64_m5_kc96,5,96,64,64,false)
TUNE_ENTRY(p5_pack80_m5_kc96,5,96,64,80,false)
TUNE_ENTRY(p5_pack64_m5_kc128,5,128,64,64,false)
TUNE_ENTRY(p5_pack80_m5_kc128,5,128,64,80,false)
TUNE_ENTRY(p5_pack80_m5_kc64,5,64,64,80,false)
TUNE_ENTRY(p5_pack80_wp5_m5_kc96,5,96,64,80,true)
TUNE_ENTRY(p5_pack64_wp5_m5_fullC,5,0,64,64,true)
TUNE_ENTRY(p5_direct6_kc96_mask10,6,96,64,0,false)
TUNE_ENTRY(p5_pack80_m6_kc96,6,96,64,80,false)
TUNE_ENTRY(p5_pack80_m6_kc128,6,128,64,80,false)
TUNE_ENTRY(p5_pack64_m6_kc96,6,96,64,64,false)
TUNE_ENTRY(p5_compact_wp5_m5_fullC,5,0,64,0,true)
TUNE_ENTRY(p5_pack48_wp5_m5_fullC_p32,5,0,32,48,true)
TUNE_ENTRY(p5_compact_wp5_m5_fullC_p256,5,0,256,0,true)
TUNE_ENTRY(p5_pack80_wp5_m5_fullC,5,0,64,80,true)
extern "C" int p5_run(void*p,const float*x,float*y,int variant){
 if(!p||!x||!y||variant<0||variant>=29)return -1;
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
  case 11:p5_direct5_kc96_mask10(a,x,y);break;
  case 12:p5_direct5_kc128_mask10(a,x,y);break;
  case 13:p5_direct5_kc64_mask10(a,x,y);break;
  case 14:p5_pack64_m5_kc96(a,x,y);break;
  case 15:p5_pack80_m5_kc96(a,x,y);break;
  case 16:p5_pack64_m5_kc128(a,x,y);break;
  case 17:p5_pack80_m5_kc128(a,x,y);break;
  case 18:p5_pack80_m5_kc64(a,x,y);break;
  case 19:p5_pack80_wp5_m5_kc96(a,x,y);break;
  case 20:p5_pack64_wp5_m5_fullC(a,x,y);break;
  case 21:p5_direct6_kc96_mask10(a,x,y);break;
  case 22:p5_pack80_m6_kc96(a,x,y);break;
  case 23:p5_pack80_m6_kc128(a,x,y);break;
  case 24:p5_pack64_m6_kc96(a,x,y);break;
  case 25:p5_compact_wp5_m5_fullC(a,x,y);break;
  case 26:p5_pack48_wp5_m5_fullC_p32(a,x,y);break;
  case 27:p5_compact_wp5_m5_fullC_p256(a,x,y);break;
  case 28:p5_pack80_wp5_m5_fullC(a,x,y);break;

 }
 return 0;
}
