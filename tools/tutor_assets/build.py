# Cuts the tutor call artwork out of the approved prototype mockup.
# Usage (from this folder, with the mockup saved as img/proto.webp):
#   docker build -t tal-imgtool . && docker run --rm -v "$PWD:/work" tal-imgtool python build.py
# Then copy img/{mira_scene.jpg,mouth_*.png,eyes_closed.png} to mobile/assets/tutor/.
# Boxes used here must match MOUTH_BOX / EYES_BOX in mobile/src/MiraAvatar.tsx.

import cv2, numpy as np
from PIL import Image
im = np.array(Image.open('img/proto.webp').convert('RGB')).astype(np.uint8)
H, W, _ = im.shape
out = im.copy()

# ---- 1. remove speech bubble (fill shape incl. text), vertical interpolation per column
y0, y1, x0, x1 = 235, 515, 140, 715
reg = im[y0:y1, x0:x1].astype(int)
white = (reg[...,0] > 225) & (reg[...,1] > 215) & (reg[...,2] > 215)
m = white.astype(np.uint8) * 255
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
# fill holes (text)
ff = m.copy(); h, w = ff.shape; tmp = np.zeros((h + 2, w + 2), np.uint8)
cv2.floodFill(ff, tmp, (0, 0), 255)
m = m | cv2.bitwise_not(ff)
m = cv2.dilate(m, np.ones((7, 7), np.uint8))
bubble = np.zeros((H, W), np.uint8); bubble[y0:y1, x0:x1] = m
for x in range(x0, x1):
    ys = np.where(bubble[:, x] > 0)[0]
    if len(ys) == 0: continue
    top, bot = ys.min(), ys.max()
    a = out[top - 6:top - 2, x].astype(float).mean(0)
    b = out[bot + 3:bot + 7, x].astype(float).mean(0)
    # if the pixel below is hair (dark), extend the wall colour instead
    if b.sum() < a.sum() * 0.85: b = a
    for y in range(top, bot + 1):
        t = (y - top) / max(1, bot - top)
        out[y, x] = (a * (1 - t) + b * t).astype(np.uint8)
# soften column streaks inside the filled area
blur = cv2.GaussianBlur(out, (9, 9), 0)
mm = cv2.GaussianBlur(bubble, (9, 9), 0)[..., None] / 255.0
out = (out * (1 - mm) + blur * mm).astype(np.uint8)

# ---- 2. yellow "sparkle" strokes
yreg = np.zeros((H, W), np.uint8)
r = im[180:300, 95:210].astype(int)
yel = ((r[..., 0] > 190) & (r[..., 1] > 150) & (r[..., 2] < 130)).astype(np.uint8) * 255
yreg[180:300, 95:210] = cv2.dilate(yel, np.ones((7, 7), np.uint8))
out = cv2.inpaint(out, yreg, 7, cv2.INPAINT_TELEA)

# ---- 2b. phone status bar, close button and score pill from the mockup
ui = np.zeros((H, W), np.uint8)
sb = im[8:75].astype(int).sum(-1)
ui[8:75] = cv2.dilate(((sb > 560) | (sb < 90)).astype(np.uint8) * 255, np.ones((9, 9), np.uint8))
cv2.circle(ui, (80, 147), 50, 255, -1)
cv2.rectangle(ui, (636, 99), (828, 195), 255, -1)
out = cv2.inpaint(out, ui, 11, cv2.INPAINT_TELEA)

TOP, BOTTOM = 0, 1418
Image.fromarray(out[TOP:BOTTOM]).save('img/mira_scene.jpg', quality=90)

