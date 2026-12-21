#!/usr/bin/env python3
"""Images traduites en français (sprites et fonds contenant du texte).

Toutes les modifications sont recalculées à partir des fichiers de la ROM
japonaise de l'utilisateur : aucun graphisme du jeu n'est distribué ici.

  * d2_ObjBattleData.bin     « ミス! »          -> « RATÉ! »  (lettres reprises
                                                    des versions européennes
                                                    présentes dans le fichier)
  * d2_ObjNaviMapData.bin    bouton « メニュー » -> « Menu »   (version FR du jeu)
  * d2_ObjCommonData.bin     « NEW »             -> « NOUVEAU » (version FR du jeu)
  * d2_ObjFldMenuTopData.bin « NEW »             -> « NOUVEAU » (version FR du jeu)
  * d2_ObjPastData.bin       « パーティランク »   -> « RANG D'ÉQUIPE »
  * d2_ObjVsTitleData.bin    « パーティランク »   -> « RANG D'ÉQUIPE »
  * battle_bg_switch.chr     « パーティ / スタンバイ » -> « ÉQUIPE / RÉSERVE »
  * d2_SystemData.bin        menu « Changer de monstres » hors combat :
                             ÉQUIPE, RÉSERVE, ENCLOS, MEMBRES, MONSTRES,
                             ÉQUIPE ADV., RÉSERVE ADV.

Chaque fichier n'est modifié que s'il correspond exactement à l'original
japonais (empreinte SHA-1) ; sinon il est laissé tel quel, avec un avertissement.

Usage autonome :  images_vf.py <dossier data de la ROM extraite>
"""
import hashlib
import struct
import sys
from collections import Counter
from pathlib import Path

ORIGINAUX = {
    'd2_ObjBattleData.bin':     'bb0c3d9aa6ffad020dbcdbf4eb8aba88d801f008',
    'd2_ObjNaviMapData.bin':    'e1f9e5ddd8672c658a329528f36e968219a7334b',
    'd2_ObjCommonData.bin':     'a03891e2122ea4dd8e354cd92dac0037664611c6',
    'd2_ObjFldMenuTopData.bin': 'b0356df64e78255345eb48961caa5171e6a2bf76',
    'd2_ObjPastData.bin':       '34df24ae04197ee58548ab17064ac2571946f390',
    'd2_ObjVsTitleData.bin':    'fa88250d4fdb5715bf9c5c4f3d209df469299e5d',
    'battle_bg_switch.chr':     '1e3bcf79d7d3cc061c6abf22f34a05da3e8383d5',
    'd2_SystemData.bin':        '24aae4396da8534b2bd0d0d40bc62b1e34c9ae10',
}

# ── Sprites Nitro (NCER + NCGR) ──────────────────────────────────────────────

