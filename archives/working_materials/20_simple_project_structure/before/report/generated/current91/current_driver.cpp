template<bool Compact,bool Stream> static __attribute__((always_inline)) inline void primary_layout(P5Context&a,const float*x,float*y){
 constexpr int C=256,S=400,XS=Compact?16:80;
 float*packed=a.panel_data();
 for(int p0=0;p0<S;p0+=64){
  const int width=std::min(64,S-p0);
  if constexpr(Compact){if(width==64)pack_block_major<64>(x+p0,packed);else pack_block_major<16>(x+p0,packed);}
  else{if(width==64)pack_four_rows<64>(x+p0,packed);else pack_four_rows<16>(x+p0,packed);}
  for(int s=0;s<width;s+=16){
   const float*in=Compact?packed+(size_t)(s/16)*C*16:packed+s;
   for(int o=0;o<252;o+=6)
    fixed_tile<6,true,4,C,XS,S,false,true,Stream>(in,a.wp6.data()+(size_t)(o/6)*C*6,a.b.data()+o,y+(size_t)o*S+p0+s,0,C);
   apply_fresh<4,2>(in,a.w.data()+(size_t)252*C,a.b.data()+252,y+(size_t)252*S+p0+s,C,XS,S,0,C,true);
  }
 }
}
