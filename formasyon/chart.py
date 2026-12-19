"""Matplotlib chart uses the exact frozen Pattern object + event candle only."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Rectangle
from .card import details, pair, period, price, stamp, structure, STYLES, volume_text
from .model import NAMES,STAGES,utc
from .schematic import draw_schematic

def draw(path,symbol,tf,e,b):
    p=e.pattern; start=max(0,p.start-10); end=e.i
    # Include formation and exact event, not later candles even in a catch-up run.
    x=np.arange(start,end+1); colors=np.where(b.c[x]>=b.o[x],"#2bd3a0","#f46d75")
    bg="#0b1524"
    fig=plt.figure(figsize=(9,11.2),facecolor=bg)
    ax=fig.add_axes([.05,.477,.765,.337],facecolor=bg)
    scheme=fig.add_axes([.645,.827,.315,.078])
    try:
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(color="#243346",lw=.75)
        ax.tick_params(length=0,labelleft=False,colors="#aabbd1",labelsize=13,pad=8)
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
                ax.scatter([i],[real],s=57,facecolors=bg,edgecolors="#ecf4ff" if exact else color,linewidths=1.6,zorder=6)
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
        ax.autoscale_view()
        ax.set_xlim(start-1,end+max(1,len(x)*.025))
        ax.margins(y=.09)
        ticks=np.linspace(start,end,4,dtype=int)
        ax.set_xticks(ticks)
        fmt = slice(2,10) if len(x)>365 else slice(5,10)
        labels=[utc(b.t[i])[fmt].split("-") for i in ticks]
        if tf=="1d":
            ax.set_xticklabels([".".join(reversed(items)) for items in labels])
        else:
            ax.set_xticklabels([stamp(b.t[i]).split("  ·  ")[0][:-5]+" "+stamp(b.t[i]).split("  ·  ")[1][:5] for i in ticks],fontsize=11)
        line_color=colors[-1]
        ax.annotate(price(e.price),xy=(end,e.price),xytext=(1.025,e.price),
                    textcoords=("axes fraction","data"),va="center",ha="left",
                    fontsize=min(15,84/len(price(e.price))),weight="bold",color=bg,
                    bbox=dict(boxstyle="round,pad=.3",fc=line_color,ec="none"),
                    arrowprops=dict(arrowstyle="-",color=line_color,lw=1.8))
        draw_schematic(scheme,p.kind)
        scheme.set_axis_off()
        scheme.set_ylim(0,1)
        for label in scheme.texts:
            label.set_visible(False)

        def put(x,y,value,size,color="#f1f6ff",bold=False,right=False,width=.88):
            item=fig.text(x,y,value,ha="right" if right else "left",va="center",
                          fontsize=size,color=color,weight="bold" if bold else "normal")
            measured=item.get_window_extent(fig.canvas.get_renderer()).width
            if measured>width*fig.bbox.width:
                item.set_fontsize(size*width*fig.bbox.width/measured)

        muted="#aebed2"
        put(.05,.943,pair(symbol),36,bold=True,width=.60)
        put(.95,.943,"Spot · "+period(tf),23,muted,True,True,.26)
        put(.05,.867,NAMES[p.kind],24,bold=True,width=.56)
        fig.add_artist(Rectangle((0,0),1,.412,transform=fig.transFigure,color="#1b1d30",zorder=-1))
        tone=STYLES[e.stage][1]
        label,summary=details(e)
        put(.05,.371,"●  "+STAGES[e.stage],25,tone,True)
        put(.05,.315,summary,27,bold=True)
        for y,name,value in ((.252,"Kapanış",e.price),(.202,label,e.level)):
            put(.05,y,name,20,muted,width=.44)
            put(.95,y,price(value),22,bold=True,right=True,width=.43)
        put(.05,.152,"Hacim (20 mum)",19,muted,width=.44)
        put(.95,.152,volume_text(e.rvol),20,bold=True,right=True,width=.43)
        fig.add_artist(plt.Line2D([.05,.95],[.115,.115],transform=fig.transFigure,color="#404354",lw=1))
        put(.05,.080,structure(p),17,bold=True)
        put(.05,.034,stamp(b.close_t[e.i]+1),15,muted)
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        fig.savefig(path,dpi=250 if len(x)>500 else 135,facecolor=fig.get_facecolor())
    finally: plt.close(fig)
