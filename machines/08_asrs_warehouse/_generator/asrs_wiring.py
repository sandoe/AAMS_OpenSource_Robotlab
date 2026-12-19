"""Continuous harness centre lines in machine mm, including both chain interiors."""
import math

def chain(start,end,length):
 r=17; crown=(length+start+end-math.pi*r)/2
 n=max(1,math.ceil(abs(crown-start)/8))
 pts=[(start+(crown-start)*i/n,r) for i in range(n+1)]
 pts += [(crown+r*math.sin(math.pi*i/32),r*math.cos(math.pi*i/32)) for i in range(1,33)]
 n=max(1,math.ceil(abs(crown-end)/8))
 return pts+[(crown+(end-crown)*i/n,-r) for i in range(1,n+1)]

def routes(cx=140,zt=150,yf=0):
 source=[(62,258,24),(62,258,19),(28,250,19),(28,150,19),(44,130,23),(52,116,23)]
 x=[(u,v+99,23) for u,v in chain(52,cx,346)]
 bridge=[(cx,82,23),(cx-35,70,23),(cx-35,17,45),(cx-22,17,62)]
 z=[(cx-22,v,u) for u,v in chain(62,zt-10,250)]
 trunk=source+x[1:]+bridge[1:]+z[1:]
 return {
 'X motor': source[:4]+[(12,145,20),(-48,145,20),(-48,42,48),(-44,42,48)],
 'X MIN':source[:4]+[(12,145,20),(12,12,20),(26,12,19)],
 'X MAX':source[:4]+[(28,140,19),(394,140,19),(394,12,19),(384,12,19)],
 'IO IR':source[:3]+[(390,250,19),(390,175,19),(390,175,115),(372,175,115)],
 'Y motor':trunk+[(cx,-17,zt-10),(cx+28,28,zt-10),(cx+28,80,zt-24),(cx+23,103,zt-24)],
 'Y MIN':trunk+[(cx,-17,zt-10),(cx-24,28,zt-7),(cx-24,63,zt+3),(cx-22,63,zt+3)],
 'Y MAX':trunk+[(cx,-17,zt-10),(cx+25,28,zt-7),(cx+25,155,zt+3),(cx+14,155,zt+3)],
 'Fork IR':trunk+[(cx,-17,zt-10),(cx+26,28,zt-7),(cx+26,130,zt-7),(cx+14,155+yf,zt-5),(cx,155+yf,zt+1)],
 'Z motor':source+x[1:]+bridge+[(cx-34,17,80),(cx-34,17,350),(cx,17,370),(cx,42,368)],
 'Z MIN':source+x[1:]+bridge+[(cx-30,30,55)],
 'Z MAX':source+x[1:]+bridge+[(cx-34,17,80),(cx-34,17,327),(cx-30,30,327)],
 }
