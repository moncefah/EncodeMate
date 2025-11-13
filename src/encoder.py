import os
import math
import binascii
from PIL import Image, ImageDraw

# Couleurs de calibration (R, G, B)
REFERENCE_COLORS = [
    (255, 0, 0),
    (0, 255, 0),
    (0, 0, 255),
]

def draw_finder(draw: ImageDraw.Draw, row: int, col: int, size: int, px: int):
    x0, y0 = col*px, row*px
    L = size*px
    draw.rectangle([x0, y0, x0+L, y0+L], fill="black")
    draw.rectangle([x0+px, y0+px, x0+(size-1)*px, y0+(size-1)*px], fill="white")
    draw.rectangle([x0+2*px, y0+2*px, x0+(size-2)*px, y0+(size-2)*px], fill="black")

def prepare_data(message: str,
                 cell_size: int,
                 finder_size: int,
                 quiet_zone: int,
                 logo_cell_size: int,
                 bits_per_cell: int = 3) -> bytearray:
    """
    Prépare header + message + CRC32, avec padding final.
    Header (7 octets):
      [cell_size, finder_size, quiet_zone, logo_cell_size, bits_per_cell, len_hi, len_lo]
    Puis message UTF-8, puis CRC32 (4 octets big-endian).
    """
    msg_bytes = message.encode('utf-8')
    length    = len(msg_bytes)
    header = bytearray([
        cell_size   & 0xFF,
        finder_size & 0xFF,
        quiet_zone  & 0xFF,
        logo_cell_size & 0xFF,
        bits_per_cell  & 0xFF
    ])
    header.extend(length.to_bytes(2, 'big'))
    buf = header + msg_bytes
    # CRC32 sur le seul message
    crc = binascii.crc32(msg_bytes) & 0xFFFFFFFF
    buf.extend(crc.to_bytes(4, 'big'))
    # padding pour multiple de bits_per_cell
    pad = (-len(buf)) % bits_per_cell
    if pad:
        buf.extend(b'\x00' * pad)
    return buf

def encode_message_to_image(
        message: str,
        cell_size: int,
        finder_size: int,
        quiet_zone: int,
        logo_path: str = None,
        logo_cell_size: int = 0,
        bits_per_cell: int = 3
) -> Image.Image:
    # 1) Prépare le flux de données
    data = prepare_data(message, cell_size, finder_size,
                        quiet_zone, logo_cell_size, bits_per_cell)
    n_cells     = len(data) // bits_per_cell
    rows_needed = math.ceil(n_cells / finder_size)
    grid        = 2*(quiet_zone + finder_size) + max(rows_needed, logo_cell_size)
    px          = cell_size

    img  = Image.new("RGB", (grid*px, grid*px), (240,240,240))
    draw = ImageDraw.Draw(img)

    # 2) Draw finders
    draw_finder(draw, quiet_zone, quiet_zone, finder_size, px)
    draw_finder(draw, quiet_zone, grid-quiet_zone-finder_size, finder_size, px)
    draw_finder(draw, grid-quiet_zone-finder_size, quiet_zone, finder_size, px)

    # 3) Calibration patches
    row_rgb   = quiet_zone
    avail     = grid - 2*(quiet_zone + finder_size)
    start_col = quiet_zone + finder_size + (avail - len(REFERENCE_COLORS))//2
    for i, col in enumerate(REFERENCE_COLORS):
        x0 = (start_col+i)*px; y0 = row_rgb*px
        draw.rectangle([x0, y0, x0+px, y0+px], fill=col)

    # 4) Collecte cellules utiles
    cells = []
    row_start = quiet_zone + finder_size + 1
    tl, tr    = quiet_zone, grid-quiet_zone-finder_size
    lc0 = (grid-logo_cell_size)//2; lc1 = lc0+logo_cell_size
    for r in range(row_start, grid-quiet_zone):
        for c in range(quiet_zone, grid-quiet_zone):
            if (r < quiet_zone+finder_size and
                    (tl<=c<tl+finder_size or tr<=c<tr+finder_size)):
                continue
            if lc0<=r<lc1 and lc0<=c<lc1:
                continue
            cells.append((r,c))

    # 5) Écriture des données
    for idx in range(n_cells):
        chunk = data[idx*bits_per_cell:(idx+1)*bits_per_cell]
        rgb   = tuple(chunk)  # chaque octet déjà 0–255
        r, c  = cells[idx]
        x0, y0 = c*px, r*px
        draw.rectangle([x0, y0, x0+px, y0+px], fill=rgb)

    # 6) Logo optionnel
    if logo_path and logo_cell_size>0 and os.path.isfile(logo_path):
        logo = Image.open(logo_path).convert("RGBA")
        L    = logo_cell_size * px
        logo = logo.resize((L, L), Image.LANCZOS)
        off  = (img.width - L)//2
        img.paste(logo, (off, off), logo)

    return img

# ─── Usage ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    out = encode_message_to_image(
        "Test CRC!", 120, 5, 4, None, 3, bits_per_cell=3
    )
    out.save("output_crc.png")
    print("Encoded → output_crc.png")
