"""Causal pattern recognition. All prices, confirmation dates and levels are closed-bar data."""
from itertools import combinations
from dataclasses import replace
import numpy as np
from .model import Bars, Config, Pivot, Line, Pattern, Event

def atr_series(b, n):
    prev=np.r_[b.c[0],b.c[:-1]]
    tr=np.maximum(b.h-b.l,np.maximum(abs(b.h-prev),abs(b.l-prev)))
    out=np.full(len(b),np.nan)
    if len(b)>=n:
        out[n-1]=tr[:n].mean()
        for i in range(n,len(b)): out[i]=(out[i-1]*(n-1)+tr[i])/n
    return out

def confirmed_pivots(b, cfg):
    """Each pivot first becomes available at index i + right. No endpoint extrapolation."""
    left, right = cfg.pivot_left, cfg.pivot_right
    width = left + right + 1
    if len(b) < width:
        return
    # First occurrence wins ties, matching the strict left and inclusive right tests.
    window = np.lib.stride_tricks.sliding_window_view
    highs = window(b.h, width).argmax(axis=1) == left
    lows = window(b.l, width).argmin(axis=1) == left
    for j in np.flatnonzero(highs ^ lows):
        i = int(j) + left
        high = bool(highs[j])
        yield Pivot(i, float(b.h[i] if high else b.l[i]), high, i + right)


def between(a,b):
    return Line(a.i,a.value,(b.value-a.value)/(b.i-a.i),(a.i,b.i))

def horizontal(p, value=None, touches=None):
    return Line(p.i,p.value if value is None else float(value),0.0,touches or (p.i,))

# A small floating-point allowance is NOT a trading tolerance.
def _eps(price):
    return max(1e-12, float(np.max(np.abs(price)))*1e-10)

def _line_clear(b,line,start,end,atr,cfg,high,wick=True):
    if end<start: return True
    x=np.arange(start,end+1)
    y=line.at(x)
    if np.any(y<=0): return False
    body=np.maximum(b.o[x],b.c[x]) if high else np.minimum(b.o[x],b.c[x])
    gap=(y-body) if high else (body-y)
    if gap.min() < -_eps(y): return False
    if wick:
        extreme=b.h[x] if high else b.l[x]
        gap=(y-extreme) if high else (extreme-y)
        if gap.min() < -cfg.penetration_atr*atr-_eps(y): return False
    return True

def _line_options(b,pivots,start,end,atr,cfg,high):
    """Enumerate actual confirmed wick-anchor pairs, not regression lines."""
    side=[p for p in pivots if p.high==high]
    if len(side)<2: return []
    x=np.arange(start,end+1)
    data=b.h[x] if high else b.l[x]
    span=max(end-start,1)
    options=[]
    for a,z in combinations(side,2):
        if z.i-a.i < max(4,span*.22): continue
        line=between(a,z)
        if not _line_clear(b,line,start,end,atr,cfg,high): continue
        touches=tuple(q.i for q in side if abs(line.at(q.i)-q.value)<=cfg.touch_atr*atr)
        if len(touches)<2 or touches[-1]-touches[0]<max(4,span*.22): continue
        line=Line(line.i,line.value,line.slope,touches)
        y=line.at(x)
        gap=y-data if high else data-y
        cover=(touches[-1]-touches[0])/span
        contact_error=float(np.mean([abs(line.at(q.i)-q.value)/atr for q in side if q.i in touches]))
        wick_error=float(np.maximum(-gap,0).sum()/atr)
        residual=float(np.maximum(gap,0).mean()/atr)
        # Rank balance and geometry; no subsequent price return is used.
        score=len(touches)+cover-contact_error-.5*wick_error
        options.append((line,score,cover,contact_error,wick_error,residual))
    return sorted(options,key=lambda z:(z[1],-z[-1]),reverse=True)

def fitted_line(b,pivots,start,end,atr,cfg,high):
    """Public single-line helper. Envelopes use the joint optimiser below."""
    options=_line_options(b,pivots,start,end,atr,cfg,high)
    return options[0][0] if options else None

