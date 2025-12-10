def detect_trace_errors(edges, lines):
    warnings = []

    # Caso 1: No se ven líneas -> posible fallo de extrusión
    if lines is None or len(lines) == 0:
        warnings.append("No se detectan trazos. Posible falta de extrusión.")

    # Caso 2: Detectar demasiadas líneas -> ruido o warping
    if lines is not None and len(lines) > 30:
        warnings.append("Demasiados trazos detectados. Posible ruido o impresión irregular.")

    return {
        "warnings": warnings
    }
