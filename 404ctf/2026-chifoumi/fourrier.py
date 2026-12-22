import numpy as np
import matplotlib.pyplot as plt
from scipy.io import wavfile
from scipy.signal import spectrogram
from matplotlib.widgets import Slider
import sys

# 1. Charger le fichier WAV (passé en argument ou 'message.wav' par défaut)
fichier = sys.argv[1] if len(sys.argv) > 1 else 'message.wav'

try:
    samplerate, data = wavfile.read(fichier)
except FileNotFoundError:
    print(f"Erreur : Impossible de trouver le fichier '{fichier}'.")
    print("Usage: python decode.py [chemin_du_fichier.wav]")
    sys.exit(1)

if len(data.shape) > 1:
    data = data[:, 0]

# 2. Configurer la figure et l'affichage initial
fig, ax = plt.subplots(figsize=(12, 7))
plt.subplots_adjust(bottom=0.2)  # Laisser de la place en bas pour le curseur

# Valeurs initiales
nperseg_init = 2048

# Calcul initial
frequencies, times, spectrogram_data = spectrogram(data, fs=samplerate, nperseg=nperseg_init)
log_spectrogram = 10 * np.log10(spectrogram_data + 1e-10)

# Affichage du spectrogramme initial
quadmesh = ax.pcolormesh(times, frequencies, log_spectrogram, shading='gouraud', cmap='viridis')
ax.set_ylabel('Fréquence [Hz]')
ax.set_xlabel('Temps [sec]')
ax.set_title(f'Message caché de Fourier - {fichier}')

# 3. Créer le Slider (Curseur)
# Position du curseur : [gauche, bas, largeur, hauteur]
ax_slider = plt.axes([0.2, 0.05, 0.6, 0.03])
slider_nperseg = Slider(
    ax=ax_slider,
    label='Résolution (nperseg) ',
    valmin=256,
    valmax=8192,
    valinit=nperseg_init,
    valfmt='%d',
    valstep=128 # On avance par pas pour rester sur des puissances de 2 ou proches
)

# 4. Fonction de mise à jour appelée quand on bouge le curseur
def update(val):
    nperseg_actuel = int(slider_nperseg.val)
    
    # Recalcul de la FFT avec la nouvelle valeur
    f, t, Sxx = spectrogram(data, fs=samplerate, nperseg=nperseg_actuel)
    log_Sxx = 10 * np.log10(Sxx + 1e-10)
    
    # On accède à la variable globale pour virer l'ancien rendu
    global quadmesh
    if quadmesh in ax.collections:
        quadmesh.remove()  # C'est cette méthode qui résout le problème proprement !
    
    # On redessine le nouveau spectrogramme
    quadmesh = ax.pcolormesh(t, f, log_Sxx, shading='gouraud', cmap='viridis')
    
    # Ajuster les limites des axes pour coller aux données
    ax.set_xlim(t.min(), t.max())
    ax.set_ylim(f.min(), f.max())
    
    fig.canvas.draw_idle()
    
# Connecter le curseur à la fonction de mise à jour
slider_nperseg.on_changed(update)

plt.show()
