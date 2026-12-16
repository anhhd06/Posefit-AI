import numpy as np

def calculate_angle(a, b, c):
    a = np.array(a) # Điểm đầu (VD: Hông)
    b = np.array(b) # Điểm đỉnh/khớp giữa (VD: Đầu gối)
    c = np.array(c) # Điểm cuối (VD: Cổ chân)
    
    # Tính hiệu góc theo radian bằng arctan2(dy, dx)
    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = np.abs(radians * 180.0 / np.pi)
    
    # Đưa góc về thang [0, 180]
    if angle > 180.0:
        angle = 360.0 - angle
        
    return angle