# ---- 3. faceless base for mouth / eye frames
skin = np.array([252, 172, 137])
def feature_mask(box, thr=45):
    xa, ya, xb, yb = box
    reg = out[ya:yb, xa:xb].astype(int)
    d = np.abs(reg - skin).sum(-1)
    mk = (d > thr).astype(np.uint8) * 255
    mk = cv2.morphologyEx(mk, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    mk = cv2.dilate(mk, np.ones((7, 7), np.uint8))
    full = np.zeros((H, W), np.uint8); full[ya:yb, xa:xb] = mk
    return full

MOUTH = (385, 920, 500, 1008)
EYES = (262, 764, 594, 894)
mouth_mask = feature_mask(MOUTH)
eye_mask = feature_mask((266, 768, 406, 892)) | feature_mask((460, 766, 592, 890))
bare = cv2.inpaint(out, mouth_mask | eye_mask, 9, cv2.INPAINT_TELEA)

def crop(a, box): xa, ya, xb, yb = box; return a[ya:yb, xa:xb].copy()
def save(a, name): Image.fromarray(a).save('img/' + name)

# mouth frames: squash the real mouth vertically from its top lip
mouth_src = crop(out, MOUTH)
mouth_bare = crop(bare, MOUTH)
mmask = crop(mouth_mask, MOUTH)
for name, k in [('mouth_half.png', 0.62), ('mouth_small.png', 0.34)]:
    f = mouth_bare.copy()
    h = mouth_src.shape[0]
    top = 6  # mouth begins ~10px into the box (y 930)
    nh = int((h - top) * k)
    sq = cv2.resize(mouth_src[top:], (mouth_src.shape[1], nh), interpolation=cv2.INTER_AREA)
    sm = cv2.resize(mmask[top:], (mouth_src.shape[1], nh), interpolation=cv2.INTER_AREA)
    sm = cv2.erode(sm, np.ones((5, 5), np.uint8))
    sm = cv2.GaussianBlur(sm, (3, 3), 0)[..., None] / 255.0
    f[top:top + nh] = (sq * sm + f[top:top + nh] * (1 - sm)).astype(np.uint8)
    save(f, name)
f = mouth_bare.copy()
ox, oy = MOUTH[0], MOUTH[1]
pts = np.array([[(1-t)**2*(398-ox) + 2*(1-t)*t*(442-ox) + t*t*(488-ox), (1-t)**2*(940-oy) + 2*(1-t)*t*(972-oy) + t*t*(932-oy)] for t in np.linspace(0, 1, 40)], np.int32)
cv2.polylines(f, [pts], False, (122, 28, 40), 6, cv2.LINE_AA)
save(f, 'mouth_closed.png')

# eyes closed: happy closed lids
e = crop(bare, EYES); ex, ey = EYES[0], EYES[1]
ink = (40, 18, 52)
for (l, mid, rr, flick) in [((292, 832), (342, 856), (394, 826), ((292, 832), (276, 820))),
                            ((474, 824), (522, 852), (570, 830), ((570, 830), (586, 816)))]:
    curve = []
    for t in np.linspace(0, 1, 30):
        px = (1 - t) ** 2 * l[0] + 2 * (1 - t) * t * mid[0] + t ** 2 * rr[0]
        py = (1 - t) ** 2 * l[1] + 2 * (1 - t) * t * mid[1] + t ** 2 * rr[1] - 8 * (1 - (2 * t - 1) ** 2) * 0
        curve.append([px - ex, py - ey])
    cv2.polylines(e, [np.array(curve, np.int32)], False, ink, 7, cv2.LINE_AA)
    cv2.line(e, (flick[0][0] - ex, flick[0][1] - ey), (flick[1][0] - ex, flick[1][1] - ey), ink, 7, cv2.LINE_AA)
save(e, 'eyes_closed.png')

print('scene', out[TOP:BOTTOM].shape, 'mouth box', MOUTH, 'eyes box', EYES, 'top', TOP)
# preview sheet
prev = out.copy()
Image.fromarray(prev[150:1100]).save('img/check_top.png')
big = lambda a, s: cv2.resize(a, (a.shape[1]*s, a.shape[0]*s), interpolation=cv2.INTER_NEAREST)
row = np.concatenate([big(mouth_src,3), big(crop(bare,MOUTH),3)] + [big(np.array(Image.open('img/'+n).convert('RGB')),3) for n in ['mouth_half.png','mouth_small.png','mouth_closed.png']], 1)
Image.fromarray(row).save('img/check_mouth.png')
Image.fromarray(np.concatenate([crop(out,EYES), e], 0)).save('img/check_eyes.png')

# ---- 4. feathered RGBA overlays
def feather(mask_full, box):
    mk = crop(mask_full, box)
    mk = cv2.dilate(mk, np.ones((9, 9), np.uint8))
    return cv2.GaussianBlur(mk, (9, 9), 0)
ma = feather(mouth_mask, MOUTH)
for n in ['mouth_half.png', 'mouth_small.png', 'mouth_closed.png']:
    rgb = np.array(Image.open('img/' + n).convert('RGB'))
    Image.fromarray(np.dstack([rgb, ma])).save('img/' + n)
ea = feather(eye_mask, EYES)
rgb = np.array(Image.open('img/eyes_closed.png').convert('RGB'))
Image.fromarray(np.dstack([rgb, ea])).save('img/eyes_closed.png')
