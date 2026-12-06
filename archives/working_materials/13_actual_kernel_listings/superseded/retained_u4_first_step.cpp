   if constexpr(U>0){
    __m256 x0=_mm256_loadu_ps(x+(size_t)(k+0)*XS+0);
    __m256 x1=_mm256_loadu_ps(x+(size_t)(k+0)*XS+8);
    __m256 q=_mm256_set1_ps(Packed?w[(size_t)(k+0)*M+0]:w[0*C+k+0]);
    a0_0=_mm256_fmadd_ps(x0,q,a0_0);
    a0_1=_mm256_fmadd_ps(x1,q,a0_1);
    q=_mm256_set1_ps(Packed?w[(size_t)(k+0)*M+1]:w[1*C+k+0]);
    a1_0=_mm256_fmadd_ps(x0,q,a1_0);
    a1_1=_mm256_fmadd_ps(x1,q,a1_1);
    q=_mm256_set1_ps(Packed?w[(size_t)(k+0)*M+2]:w[2*C+k+0]);
    a2_0=_mm256_fmadd_ps(x0,q,a2_0);
    a2_1=_mm256_fmadd_ps(x1,q,a2_1);
    q=_mm256_set1_ps(Packed?w[(size_t)(k+0)*M+3]:w[3*C+k+0]);
    a3_0=_mm256_fmadd_ps(x0,q,a3_0);
    a3_1=_mm256_fmadd_ps(x1,q,a3_1);
    q=_mm256_set1_ps(Packed?w[(size_t)(k+0)*M+4]:w[4*C+k+0]);
    a4_0=_mm256_fmadd_ps(x0,q,a4_0);
    a4_1=_mm256_fmadd_ps(x1,q,a4_1);
    q=_mm256_set1_ps(Packed?w[(size_t)(k+0)*M+5]:w[5*C+k+0]);
    a5_0=_mm256_fmadd_ps(x0,q,a5_0);
    a5_1=_mm256_fmadd_ps(x1,q,a5_1);
   }
