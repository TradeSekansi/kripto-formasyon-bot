"""Original, illustrative form shapes; no instrument data or forecast."""
import numpy as np
from .model import NAMES

UPPER="#77b4ff"; LOWER="#e9ad64"; PRICE="#e5edf9"
ENVELOPES={
    "ASC_TRI":(.82,.82,.19,.64),
    "DESC_TRI":(.82,.37,.19,.19),
    "SYM_TRI":(.82,.61,.19,.45),
    "FALL_WEDGE":(.88,.36,.40,.21),
    "RISE_WEDGE":(.60,.82,.14,.70),
    "ASC_CHANNEL":(.55,.88,.12,.45),
    "DESC_CHANNEL":(.88,.55,.45,.12),
    "FLAT_CHANNEL":(.75,.75,.25,.25),
}
def _line(ax,x,y,color,**kwargs):
    ax.plot(x,y,color=color,solid_capstyle="round",**kwargs)

def draw_schematic(ax,kind):
    """Independent reference drawing; never uses price data or extrapolated candles."""
    ax.set_facecolor("#111c2c")
    for sp in ax.spines.values():sp.set_color("#263449")
    ax.set_xticks([]);ax.set_yticks([])
    ax.set_xlim(0,1);ax.set_ylim(0,1.18)
    ax.text(.035,1.10,"FORMASYON ŞEMASI · "+NAMES[kind],color="#eef5ff",fontsize=13,
            fontweight="bold",va="top")
    ax.text(.035,.98,"Temsilî çizim — fiyat tahmini değildir.",color="#94a7c0",fontsize=9,va="top")
    if kind in ENVELOPES:
        u0,u1,l0,l1=ENVELOPES[kind]
        a,z=.12,.92
        _line(ax,[a,z],[u0,u1],UPPER,lw=1.8)
        _line(ax,[a,z],[l0,l1],LOWER,lw=1.8)
        ts=np.linspace(0,1,7)
        y=[u0+(u1-u0)*t if i%2==0 else l0+(l1-l0)*t for i,t in enumerate(ts)]
        _line(ax,a+(z-a)*ts,y,PRICE,lw=2.1,marker="o",markersize=3)
    elif kind in ("BULL_FLAG","BEAR_FLAG"):
        a,z=.39,.92
        mirror=lambda v:np.asarray(v) if kind=="BULL_FLAG" else .98-np.asarray(v)
        u0,u1,l0,l1=.84,.64,.53,.33
        upper=mirror([u0,u1]);lower=mirror([l0,l1])
        _line(ax,[a,z],upper,UPPER if kind=="BULL_FLAG" else LOWER,lw=1.8)
        _line(ax,[a,z],lower,LOWER if kind=="BULL_FLAG" else UPPER,lw=1.8)
        ts=np.linspace(0,1,7)
        ys=[u0+(u1-u0)*t if i%2==0 else l0+(l1-l0)*t for i,t in enumerate(ts)]
        _line(ax,[.08,.16,.23,a],[*mirror([.14,.20,.16]),*mirror([u0])],PRICE,lw=2.1)
        _line(ax,a+(z-a)*ts,mirror(ys),PRICE,lw=2.1,marker="o",markersize=3)
    elif kind in ("DB","DT","HS","IHS"):
        if kind in ("DB","DT"):
            x=[.08,.24,.44,.67,.89];y=[.80,.22,.60,.22,.56]
            if kind=="DT":y=[1-v for v in y]
            neck=y[2];color=UPPER if kind=="DB" else LOWER
            _line(ax,[.24,.92],[neck,neck],color,lw=1.8)
        else:
            x=[.07,.22,.34,.50,.66,.78,.92];y=[.27,.68,.40,.85,.40,.68,.43]
            if kind=="IHS":y=[1-v for v in y]
            neck=y[2];color=LOWER if kind=="HS" else UPPER
            _line(ax,[.22,.92],[neck,neck],color,lw=1.8)
        _line(ax,x,y,PRICE,lw=2.1,marker="o",markersize=3)
    elif kind=="CUP":
        # Rounded U and shallow handle; deliberately stop before any break.
        x=np.linspace(.24,.73,90);y=.25+.51*((x-.485)/.245)**2
        _line(ax,[.07,.15,.24],[.28,.48,.76],PRICE,lw=2.1)
        _line(ax,x,y,PRICE,lw=2.1)
        hx=np.linspace(.73,.92,30);hy=.76-.13*np.sin(np.pi*(hx-.73)/.24)
        _line(ax,hx,hy,PRICE,lw=2.1)
        _line(ax,[.24,.92],[.76,.76],UPPER,lw=1.8)
    else:
        raise ValueError("unsupported form shape")
