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


def rectangles(C, S, O, variant):
    if variant.get('tuned'):
        yield from tuned_rectangles(C,S,O,variant)
        return
    panel, chunk = variant['panel'], variant['KC'] or C
    for start in range(0, S, panel):
        end = min(S, start + panel)
        for kb in range(0, C, chunk):
            ke = min(C, kb + chunk)
            o = 0
            while o + 5 <= O:
                s = start
                while s + 16 <= end:
                    yield o, o + 5, s, s + 16, kb, ke
                    s += 16
                if variant['vector_tails'] and s + 8 <= end:
                    yield o, o + 5, s, s + 8, kb, ke
                    s += 8
                if s < end: yield o, o + 5, s, end, kb, ke
                o += 5
            if variant['vector_tails'] and o < O:
                s = start
                while s + 16 <= end:
                    yield o, O, s, s + 16, kb, ke
                    s += 16
                if s + 8 <= end:
                    yield o, O, s, s + 8, kb, ke
                    s += 8
                if s < end: yield o, O, s, end, kb, ke
            else:
                for channel in range(o, O):
                    s = start
                    while s + 8 <= end:
                        yield channel, channel + 1, s, s + 8, kb, ke
                        s += 8
                    if s < end: yield channel, channel + 1, s, end, kb, ke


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
