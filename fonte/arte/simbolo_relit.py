# Redesenho em alta resolução do símbolo do Britannia Relit (sol de 8 raios com lua crescente),
# a partir do logotipo do site. Uso: python simbolo_relit.py <saida.png> [tamanho]
import math, sys
from PIL import Image, ImageDraw, ImageChops
saida = sys.argv[1]; tam = int(sys.argv[2]) if len(sys.argv) > 2 else 512
COR = (233, 164, 73)
S = 4 * tam; u = S / 31.0          # o símbolo ocupa ~±15 unidades
cx = cy = S / 2
img = Image.new('L', (S, S), 0); d = ImageDraw.Draw(img)
r0, r1, w = 8.6 * u, 13.6 * u, 2.4 * u
for k in range(8):
    a = math.radians(-90 + 45 * k)
    p0 = (cx + r0 * math.cos(a), cy + r0 * math.sin(a)); p1 = (cx + r1 * math.cos(a), cy + r1 * math.sin(a))
    d.line([p0, p1], fill=255, width=int(w))
    for p in (p0, p1):
        d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=255)
mx, my, R = cx - 0.2 * u, cy - 0.8 * u, 6.1 * u
lua = Image.new('L', (S, S), 0); ImageDraw.Draw(lua).ellipse([mx - R, my - R, mx + R, my + R], fill=255)
cx1, cy1, R1 = mx + 2.6 * u, my - 2.1 * u, 5.3 * u
corte = Image.new('L', (S, S), 0); ImageDraw.Draw(corte).ellipse([cx1 - R1, cy1 - R1, cx1 + R1, cy1 + R1], fill=255)
img = ImageChops.lighter(img, ImageChops.subtract(lua, corte))
out = Image.new('RGBA', (S, S), COR + (0,)); out.putalpha(img)
out.resize((tam, tam), Image.LANCZOS).save(saida)
print('ok', saida)
