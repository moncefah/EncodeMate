import os
import math
from encoder import encode_message_to_image, prepare_data, REFERENCE_COLORS
from decoder import decode_image_to_message
from PIL import Image

IMG_DIR = "img"
ENCODED_FILE = "output.png"

# Paramètres par défaut
DEFAULT_CELL_SIZE     = 120
DEFAULT_FINDER_SIZE   = 5
DEFAULT_QUIET_ZONE    = 4
DEFAULT_LOGO_SIZE     = 3
DEFAULT_BITS_PER_CELL = 3

def ensure_dir():
    os.makedirs(IMG_DIR, exist_ok=True)

def find_logo():
    for fn in os.listdir(IMG_DIR):
        if "logo" in fn.lower() and fn.lower().endswith((".png", ".jpg", ".jpeg")):
            return os.path.join(IMG_DIR, fn)
    return None

def save_image(img, filename):
    if not filename.lower().endswith('.png'):
        filename += '.png'
    path = os.path.join(IMG_DIR, filename)
    img.save(path, format='PNG')
    return path

def generate_rotations(base_path):
    img = Image.open(base_path)
    for angle in [90, 180, 270]:
        rotated = img.rotate(angle, expand=True)
        rotated.save(os.path.join(IMG_DIR, f"output_rot{angle}.png"))

def encode_menu():
    msg = input("📤 Message à encoder : ")
    data = prepare_data(
        msg,
        DEFAULT_CELL_SIZE,
        DEFAULT_FINDER_SIZE,
        DEFAULT_QUIET_ZONE,
        DEFAULT_LOGO_SIZE,
        DEFAULT_BITS_PER_CELL,
    )

    header = list(data[:7])
    print("\n🗂️ Header metadata :")
    print(f" - cell_size      : {header[0]} px par cellule")
    print(f" - finder_size    : {header[1]} cellules")
    print(f" - quiet_zone     : {header[2]} cellules")
    print(f" - logo_cell_size : {header[3]} cellules")
    print(f" - bits_per_cell  : {header[4]}")
    message_length = header[5] * 256 + header[6]
    print(f" - message_length : {message_length} octets")

    cell_size   = DEFAULT_CELL_SIZE
    finder_size = DEFAULT_FINDER_SIZE
    quiet_zone  = DEFAULT_QUIET_ZONE
    logo_size   = DEFAULT_LOGO_SIZE
    bits        = DEFAULT_BITS_PER_CELL

    logo_path = find_logo()
    img = encode_message_to_image(
        msg,
        cell_size=cell_size,
        finder_size=finder_size,
        quiet_zone=quiet_zone,
        logo_path=logo_path,
        logo_cell_size=logo_size,
        bits_per_cell=bits,
    )
    output_path = save_image(img, ENCODED_FILE)

    # Génère les images tournées automatiquement (camouflage)
    generate_rotations(output_path)
    print(f"✅ Image encodée enregistrée : {output_path} (et rotations générées)")

def decode_menu():
    files = [f for f in os.listdir(IMG_DIR) if f.lower().endswith('.png')]
    if not files:
        print("❌ Aucun fichier PNG trouvé dans img/.")
        return
    print("📂 Images disponibles pour décodage :")
    for i, fn in enumerate(files, 1):
        print(f"  {i}. {fn}")
    sel = input("Sélection (numéro ou chemin) : ").strip()
    path = files[int(sel)-1] if sel.isdigit() and 1 <= int(sel) <= len(files) else sel
    full_path = os.path.join(IMG_DIR, path) if not os.path.isabs(path) else path

    try:
        msg, ok, meta = decode_image_to_message(
            full_path,
            cell_size=DEFAULT_CELL_SIZE,
            finder_size=DEFAULT_FINDER_SIZE,
            quiet_zone=DEFAULT_QUIET_ZONE,
            logo_cell_size=DEFAULT_LOGO_SIZE,
        )
        if ok:
            print("\n✅ Message décodé :", msg)
            print("\n🗂️ Header observé :")
            for key, val in meta.items():
                print(f" - {key:15}: {val}")
        else:
            print("❌ Échec du décodage.")
    except Exception as e:
        print(f"⚠️ Erreur lors du décodage : {e}")

def main():
    ensure_dir()
    while True:
        print("\nChoix : [E]ncoder / [D]écoder / [Q]uitter")
        choice = input("> ").strip().lower()
        if choice == 'e':
            encode_menu()
        elif choice == 'd':
            decode_menu()
        elif choice == 'q':
            print("👋 À bientôt !")
            break
        else:
            print("⚠️ Choix invalide, entrez E, D ou Q.")

if __name__ == '__main__':
    main()
