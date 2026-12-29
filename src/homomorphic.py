import cv2
import numpy as np

def homomorphic_filter(image_bgr, d0=30, r_l=0.5, r_h=2.0, c=1.0):
    """
    Applies Homomorphic Filtering to balance illumination and boost reflectance.
    d0: Cutoff frequency
    r_l: Low-frequency gain (< 1.0 to suppress uneven illumination)
    r_h: High-frequency gain (> 1.0 to boost details/contrast)
    c: Sharpness parameter for filter transition
    """
    # Convert image to YCrCb to process luminance (Y channel) only
    ycrcb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2YCrCb)
    y_channel = ycrcb[:, :, 0].astype(np.float32) / 255.0

    # 1. Natural log transform (Illumination-Reflectance separation)
    y_log = np.log1p(y_channel)

    # 2. 2D Fast Fourier Transform (FFT)
    fft = np.fft.fft2(y_log)
    fft_shift = np.fft.fftshift(fft)

    # 3. Gaussian High-Emphasis Filter transfer function
    rows, cols = y_channel.shape
    u, v = np.meshgrid(np.arange(cols) - cols // 2, np.arange(rows) - rows // 2)
    d = np.sqrt(u**2 + v**2)
    H = (r_h - r_l) * (1 - np.exp(-c * (d**2 / (d0**2)))) + r_l

    # 4. Multiply in frequency domain
    filtered_fft = fft_shift * H

    # 5. Inverse FFT back to spatial domain
    ifft_shift = np.fft.ifftshift(filtered_fft)
    y_filtered = np.fft.ifft2(ifft_shift)
    y_filtered = np.real(y_filtered)

    # 6. Exponential transform & normalization
    y_exp = np.expm1(y_filtered)
    y_norm = np.clip((y_exp - np.min(y_exp)) / (np.max(y_exp) - np.min(y_exp) + 1e-8), 0, 1)

    # Merge back and convert to BGR
    ycrcb[:, :, 0] = (y_norm * 255).astype(np.uint8)
    return cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2BGR)

if __name__ == "__main__":
    print("Homomorphic filter module ready.")
