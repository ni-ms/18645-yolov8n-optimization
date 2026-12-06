"""Preparation-only schedule model; no native code or performance simulation."""


def course_steps(C, U):
    """Model explicit groups and peeled end, including every formed pointer."""
    k = 0
    while k < C-U:
        yield list(range(k, k+U)), k+U
        k += U
    while k < C:
        yield [k], k+1 if k+1 < C else k
        k += 1


def packed5(w, C, O):
    return [w[(group*5+m)*C+k] for group in range(O//5)
            for k in range(C) for m in range(5)]


def rectangles(C,S,O,v):
    if v.get('block_weight'):
        if (C,S,O) not in {(256,400,256),(384,100,256)}:
            yield from tuned_rectangles(C,S,O,current_variant(C,S,O,v));return
        for p in range(0,S,v['panel']):
            width=min(v['panel'],S-p)
            for kb in range(0,C,v['KC']):
                for s in range(0,width-width%16,16):
                    for o in range(0,O-10,6):yield o,o+6,p+s,p+s+16,kb,kb+v['KC']
                    yield O-10,O,p+s,p+s+16,kb,kb+v['KC']
                if width%16 and kb==0:yield 0,O,p+width-width%16,p+width,0,C
        return
    if (C,S,O) not in FIXED_SHAPES:
        yield from tuned_rectangles(C,S,O,current_variant(C,S,O,v));return
    chunk=(384 if C==384 else 256) if v['KC']==0 else v['KC']
    for p in range(0,S,v['panel']):
        width=min(v['panel'],S-p)
        for kb in range(0,C,chunk):
            ke=min(C,kb+chunk);s=0
            while s+16<=width:
                full=O-6 if v['tail6'] and O%5==1 else O//v['M']*v['M']
                for o in range(0,full,v['M']):yield o,o+v['M'],p+s,p+s+16,kb,ke
                if full<O:yield full,O,p+s,p+s+16,kb,ke
                s+=16
            if s<width:
                for o in range(0,O,10):yield o,min(O,o+10),p+s,p+width,kb,ke


def verify(C, S, O, variant):
    next_channel = [[0] * S for _ in range(O)]
    for o0, o1, s0, s1, kb, ke in rectangles(C, S, O, variant):
        assert 0 <= o0 < o1 <= O and 0 <= s0 < s1 <= S and 0 <= kb < ke <= C
        for o in range(o0, o1):
            for position in range(s0, s1):
                assert next_channel[o][position] == kb
                next_channel[o][position] = ke
    assert all(k == C for row in next_channel for k in row)


def tuned_rectangles(C,S,O,variant):
    M=variant['M'];panel=variant['panel'];chunk=variant['KC'] or C
    for p in range(0,S,panel):
        width=min(panel,S-p);full=width-width%8
        for kb in range(0,C,chunk):
            ke=min(C,kb+chunk)
            if variant.get('spatial_outer'):
                for s in range(0,full,16):
                    for o in range(0,O,M):
                        yield o,min(O,o+M),p+s,p+min(full,s+16),kb,ke
            else:
                for o in range(0,O,M):
                    for s in range(0,full,16):
                        yield o,min(O,o+M),p+s,p+min(full,s+16),kb,ke
            if full<width:
                for o in range(0,O,10):yield o,min(O,o+10),p+full,p+width,kb,ke


FIXED_SHAPES={(256,400,256),(192,1600,64),(512,400,256),(80,400,80),(384,100,256)}


def current_variant(C,S,O,variant):
    v=dict(variant)
    v.update(M=5,KC=0 if (C,S,O)==(384,100,256) else 128 if (C,S,O)==(80,400,80) else 256,
             panel=64,pack_stride=0 if (C,S,O)==(80,400,80) else 80)
    return v

