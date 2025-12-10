import cv2 
import camera_module
import image_processing
import trace_analysis
import error_detection

def main():
    cap = camera_module.start_camera()

    if cap is None:
        print("❌ Error: No se pudo acceder a la cámara.")
        return

    print("📷 Cámara abierta correctamente. Presiona 'q' para salir.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("❌ No se pudo leer el frame.")
            break

        # --- PROCESAMIENTO ---
        edges = image_processing.preprocess_frame(frame)
        lines = image_processing.detect_lines(edges)
        analysis = trace_analysis.analyze_lines(lines)

        print(f"Líneas detectadas: {analysis['count']}")

        # --- DETECCIÓN DE ERRORES ---
        errors = error_detection.detect_trace_errors(edges, lines)
        if len(errors["warnings"]) > 0:
            print("⚠ Errores detectados:", errors["warnings"])

        # --- DIBUJAR LÍNEAS ---
        frame_with_lines = image_processing.draw_lines(frame, lines)

        # --- MOSTRAR ---
        cv2.imshow("Vista en tiempo real", frame_with_lines)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
