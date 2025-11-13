# decode.py

import cv2
import numpy as np
import math
import binascii
from PIL import Image

def build_cell_matrix(img_bgr, cell_size):
    """
    Construire une matrice binaire grid×grid où chaque cellule vaut 1
    si le pixel central est sombre (noir), 0 sinon.
    """
    h, w, _ = img_bgr.shape
    grid = w // cell_size
    mat = [[0]*grid for _ in range(grid)]
    for i in range(grid):
        for j in range(grid):
            x = j*cell_size + cell_size//2
            y = i*cell_size + cell_size//2
            b, g, r = img_bgr[y, x]
            mat[i][j] = 1 if (r<50 and g<50 and b<50) else 0
    return mat

def detect_notch(core, size):
    """
    Détecte la rotation en repérant le petit L noir (5 cellules) dans la matrice recadrée.
    """
    base = [(0,0),(0,1),(0,2),(1,0),(2,0)]
    transforms = {
        0:   lambda i,j: ( i,   j),
        90:  lambda i,j: ( size-1-j,  i),
        180: lambda i,j: ( size-1-i, size-1-j),
        270: lambda i,j: ( j, size-1-i),
    }
    for rot, tf in transforms.items():
        if all(core[tf(i,j)[0]][tf(i,j)[1]] == 1 for (i,j) in base):
            return rot
    return None

def rotate_bgr(img, rot):
    """Tourne l’image BGR de 0/90/180/270°."""
    if   rot ==  90: return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif rot == 180: return cv2.rotate(img, cv2.ROTATE_180)
    elif rot == 270: return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return img

