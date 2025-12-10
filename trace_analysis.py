import numpy as np

def analyze_lines(lines):
    if lines is None:
        return {
            "count": 0,
            "angles": []
        }

    angles = []
    for line in lines:
        rho, theta = line[0]
        angle_deg = np.degrees(theta)
        angles.append(angle_deg)

    return {
        "count": len(lines),
        "angles": angles
    }