def _joint_envelope(b,w,s,e,t,a,cfg):
    """Evaluate every admissible upper/lower pair in the bounded pivot window."""
    ups=_line_options(b,w,s,e,a,cfg,True)
    lows=_line_options(b,w,s,e,a,cfg,False)
    best=None;best_rank=None;span=max(e-s,1)
    for up,us,uc,ue,uw,ur in ups:
        for lo,ls,lc,le,lw,lr in lows:
            if up.at(t)<=lo.at(t): continue
            if not _line_clear(b,up,e+1,t,a,cfg,True) or not _line_clear(b,lo,e+1,t,a,cfg,False): continue
            cls=classify_envelope(up,lo,s,e,a)
            if cls is None: continue
            contacts=sorted([(i,1) for i in up.touches]+[(i,-1) for i in lo.touches])
            # True oscillation between boundaries, not two isolated clusters.
            alternations=sum(x[1]!=y[1] for x,y in zip(contacts,contacts[1:]))
            if alternations<3: continue
            # Both endpoints of the selected window must be represented by contacts.
            if contacts[0][0]-s>.22*span or e-contacts[-1][0]>.22*span: continue
            score=us+ls+.5*min(uc,lc)+.25*min(len(up.touches),len(lo.touches))
            # Compactness is only a tie-breaker; fitted bodies must always be clear.
            rank=(score,alternations,-(ur+lr))
            if best_rank is None or rank>best_rank:
                best_rank=rank;best=(up,lo,cls,score)
    return best

# Shape thresholds use formation width, not volatility in isolation.
# ATR is used only to reject tiny/degenerate structures.
HORIZONTAL_WIDTH = .10
PARALLEL_WIDTH = .15
CONTRACTION_WIDTH = .20

def classify_envelope(upper,lower,start,end,atr):
    span=end-start
    if span<1 or not np.isfinite(atr) or atr<=0: return None
    w0=upper.at(start)-lower.at(start); w1=upper.at(end)-lower.at(end)
    if not np.isfinite(w0+w1) or min(w0,w1)<.65*atr or w0<1.4*atr: return None
    u=upper.slope*span/w0; l=lower.slope*span/w0
    ratio=w1/w0
    # Disjoint width regimes. A 15–20% contraction or a widening structure
    # is deliberately unclassified instead of being forced into a channel.
    tol=1e-10
    def trend(x):
        return 0 if abs(x)<=HORIZONTAL_WIDTH+tol else (1 if x>0 else -1)
    us,ls=trend(u),trend(l)
    if ratio<=1-CONTRACTION_WIDTH+tol:
        return {(0,1):("ASC_TRI",(1,)),(-1,0):("DESC_TRI",(-1,)),
                (-1,1):("SYM_TRI",(1,-1)),(-1,-1):("FALL_WEDGE",(1,)),
                (1,1):("RISE_WEDGE",(-1,))}.get((us,ls))
    if abs(ratio-1)<=PARALLEL_WIDTH+tol:
        return {(0,0):("FLAT_CHANNEL",(1,-1)),(1,1):("ASC_CHANNEL",(1,-1)),
                (-1,-1):("DESC_CHANNEL",(1,-1))}.get((us,ls))
    return None

def _valid_at_birth(b, pattern, t, cfg):
    # The fitted region and confirmation tail must not cut a candle body.
    # Necklines are structural boundaries; the cup handle invalidation is not the cup floor.
    envelope=pattern.kind in {"ASC_TRI","DESC_TRI","SYM_TRI","FALL_WEDGE","RISE_WEDGE",
        "ASC_CHANNEL","DESC_CHANNEL","FLAT_CHANNEL","BULL_FLAG","BEAR_FLAG"}
    start=pattern.anchors[1] if pattern.kind.endswith("FLAG") else pattern.start
    if envelope:
        for high,line in ((True,pattern.upper),(False,pattern.lower)):
            if line is None or not _line_clear(b,line,start,t,pattern.atr,cfg,high): return False
        if pattern.upper.at(t)<=pattern.lower.at(t): return False
    else:
        for d in pattern.directions:
            line=pattern.trigger(d)
            if line is None or not _line_clear(b,line,start,t,pattern.atr,cfg,d==1): return False
    # Confirmation tail must not already have a close beyond a trigger or invalidation.
    for d in (1,-1):
        line=pattern.trigger(d)
        if line is None: continue
        for j in range(pattern.end+1,t+1):
            if d*(b.c[j]-line.at(j))>cfg.break_atr*pattern.atr: return False
    return True

