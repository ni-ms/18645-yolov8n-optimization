#include "candidate.h"
#include <cstddef>
#include <cstdint>
#include <vector>
#include <cmath>
#include <algorithm>
#include "tuned_tiles.h"
#include <cstring>
#include "fixed_tiles.h"
#include "tail_tiles.h"

struct P5Context {
 int C,S,O;
 std::vector<float>w,b,wp,wp6,wkb128,wkb64,wp8,scratch,output_scratch;
 float*output_data(){return (float*)(((uintptr_t)output_scratch.data()+63)&~(uintptr_t)63);}
 float*panel_data(){return (float*)(((uintptr_t)scratch.data()+63)&~(uintptr_t)63);}
 P5Context(int c,int s,int o,const float*ww,const float*bb):C(c),S(s),O(o),w(ww,ww+(size_t)o*c),b(o,0),wp((size_t)(o/5)*c*5),wp6((size_t)(o/6)*c*6),wkb128(((c==256&&s==400&&o==256)||(c==384&&s==100&&o==256))?(size_t)(o/6)*c*6:0),wkb64(wkb128.size()),wp8((c==384&&s==100&&o==256)?(size_t)o*c:0),scratch((size_t)c*80+16),output_scratch(s==100?(size_t)o*112+16:0){
  if(bb)for(int j=0;j<o;++j)b[j]=bb[j];
  // Only complete groups are packed; channel tails use the owned original copy.
  for(int group=0;group<o/5;++group)for(int k=0;k<c;++k)for(int m=0;m<5;++m)
   wp[((size_t)group*c+k)*5+m]=w[(size_t)(group*5+m)*c+k];
  for(int group=0;group<o/6;++group)for(int k=0;k<c;++k)for(int m=0;m<6;++m)
   wp6[((size_t)group*c+k)*6+m]=w[(size_t)(group*6+m)*c+k];
  if(!wkb128.empty())for(int K:{128,64}){float*dest=K==128?wkb128.data():wkb64.data();
   for(int block=0;block<c/K;++block)for(int group=0;group<o/6;++group)for(int k=0;k<K;++k)for(int m=0;m<6;++m)
    dest[(((size_t)block*(o/6)+group)*K+k)*6+m]=w[(size_t)(group*6+m)*c+block*K+k];
  }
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
 try{return new P5Context(C,S,O,w,b);}catch(...){return nullptr;}
}
extern "C" void p5_destroy(void*p){delete (P5Context*)p;}
extern "C" int p5_variant_count(){return 4;}
static bool overlap(const float*x,size_t nx,const float*y,size_t ny){
 const uintptr_t a=(uintptr_t)x,b=(uintptr_t)y;
 if(nx>UINTPTR_MAX/4||ny>UINTPTR_MAX/4||a>UINTPTR_MAX-nx*4||b>UINTPTR_MAX-ny*4)return true;
 return a<b+ny*4&&b<a+nx*4;
}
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
template<int M,int V,bool WP> static __attribute__((always_inline)) inline void compute_group(P5Context&a,const float*in,float*y,int XS,int p0,int s,int o,int kb,int ke,bool first){
 const float*w=WP?a.wp.data()+(size_t)(o/5)*a.C*5:a.w.data()+(size_t)o*a.C;
 const float*b=a.b.data()+o;float*out=y+(size_t)o*a.S+p0+s;
 if(first)fresh_tile<M,V,WP,true>(in+s,w,b,out,a.C,XS,a.S,kb,ke);
 else fresh_tile<M,V,WP,false>(in+s,w,b,out,a.C,XS,a.S,kb,ke);
}
template<int Main,int V,bool WP> static __attribute__((always_inline)) inline void all_channels(P5Context&a,const float*in,float*y,int XS,int p0,int s,int kb,int ke,bool first){
 int o=0;for(;o<=a.O-Main;o+=Main)compute_group<Main,V,WP>(a,in,y,XS,p0,s,o,kb,ke,first);
 if(o<a.O){const float*w=a.w.data()+(size_t)o*a.C;const float*b=a.b.data()+o;float*out=y+(size_t)o*a.S+p0+s;
 switch(a.O-o){
 case 1:apply_fresh<1,V>(in+s,w,b,out,a.C,XS,a.S,kb,ke,first);break;
 case 2:apply_fresh<2,V>(in+s,w,b,out,a.C,XS,a.S,kb,ke,first);break;
 case 3:apply_fresh<3,V>(in+s,w,b,out,a.C,XS,a.S,kb,ke,first);break;
 case 4:apply_fresh<4,V>(in+s,w,b,out,a.C,XS,a.S,kb,ke,first);break;
 case 5:apply_fresh<5,V>(in+s,w,b,out,a.C,XS,a.S,kb,ke,first);break;
 }}
}
template<int M,int KC,int Panel,int PackStride,bool PackedW,bool SpatialOuter>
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
   if constexpr(SpatialOuter){
    int s=0;for(;s<=width-16;s+=16)all_channels<M,2,PackedW>(a,in,y,XS,p0,s,kb,ke,first);
    for(;s<=width-8;s+=8)all_channels<M,1,false>(a,in,y,XS,p0,s,kb,ke,first);
   }else{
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
extern "C" size_t p5_packed_weight_bytes(void*p){return p?(((P5Context*)p)->wp.size()+((P5Context*)p)->wp6.size()+((P5Context*)p)->wkb128.size()+((P5Context*)p)->wkb64.size()+((P5Context*)p)->wp8.size())*sizeof(float):0;}
extern "C" size_t p5_workspace_bytes(void*p){return p?(((P5Context*)p)->scratch.size()+((P5Context*)p)->output_scratch.size())*sizeof(float):0;}
static __attribute__((noinline)) void current_driver(P5Context&a,const float*x,float*y){
 if(a.C==80&&a.S==400&&a.O==80)tuned_driver<5,128,64,0,true,true>(a,x,y);
 else if(a.C==384&&a.S==100&&a.O==256)tuned_driver<5,0,64,80,true,true>(a,x,y);
 else tuned_driver<5,256,64,80,true,true>(a,x,y);
}
template<int C,int XS,int YS> static __attribute__((always_inline)) inline void narrow_tile(const float*x,const float*w,const float*b,float*y,int len,bool first){
 if(first)fixed_tile<6,true,2,C,XS,YS,false,false,true>(x,w,b,y,0,len);
 else fixed_tile<6,true,2,C,XS,YS,false,false,false>(x,w,b,y,0,len);
}
template<int C,int S,int O,int Mode> static __attribute__((always_inline)) inline void run_major(P5Context&a,const float*x,float*y){
 constexpr int KC=Mode==3?64:128,Panel=Mode==2?32:64,PS=Mode==2?48:80,YS=S==100?112:S,Groups=O/6,Full=O-10;
 float*out=S==100?a.output_data():y;
 for(int p0=0;p0<S;p0+=Panel){const int width=std::min(Panel,S-p0);float*packed=a.panel_data();
  for(int k=0;k<C;++k){int s=0;for(;s<=width-8;s+=8)_mm256_store_ps(packed+(size_t)k*PS+s,_mm256_loadu_ps(x+(size_t)k*S+p0+s));for(;s<width;++s)packed[(size_t)k*PS+s]=x[(size_t)k*S+p0+s];}
  for(int kb=0;kb<C;kb+=KC){const bool first=kb==0;const float*in=packed+(size_t)kb*PS;
   int s=0;for(;s<=width-16;s+=16){
    for(int o=0;o<Full;o+=6){const float*w;
     if constexpr(Mode==1)w=a.wp6.data()+((size_t)(o/6)*C+kb)*6;
     else {const float*base=KC==128?a.wkb128.data():a.wkb64.data();w=base+(((size_t)(kb/KC)*Groups+o/6)*KC)*6;}
     narrow_tile<C,PS,YS>(in+s,w,a.b.data()+o,out+(size_t)o*YS+p0+s,KC,first);
    }
    apply_fresh<5,2>(in+s,a.w.data()+(size_t)Full*C+kb,a.b.data()+Full,out+(size_t)Full*YS+p0+s,C,PS,YS,0,KC,first);
    apply_fresh<5,2>(in+s,a.w.data()+(size_t)(Full+5)*C+kb,a.b.data()+Full+5,out+(size_t)(Full+5)*YS+p0+s,C,PS,YS,0,KC,first);
   }
   if constexpr(S==100){if(s<width&&first){
    int o=0;for(;o<=O-24;o+=24)tail_tile<3,false,C,PS,YS>(packed+s,a.wp8.data()+(size_t)(o/8)*C*8,a.b.data()+o,out+(size_t)o*YS+p0+s);
    tail_tile<2,false,C,PS,YS>(packed+s,a.wp8.data()+(size_t)(o/8)*C*8,a.b.data()+o,out+(size_t)o*YS+p0+s);
   }}
  }
 }
 if constexpr(S==100)for(int o=0;o<O;++o){int s=0;for(;s<=S-8;s+=8)_mm256_storeu_ps(y+(size_t)o*S+s,_mm256_load_ps(out+(size_t)o*YS+s));for(;s<S;++s)y[(size_t)o*S+s]=out[(size_t)o*YS+s];}
}
template<int Mode> static __attribute__((always_inline)) inline void dispatch_major(P5Context&a,const float*x,float*y){
 if(a.C==256&&a.S==400&&a.O==256)run_major<256,400,256,Mode>(a,x,y);
 else if(a.C==384&&a.S==100&&a.O==256)run_major<384,100,256,Mode>(a,x,y);
 else current_driver(a,x,y);
}
#define MAJOR(ID) extern "C" __attribute__((noinline)) void p5_major_##ID(P5Context&a,const float*x,float*y){dispatch_major<ID>(a,x,y);}
MAJOR(0)
MAJOR(1)
MAJOR(2)
MAJOR(3)
extern "C" int p5_run(void*p,const float*x,float*y,int v){if(!p||!x||!y||v<0||v>=4)return -1;auto&a=*(P5Context*)p;if(overlap(x,(size_t)a.C*a.S,y,(size_t)a.O*a.S))return -1;switch(v){case 0:p5_major_0(a,x,y);break;case 1:p5_major_1(a,x,y);break;case 2:p5_major_2(a,x,y);break;case 3:p5_major_3(a,x,y);break;}return 0;}