_SIZES = {(0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
          (1, 0): (16, 8), (1, 1): (32, 8), (1, 2): (32, 16), (1, 3): (64, 32),
          (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64)}


class Sprites:
    """Conteneur d2_Obj*.bin : sections RECN (cellules) et RGCN (carreaux 4 bpp)."""

    def __init__(self, data: bytes):
        self.d = bytearray(data)
        n = struct.unpack_from('<I', self.d, 0)[0]
        offs = struct.unpack_from('<%dI' % n, self.d, 4)
        sec = {bytes(self.d[o:o + 4]): o for o in offs if self.d[o:o + 4]}
        c = sec[b'RGCN'] + 0x10                                   # bloc RAHC
        _, _, depth, _, _, dsz, doff = struct.unpack_from('<HHIIIII', self.d, c + 8)
        if depth != 3:
            raise ValueError('carreaux non 4 bpp')
        self.gfx = c + 8 + doff
        c = sec[b'RECN'] + 0x10                                   # bloc KBEC
        ncell, attr, coff, mapping = struct.unpack_from('<HHII', self.d, c + 8)
        if mapping != 0:
            raise ValueError('mode de carreaux inattendu')
        self.table = c + 8 + coff
        self.csz = 16 if attr & 1 else 8
        self.oam = self.table + ncell * self.csz
        self.ncell = ncell

    def redirect(self, dst: int, src: int):
        t, s = self.table, self.csz
        self.d[t + dst * s:t + (dst + 1) * s] = self.d[t + src * s:t + (src + 1) * s]

    def geom(self, k: int):
        nb, _, oo = struct.unpack_from('<HHI', self.d, self.table + k * self.csz)
        out = []
        for j in range(nb):
            a0, a1, a2 = struct.unpack_from('<HHH', self.d, self.oam + oo + 6 * j)
            y = a0 & 0xFF; y = y - 256 if y >= 128 else y
            x = a1 & 0x1FF; x = x - 512 if x >= 256 else x
            w, h = _SIZES[((a0 >> 14) & 3, (a1 >> 14) & 3)]
            if a0 & 0x2000 or a1 & 0x3000:
                raise ValueError('OAM 8 bpp ou retourné non géré')
            out.append((x, y, w, h, (a2 & 0x3FF) * 32))
        return out

    def _blocks(self, k):
        g = self.geom(k)
        x0 = min(e[0] for e in g); y0 = min(e[1] for e in g)
        W = max(e[0] + e[2] for e in g) - x0; H = max(e[1] + e[3] for e in g) - y0
        return g, x0, y0, W, H

    def read(self, k):
        g, x0, y0, W, H = self._blocks(k)
        M = [[0] * W for _ in range(H)]
        for x, y, w, h, start in g:
            for ty in range(h // 8):
                for tx in range(w // 8):
                    o = self.gfx + start + (ty * (w // 8) + tx) * 32
                    for py in range(8):
                        for px in range(8):
                            b = self.d[o + py * 4 + px // 2]
                            M[y - y0 + ty * 8 + py][x - x0 + tx * 8 + px] = (b >> 4) if px & 1 else (b & 15)
        return M

    def write(self, k, M):
        g, x0, y0, W, H = self._blocks(k)
        for x, y, w, h, start in g:
            for ty in range(h // 8):
                for tx in range(w // 8):
                    o = self.gfx + start + (ty * (w // 8) + tx) * 32
                    for py in range(8):
                        for px in range(0, 8, 2):
                            X, Y = x - x0 + tx * 8 + px, y - y0 + ty * 8 + py
                            self.d[o + py * 4 + px // 2] = (M[Y][X] & 15) | ((M[Y][X + 1] & 15) << 4)


# ── Petite police capitales, trait de 1 px (dessin original) ────────────────

_GLYPHES = {
    'R': ["###.", "#..#", "#..#", "###.", "#.#.", "#..#"],
    'A': [".##.", "#..#", "#..#", "####", "#..#", "#..#"],
    'N': ["#..#", "##.#", "##.#", "#.##", "#.##", "#..#"],
    'G': [".###", "#...", "#...", "#.##", "#..#", ".###"],
    'D': ["###.", "#..#", "#..#", "#..#", "#..#", "###."],
    'E': ["####", "#...", "###.", "#...", "#...", "####"],
    'Q': [".##.", "#..#", "#..#", "#..#", "#.#.", ".#.#"],
    'U': ["#..#", "#..#", "#..#", "#..#", "#..#", ".##."],
    'I': ["#", "#", "#", "#", "#", "#"],
    'P': ["###.", "#..#", "#..#", "###.", "#...", "#..."],
    'S': [".###", "#...", ".##.", "...#", "...#", "###."],
    'V': ["#..#", "#..#", "#..#", "#..#", ".##.", ".##."],
    'M': ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#"],
    'C': [".###", "#...", "#...", "#...", "#...", ".###"],
    'L': ["#...", "#...", "#...", "#...", "#...", "####"],
    'O': [".##.", "#..#", "#..#", "#..#", "#..#", ".##."],
    'T': ["###", ".#.", ".#.", ".#.", ".#.", ".#."],
    'B': ["###.", "#..#", "###.", "#..#", "#..#", "###."],
    '.': [".", ".", ".", ".", ".", "#"],
    "'": ["#", "#", ".", ".", ".", "."],
    ' ': ["..", "..", "..", "..", "..", ".."],
}
_ACCENTS = {'É': ('E', "..##")}


def _texte(s, haut):
    """Grille 0/1 : 2 lignes d'accent + 6 (ou 8 si haut) lignes de lettres."""
    cols = []
    for i, ch in enumerate(s):
        base, acc = _ACCENTS.get(ch, (ch, None))
        g = _GLYPHES[base]
        if haut:
            g = [g[0], g[1], g[1], g[2], g[3], g[4], g[4], g[5]]
        for x in range(len(g[0])):
            col = [0, 0] + [1 if g[y][x] == '#' else 0 for y in range(len(g))]
            if acc and acc[x] == '#':
                col[0] = 1
            cols.append(col)
        if i < len(s) - 1:
            cols.append([0] * (len(g) + 2))
    return [[c[y] for c in cols] for y in range(len(cols[0]))]


def _contour(mask):
    """0 vide, 1 contour, 2 trait (contour d'1 px tout autour)."""
    H, W = len(mask), len(mask[0])
    out = [[0] * (W + 2) for _ in range(H + 2)]
    for y in range(H):
        for x in range(W):
            if mask[y][x]:
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if out[y + 1 + dy][x + 1 + dx] == 0:
                            out[y + 1 + dy][x + 1 + dx] = 1
    for y in range(H):
        for x in range(W):
            if mask[y][x]:
                out[y + 1][x + 1] = 2
    return out


# ── Modifications ────────────────────────────────────────────────────────────

def _rate(sp: Sprites):
    """Cellule 90 « ミス! » -> « RATÉ! », lettres prises dans ERREUR! (92) et FALTA! (95)."""
    ER, FA = sp.read(92), sp.read(95)
    cols = lambda M, a, b: [[M[y][x] for x in range(a, b + 1)] for y in range(16)]
    R = cols(ER, 7, 13); A = cols(FA, 25, 31); T = cols(FA, 18, 25)
    E = cols(ER, 19, 25); EX = cols(ER, 37, 42)
    corps = [E[r] for r in (0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 13, 14, 15)]
    accent = [[0, 0, 0, 1, 1, 1, 0], [0, 0, 1, 3, 3, 1, 0], [0, 1, 3, 3, 1, 0, 0]]
    lettres = [R, A, T, accent + corps, EX]
    M = [list(r) for r in lettres[0]]
    for g in lettres[1:]:
        for y in range(16):
            M[y][-1] = max(M[y][-1], g[y][0])      # contour partagé
            M[y] += g[y][1:]
    W = len(M[0]); pad = (32 - W) // 2
    sp.write(90, [[0] * pad + r + [0] * (32 - W - pad) for r in M])


def _rang_blanc(sp: Sprites):
    """PastData 151 : texte blanc (2) contour noir (1) sur fond transparent, 64x16."""
    T = _contour(_texte("RANG D'ÉQUIPE", True)); h, w = len(T), len(T[0])
    M = [[0] * 64 for _ in range(16)]; ox = (64 - w) // 2
    for y in range(h):
        for x in range(w):
            M[2 + y][ox + x] = T[y][x]
    sp.write(151, M)


def _rang_vert(sp: Sprites):
    """VsTitle 26 : étiquette verte 80x16, texte en dégradé jaune-rouge, contour f."""
    O = sp.read(26); M = [r[:] for r in O]
    for y in range(2, 14):
        fond = Counter(v for v in O[y][8:72] if v in (5, 6, 7, 8)).most_common(1)[0][0]
        for x in range(3, 77):
            if M[y][x] in (0xF, 1, 2, 3, 4):
                M[y][x] = fond
    deg = {3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2, 9: 3, 10: 3, 11: 4, 12: 4}
    T = _contour(_texte("RANG D'ÉQUIPE", True)); h, w = len(T), len(T[0]); ox = (80 - w) // 2
    for y in range(h):
        for x in range(w):
            if T[y][x] == 1:
                M[2 + y][ox + x] = 0xF
            elif T[y][x] == 2:
                M[2 + y][ox + x] = deg[2 + y]
    sp.write(26, M)


def _onglets(chr_: bytearray):
    """battle_bg_switch.chr : étiquettes 56x16 (carreaux 401-414 / 433-446)."""
    def grille(haut, bas):
        M = [[0] * 56 for _ in range(16)]
        for r, rang in enumerate((haut, bas)):
            for k, t in enumerate(rang):
                for y in range(8):
                    for x in range(8):
                        b = chr_[t * 32 + y * 4 + x // 2]
                        M[r * 8 + y][k * 8 + x] = (b >> 4) if x & 1 else (b & 15)
        return M

    def poser(haut, bas, M):
        for r, rang in enumerate((haut, bas)):
            for k, t in enumerate(rang):
                for y in range(8):
                    for x in range(0, 8, 2):
                        chr_[t * 32 + y * 4 + x // 2] = M[r * 8 + y][k * 8 + x] | (M[r * 8 + y][k * 8 + x + 1] << 4)

    for haut, bas, txt, x0 in ((range(401, 408), range(433, 440), 'ÉQUIPE', 16),
                               (range(408, 415), range(440, 447), 'RÉSERVE', 13)):
        M = grille(haut, bas)
        for y in range(3, 13):
            for x in range(x0, 53):
                if M[y][x] in (4, 0xF):
                    M[y][x] = 0xB
        T = _contour(_texte(txt, False))
        for y in range(len(T)):
            for x in range(len(T[0])):
                if T[y][x]:
                    M[3 + y][x0 + 1 + x] = 0xF if T[y][x] == 1 else 4
        poser(haut, bas, M)


def _etiquettes(chr_: bytearray, haut, bas, zones):
    """Redessine le texte d'étiquettes grises (fond b, texte blanc 4, contour f).
    haut/bas : carreaux des deux rangées ; zones : (texte, x début, x fin, centré)."""
    W = len(haut) * 8
    M = [[0] * W for _ in range(16)]
    for r, rang in enumerate((haut, bas)):
        for k, t in enumerate(rang):
            for y in range(8):
                for x in range(8):
                    b = chr_[t * 32 + y * 4 + x // 2]
                    M[r * 8 + y][k * 8 + x] = (b >> 4) if x & 1 else (b & 15)
    for txt, x0, x1, centre in zones:
        for y in range(3, 13):
            for x in range(x0, x1):
                if M[y][x] in (4, 0xF):
                    M[y][x] = 0xB
        T = _contour(_texte(txt, False)); w = len(T[0])
        if w > x1 - x0 + 1:
            raise SystemExit(f'images_vf : « {txt} » trop long ({w} px pour {x1 - x0 + 1})')
        ox = x0 + (x1 - x0 - w) // 2 if centre else x0 + 1
        for y in range(len(T)):
            for x in range(w):
                if T[y][x]:
                    M[3 + y][ox + x] = 0xF if T[y][x] == 1 else 4
    for r, rang in enumerate((haut, bas)):
        for k, t in enumerate(rang):
            for y in range(8):
                for x in range(0, 8, 2):
                    chr_[t * 32 + y * 4 + x // 2] = M[r * 8 + y][k * 8 + x] | (M[r * 8 + y][k * 8 + x + 1] << 4)


ETIQUETTES_MENU = {          # menu « Changer de monstres » hors combat (d2_SystemData.bin)
    'party':   'ÉQUIPE',
    'standby': 'RÉSERVE',
    'storage': 'ENCLOS',
    'member':  'MEMBRES',
    'ally':    'MONSTRES',
    'foe_party':   'ÉQUIPE ADV.',
    'foe_standby': 'RÉSERVE ADV.',
}


def _menu_changer(data: bytearray):
    """d2_SystemData.bin, section 1 (carreaux 4 bpp) : étiquettes du menu de changement."""
    n = struct.unpack_from('<I', data, 0)[0]
    o = struct.unpack_from('<%dI' % n, data, 4)[1]
    chr_ = memoryview(data)[o:]
    E = ETIQUETTES_MENU
    R = lambda a, n: range(a, a + n)
    _etiquettes(chr_, R(608, 7), R(640, 7), [(E['party'], 16, 53, False)])
    _etiquettes(chr_, R(615, 7), R(647, 7), [(E['standby'], 13, 53, False)])
    _etiquettes(chr_, R(622, 8), R(654, 8), [(E['storage'], 19, 61, False)])
    _etiquettes(chr_, R(688, 7), R(720, 7), [(E['member'], 3, 53, True)])
    _etiquettes(chr_, R(695, 8), R(727, 8), [(E['ally'], 3, 61, True)])
    _etiquettes(chr_, R(736, 16), R(768, 16), [(E['foe_party'], 3, 59, True), (E['foe_standby'], 65, 123, True)])


def _redir(plan):
    def f(sp: Sprites):
        for dst, src in plan.items():
            sp.redirect(dst, src)
    return f


_SPRITES = {
    'd2_ObjBattleData.bin':     ('« RATÉ! »', _rate),
    'd2_ObjNaviMapData.bin':    ('bouton « Menu »', _redir({10: 12})),
    'd2_ObjCommonData.bin':     ('« NOUVEAU »', _redir({37: 65, 38: 66, 39: 67, 62: 65, 63: 66, 64: 67})),
    'd2_ObjFldMenuTopData.bin': ('« NOUVEAU »', _redir({62: 68, 63: 69, 64: 70, 65: 68, 66: 69, 67: 70})),
    'd2_ObjPastData.bin':       ("« RANG D'ÉQUIPE »", _rang_blanc),
    'd2_ObjVsTitleData.bin':    ("« RANG D'ÉQUIPE »", _rang_vert),
}


def apply_images_vf(data_dir, log=print):
    """Applique toutes les images FR dans le dossier data d'une ROM extraite.
    Renvoie le nombre de fichiers modifiés."""
    data_dir = Path(data_dir)
    faits = 0
    log('Images en français :')
    for nom in list(_SPRITES) + ['battle_bg_switch.chr', 'd2_SystemData.bin']:
        p = data_dir / nom
        if not p.is_file():
            log(f'  ATTENTION : {nom} introuvable, ignoré')
            continue
        brut = p.read_bytes()
        if hashlib.sha1(brut).hexdigest() != ORIGINAUX[nom]:
            log(f'  ATTENTION : {nom} ne correspond pas à la ROM japonaise d\'origine, ignoré')
            continue
        if nom == 'battle_bg_switch.chr':
            d = bytearray(brut); _onglets(d); quoi = '« ÉQUIPE / RÉSERVE »'
        elif nom == 'd2_SystemData.bin':
            d = bytearray(brut); _menu_changer(d); quoi = 'menu « Changer de monstres »'
        else:
            quoi, f = _SPRITES[nom]; sp = Sprites(brut); f(sp); d = sp.d
        if len(d) != len(brut):
            raise SystemExit(f'images_vf : taille modifiée pour {nom}')
        p.write_bytes(bytes(d))
        log(f'  {nom} : {quoi}')
        faits += 1
    return faits


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    apply_images_vf(sys.argv[1])