def _reversals(b,p,t,a,cfg):
    out=[]
    if len(p)>=3:
        x,y,z=p[-3:]
        span=z.i-x.i
        if cfg.min_span<=span<=cfg.max_span and x.high==z.high and x.high!=y.high:
            d=-1 if x.high else 1
            depth=min(d*(y.value-x.value),d*(y.value-z.value))
            # neckline is the INTERMEDIATE pivot, not either bottom/top.
            prior_i=max(0,x.i-10)
            prior=d*(b.c[prior_i]-b.c[x.i])
            if abs(x.value-z.value)<=min(.85*a,.25*depth) and depth>=1.5*a and prior>=.45*a:
                neck=horizontal(y)
                invalid=horizontal(x, min(x.value,z.value) if d==1 else max(x.value,z.value),(x.i,z.i))
                out.append(Pattern("DB" if d==1 else "DT",x.i,z.i,t,(d,),
                    neck if d==1 else invalid,invalid if d==1 else neck,a,(x.i,y.i,z.i),3+min(depth/a,4)))
    if len(p)>=5:
        x,y,h,z,w=p[-5:]
        if x.high==h.high==w.high and y.high==z.high and x.high!=y.high:
            d=-1 if x.high else 1
            span=w.i-x.i
            neck=between(y,z)
            head_depth=min(d*(x.value-h.value),d*(w.value-h.value))
            shoulders=abs(x.value-w.value)
            symmetry=(h.i-x.i)/max(w.i-h.i,1)
            prior=d*(b.c[max(0,x.i-10)]-b.c[x.i])
            if (cfg.min_span<=span<=cfg.max_span and head_depth>=.6*a
                and shoulders<=1.1*a and .35<=symmetry<=2.8 and prior>=.45*a
                and min(d*(neck.at(x.i)-x.value),d*(neck.at(w.i)-w.value))>=.8*a
                and abs(neck.slope)*span<=2*a):
                invalid=horizontal(h)
                out.append(Pattern("IHS" if d==1 else "HS",x.i,w.i,t,(d,),
                    neck if d==1 else invalid,invalid if d==1 else neck,a,
                    tuple(o.i for o in (x,y,h,z,w)),5+min(head_depth/a,3)))
    return out

def _flag(b,p,w,upper,lower,t,a,cfg):
    # Pole terminates at first consolidation pivot. Earlier opposite swing is its base.
    start=w[0].i; end=w[-1].i
    if not 5<=end-start<=35: return None
    preceding=[q for q in p if q.i<start and q.high!=w[0].high and start-q.i<=30]
    if not preceding: return None
    pole=preceding[-1]; d=1 if w[0].high else -1
    move=d*(w[0].value-pole.value)
    if move<3.0*a: return None
    segment=b.l[start:end+1] if d==1 else b.h[start:end+1]
    retrace=(w[0].value-segment.min()) if d==1 else (segment.max()-w[0].value)
    us=upper.slope*(end-start)/a; ls=lower.slope*(end-start)/a
    if not .08*move<=retrace<=.55*move: return None
    if d*us>.35 or d*ls>.35 or max(abs(us),abs(ls))>move/a*.75: return None
    if abs(us-ls)>.9: return None
    return Pattern("BULL_FLAG" if d==1 else "BEAR_FLAG",pole.i,end,t,(d,),upper,lower,a,
                   (pole.i,)+tuple(q.i for q in w),6+len(upper.touches)+len(lower.touches))

