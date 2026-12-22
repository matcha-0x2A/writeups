import numpy as np
from scipy.io import wavfile

# 1. Charger l'audio
samplerate, data = wavfile.read("message_secret.wav")
if len(data.shape) > 1: data = data[:, 0]

# Les 20 positions temporelles des blocs
timings = [
    0.05, 0.15, 0.25, 0.35, 0.45, 0.52, 0.60, 0.68, 0.76, 0.85, 
    0.95, 1.05, 1.15, 1.25, 1.35, 1.45, 1.55, 1.65, 1.75, 1.85
]

freqs_theoriques = [1500, 2000, 2500, 3000, 3500, 4000, 4500]

# Extraire la matrice des bits (True/False) pour chaque bloc temporel
matrice_bits = []

for t in timings:
    sample_idx = int(t * samplerate)
    morceau = data[sample_idx - 512 : sample_idx + 512]
    
    fft_data = np.abs(np.fft.rfft(morceau))
    freqs = np.fft.rfftfreq(1024, d=1/samplerate)
    
    seuil = np.max(fft_data) * 0.40
    pics = np.where(fft_data > seuil)[0]
    
    freqs_detectees = set()
    for p in pics:
        f_arrondie = round(freqs[p] / 500) * 500
        if f_arrondie in freqs_theoriques:
            freqs_detectees.add(f_arrondie)
            
    # On crée une liste de 7 bits pour ce bloc (1 si la fréquence est là, 0 sinon)
    bloc_bits = [1 if f in freqs_detectees else 0 for f in freqs_theoriques]
    matrice_bits.append(bloc_bits)

# 2. Tester les 4 combinaisons de reconstruction
def decode_combinaison(bits_list, reverse_bits=False):
    caracteres = []
    for bloc in bits_list:
        # Subtilité de l'ordre des bits (Little Endian vs Big Endian des fréquences)
        ordre_bits = bloc[::-1] if reverse_bits else bloc
        
        valeur_octet = 0
        for i, bit in enumerate(ordre_bits):
            if bit:
                valeur_octet += 2**i
                
        if 32 <= valeur_octet <= 126:
            caracteres.append(chr(valeur_octet))
        else:
            caracteres.append('.')
    return "".join(caracteres)

print("-" * 60)
print("TEST 1 : Temps Normal / Bits Normaux (Fréquence basse = poids faible)")
print("->", decode_combinaison(matrice_bits, reverse_bits=False))
print("-" * 60)
print("TEST 2 : Temps Normal / Bits Inversés (Fréquence haute = poids faible)")
print("->", decode_combinaison(matrice_bits, reverse_bits=True))
print("-" * 60)
print("TEST 3 : Temps Inversé (Audio à l'envers) / Bits Normaux")
print("->", decode_combinaison(matrice_bits[::-1], reverse_bits=False))
print("-" * 60)
print("TEST 4 : Temps Inversé (Audio à l'envers) / Bits Inversés")
print("->", decode_combinaison(matrice_bits[::-1], reverse_bits=True))
print("-" * 60)