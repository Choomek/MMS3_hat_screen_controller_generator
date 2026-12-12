import sys
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
def crop(src,dst,cx,cy,half_w,half_h,dpi=600,ox=668,oy=572,x0=80,y0=90):
    k=dpi/200.0; s=11.71*k
    im=Image.open(src)
    px=lambda x: int(ox*k+(x-x0)*s); py=lambda y: int(oy*k+(y-y0)*s)
    box=(px(cx-half_w),py(cy-half_h),px(cx+half_w),py(cy+half_h))
    c=im.crop(box)
    if c.size[0]>1600: c=c.resize((1600,int(c.size[1]*1600/c.size[0])))
    c.save(dst)
if __name__=='__main__':
    a=sys.argv; crop(a[1],a[2],float(a[3]),float(a[4]),float(a[5]),float(a[6]))
