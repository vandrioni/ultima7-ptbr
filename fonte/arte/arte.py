import math, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

D = r'C:\Games\Ultima\Relit_PtBr\data'
SRC = r'C:\Games\Ultima\relit_src'
SP = os.path.dirname(os.path.abspath(__file__))
SAIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SP, 'arte.png')
W, H = 1920, 1080
F = r'C:\Windows\Fonts'
VERDE, AMARELO, AZUL = (0, 156, 59), (255, 223, 0), (0, 39, 118)
OURO = (232, 196, 92)

def fonte(nome, tam): return ImageFont.truetype(os.path.join(F, nome), tam)

# ---------- fundo: mapas ----------
def regiao(pasta, z, cxt, cyt, w, h, mar=(8, 14, 30)):
    ppt = 2 ** (z - 4); n = 96 >> (7 - z)
    x0 = int(cxt * ppt - w / 2); y0 = int(cyt * ppt - h / 2)
    im = Image.new('RGB', (w, h), mar)
    for col in range(x0 // 256, (x0 + w) // 256 + 1):
        for row in range(y0 // 256, (y0 + h) // 256 + 1):
            p = os.path.join(D, pasta, str(z), str(col), f'{n - 1 - row}.png')
            if os.path.exists(p):
                im.paste(Image.open(p).convert('RGB'), (col * 256 - x0, row * 256 - y0))
    return im

esq = Image.new('RGB', (W, H)); esq.paste(regiao('mapa_kx', 6, 870, 1380, 1200, H), (0, 0))       # Britain
dir_ = Image.new('RGB', (W, H)); dir_.paste(regiao('mapa_si', 6, 1000, 1800, 1200, H), (W - 1200, 0))  # Fawn
masc = Image.new('L', (W, H)); md = ImageDraw.Draw(masc)
for x in range(W):   # 255 = mapa da esquerda
    t = (x - 760) / 400
    md.line([(x, 0), (x, H)], fill=int(255 * (1 - max(0, min(1, t)))))
fundo = Image.composite(esq, dir_, masc)
fundo = ImageEnhance.Color(fundo).enhance(0.6)
fundo = ImageEnhance.Brightness(fundo).enhance(0.62)
# tinta: verde à esquerda, azul à direita
tinta = Image.new('RGB', (W, H))
td = ImageDraw.Draw(tinta)
for x in range(W):
    t = x / (W - 1)
    c = tuple(int(VERDE[i] * (1 - t) + AZUL[i] * t) for i in range(3))
    td.line([(x, 0), (x, H)], fill=c)
fundo = Image.blend(fundo, tinta, 0.22)
# vinheta
vin = Image.new('L', (W, H), 0)
vd = ImageDraw.Draw(vin)
for i in range(60):
    a = int(255 * min(1, 0.35 + 0.65 * (i / 60) ** 1.5))
    vd.rounded_rectangle([i * 9, i * 5, W - i * 9, H - i * 5], radius=200, outline=None, fill=a)
vin = vin.filter(ImageFilter.GaussianBlur(60))
fundo = Image.composite(fundo, Image.new('RGB', (W, H), (2, 6, 10)), vin)
arte = fundo.convert('RGBA')
esc = Image.new('RGBA', (W, H), (0, 0, 0, 0))   # sombra suave atrás do título e dos textos
ed = ImageDraw.Draw(esc)
ed.ellipse([380, 20, W - 380, 290], fill=(0, 0, 0, 120))
ed.ellipse([330, 640, W - 330, 830], fill=(0, 0, 0, 140))
arte.alpha_composite(esc.filter(ImageFilter.GaussianBlur(50)))

# ---------- losango da bandeira ----------
cam = Image.new('RGBA', (W, H), (0, 0, 0, 0))
cd = ImageDraw.Draw(cam)
cx, cy = W // 2, 470
los = [(cx - 700, cy), (cx, cy - 400), (cx + 700, cy), (cx, cy + 400)]
cd.polygon(los, fill=AMARELO + (26,))
cd.line(los + [los[0]], fill=OURO + (110,), width=3)
cd.ellipse([cx - 245, cy - 245, cx + 245, cy + 245], fill=AZUL + (120,))
cd.ellipse([cx - 245, cy - 245, cx + 245, cy + 245], outline=(255, 255, 255, 60), width=2)
arte.alpha_composite(cam.filter(ImageFilter.GaussianBlur(1)))

def cola(img, x, y, sombra=True, brilho=None):
    if brilho:
        g = Image.new('RGBA', img.size, brilho + (0,))
        g.putalpha(img.getchannel('A'))
        pad = 40
        gg = Image.new('RGBA', (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
        gg.alpha_composite(g, (pad, pad))
        gg = gg.filter(ImageFilter.GaussianBlur(18))
        a = gg.getchannel('A').point(lambda v: min(255, v * 3))
        gg.putalpha(a)
        arte.alpha_composite(gg, (x - pad, y - pad))
    if sombra:
        s = Image.new('RGBA', img.size, (0, 0, 0, 0))
        s.putalpha(img.getchannel('A').point(lambda v: v * 0.8))
        pad = 20
        ss = Image.new('RGBA', (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
        ss.alpha_composite(s, (pad, pad))
        ss = ss.filter(ImageFilter.GaussianBlur(6))
        arte.alpha_composite(ss, (x - pad + 4, y - pad + 6))
    arte.alpha_composite(img, (x, y))

def escala_alt(img, alt):
    return img.resize((round(img.width * alt / img.height), alt), Image.LANCZOS)

# ---------- título ----------
u7 = escala_alt(Image.open(os.path.join(SRC, 'data/frame/ultima7.png')).convert('RGBA'), 128)
cola(u7, (W - u7.width) // 2, 48)
bg = escala_alt(Image.open(os.path.join(SRC, 'data/frame/blackgate.png')).convert('RGBA'), 50)
si = escala_alt(Image.open(os.path.join(SRC, 'data/frame/serpentisle.png')).convert('RGBA'), 50)
sep = 70
tot = bg.width + sep + si.width
x = (W - tot) // 2
cola(bg, x, 200); cola(si, x + bg.width + sep, 200)
d = ImageDraw.Draw(arte)
d.regular_polygon((x + bg.width + sep // 2, 226, 9), 4, fill=OURO)

# ---------- ankh ----------
ank = Image.open(os.path.join(SP, 'ico_ptbr.png')).convert('RGBA')
bb = ank.getbbox(); ank = ank.crop(bb)
ank = escala_alt(ank, 330)
cola(ank, (W - ank.width) // 2, cy - 165 + 10, brilho=(255, 240, 190))

# ---------- textos ----------
def texto_centro(y, txt, fnt, cor, espac=0, sombra=True):
    larg = sum(fnt.getlength(c) for c in txt) + espac * (len(txt) - 1)
    x = (W - larg) / 2
    camada = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(camada)
    xx = x
    for c in txt:
        dd.text((xx, y), c, font=fnt, fill=cor)
        xx += fnt.getlength(c) + espac
    if sombra:
        s = camada.copy(); s.putalpha(camada.getchannel('A'))
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sh.putalpha(camada.getchannel('A').point(lambda v: v * 0.9))
        sh = sh.filter(ImageFilter.GaussianBlur(5))
        arte.alpha_composite(sh, (3, 5))
    arte.alpha_composite(camada)

texto_centro(668, 'EM PORTUGUÊS DO BRASIL', fonte('GARABD.TTF', 66), (247, 214, 92), espac=6)
texto_centro(752, 'traduzido e dublado', fonte('GARAIT.TTF', 44), (235, 235, 225), espac=1)

# ---------- faixa de baixo: Exult + Relit + Brasil ----------
faixa = Image.new('RGBA', (W, 170), (0, 0, 0, 0))
fd = ImageDraw.Draw(faixa)
fd.rectangle([0, 0, W, 170], fill=(0, 0, 0, 120))
fd.line([(0, 0), (W, 0)], fill=OURO + (150,), width=2)
fd.line([(0, 169), (W, 169)], fill=OURO + (150,), width=2)
arte.alpha_composite(faixa, (0, 838))

# Exult: o logotipo do jogo (pixel art), sem o ankh
lg = Image.open(os.path.join(SP, 'ankh_relit.png')).convert('RGB')
px = lg.load()
ys = [y for y in range(lg.height) if any(px[x, y][2] > 60 and px[x, y][2] > px[x, y][1] + 20 for x in range(lg.width))]
# separa as linhas do texto EXULT (a maior faixa contínua de baixo)
blocos = []; ini = ys[0]; ant = ys[0]
for y in ys[1:]:
    if y != ant + 1: blocos.append((ini, ant)); ini = y
    ant = y
blocos.append((ini, ant))
y0, y1 = max(blocos, key=lambda b: b[1] - b[0])
ex = lg.crop((0, y0, lg.width, y1 + 1))
ex = ex.crop(Image.eval(ex.convert('L'), lambda v: 255 if v > 25 else 0).getbbox())
exa = ex.convert('RGBA'); a = exa.load()
for yy in range(exa.height):
    for xx in range(exa.width):
        r, g, b, _ = a[xx, yy]
        a[xx, yy] = (r, g, b, 0 if max(r, g, b) < 25 else 255)
print('exult', exa.size)
exa = exa.resize((exa.width * 2, exa.height * 2), Image.NEAREST)

sol = Image.open(os.path.join(SP, 'simbolo_relit.png')).convert('RGBA')   # sol e lua do Britannia Relit (simbolo_relit.py)
sol = escala_alt(sol.crop(sol.getchannel('A').getbbox()), 92)
marca = escala_alt(Image.open(os.path.join(SRC, 'data/frame/relit.png')).convert('RGBA'), 60)
ESP_SOL = 26
relit = Image.new('RGBA', (sol.width + ESP_SOL + marca.width, max(sol.height, marca.height)), (0, 0, 0, 0))

# bandeira do Brasil (Lei 5.700: 20x14 módulos)
def bandeira(larg):
    M = larg / 20; Hh = round(14 * M); S = 4
    im = Image.new('RGBA', (larg * S, Hh * S), VERDE + (255,))
    dd = ImageDraw.Draw(im); m = M * S
    dd.polygon([(1.7 * m, 7 * m), (10 * m, 1.7 * m), (18.3 * m, 7 * m), (10 * m, 12.3 * m)], fill=AMARELO)
    dd.ellipse([6.5 * m, 3.5 * m, 13.5 * m, 10.5 * m], fill=AZUL)
    # faixa branca: arcos de raio 8 e 8,5 com centro em (8, 14), recortada pelo círculo
    fx = Image.new('L', im.size, 0); fdd = ImageDraw.Draw(fx)
    fdd.ellipse([(8 - 8.5) * m, (14 - 8.5) * m, (8 + 8.5) * m, (14 + 8.5) * m], fill=255)
    fdd.ellipse([(8 - 8) * m, (14 - 8) * m, (8 + 8) * m, (14 + 8) * m], fill=0)
    circ = Image.new('L', im.size, 0); ImageDraw.Draw(circ).ellipse([6.5 * m, 3.5 * m, 13.5 * m, 10.5 * m], fill=255)
    fx = ImageChops.multiply(fx, circ)
    im.paste((255, 255, 255, 255), mask=fx)
    estrelas = [(7.0, 7.0, .17), (7.45, 8.35, .2), (6.85, 8.05, .1), (7.65, 9.05, .12), (7.95, 8.75, .1), (7.25, 9.35, .08),
                (8.05, 9.9, .17), (9.85, 8.05, .13), (9.95, 9.45, .17), (9.35, 8.85, .12), (10.5, 8.6, .12), (10.2, 9.05, .07),
                (12.15, 6.05, .15), (11.5, 7.65, .1), (12.1, 7.95, .1), (11.3, 9.4, .1), (11.8, 9.6, .1), (11.5, 9.95, .09),
                (12.8, 8.3, .17), (13.0, 7.65, .1), (13.2, 8.05, .09), (12.9, 8.85, .1), (13.1, 9.25, .09), (12.65, 9.55, .09),
                (12.3, 9.85, .09), (12.55, 10.05, .08), (10.0, 10.2, .09)]
    for ex_, ey, r in estrelas:
        dd.regular_polygon((ex_ * m, ey * m, r * m), 5, rotation=0, fill=(255, 255, 255))
    # ORDEM E PROGRESSO ao longo do arco
    fnt = ImageFont.truetype(os.path.join(F, 'arialbd.ttf'), max(8, int(0.36 * m)))
    txt = 'ORDEM E PROGRESSO'
    raio = 8.25 * m; ccx, ccy = 8 * m, 14 * m
    ls = [fnt.getlength(c) for c in txt]; total = sum(ls)
    ang0 = math.atan2(-(14 - 6.1) * m, (10 - 8) * m)   # meio do texto perto do centro do círculo
    ang = ang0 + (total / 2) / raio
    for c, l in zip(txt, ls):
        ang -= (l / 2) / raio
        px_, py_ = ccx + raio * math.cos(ang), ccy + raio * math.sin(ang)
        g = Image.new('RGBA', (int(l) + 8, int(0.6 * m) + 8), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((4, 4), c, font=fnt, fill=VERDE + (255,))
        rot = math.degrees(-(ang + math.pi / 2))
        g = g.rotate(rot, resample=Image.BICUBIC, expand=True)
        im.alpha_composite(g, (int(px_ - g.width / 2), int(py_ - g.height / 2)))
        ang -= (l / 2) / raio
    return im.resize((larg, Hh), Image.LANCZOS)

band = bandeira(150)

fmais = fonte('GARABD.TTF', 72)
def mais():
    g = Image.new('RGBA', (60, 90), (0, 0, 0, 0)); ImageDraw.Draw(g).text((30, 45), '+', font=fmais, fill=OURO, anchor='mm')
    return g
itens = [exa, mais(), relit, mais(), band]
gap = 44
tot = sum(i.width for i in itens) + gap * (len(itens) - 1)
x = (W - tot) // 2
for it in itens:
    y = 838 + (170 - it.height) // 2
    if it is exa:
        cola(it, x, y, brilho=(225, 232, 255))
    elif it is band:
        sh = Image.new('RGBA', (it.width + 40, it.height + 40), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([20, 20, 20 + it.width, 20 + it.height], fill=(0, 0, 0, 170))
        arte.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)), (x - 20 + 4, y - 20 + 5))
        arte.alpha_composite(it, (x, y))
        ImageDraw.Draw(arte).rectangle([x - 1, y - 1, x + it.width, y + it.height], outline=(255, 255, 255, 90))
    elif it is relit:
        cola(sol, x, y + (it.height - sol.height) // 2, brilho=(255, 170, 60))
        cola(marca, x + sol.width + ESP_SOL, y + (it.height - marca.height) // 2 + 3)
    else:
        cola(it, x, y)
    x += it.width + gap

# ---------- rodapé ----------
texto_centro(1030, 'Relit PtBr 2.0   ·   tradução e dublagem por Vinoni   ·   github.com/vandrioni/ultima7-ptbr',
             fonte('GARA.TTF', 27), (205, 205, 195), espac=1)

arte.convert('RGB').save(SAIDA, quality=95)
arte.convert('RGB').resize((W // 2, H // 2), Image.LANCZOS).save(os.path.join(SP, 'previa.png'))
print('ok', SAIDA)
