import numpy as np
import matplotlib.pyplot as plt
from scipy.io import wavfile
from scipy.signal import spectrogram
import sys

# 1. Charger le fichier WAV
fichier = sys.argv[1] if len(sys.argv) > 1 else 'message_secret.wav'

try:
    samplerate, data = wavfile.read(fichier)
except FileNotFoundError:
    print(f"Erreur : Impossible de trouver le fichier '{fichier}'.")
    sys.exit(1)

if len(data.shape) > 1:
    data = data[:, 0]

# 2. Définir les différentes valeurs de nperseg à tester
# Plus c'est bas, plus c'est précis dans le temps. Plus c'est haut, plus c'est précis en fréquence.
valeurs_nperseg = [256, 512, 1024, 2048, 4096, 8192]

# Créer une figure avec une grille de 3 lignes x 2 colonnes
fig, axes = plt.subplots(3, 2, figsize=(15, 12))
axes = axes.flatten()  # Aplatir la matrice d'axes pour boucler facilement dessus

print("[+] Génération de la planche comparative des résolutions de Fourier...")

# 3. Boucler sur chaque valeur et dessiner le spectrogramme associé
for i, nperseg in enumerate(valeurs_nperseg):
    ax = axes[i]
    
    # Calcul du spectrogramme
    frequencies, times, spectrogram_data = spectrogram(data, fs=samplerate, nperseg=nperseg)
    log_spectrogram = 10 * np.log10(spectrogram_data + 1e-10)
    
    # Affichage
    quadmesh = ax.pcolormesh(times, frequencies, log_spectrogram, shading='gouraud', cmap='viridis')
    
    # On zoome sur la zone utile (1000 Hz à 5000 Hz) pour mieux lire le message
    ax.set_ylim(500, 5500)
    
    # Titre et habillage
    ax.set_title(f"nperseg = {nperseg}", fontsize=12, fontweight='bold')
    if i >= 4:  # Ne mettre les labels du bas que sur la dernière ligne
        ax.set_xlabel('Temps [sec]')
    if i % 2 == 0:  # Ne mettre les labels de gauche que sur la colonne de gauche
        ax.set_ylabel('Fréquence [Hz]')

plt.suptitle(f"Analyse multi-résolution de Fourier : {fichier}", fontsize=16, fontweight='bold', y=0.98)
plt.tight_layout()

print("[+] Affichage de la grille. Cherche la case où les blocs jaunes sont les plus nets !")
plt.show()