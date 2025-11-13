# EncodeMate 🔐

EncodeMate est une application Python qui permet d'encoder un message texte dans une image et de le décoder automatiquement.

## Installation
```bash
git clone https://github.com/moncefah/EncodeMate.git
cd EncodeMate
pip install pillow opencv-python numpy
Utilisation
Lancez l'application :

bash
python main.py
Suivez le menu interactif :

[E] pour encoder un message

[D] pour décoder une image

[Q] pour quitter

Encoder un message
Choisissez E, entrez votre message texte. L'image est générée dans img/output.png avec des versions tournées automatiquement (output_rot90.png, etc.). Si un fichier logo.png est présent dans img/, il sera intégré au centre.

Décoder un message
Choisissez D, sélectionnez une image. Le message décodé s'affiche avec ses métadonnées.

Paramètres
Paramètre	Valeur	Description
cell_size	120	Taille d'une cellule en pixels
finder_size	5	Taille des repères de détection
quiet_zone	4	Marge blanche autour du code
logo_cell_size	3	Taille du logo central
bits_per_cell	3	Octets RGB par cellule
Structure
text
EncodeMate/
├── encoder.py
├── decoder.py
├── main.py
├── img/
└── README.md
Technologies
Python 3, Pillow, OpenCV, NumPy

Auteur
Moncef Ahmane - github.com/moncefah

Licence
Licence MIT
