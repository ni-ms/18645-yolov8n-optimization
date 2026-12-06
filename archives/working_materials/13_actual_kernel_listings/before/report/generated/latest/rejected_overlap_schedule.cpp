template<bool Stream> static __attribute__((noinline)) void overlap_primary(P5Context&a,const float*x,float*y){
 constexpr int C=256,S=400,O=256,PS=80,SlotFloats=256*80;
 float*base=a.panel_data();
 pack_four_rows<64>(x,base);
 for(int p=0;p<7;++p){
  const int p0=p*64,width=p<6?64:16;
  const float*in=base+(p%2)*SlotFloats;
  float*next=base+((p+1)%2)*SlotFloats;
  int copied=0;
  for(int s=0;s<width;s+=16){
   for(int o=0;o<252;o+=6){
    fixed_tile<6,true,4,C,PS,S,false,true,Stream>(
      in+s,a.wp6.data()+(size_t)(o/6)*C*6,a.b.data()+o,y+(size_t)o*S+p0+s,0,C);
    if(p+1<7&&copied<256){
     const float*src=x+(size_t)copied*S+(p+1)*64;
     float*dst=next+(size_t)copied*PS;
     if(p+1<6)copy_four_rows_piece<64>(src,dst);
     else copy_four_rows_piece<16>(src,dst);
     copied+=4;
    }
   }
   // Exactly the baseline final four output channels, with ascending fullC FMA.
   apply_fresh<4,2>(in+s,a.w.data()+(size_t)252*C,a.b.data()+252,
                    y+(size_t)252*S+p0+s,C,PS,S,0,C,true);
  }
 }
}
