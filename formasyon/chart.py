"""Matplotlib chart uses the exact frozen Pattern object + event candle only."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.ticker import FuncFormatter
from .model import NAMES,STAGES,utc
from .schematic import draw_schematic

def draw(path,symbol,tf,e,b):
    p=e.pattern; start=max(0,p.start-10); end=e.i
    # Include formation and exact event, not later candles even in a catch-up run.
    x=np.arange(start,end+1); colors=np.where(b.c[x]>=b.o[x],"#2bd3a0","#f46d75")
    # One portrait photo: actual candles + volume above, illustrative form below.
    fig=plt.figure(figsize=(9,10.2),facecolor="#0d1421")
    grid=fig.add_gridspec(3,1,height_ratios=(5.0,1.0,2.4),hspace=.24)
    ax=fig.add_subplot(grid[0]); vol=fig.add_subplot(grid[1],sharex=ax)
    scheme=fig.add_subplot(grid[2])
    # Keep the two market panels close while leaving room before the schematic.
    ax.tick_params(labelbottom=False)
    try:
        for a in (ax,vol):
            a.set_facecolor("#111c2c"); a.tick_params(colors="#b2bfd1",labelsize=9)
            a.grid(color="#263449",alpha=.65,linewidth=.65)
            for sp in a.spines.values(): sp.set_color("#253449")
            a.yaxis.tick_right()
        ax.add_collection(LineCollection([[(i,b.l[i]),(i,b.h[i])] for i in x],colors=colors,linewidths=.35 if len(x)>500 else .9))
        bodies=[]
        for i in x:
            a,bod=sorted((b.o[i],b.c[i])); bod=max(bod,a+(b.h[i]-b.l[i])*.025,e.price*1e-10+a)
            bodies.append([(i-.32,a),(i+.32,a),(i+.32,bod),(i-.32,bod)])
        ax.add_collection(PolyCollection(bodies,facecolors=colors,edgecolors=colors,linewidths=0 if len(x)>500 else .45))
        formation_start=p.anchors[1] if p.kind.endswith("FLAG") else p.start
        ax.axvspan(formation_start,p.end,color="#6884b2",alpha=.075)
        # Frozen geometry ends at the final structural pivot. A dashed projection is
        # not part of the fit and stops at the first break, not the later retest.
        projection_end=e.breakout_i if e.breakout_i is not None else e.i
        reversal=p.kind in ("HS","IHS","DT","DB","CUP")
        for high,line,color,label in ((True,p.upper,"#77b4ff","Direnç"),(False,p.lower,"#e9ad64","Destek")):
            if line is None: continue
            direction=1 if high else -1
            structural=not reversal or direction in p.directions
            if reversal:
                label="Boyun / kırılım çizgisi" if structural else "Yapı geçersizlik seviyesi"
                # Invalidation is not a fitted trendline. Show only from the pivot
                # where it is defined. In particular, cup handle is not the cup floor.
                if not structural:
                    lo=max(formation_start,min(line.touches))
                    if p.kind=="CUP":lo=p.anchors[3]
                    ax.plot([lo,projection_end],[line.at(lo),line.at(projection_end)],color=color,lw=1.1,ls=":",label=label)
                    continue
                lo=max(formation_start,min(line.touches))
            else:
                lo=formation_start
            vals=line.at(np.array([lo,p.end]))
            if np.all(vals>0):
                ax.plot([lo,p.end],vals,color=color,lw=1.75,label=label)
            if projection_end>p.end:
                vals=line.at(np.array([p.end,projection_end]))
                if np.all(vals>0):ax.plot([p.end,projection_end],vals,color=color,lw=1.25,ls="--",alpha=.85)
            # Touch markers sit on REAL wick extrema, not on the projected line.
            for i in line.touches:
                if not lo<=i<=p.end:continue
                real=b.h[i] if high else b.l[i]; fitted=line.at(i)
                exact=abs(real-fitted)<=max(abs(real)*1e-10,1e-12)
                if not exact:
                    ax.plot([i,i],[real,fitted],color=color,lw=.65,alpha=.8,ls=":")
                ax.scatter([i],[real],s=26,facecolors=color if exact else "#111c2c",edgecolors=color,zorder=6)
        if p.kind.endswith("FLAG"):
            i,j=p.anchors[:2];d=1 if p.kind=="BULL_FLAG" else -1
            ys=[b.l[i],b.h[j]] if d==1 else [b.h[i],b.l[j]]
            ax.plot([i,j],ys,color="#a7bbdc",alpha=.9,lw=1.25,ls=":",label="Direk")
        if reversal:
            ys=[]
            for j,i in enumerate(p.anchors):
                if p.kind=="CUP": high=j in (0,2)
                elif p.kind in ("DT","HS"): high=j%2==0
                else: high=j%2==1
                ys.append(b.h[i] if high else b.l[i])
            # Mark real pivots. A cup is NOT represented by a fictitious V/curve.
            if p.kind=="CUP":
                ax.scatter(p.anchors,ys,color="#a7bbdc",s=20,zorder=7)
            else:
                ax.plot(p.anchors,ys,color="#a7bbdc",alpha=.7,lw=1.15,ls=":",marker="o",markersize=3)
        if e.breakout_i is not None and e.i>e.breakout_i:
            ax.plot([e.breakout_i,e.i],[e.level,e.level],color="#f5ce79",ls="--",lw=1.1,label="Sabit kırılım seviyesi")
        else:
            ax.scatter([e.i],[e.level],s=32,c="#f5ce79",marker="_",zorder=7,label="Olay seviyesi")
        ax.axvline(e.i,color="#9caec9",ls=":",lw=1.0)
        ax.scatter([e.i],[e.price],s=65,c="#2bd3a0" if e.direction==1 else "#f46d75",marker="^" if e.direction==1 else "v",zorder=8)
        ax.autoscale_view(); ax.set_xlim(start-.8,end+2)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v:.7g}"))
        vol.bar(x,b.v[x],color=colors,width=.65,alpha=.7)
        vol.set_ylabel("Hacim",color="#a7bbdc",fontsize=9)
        ticks=np.unique(np.linspace(start,end,6,dtype=int)); vol.set_xticks(ticks)
        vol.set_xticklabels([utc(b.t[i])[5:16].replace("T"," ") for i in ticks],fontsize=8)
        ax.legend(facecolor="#111c2c",edgecolor="#263449",labelcolor="#b2bfd1",fontsize=8,loc="upper left")
        draw_schematic(scheme,p.kind)
        fig.text(.07,.962,f"{symbol}  ·  {tf.upper()}   |   {NAMES[p.kind]}",color="#eef5ff",fontsize=18,fontweight="bold")
        grade={"BASIC":"  |  4 temas","MULTI":"  |  5+ temas"}.get(p.contact_grade,"")
        fig.text(.07,.93,f"{STAGES[e.stage]}  ·  {e.price:.9g}  |  Seviye: {e.level:.9g}"+grade,color="#9dbde9",fontsize=11)
        fig.text(.07,.902,"GERÇEK MUM GRAFİĞİ  ·  Düz: formasyon  |  Kesik: uzantı  |  Nokta: temas",color="#94a7c0",fontsize=9)
        fig.text(.07,.022,f"{utc(b.close_t[e.i]+1)[:16].replace('T',' ')} UTC  •  Kapanmış mumlar",color="#94a7c0",fontsize=9)
        fig.subplots_adjust(left=.07,right=.85,top=.883,bottom=.055)
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        fig.savefig(path,dpi=250 if len(x)>500 else 135,facecolor=fig.get_facecolor())
    finally: plt.close(fig)
