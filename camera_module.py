import cv2

def start_camera(index=0):
    print("🎥 Iniciando cámara...")

    cap = cv2.VideoCapture(index)

    if not cap.isOpened():
        print("❌ No se pudo abrir la cámara.")
        return None
    
    print("✔ Cámara iniciada correctamente.")
    return cap

