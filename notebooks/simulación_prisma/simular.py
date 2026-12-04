
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def simulate_grating_sweep(
    wavenumber_cm,
    absorbance,
    wavelength_range_um=(10000.0/1300, 10000.0/800), #la ficha tecnica de la gradilla indica que el rango optimo de longitud onda es de 9 a 11 um 
    n_steps=150,
    slit_width_mm=0.5,
    focal_length_mm=100.0,
    dispersion_nm_mrad=4.2,
    reference_intensity=None,
    efficiency=None,
):
    """
    Simulate absorbance measured by a scanning grating monochromator.

    Assumptions:
      - First-order, isolated spectral band
      - Gaussian instrument response
      - Constant reciprocal angular dispersion
      - Effective slit width includes optical magnification

    reference_intensity and efficiency, when supplied, must be
    arrays sampled on wavenumber_cm. The reference spectrum must
    represent spectral intensity per unit wavenumber.

    Returns a DataFrame with one row per sweep position.
    """

    nu = np.asarray(wavenumber_cm, dtype=float)
    A = np.asarray(absorbance, dtype=float)

    if nu.ndim != 1 or A.shape != nu.shape:
        raise ValueError("Wavenumber and absorbance must be 1D and aligned.")

    if np.any(~np.isfinite(nu)) or np.any(~np.isfinite(A)):
        raise ValueError("Inputs contain NaN or infinity.")

    if np.any(nu <= 0) or len(nu) < 2:
        raise ValueError("At least two positive wavenumbers are required.")

    if slit_width_mm <= 0 or focal_length_mm <= 0:
        raise ValueError("Slit width and focal length must be positive.")

    if dispersion_nm_mrad <= 0 or n_steps < 2:
        raise ValueError("Invalid dispersion or number of steps.")

    # Sort the FTIR spectral axis.
    idx = np.argsort(nu)
    nu = nu[idx]
    A = A[idx]

    # Convert wavenumber (cm^-1) to wavelength (um).
    wavelength_um = 10000.0 / nu

    # Source and detector weighting, per unit wavenumber.
    if reference_intensity is None:
        source = np.ones_like(nu)
    else:
        source = np.asarray(reference_intensity, dtype=float)[idx]

    if efficiency is None:
        eta = np.ones_like(nu)
    else:
        eta = np.asarray(efficiency, dtype=float)[idx] #ojo, la eficiencia es dependiente de la longitud de onda pero se asume constante TODO: clarificar con Alvaro que hacer para el calculo/ revisar literatura) 

    if np.any(~np.isfinite(source * eta)) or np.any(source * eta < 0):
        raise ValueError("Reference intensity and efficiency must be finite and nonnegative.")

    # Angular acceptance of optical system in mrad.
    angular_width_mrad = (
        slit_width_mm / focal_length_mm * 1000.0
    )

    # Approximate spectral FWHM, in micrometers.
    fwhm_um = (
        dispersion_nm_mrad * angular_width_mrad / 1000.0
    )

    sigma_um = fwhm_um / (2 * np.sqrt(2 * np.log(2)))

    # Uniformly spaced commanded wavelength centers.
    centers_um = np.linspace(
        wavelength_range_um[0],
        wavelength_range_um[1],
        n_steps,
    )

    # Transform absorbance into transmittance.
    transmission = 10.0 ** (-A)

    output = []

    for center_um in centers_um:

        # Gaussian spectral response for this sweep position.
        response = np.exp(
            -0.5 * ((wavelength_um - center_um) / sigma_um) ** 2
        )

        weights = source * eta * response

        # Integrate in wavenumber because source is defined per cm^-1.
        I_reference = np.trapezoid(weights, nu)
        I_sample = np.trapezoid(weights * transmission, nu)

        if I_reference <= 0 or I_sample <= 0:
            simulated_A = np.nan
        else:
            simulated_A = -np.log10(I_sample / I_reference)

        output.append({
            "wavelength_um": center_um,
            "wavenumber_cm": 10000.0 / center_um,
            "absorbance_simulated": simulated_A,
            "bandpass_fwhm_nm": fwhm_um * 1000.0,
        })

    return pd.DataFrame(output)
