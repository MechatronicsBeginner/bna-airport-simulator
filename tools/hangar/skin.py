# Smooth closed surface through scattered points: radius over station s and angle th (0 = top), left and right alike.
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from scipy.interpolate import BSpline
class Skin:
    def __init__(k,s,th,r,s0,s1,ns=60,nt=48,ps=3e-3,pt=3e-4,rounds=6,tol=0.012,knots=None):
        k.s0,k.s1,k.ns,k.nt=s0,s1,ns,nt; inner=np.linspace(s0,s1,ns-2) if knots is None else knots; k.ns=len(inner)+2
        k.t=np.r_[[inner[0]]*3,inner,[inner[-1]]*3]
        s=np.r_[s,s]; th=np.r_[th,-th]; r=np.r_[r,r]; B=k.basis(s,th); D=sp.diags([1,-2,1],[0,1,2],shape=(k.ns-2,k.ns)); g=np.convolve(k.t[1:-1],np.ones(3)/3,'valid')[:k.ns]
        h0=np.diff(g); rows=[];cols=[];vals=[]
        for i in range(1,k.ns-1):
            a,b=h0[i-1],h0[i]; rows+=[i-1]*3; cols+=[i-1,i,i+1]; vals+=[2/(a*(a+b)),-2/(a*b),2/(b*(a+b))]
        D=sp.csr_matrix((vals,(rows,cols)),shape=(k.ns-2,k.ns)); w=2*np.pi/nt; E=sp.lil_matrix((nt,nt))
        for j in range(nt): E[j,j]=-2/w**2; E[j,(j+1)%nt]=1/w**2; E[j,(j-1)%nt]=1/w**2
        # a circle has a constant radius, so bending along the angle is what the penalty holds down
        pen=ps*sp.kron(D.T@D,sp.eye(nt))+pt*sp.kron(sp.eye(k.ns),(E.T@E)); wt=np.ones(len(r)); n=len(r)
        for it in range(rounds):
            W=sp.diags(wt); k.c=spsolve((B.T@W@B+pen).tocsc(),B.T@(wt*r)); res=B@k.c-r; tl=max(tol,0.06*0.5**it); wt=1/(1+(res/tl)**4)
        good=wt>.5; k.note=f"kept {good.mean():.0%} of {n//2} points, rms {1000*res[good].std():.1f} mm, worst kept {1000*np.abs(res[good]).max():.0f} mm"; k.res=res[:n//2]; k.wt=wt[:n//2]
    def basis(k,s,th):
        s=np.clip(np.asarray(s,float).ravel(),k.s0,k.s1-1e-9); A=BSpline.design_matrix(s,k.t,3); u=(np.asarray(th,float).ravel()/(2*np.pi)*k.nt)%k.nt; j=np.floor(u).astype(int); f=u-j
        b=np.stack([(1-f)**3/6,(3*f**3-6*f**2+4)/6,(-3*f**3+3*f**2+3*f+1)/6,f**3/6],1); T=sp.csr_matrix((b.ravel(),(np.repeat(np.arange(len(u)),4),((j[:,None]+np.arange(-1,3))%k.nt).ravel())),shape=(len(u),k.nt))
        A=A.tocsr(); rows=np.repeat(np.arange(len(s)),16); Ai=A.indices.reshape(-1,4); Av=A.data.reshape(-1,4); T.sort_indices(); Ti=((j[:,None]+np.arange(-1,3))%k.nt)
        return sp.csr_matrix(((Av[:,:,None]*b[:,None,:]).ravel(),(rows,(Ai[:,:,None]*k.nt+Ti[:,None,:]).ravel())),shape=(len(s),k.ns*k.nt))
    def __call__(k,s,th):
        s,th=np.broadcast_arrays(s,th); return (k.basis(s,th)@k.c).reshape(s.shape)
