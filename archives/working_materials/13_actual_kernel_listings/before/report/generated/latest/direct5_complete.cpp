extern "C" __attribute__((noinline)) void direct_5_16(const float* x,const float* w,const float* b,float* y,int C,int S) {
  V8 a0_0=bc(b ? b[0] : 0.0f);
  V8 a0_1=bc(b ? b[0] : 0.0f);
  V8 a1_0=bc(b ? b[1] : 0.0f);
  V8 a1_1=bc(b ? b[1] : 0.0f);
  V8 a2_0=bc(b ? b[2] : 0.0f);
  V8 a2_1=bc(b ? b[2] : 0.0f);
  V8 a3_0=bc(b ? b[3] : 0.0f);
  V8 a3_1=bc(b ? b[3] : 0.0f);
  V8 a4_0=bc(b ? b[4] : 0.0f);
  V8 a4_1=bc(b ? b[4] : 0.0f);
  for(int k=0;k<C;++k) {
    V8 x0=ld(x+(size_t)k*S+0);
    V8 x1=ld(x+(size_t)k*S+8);
    V8 w0=bc(w[(size_t)0*C+k]);
    a0_0=fm(x0,w0,a0_0);
    a0_1=fm(x1,w0,a0_1);
    V8 w1=bc(w[(size_t)1*C+k]);
    a1_0=fm(x0,w1,a1_0);
    a1_1=fm(x1,w1,a1_1);
    V8 w2=bc(w[(size_t)2*C+k]);
    a2_0=fm(x0,w2,a2_0);
    a2_1=fm(x1,w2,a2_1);
    V8 w3=bc(w[(size_t)3*C+k]);
    a3_0=fm(x0,w3,a3_0);
    a3_1=fm(x1,w3,a3_1);
    V8 w4=bc(w[(size_t)4*C+k]);
    a4_0=fm(x0,w4,a4_0);
    a4_1=fm(x1,w4,a4_1);
  }
  st(y+(size_t)0*S+0,a0_0);
  st(y+(size_t)0*S+8,a0_1);
  st(y+(size_t)1*S+0,a1_0);
  st(y+(size_t)1*S+8,a1_1);
  st(y+(size_t)2*S+0,a2_0);
  st(y+(size_t)2*S+8,a2_1);
  st(y+(size_t)3*S+0,a3_0);
  st(y+(size_t)3*S+8,a3_1);
  st(y+(size_t)4*S+0,a4_0);
  st(y+(size_t)4*S+8,a4_1);
}
