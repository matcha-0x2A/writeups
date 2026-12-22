#!/usr/bin/env python3
"""
Extracteur de payloads pour fichiers PCAP de manette Sony DualSense Bluetooth
Extrait toutes les payloads des paquets et les sauvegarde dans différents formats
"""

import struct
import sys
import os
from datetime import datetime

def read_pcap_global_header(file_handle):
    """Lit l'en-tête global du fichier PCAP"""
    header = file_handle.read(24)
    if len(header) < 24:
        raise ValueError("Fichier PCAP trop court")
    
    magic = struct.unpack('I', header[:4])[0]
    
    # Déterminer l'endianness
    if magic == 0xa1b2c3d4:
        endian = '>'  # Big endian
    elif magic == 0xd4c3b2a1:
        endian = '<'  # Little endian
    else:
        raise ValueError("Magic number PCAP invalide")
    
    # Lire le reste de l'en-tête
    version_major, version_minor, thiszone, sigfigs, snaplen, network = struct.unpack(
        endian + 'HHIIII', header[4:24]
    )
    
    return {
        'endian': endian,
        'version_major': version_major,
        'version_minor': version_minor,
        'thiszone': thiszone,
        'sigfigs': sigfigs,
        'snaplen': snaplen,
        'network': network
    }

def read_packet_header(file_handle, endian):
    """Lit l'en-tête d'un paquet"""
    header = file_handle.read(16)
    if len(header) < 16:
        return None
    
    ts_sec, ts_usec, incl_len, orig_len = struct.unpack(endian + 'IIII', header)
    
    return {
        'timestamp': ts_sec + ts_usec / 1000000.0,
        'incl_len': incl_len,
        'orig_len': orig_len
    }

def extract_payload_from_packet(packet_data):
    """Extrait la payload d'un paquet en ignorant les en-têtes"""
    if len(packet_data) < 14:  # Ethernet header minimum
        return packet_data
    
    # Skip Ethernet header (14 bytes)
    offset = 14
    
    # Si c'est de l'IP, skip l'en-tête IP
    if offset < len(packet_data) and len(packet_data) > offset + 20:
        ip_version = (packet_data[offset] >> 4) & 0xF
        if ip_version == 4:
            ip_header_len = (packet_data[offset] & 0xF) * 4
            offset += ip_header_len
            
            # Si c'est UDP/TCP, skip l'en-tête de transport
            if offset < len(packet_data):
                protocol = packet_data[offset - ip_header_len + 9] if offset >= ip_header_len else 0
                if protocol == 6:  # TCP
                    if offset + 20 <= len(packet_data):
                        tcp_header_len = ((packet_data[offset + 12] >> 4) & 0xF) * 4
                        offset += tcp_header_len
                elif protocol == 17:  # UDP
                    offset += 8
    
    # Retourner la payload (données après tous les en-têtes)
    return packet_data[offset:] if offset < len(packet_data) else b''

def analyze_dualsense_payload(payload):
    """Analyse spécifique pour les données DualSense"""
    if len(payload) == 0:
        return None
    
    info = {
        'size': len(payload),
        'first_bytes': payload[:min(16, len(payload))].hex(),
        'type': 'unknown'
    }
    
    # Détection de patterns typiques DualSense
    if len(payload) >= 78 and payload[0] == 0x01:
        info['type'] = 'dualsense_input_report'
        if len(payload) >= 10:
            # Stick analogiques (approximatif)
            left_x = payload[1] if len(payload) > 1 else 0
            left_y = payload[2] if len(payload) > 2 else 0
            right_x = payload[3] if len(payload) > 3 else 0
            right_y = payload[4] if len(payload) > 4 else 0
            info['analog_sticks'] = f"L({left_x},{left_y}) R({right_x},{right_y})"
            
    elif len(payload) >= 4 and payload[0] in [0x02, 0x05, 0x31]:
        info['type'] = 'dualsense_output_report'
    
    return info

def extract_all_payloads(pcap_file_path):
    """Extrait toutes les payloads du fichier PCAP"""
    payloads = []
    
    print(f"Analyse du fichier: {pcap_file_path}")
    
    with open(pcap_file_path, 'rb') as f:
        try:
            # Lire l'en-tête global
            global_header = read_pcap_global_header(f)
            print(f"PCAP version: {global_header['version_major']}.{global_header['version_minor']}")
            print(f"Type de réseau: {global_header['network']}")
            
            packet_count = 0
            
            while True:
                # Lire l'en-tête du paquet
                packet_header = read_packet_header(f, global_header['endian'])
                if not packet_header:
                    break
                
                # Lire les données du paquet
                packet_data = f.read(packet_header['incl_len'])
                if len(packet_data) < packet_header['incl_len']:
                    break
                
                packet_count += 1
                
                # Extraire la payload
                payload = extract_payload_from_packet(packet_data)
                
                if len(payload) > 0:
                    timestamp = datetime.fromtimestamp(packet_header['timestamp'])
                    dualsense_info = analyze_dualsense_payload(payload)
                    
                    payload_info = {
                        'packet_number': packet_count,
                        'timestamp': timestamp,
                        'payload_size': len(payload),
                        'payload': payload,
                        'dualsense_info': dualsense_info
                    }
                    
                    payloads.append(payload_info)
                    
                    if packet_count % 100 == 0:
                        print(f"Traité {packet_count} paquets...")
            
            print(f"Total: {packet_count} paquets analysés")
            print(f"Payloads extraites: {len(payloads)}")
            
        except Exception as e:
            print(f"Erreur lors de l'analyse: {e}")
            return []
    
    return payloads