def get_calibration_centers(grid, cell_size, finder, quiet):
    """
    Renvoie les centres (x,y) en px des 3 patches R/G/B sur la rangée de calibration.
    """
    avail = grid - 2*(quiet + finder)
    start = quiet + finder + (avail - 3)//2
    row   = quiet
    return [
        ((start+i)*cell_size + cell_size//2,
         row*cell_size   + cell_size//2)
        for i in range(3)
    ]

def get_data_cells(grid, finder, quiet, logo):
    """
    Liste toutes les cellules libres (hors finders et zone logo).
    """
    cells = []
    tl0 = quiet
    tr0 = grid - quiet - finder
    lc0 = (grid - logo)//2
    lc1 = lc0 + logo
    for r in range(quiet+finder+1, grid-quiet):
        for c in range(quiet, grid-quiet):
            if r<quiet+finder and ((tl0<=c<tl0+finder) or (tr0<=c<tr0+finder)):
                continue
            if lc0<=r<lc1 and lc0<=c<lc1:
                continue
            cells.append((r,c))
    return cells

def attempt_decode_crc(img_rgb, init_cell, init_finder, init_quiet, init_logo, rot):
    """
    Tente de décoder avec l’image tournée de rot degrés.
    Lit le header AVANT calibration, recalcule la grille, applique la calibration,
    lit payload+CRC (en tronquant si nécessaire), vérifie le CRC et décode le texte.
    """
    # 1) réalignement
    img_bgr    = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
    aligned    = rotate_bgr(img_bgr, rot)
    aligned_rgb= cv2.cvtColor(aligned, cv2.COLOR_BGR2RGB)

    # 2) header brut AVANT calibration
    grid0    = aligned_rgb.shape[1] // init_cell
    cells0   = get_data_cells(grid0, init_finder, init_quiet, init_logo)
    hdr_cells= math.ceil(7/3)
    raw_hdr  = bytearray()
    for r,c in cells0[:hdr_cells]:
        x = c*init_cell + init_cell//2
        y = r*init_cell + init_cell//2
        raw_hdr.extend(aligned_rgb[y, x])
    cell_h, finder_h, quiet_h, logo_h, bits_h, hi, lo = raw_hdr[:7]
    msg_len = (hi<<8) | lo

    # 3) recalcul grille & cells réelles
    cell_size     = cell_h
    finder_size   = finder_h
    quiet_zone    = quiet_h
    logo_cell_size= logo_h
    bits_per_cell = bits_h
    grid          = aligned_rgb.shape[1] // cell_size
    cells         = get_data_cells(grid, finder_size, quiet_zone, logo_cell_size)

    # 4) calibration couleur
    (xr,yr),(xg,yg),(xb,yb) = get_calibration_centers(
        grid, cell_size, finder_size, quiet_zone
    )
    r_obs = max(int(aligned_rgb[yr, xr, 0]),1)
    g_obs = max(int(aligned_rgb[yg, xg, 1]),1)
    b_obs = max(int(aligned_rgb[yb, xb, 2]),1)
    gains = np.array([255/r_obs, 255/g_obs, 255/b_obs], dtype=np.float32)
    corr  = np.clip(
        aligned_rgb.astype(np.float32) * gains.reshape((1,1,3)),
        0, 255
    ).astype(np.uint8)

    # 5) lecture payload+CRC (tronque si grille insuffisante)
    total_bytes = 7 + msg_len + 4
    total_cells = math.ceil(total_bytes / bits_per_cell)
    max_cells   = min(total_cells, len(cells))
    raw = bytearray()
    for r,c in cells[:max_cells]:
        x = c*cell_size + cell_size//2
        y = r*cell_size + cell_size//2
        raw.extend(corr[y, x])

    payload  = raw[7:7+msg_len]
    crc_read = int.from_bytes(raw[7+msg_len:7+msg_len+4], 'big')
    crc_calc = binascii.crc32(payload) & 0xFFFFFFFF

    # 6) décodage UTF-8 + validation CRC
    try:
        text = payload.decode('utf-8')
        ok   = (crc_calc == crc_read)
    except:
        text = payload.decode('utf-8', errors='replace')
        ok   = False

    return text, ok, {
        'rotation':        rot,
        'cell_size':       cell_h,
        'finder_size':     finder_h,
        'quiet_zone':      quiet_h,
        'logo_cell_size':  logo_h,
        'bits_per_cell':   bits_h,
        'message_length':  msg_len,
        'crc_read':        crc_read,
        'crc_calc':        crc_calc,
    }

def decode_image_to_message(
        img_path: str,
        cell_size: int,
        finder_size: int,
        quiet_zone: int,
        logo_cell_size: int
) -> tuple[str,bool,dict]:
    """
    Tente d’abord la rotation détectée par notch, puis,
    si échec, brute‐force sur (0,90,180,270).
    """
    # a) charger PIL pour notch detection
    img_pil = Image.open(img_path).convert('RGB')
    pix     = img_pil.load()
    grid0   = img_pil.size[0] // cell_size

    # b) construire matrice binaire pour notch
    mat = [[ 'black' if pix[j*cell_size+cell_size//2, i*cell_size+cell_size//2][0]<50 else 'white'
             for j in range(grid0)] for i in range(grid0)]
    # c) recadrer et détecter notch
    core = [ row[quiet_zone:grid0-quiet_zone]
             for row in mat[quiet_zone:grid0-quiet_zone] ]
    rot  = detect_notch(core, len(core))

    # 1) essai notch
    img_bgr = cv2.imread(img_path)
    img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    if rot is not None:
        try:
            return attempt_decode_crc(
                img_rgb, cell_size, finder_size, quiet_zone, logo_cell_size, rot
            )
        except Exception:
            pass

    # 2) brute-force fallback
    for angle in (0, 90, 180, 270):
        try:
            return attempt_decode_crc(
                img_rgb, cell_size, finder_size, quiet_zone, logo_cell_size, angle
            )
        except Exception:
            continue

    raise RuntimeError("Decoding failed on all rotations")

# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    MSG, OK, INFO = decode_image_to_message(
        "img/output.png", 120, 5, 4, 3
    )
    print("Decoded message:", MSG)
    print("Success:", OK)
    print("Meta:", INFO)