def _envelopes(b,p,t,a,cfg):
    out=[]
    # A cap on pivot windows/pairs bounds computation, while testing multiple scales.
    for count in (4,5,6,8,10):
        if len(p)<count: continue
        w=p[-count:]; s=w[0].i; e=w[-1].i
        if not cfg.min_span<=e-s<=cfg.max_span: continue
        pair=_joint_envelope(b,w,s,e,t,a,cfg)
        if pair is None: continue
        u,l,cls,score=pair
        flag=_flag(b,p,w,u,l,t,a,cfg) if "CHANNEL" in cls[0] else None
        if flag is not None:
            out.append(flag); continue
        out.append(Pattern(cls[0],s,e,t,cls[1],u,l,a,tuple(q.i for q in w),
                           score+min((e-s)/30,2)))
    return out

def _rounded_cup(b,left,right,atr,depth):
    span=right-left
    # Require an observable prior advance, not a small rebound after a large decline.
    lookback=min(40,max(10,span//2))
    first=max(0,left-lookback)
    if left-first<10 or b.c[left]-b.c[first]<max(1.5*atr,.45*depth):
        return False
    bottom=left+int(np.argmin(b.c[left:right+1]))
    if not .25*span<=bottom-left<=.75*span: return False
    gaps=[]
    for rim in (left,right):
        side_depth=b.c[rim]-b.c[bottom]
        if side_depth<=0: return False
        idx=np.arange(min(rim,bottom),max(rim,bottom)+1)
        x=np.abs(idx-bottom)/abs(rim-bottom)
        y=(b.c[idx]-b.c[bottom])/side_depth
        # A straight-sided V has y=x; rounded sides spend longer low.
        gap=float(np.mean(x-y))
        if gap<.06 or np.mean(y<=.25)<.33: return False
        gaps.append(gap)
    return min(gaps)>=.06 and np.mean(gaps)>=.09

def _cups(b,p,t,a,cfg):
    # Last handle low; search multiple confirmed rim/bottom/rim combinations.
    if len(p)<4 or p[-1].high: return []
    handle=p[-1]; out=[]
    for right in reversed(p[-5:-1]):
        if not right.high or not 4<=handle.i-right.i<=30: continue
        earlier=[x for x in p if 20<=right.i-x.i and handle.i-x.i<=cfg.max_span and x.high]
        for left in earlier[-4:]:
            segment=b.l[left.i:right.i+1]; bi=left.i+int(np.argmin(segment))
            span=right.i-left.i
            if not .25*span<=bi-left.i<=.75*span: continue
            rim=max(left.value,right.value); depth=rim-b.l[bi]
            if depth<2.8*a or abs(left.value-right.value)>min(1.1*a,.25*depth): continue
            retrace=rim-handle.value
            if not .12*depth<=retrace<=.50*depth: continue
            if not _rounded_cup(b,left.i,right.i,a,depth): continue
            # Handle must not already cross rim before its confirmation.
            if np.max(b.h[right.i+1:handle.i+1])>rim+.20*a: continue
            u=horizontal(left,rim,(left.i,right.i)); l=horizontal(handle)
            out.append(Pattern("CUP",left.i,handle.i,t,(1,),u,l,a,
                       (left.i,bi,right.i,handle.i),5+min(depth/a,4)))
    return out

def candidates(b,p,t,a,cfg):
    if not np.isfinite(a) or a<=0: return []
    found=_reversals(b,p,t,a,cfg)+_envelopes(b,p,t,a,cfg)+_cups(b,p,t,a,cfg)
    return [q for q in found if cfg.min_span <= q.end-q.start <= cfg.max_span and _valid_at_birth(b,q,t,cfg)]

def _overlap(a,b):
    return max(0,min(a.end,b.end)-max(a.start,b.start)+1)/max(1,max(a.end-a.start+1,b.end-b.start+1))

def _same_structure(a,b,d):
    if a.kind!=b.kind or _overlap(a,b)<.60: return False
    tol=.65*max(a.atr,b.atr)
    # Compare at both ends of the overlap and at confirmation, including the opposite boundary.
    for x in (max(a.start,b.start),min(a.end,b.end),max(a.born,b.born)):
        if abs(a.trigger(d).at(x)-b.trigger(d).at(x))>tol: return False
        aa,bb=a.trigger(-d),b.trigger(-d)
        if aa is not None and bb is not None and abs(aa.at(x)-bb.at(x))>tol: return False
    return True

def _same_event_level(a,b):
    if a.i!=b.i or a.direction!=b.direction: return False
    delta=abs(a.level-b.level)
    if delta<=_eps(np.array([a.level,b.level])): return True
    # Nested structures may be valid on several scales, but an overlapping
    # consolidation at the same nearby trigger is still one breakout event.
    x,y=a.pattern,b.pattern
    overlap=max(0,min(x.end,y.end)-max(x.start,y.start)+1)
    ratio=overlap/max(1,min(x.end-x.start+1,y.end-y.start+1))
    return ratio>=.60 and delta<=.35*max(a.atr,b.atr)

def _merge_events(events):
    """Group competing labels at the same observed breakout, keeping other scales.
    All alternatives remain frozen and auditable; none receives a second event.
    """
    groups=[]
    for ev in sorted(events,key=lambda e:(-e.pattern.quality,e.pattern.kind,e.pattern.anchors)):
        for j,primary in enumerate(groups):
            if _same_event_level(ev,primary):
                groups[j]=replace(primary,alternatives=primary.alternatives+(ev.pattern,))
                break
        else: groups.append(ev)
    return groups

def _rvol(b,t):
    if t<20: return None
    mean=float(b.v[t-20:t].mean())
    return float(b.v[t]/mean) if mean>0 else None

def _event(b,p,t,d,stage,level,a,bi=None,origin=None,alternatives=()):
    return Event(p,t,d,stage,float(level),float(b.c[t]),float(a),_rvol(b,t),
                 float(d*(b.c[t]-level)/max(a,1e-12)),bi,origin,alternatives)

def scan(b:Bars,cfg=Config()):
    """Sequential replay. A pattern is frozen at birth and only eligible next closed bar."""
    b.validate()
    if len(b)<max(cfg.atr_len+21,cfg.min_span+cfg.pivot_right+2): return []
    atr=atr_series(b,cfg.atr_len)
    streams = {}
    settings = [cfg]
    for radius, floor in ((12,181), (36,366), (72,501)):
        if cfg.max_span >= floor and len(b) > floor + radius:
            settings.append(replace(cfg, pivot_left=radius, pivot_right=radius,
                                    min_span=max(cfg.min_span, floor)))
    for layer in settings:
        history = []
        for pivot in confirmed_pivots(b, layer):
            streams.setdefault(pivot.confirmed, []).append((layer, history, pivot))
    active=[]; pending=[]; events=[]; seen=set(); emitted=[]
    for t in range(1,len(b)):
        a=float(atr[t-1]) # all breakout thresholds use preceding ATR
        if not np.isfinite(a) or a<=0: continue
        # After breakout, track fixed level. Failure before retest (conservative).
        next_pending=[]
        for p,d,bi,level,ba,origin,alternatives in pending:
            if t-bi>cfg.retest_wait: continue
            distance=d*(b.c[t]-level)
            wick=(b.l[t]-level)*d if d==1 else (b.h[t]-level)*d
            if distance < -cfg.fail_atr*ba or wick < -cfg.retest_max_depth*ba:
                events.append(_event(b,p,t,d,"FAILED",level,a,bi,origin,alternatives)); continue
            if t>bi and wick<=cfg.retest_atr*ba and distance>=0:
                events.append(_event(b,p,t,d,"RETEST",level,a,bi,origin,alternatives)); continue
            next_pending.append((p,d,bi,level,ba,origin,alternatives))
        pending=next_pending
        keep=[]; broken=[]; near_events=[]
        for p,near_sent in active:
            if t-p.born>cfg.expiry: continue
            if p.upper and p.lower and p.upper.at(t)<=p.lower.at(t): continue
            # A one-sided structure is no longer valid if its opposite structural
            # boundary is pierced before breakout (e.g. a new lower low after DB).
            # In strict geometry the opposite wick may not cross, even when its
            # close recovers. The breakout-side wick remains a projection/sweep.
            if len(p.directions)==1:
                d=p.directions[0]; opposite=p.trigger(-d)
                if opposite is not None:
                    level=opposite.at(t)
                    outside=level-b.l[t] if d==1 else b.h[t]-level
                    if outside>cfg.penetration_atr*p.atr+_eps(np.array([level])): continue
            hit=False; invalid=False; close_nears=[]
            for d in (1,-1):
                line=p.trigger(d)
                if line is None: continue
                level=line.at(t); prevlevel=line.at(t-1)
                if min(level,prevlevel)<=0: invalid=True; continue
                dist=d*(b.c[t]-level); prev=d*(b.c[t-1]-prevlevel)
                gap=cfg.break_atr*p.atr
                if d not in p.directions:
                    if dist>gap: invalid=True
                    continue
                if dist>gap:
                    hit=True # even if crossing happened before eligibility, retire
                    if t>=max(cfg.atr_len+20,cfg.min_span+cfg.pivot_right+1) and prev<=gap and (d==1 or cfg.side=="both"):
                        closepos=(b.c[t]-b.l[t])/max(b.h[t]-b.l[t],1e-12)
                        closepos=closepos if d==1 else 1-closepos
                        body=d*(b.c[t]-b.o[t])
                        rv=_rvol(b,t)
                        stage=("EXTENDED" if dist/a>cfg.max_extension_atr else
                               "BREAK" if rv is not None and rv>=cfg.rvol_min and closepos>=.65 and body>0
                               else "WEAK")
                        broken.append(_event(b,p,t,d,stage,level,a,t))
                    continue
                if t>=max(cfg.atr_len+20,cfg.min_span+cfg.pivot_right+1) and -cfg.near_atr*a<=dist<=0 and d not in near_sent and (d==1 or cfg.side=="both"):
                    # Near events are only emitted once per frozen structure/direction.
                    close_nears.append(_event(b,p,t,d,"NEAR",level,a))
            if not hit and not invalid:
                for ev in close_nears:
                    near_events.append(ev); near_sent=near_sent|{ev.direction}
                keep.append((p,near_sent))
        active=keep
        events.extend(_merge_events(near_events))
        # Deduplicate by actual breakout geometry and level, not by name alone.
        eligible=[]
        for ev in broken:
            if any(ev.direction==dd and t-bt<=cfg.expiry and _same_structure(ev.pattern,old,dd)
                   for old,dd,bt in emitted): continue
            eligible.append(ev)
        emitted_classes=set()
        for ev in _merge_events(eligible):
            p=ev.pattern; d=ev.direction
            if (p.kind,d) in emitted_classes: continue
            emitted_classes.add((p.kind,d))
            events.append(ev)
            pending.append((p,d,t,ev.level,a,ev.stage,ev.alternatives))
            emitted.extend((q,d,t) for q in (p,)+ev.alternatives)
        emitted=[x for x in emitted if t-x[2]<=cfg.expiry]
        # Only now admit pivots that become known at the current close.
        if t not in streams:
            continue
        found = []
        for layer, piv, pivot in streams[t]:
            piv[:] = [q for q in piv if pivot.i - q.i <= layer.max_span]
            if not piv:
                piv.append(pivot)
            elif piv[-1].high == pivot.high:
                if (pivot.value <= piv[-1].value if pivot.high else pivot.value >= piv[-1].value):
                    continue
                piv[-1] = pivot
            elif abs(pivot.value-piv[-1].value) >= layer.min_move_atr*a:
                piv.append(pivot)
            else:
                continue
            found.extend(candidates(b, piv, t, float(atr[t]), layer))
        for p in sorted(found,key=lambda p:-p.quality):
            key=p.key(b)
            if key in seen: continue
            seen.add(key)
            # Keep an earlier eligible equivalent geometry frozen; don't refit it.
            if any(any(d in old.directions and _same_structure(p,old,d) for d in p.directions)
                   for old,_ in active): continue
            if len(active)<24: active.append((p,set()))
    return events