def save_payloads(payloads, output_prefix="dualsense_payloads"):
    """Sauvegarde les payloads dans différents formats"""
    if not payloads:
        print("Aucune payload à sauvegarder")
        return
    
    # Créer un dossier de sortie
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = f"{output_prefix}_{timestamp}"
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. Sauvegarder toutes les payloads en binaire
    with open(f"{output_dir}/all_payloads.bin", 'wb') as f:
        for payload_info in payloads:
            f.write(payload_info['payload'])
    
    # 2. Sauvegarder en format hexadécimal
    with open(f"{output_dir}/all_payloads.hex", 'w') as f:
        for i, payload_info in enumerate(payloads):
            f.write(f"# Paquet {payload_info['packet_number']} - {payload_info['timestamp']}\n")
            f.write(f"# Taille: {payload_info['payload_size']} bytes\n")
            if payload_info['dualsense_info']:
                f.write(f"# Type: {payload_info['dualsense_info']['type']}\n")
            hex_data = payload_info['payload'].hex()
            # Formater en lignes de 32 caractères (16 bytes)
            for j in range(0, len(hex_data), 32):
                f.write(hex_data[j:j+32] + '\n')
            f.write('\n')
    
    # 3. Sauvegarder chaque payload individuellement
    payload_dir = f"{output_dir}/individual_payloads"
    os.makedirs(payload_dir, exist_ok=True)
    
    for i, payload_info in enumerate(payloads):
        filename = f"payload_{payload_info['packet_number']:06d}.bin"
        with open(f"{payload_dir}/{filename}", 'wb') as f:
            f.write(payload_info['payload'])
    
    # 4. Créer un rapport détaillé
    with open(f"{output_dir}/analysis_report.txt", 'w', encoding='utf-8') as f:
        f.write(f"Rapport d'analyse PCAP DualSense\n")
        f.write(f"{'='*50}\n\n")
        f.write(f"Total de payloads extraites: {len(payloads)}\n")
        f.write(f"Date d'analyse: {datetime.now()}\n\n")
        
        # Statistiques par type
        type_stats = {}
        for payload_info in payloads:
            if payload_info['dualsense_info']:
                ptype = payload_info['dualsense_info']['type']
                type_stats[ptype] = type_stats.get(ptype, 0) + 1
        
        f.write("Statistiques par type:\n")
        for ptype, count in type_stats.items():
            f.write(f"  {ptype}: {count}\n")
        f.write("\n")
        
        # Détails de chaque payload
        f.write("Détails des payloads:\n")
        f.write("-" * 80 + "\n")
        for payload_info in payloads:
            f.write(f"Paquet #{payload_info['packet_number']}\n")
            f.write(f"  Timestamp: {payload_info['timestamp']}\n")
            f.write(f"  Taille: {payload_info['payload_size']} bytes\n")
            f.write(f"  Premiers bytes: {payload_info['payload'][:16].hex()}\n")
            
            if payload_info['dualsense_info']:
                info = payload_info['dualsense_info']
                f.write(f"  Type détecté: {info['type']}\n")
                if 'analog_sticks' in info:
                    f.write(f"  Sticks analogiques: {info['analog_sticks']}\n")
            f.write("\n")
    
    print(f"Payloads sauvegardées dans: {output_dir}")
    print(f"Fichiers créés:")
    print(f"  - all_payloads.bin: toutes les payloads en binaire")
    print(f"  - all_payloads.hex: toutes les payloads en hexadécimal")
    print(f"  - individual_payloads/: chaque payload dans un fichier séparé")
    print(f"  - analysis_report.txt: rapport détaillé de l'analyse")

def main():
    if len(sys.argv) != 2:
        print("Usage: python3 pcap_extractor.py <fichier.pcap>")
        print("Exemple: python3 pcap_extractor.py dualsense_capture.pcap")
        sys.exit(1)
    
    pcap_file = sys.argv[1]
    
    if not os.path.exists(pcap_file):
        print(f"Erreur: le fichier {pcap_file} n'existe pas")
        sys.exit(1)
    
    print("Extracteur de Payloads PCAP DualSense")
    print("=" * 40)
    
    # Extraire les payloads
    payloads = extract_all_payloads(pcap_file)
    
    if payloads:
        # Sauvegarder les résultats
        save_payloads(payloads)
        print("\nExtraction terminée avec succès!")
    else:
        print("Aucune payload trouvée dans le fichier PCAP")

if __name__ == "__main__":
    main()