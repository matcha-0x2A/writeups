import numpy as np
from scipy.io import wavfile

samplerate, data = wavfile.read("message_secret.wav")
if len(data.shape) > 1: data = data[:, 0]

# Les centres exacts des 20 vagues jaunes visibles sur ton graphique nperseg=1024
# On les échantillonne pile au milieu de leur durée
timings = [
    0.05, 0.15, 0.25, 0.35, 0.45, 0.52, 0.60, 0.68, 0.76, 0.85, 
    0.95, 1.05, 1.15, 1.25, 1.35, 1.45, 1.55, 1.65, 1.75, 1.85
]

freq_to_bit = {1500: 0, 2000: 1, 2500: 2, 3000: 3, 3500: 4, 4000: 5, 4500: 6}
print("Flag décodé : ", end="")

for t in timings:
    sample_idx = int(t * samplerate)
    # Fenêtre de 1024 points (comme sur ton graphique préféré)
    morceau = data[sample_idx - 512 : sample_idx + 512]
    
    fft_data = np.abs(np.fft.rfft(morceau))
    freqs = np.fft.rfftfreq(1024, d=1/samplerate)
    
    seuil = np.max(fft_data) * 0.45
    pics = np.where(fft_data > seuil)[0]
    
    valeur_octet = 0
    freqs_du_bloc = []
    for p in pics:
        f_arrondie = round(freqs[p] / 500) * 500
        if f_arrondie in freq_to_bit and f_arrondie not in freqs_du_bloc:
            freqs_du_bloc.append(f_arrondie)
            valeur_octet += 2 ** freq_to_bit[f_arrondie]
            
    if 32 <= valeur_octet <= 126:
        print(chr(valeur_octet), end="")
    else:
        # Si un caractère saute, on affiche un joker pour voir sa position
        print(".", end="")
print("\n")