import numpy as np
from scipy.io import wavfile
from scipy.signal import find_peaks

# 1. Charger l'audio
fichier = "message_secret.wav"
samplerate, data = wavfile.read(fichier)
if len(data.shape) > 1:
    data = data[:, 0]

# Normalisation du signal
data = data / np.max(np.abs(data))

# Mapping des fréquences vers les bits (2^index)
freq_to_bit = {1500: 0, 2000: 1, 2500: 2, 3000: 3, 3500: 4, 4000: 5, 4500: 6}

# Taille de la fenêtre pour la FFT
nfft = 1024

print("[+] Extraction chirurgicale du flag...")
print("Flag trouvé : ", end="", flush=True)

# 2. Détection des fronts montants (début de chaque note)
# On calcule l'énergie locale du signal pour repérer quand une note commence
index = 0
while index < len(data) - nfft:
    # On prend un petit morceau pour analyser l'intensité
    portion = data[index : index + nfft]
    energie = np.sum(portion**2)
    
    # Si le morceau contient du son significatif
    if energie > 1.0:  # Seuil d'activité audio
        # On se décale un tout petit peu vers le milieu de la note détectée (ex: 30ms plus loin)
        milieu_note = index + int(samplerate * 0.03)
        if milieu_note + nfft > len(data): break
        
        # FFT sur le milieu stable de la note
        fenetre_stable = data[milieu_note : milieu_note + nfft]
        fft_data = np.abs(np.fft.rfft(fenetre_stable))
        freqs = np.fft.rfftfreq(nfft, d=1/samplerate)
        
        # Trouver les pics de fréquences
        seuil_pic = np.max(fft_data) * 0.5
        pics, _ = find_peaks(fft_data, height=seuil_pic)
        
        # Arrondir les fréquences trouvées aux multiples de 500 Hz
        freqs_detectees = []
        for p in pics:
            f_arrondie = round(freqs[p] / 500) * 500
            if f_arrondie in freq_to_bit:
                freqs_detectees.append(f_arrondie)
        
        freqs_detectees = sorted(list(set(freqs_detectees)))
        
        # Reconstruction de l'octet ASCII
        if freqs_detectees:
            valeur_octet = 0
            for f in freqs_detectees:
                valeur_octet += 2 ** freq_to_bit[f]
            
            if 32 <= valeur_octet <= 126:
                print(chr(valeur_octet), end="", flush=True)
        
        # On "saute" toute la durée de la note (environ 90ms) pour passer directement à la suivante
        index += int(samplerate * 0.09)
    else:
        # Si c'est du silence/bruit de fond, on avance doucement
        index += int(samplerate * 0.005)

print("\n\n[+] Fin du décodage.")