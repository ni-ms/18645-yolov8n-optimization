template<int C,int S,int O,int Mode> static __attribute__((always_inline)) inline void select_tail(P5Context&a,const float*x,float*y){
 if constexpr(C==256&&S==400&&O==256){
  if constexpr(Mode==1){if(((uintptr_t)y&63)==0){
   chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,true>(a,x,y);
   _mm_sfence();return;
  }}
  chunk_driver<C,S,O,6,4,0,false,false,64,80,false,false,false,false,false,true,false>(a,x,y);
 }
