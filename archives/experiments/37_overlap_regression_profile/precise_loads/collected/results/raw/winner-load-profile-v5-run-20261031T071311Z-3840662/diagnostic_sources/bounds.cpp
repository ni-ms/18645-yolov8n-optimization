// ECE-only read-only range observer; no target entry from this helper is executed.
// Identical frozen class definition and compiler ABI, hidden unused entry points.
#include "../lean_overlap_v2/candidate.cpp"
extern "C" __attribute__((visibility("default"))) int p5_profile_ranges(void*opaque,uint64_t*out,size_t count){
 static_assert(sizeof(uintptr_t)==8&&sizeof(float)==4,"ECE ABI");
 if(!opaque||!out||count!=22)return -1;
 auto&a=*(P5Context*)opaque;if(a.C!=256||a.S!=400||a.O!=256)return -2;
 out[0]=a.C;out[1]=a.S;out[2]=a.O;out[3]=sizeof(P5Context);
 size_t i=4;for(auto*v:{&a.w,&a.b,&a.wp,&a.wp6,&a.wp8,&a.scratch,&a.output_scratch}){out[i++]=(uintptr_t)v->data();out[i++]=v->size()*sizeof(float);}
 out[i++]=(uintptr_t)a.panel_data();out[i++]=(size_t)a.C*80*sizeof(float);out[i++]=(uintptr_t)a.panel_data()+256*80*sizeof(float);out[i++]=(size_t)a.C*80*sizeof(float);return i;
}
