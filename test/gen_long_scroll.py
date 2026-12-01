"""ORIGINAL abstract 44-page test comic for cr-v84 continuous-scroll memory/blank-page tests.
Every page is colourful mid-tone art with no large white areas, so an all-white sample means a blank page.
Pages alternate between a tall shape (0.571, base render gets capped on iPad -> AI really runs)
and a regular comic shape (0.65, already sharp at screen size -> AI skips).
Output: ../testpdfs/Long_Scroll_01.pdf"""
import os, io, colorsys
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','testpdfs','Long_Scroll_01.pdf')
FT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
N=44
def page(i,w,h):
    im=Image.new('RGB',(w,h)); d=ImageDraw.Draw(im)
    hue=(i*0.137)%1
    for y in range(0,h,6):
        r,g,b=colorsys.hsv_to_rgb((hue+y/h*0.25)%1,0.65,0.55+0.25*(y/h))
        d.rectangle([0,y,w,y+6],fill=(int(r*255),int(g*255),int(b*255)))
    for k in range(9):
        r,g,b=colorsys.hsv_to_rgb((hue+0.5+k*0.05)%1,0.7,0.45)
        x0=(k*97+i*31)%(w-140); y0=(k*173+i*59)%(h-160)
        d.ellipse([x0,y0,x0+130,y0+150],fill=(int(r*255),int(g*255),int(b*255)),outline=(20,20,20),width=4)
    for x in range(0,w,40): d.line([x,0,x+h//3,h],fill=(30,30,30),width=2)
    f=ImageFont.truetype(FT,90); t=str(i+1); tw=d.textlength(t,font=f)
    d.rectangle([(w-tw)/2-20,h/2-70,(w+tw)/2+20,h/2+50],fill=(40,40,60))
    d.text(((w-tw)/2,h/2-60),t,font=f,fill=(250,220,90))
    return im
os.makedirs(os.path.dirname(OUT),exist_ok=True)
c=canvas.Canvas(OUT)
for i in range(N):
    w,h=(600,1050) if i%2==0 else (600,923)
    im=page(i,w//2,h//2)   # soft scan: half the page's point size
    buf=io.BytesIO(); im.save(buf,format='JPEG',quality=80); buf.seek(0)
    c.setPageSize((w,h)); c.drawImage(ImageReader(buf),0,0,width=w,height=h); c.showPage()
c.save(); print('wrote',OUT)
