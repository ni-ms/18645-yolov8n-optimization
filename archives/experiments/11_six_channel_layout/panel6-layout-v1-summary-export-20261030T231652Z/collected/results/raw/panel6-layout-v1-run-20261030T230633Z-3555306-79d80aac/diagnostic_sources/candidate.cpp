#include "candidate.h"
#include <cstddef>
#include <cstdint>
#include <vector>
#include <cmath>
#include <algorithm>
#include "tuned_tiles.h"
#include <cstring>
#include "fixed_tiles.h"

struct P5Context {
 int C,S,O;
 std::vector<float>w,b,wp,wp6,scratch,output_scratch;
 float*output_data(){return (float*)(((uintptr_t)output_scratch.data()+63)&~(uintptr_t)63);}
 float*panel_data(){return (float*)(((uintptr_t)scratch.data()+63)&~(uintptr_t)63);}
 P5Context(int c,int s,int o,const float*ww,const float*bb):C(c),S(s),O(o),w(ww,ww+(size_t)o*c),b(o,0),wp((size_t)(o/5)*c*5),wp6((size_t)(o/6)*c*6),scratch((size_t)c*80+16),output_scratch(s==100?(size_t)o*112+16:0){
  if(bb)for(int j=0;j<o;++j)b[j]=bb[j];
  // Only complete groups are packed; channel tails use the owned original copy.
  for(int group=0;group<o/5;++group)for(int k=0;k<c;++k)for(int m=0;m<5;++m)
   wp[((size_t)group*c+k)*5+m]=w[(size_t)(group*5+m)*c+k];
  for(int group=0;group<o/6;++group)for(int k=0;k<c;++k)for(int m=0;m<6;++m)
   wp6[((size_t)group*c+k)*6+m]=w[(size_t)(group*6+m)*c+k];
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
extern "C" int p5_variant_count(){return 7;}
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
extern "C" size_t p5_packed_weight_bytes(void*p){return p?(((P5Context*)p)->wp.size()+((P5Context*)p)->wp6.size())*sizeof(float):0;}
extern "C" size_t p5_workspace_bytes(void*p){return p?(((P5Context*)p)->scratch.size()+((P5Context*)p)->output_scratch.size())*sizeof(float):0;}
// Shared fallback avoids duplicating general driver code in every specialization.
static __attribute__((noinline)) void current_driver(P5Context&a,const float*x,float*y){
 if(a.C==80&&a.S==400&&a.O==80)tuned_driver<5,128,64,0,true,true>(a,x,y);
 else if(a.C==384&&a.S==100&&a.O==256)tuned_driver<5,0,64,80,true,true>(a,x,y);
 else tuned_driver<5,256,64,80,true,true>(a,x,y);
}
template<int M,int U,int C,int XS,int YS> static __attribute__((always_inline)) inline void layout_group(P5Context&a,const float*in,float*out,int p0,int s,int o,int kb,int ke,bool first){
 const float*w=(M==5?a.wp.data():a.wp6.data())+(size_t)(o/M)*C*M;
 if(first)fixed_tile<M,true,U,C,XS,YS,true>(in+s,w,a.b.data()+o,out+(size_t)o*YS+p0+s,kb,ke);
 else fixed_tile<M,true,U,C,XS,YS,false>(in+s,w,a.b.data()+o,out+(size_t)o*YS+p0+s,kb,ke);
}
template<int C,int S,int O,int M,int U,bool SO,bool Padding,int Block>
static __attribute__((always_inline)) inline void layout_driver(P5Context&a,const float*x,float*y){
 constexpr bool Copy=!(C==80&&S==400&&O==80);
 constexpr bool Pad=Padding&&S==100;
 constexpr int XS=Copy?80:S;
 constexpr int YS=Pad?112:S;
 constexpr int KC=C==384?(Block?Block:384):C==80?128:256;
 float*out=Pad?a.output_data():y;
 for(int p0=0;p0<S;p0+=64){
  const int valid=std::min(64,S-p0);const int width=Pad?((valid+15)/16)*16:valid;
  const float*in=x+p0;
  if constexpr(Copy){
   float*to=a.panel_data();
   for(int k=0;k<C;++k){int s=0;
    for(;s<=valid-8;s+=8)_mm256_store_ps(to+(size_t)k*XS+s,_mm256_loadu_ps(x+(size_t)k*S+p0+s));
    for(;s<valid;++s)to[(size_t)k*XS+s]=x[(size_t)k*S+p0+s];
    for(;s<width;++s)to[(size_t)k*XS+s]=0.0f;
   }in=to;
  }
  for(int kb=0;kb<C;kb+=KC){const int ke=std::min(C,kb+KC);const bool first=kb==0;
   if constexpr(SO){
    for(int s=0;s<=width-16;s+=16){
     int o=0;for(;o<=O-M;o+=M)layout_group<M,U,C,XS,YS>(a,in,out,p0,s,o,kb,ke,first);
     if constexpr(O%M>0)apply_fresh<O%M,2>(in+s,a.w.data()+(size_t)o*C,a.b.data()+o,out+(size_t)o*YS+p0+s,C,XS,YS,kb,ke,first);
    }
   }else{
    int o=0;for(;o<=O-M;o+=M)
     for(int s=0;s<=width-16;s+=16)layout_group<M,U,C,XS,YS>(a,in,out,p0,s,o,kb,ke,first);
    if constexpr(O%M>0)for(int s=0;s<=width-16;s+=16)
     apply_fresh<O%M,2>(in+s,a.w.data()+(size_t)o*C,a.b.data()+o,out+(size_t)o*YS+p0+s,C,XS,YS,kb,ke,first);
   }
   const int tail=width%16;
   if(tail){const int s=width-tail;int o=0;
    for(;o<=O-10;o+=10)apply_mask<10>(in+s,a.w.data()+(size_t)o*C,a.b.data()+o,out+(size_t)o*YS+p0+s,C,XS,YS,kb,ke,first,tail);
    if constexpr(O%10>0)apply_mask<O%10>(in+s,a.w.data()+(size_t)o*C,a.b.data()+o,out+(size_t)o*YS+p0+s,C,XS,YS,kb,ke,first,tail);
   }
  }
 }
 if constexpr(Pad)for(int o=0;o<O;++o)std::memcpy(y+(size_t)o*S,out+(size_t)o*YS,(size_t)S*sizeof(float));
}
template<int M,int U,bool SO,bool Pad,int Block> static __attribute__((always_inline)) inline void dispatch_layout(P5Context&a,const float*x,float*y){
 if(a.C==256&&a.S==400&&a.O==256)layout_driver<256,400,256,M,U,SO,Pad,Block>(a,x,y);
 else if(a.C==192&&a.S==1600&&a.O==64)layout_driver<192,1600,64,M,U,SO,Pad,Block>(a,x,y);
 else if(a.C==512&&a.S==400&&a.O==256)layout_driver<512,400,256,M,U,SO,Pad,Block>(a,x,y);
 else if(a.C==80&&a.S==400&&a.O==80)layout_driver<80,400,80,M,U,SO,Pad,Block>(a,x,y);
 else if(a.C==384&&a.S==100&&a.O==256)layout_driver<384,100,256,M,U,SO,Pad,Block>(a,x,y);
 else current_driver(a,x,y);
}
#define LAYOUT_ENTRY(ID,M,U,SO,Pad,Block) extern "C" __attribute__((noinline)) void p5_layout_##ID(P5Context&a,const float*x,float*y){dispatch_layout<M,U,SO,Pad,Block>(a,x,y);}
LAYOUT_ENTRY(0,5,1,true,false,0)
LAYOUT_ENTRY(1,6,1,true,false,0)
LAYOUT_ENTRY(2,6,2,true,false,0)
LAYOUT_ENTRY(3,5,1,false,false,0)
LAYOUT_ENTRY(4,6,2,false,false,0)
LAYOUT_ENTRY(5,6,2,true,false,256)
LAYOUT_ENTRY(6,6,2,false,false,256)
extern "C" int p5_run(void*p,const float*x,float*y,int variant){
 if(!p||!x||!y||variant<0||variant>=7)return -1;auto&a=*(P5Context*)p;
 if(overlap(x,(size_t)a.C*a.S,y,(size_t)a.O*a.S))return -1;
 switch(variant){
 case 0:p5_layout_0(a,x,y);break;case 1:p5_layout_1(a,x,y);break;
 case 2:p5_layout_2(a,x,y);break;case 3:p5_layout_3(a,x,y);break;
 case 4:p5_layout_4(a,x,y);break;case 5:p5_layout_5(a,x,y);break;
 case 6:p5_layout_6(a,x,y);break;
 }return 0;
}
