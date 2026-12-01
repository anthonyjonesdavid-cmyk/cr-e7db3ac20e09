"""Two short issues in one series, for Width-mode next-issue scroll tests."""
import os, io, colorsys
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
HERE=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(HERE,'..','testpdfs')
FT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
N=5
def page(issue,i,w,h):
    im=Image.new('RGB',(w,h)); d=ImageDraw.Draw(im)
    hue=(0.12 if issue==1 else 0.58)+i*0.07
    for y in range(0,h,6):
        r,g,b=colorsys.hsv_to_rgb((hue+y/h*0.2)%1,0.7,0.5+0.3*(y/h))
        d.rectangle([0,y,w,y+6],fill=(int(r*255),int(g*255),int(b*255)))
    for k in range(6):
        r,g,b=colorsys.hsv_to_rgb((hue+0.4+k*0.08)%1,0.65,0.5)
        x0=(k*110+i*40)%(w-160); y0=(k*150+i*70)%(h-180)
        d.ellipse([x0,y0,x0+140,y0+140],fill=(int(r*255),int(g*255),int(b*255)),outline=(20,20,20),width=4)
    f=ImageFont.truetype(FT,64)
    label=f'Width Next 0{issue}  ·  {i+1}'
    tw=d.textlength(label,font=f)
    d.rectangle([(w-tw)/2-16,h/2-50,(w+tw)/2+16,h/2+40],fill=(30,30,45))
    d.text(((w-tw)/2,h/2-44),label,font=f,fill=(250,230,90))
    return im
os.makedirs(OUT,exist_ok=True)
for issue in (1,2):
    path=os.path.join(OUT,f'Width_Next_0{issue}.pdf')
    c=canvas.Canvas(path)
    for i in range(N):
        w,h=600,920
        im=page(issue,i,w,h)
        buf=io.BytesIO(); im.save(buf,format='JPEG',quality=85); buf.seek(0)
        c.setPageSize((w,h)); c.drawImage(ImageReader(buf),0,0,width=w,height=h); c.showPage()
    c.save(); print('wrote',path)
