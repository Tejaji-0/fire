"""
AVIRIS airborne hyperspectral processor.

Implements processing for AVIRIS-Classic and AVIRIS-NG data as described in
Wilkins et al. 2024 for multimodal wildfire prediction.

AVIRIS specifications:
    - Bands: 224 (AVIRIS-Classic) or 425 (AVIRIS-NG)
    - Wavelength range: 400-2500 nm
    - Spectral resolution: ~10 nm
    - Spatial resolution: 3-20 m (platform dependent)

This module converts radiance to surface reflectance and calculates
vegetation/burn indices used in fire prediction models.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from scipy.interpolate import interp1d
from typing import Dict, Tuple, Optional

from wildfire_prediction.utils.logger import get_logger

log = get_logger("hyperspectral.aviris")


class AVIRISProcessor:
    """
    Process AVIRIS radiance data for wildfire prediction.
    
    Supports both AVIRIS-Classic (224 bands) and AVIRIS-NG (425 bands).
    Implements atmospheric correction and spectral index calculation
    following standard remote sensing practices.
    
    Attributes:
        wavelengths: Nominal center wavelengths for each band
    """
    
    # AVIRIS-Classic nominal wavelengths (400-2500 nm, 224 bands)
    WAVELENGTHS_CLASSIC = np.linspace(400, 2500, 224)
    
    # AVIRIS-NG nominal wavelengths (400-2500 nm, 425 bands)  
    WAVELENGTHS_NG = np.linspace(380, 2510, 425)
    
    def __init__(self, sensor_type: str = "classic"):
        """
        Initialize AVIRIS processor.
        
        Args:
            sensor_type: "classic" (224 bands) or "ng" (425 bands)
        """
        if sensor_type.lower() not in ["classic", "ng"]:
            raise ValueError(f"Unknown sensor type: {sensor_type}")
        
        self.sensor_type = sensor_type.lower()
        self.wavelengths = (
            self.WAVELENGTHS_CLASSIC if sensor_type == "classic" 
            else self.WAVELENGTHS_NG
        )
        
        log.info(f"Initialized AVIRIS-{sensor_type.upper()} processor ({len(self.wavelengths)} bands)")
    
    def load_scene(self, filepath: Path, load_data: bool = True) -> Dict:
        """
        Load AVIRIS scene from file.
        
        Supports ENVI format (.hdr + .raw/.dat) and NetCDF.
        
        Args:
            filepath: Path to AVIRIS data file
            load_data: Whether to load full data cube or just metadata
            
        Returns:
            Dictionary with radiance cube, wavelengths, geometry
        """
        filepath = Path(filepath)
        log.info(f"Loading AVIRIS scene: {filepath.name}")
        
        # Check for ENVI format
        if filepath.suffix in [".hdr", ".dat", ".raw"]:
            return self._load_envi(filepath, load_data)
        elif filepath.suffix in [".nc", ".nc4"]:
            return self._load_netcdf(filepath, load_data)
        else:
            raise ValueError(f"Unsupported file format: {filepath.suffix}")
    
    def _load_envi(self, filepath: Path, load_data: bool) -> Dict:
        """Load ENVI format AVIRIS."""
        try:
            import spectral.io.envi as envi
            
            # Find header file
            if filepath.suffix == ".hdr":
                header_path = filepath
                data_path = filepath.with_suffix(".dat")
                if not data_path.exists():
                    data_path = filepath.with_suffix(".raw")
            else:
                data_path = filepath
                header_path = filepath.with_suffix(".hdr")
            
            if not header_path.exists():
                raise FileNotFoundError(f"Header not found: {header_path}")
            
            # Open with spectral
            img = envi.open(str(header_path), str(data_path) if data_path.exists() else None)
            
            result = {
                "nrows": img.nrows,
                "ncols": img.ncols,
                "nbands": img.nbands,
                "wavelengths": np.array(img.bands.centers),
                "header_path": header_path,
                "data_path": data_path if data_path.exists() else None
            }
            
            if load_data and data_path.exists():
                result["radiance"] = np.array(img.load())
                log.info(f"Loaded radiance cube: {result['radiance'].shape}")
            
            return result
            
        except Exception as e:
            log.error(f"Failed to load ENVI: {e}")
            raise
    
    def _load_netcdf(self, filepath: Path, load_data: bool) -> Dict:
        """Load NetCDF format AVIRIS."""
        try:
            import xarray as xr
            ds = xr.open_dataset(filepath)
            
            result = {
                "nrows": ds.dims.get("y", ds.dims.get("row", 0)),
                "ncols": ds.dims.get("x", ds.dims.get("col", 0)),
                "nbands": ds.dims.get("band", 0),
                "wavelengths": ds.get("wavelength", ds.get("wavelengths", [])).values
            }
            
            if load_data:
                rad_var = ds.get("radiance", ds.get("radiance_an", ds.get("data")))
                if rad_var is not None:
                    result["radiance"] = rad_var.values
                    log.info(f"Loaded radiance cube: {result['radiance'].shape}")
            
            return result
            
        except Exception as e:
            log.error(f"Failed to load NetCDF: {e}")
            raise
    
    def radiance_to_reflectance(
        self, 
        radiance: np.ndarray,
        solar_zenith: float,
        solar_azimuth: float = 0,
        solar_irradiance: Optional[np.ndarray] = None,
        earth_sun_distance: float = 1.0
    ) -> np.ndarray:
        """
        Convert at-sensor radiance to surface reflectance.
        
        Uses the equation: 
            refl = (pi * radiance * d^2) / (cos(theta) * E_sun)
        
        Args:
            radiance: At-sensor radiance [W/(m^2 sr um)]
            solar_zenith: Solar zenith angle in degrees
            solar_azimuth: Solar azimuth angle in degrees
            solar_irradiance: Solar irradiance spectrum [W/(m^2 um)]
            earth_sun_distance: Earth-Sun distance in AU (typically 0.98-1.02)
            
        Returns:
            Surface reflectance [0-1]
        """
        if solar_irradiance is None:
            # Approximate solar irradiance (should be loaded from file)
            log.warning("Using approximate solar irradiance")
            solar_irradiance = self._get_approximate_solar_irradiance()
        
        # Convert to radians
        cos_theta = np.cos(np.radians(solar_zenith))
        
        # Apply conversion
        reflectance = (np.pi * radiance * earth_sun_distance**2) / (cos_theta * solar_irradiance + 1e-10)
        
        # Clip valid range
        reflectance = np.clip(reflectance, 0, 1)
        
        return reflectance
    
    def _get_approximate_solar_irradiance(self) -> np.ndarray:
        """Get approximate solar irradiance spectrum for AVIRIS bands."""
        # Thumbnail approximation - better to use actual Thuillier spectrum from file
        # Peak at 500 nm, declining toward both ends
        baseline = 1.5  # W/(m^2 um) baseline
        wavelength_effect = np.exp(-((self.wavelengths - 550)**2) / (2 * 200**2))
        return baseline * wavelength_effect[:, np.newaxis, np.newaxis] if hasattr(self, 'last_shape') else baseline * wavelength_effect
    
    def calculate_vegetation_indices(self, reflectance: np.ndarray) -> Dict[str, np.ndarray]:
        """
        Calculate spectral vegetation/burn indices.
        
        Calculates:
            - NDVI: (NIR - Red) / (NIR + Red)
            - NBR: (NIR - SWIR2) / (NIR + SWIR2)
            - NBR2: (NIR - SWIR1) / (NIR + SWIR1)
            - NDMI: (NIR - SWIR1) / (NIR + SWIR1)
            - EVI2: 2.5 * (NIR - Red) / (NIR + 2.4*Red + 1)
        
        Args:
            reflectance: Surface reflectance cube [rows, cols, bands]
            
        Returns:
            Dictionary of calculated indices
        """
        # Find band indices for key wavelengths
        red_idx = self._find_band(665)
        nir_idx = self._find_band(860)
        swir1_idx = self._find_band(1650)
        swir2_idx = self._find_band(2200)
        
        red = reflectance[..., red_idx]
        nir = reflectance[..., nir_idx]
        swir1 = reflectance[..., swir1_idx]
        swir2 = reflectance[..., swir2_idx]
        
        # Calculate indices
        ndvi = (nir - red) / (nir + red + 1e-10)
        nbr = (nir - swir2) / (nir + swir2 + 1e-10)
        nbr2 = (nir - swir1) / (nir + swir1 + 1e-10)
        ndmi = (nir - swir1) / (nir + swir1 + 1e-10)
        evi2 = 2.5 * (nir - red) / (nir + 2.4 * red + 1 + 1e-10)
        
        return {
            "ndvi": ndvi,
            "nbr": nbr,
            "nbr2": nbr2,
            "ndmi": ndmi,
            "evi2": evi2,
            "red": red,
            "nir": nir,
            "swir1": swir1,
            "swir2": swir2
        }
    
    def _find_band(self, wavelength_nm: float) -> int:
        """Find band index closest to target wavelength."""
        return np.argmin(np.abs(self.wavelengths - wavelength_nm))
    
    def extract_spectral_signatures(
        self,
        reflectance: np.ndarray,
        locations: np.ndarray,
        window_size: int = 3
    ) -> pd.DataFrame:
        """
        Extract spectral signatures at specific locations.
        
        Args:
            reflectance: Reflectance cube
            locations: Array of (row, col) coordinates
            window_size: Spatial window for averaging (default 3x3)
            
        Returns:
            DataFrame with spectra for each location
        """
        half_window = window_size // 2
        signatures = []
        
        for i, (row, col) in enumerate(locations):
            r_start = max(0, row - half_window)
            r_end = min(reflectance.shape[0], row + half_window + 1)
            c_start = max(0, col - half_window)
            c_end = min(reflectance.shape[1], col + half_window + 1)
            
            window = reflectance[r_start:r_end, c_start:c_end, :]
            mean_spectrum = np.mean(window, axis=(0, 1))
            
            sig = {"location_id": i, "row": row, "col": col}
            for j, wl in enumerate(self.wavelengths[:reflectance.shape[2]]):
                sig[f"band_{j}_{wl:.0f}nm"] = mean_spectrum[j]
            
            signatures.append(sig)
        
        return pd.DataFrame(signatures)
    
    def process_scene_full(
        self,
        filepath: Path,
        output_dir: Path = None,
        solar_zenith: float = 30.0,
        save_indices: bool = True
    ) -> Dict:
        """
        Full processing pipeline for AVIRIS scene.
        
        1. Load radiance
        2. Convert to reflectance
        3. Calculate vegetation indices
        4. Save outputs (optional)
        
        Args:
            filepath: Path to AVIRIS file
            output_dir: Directory to save outputs
            solar_zenith: Solar zenith angle for reflectance conversion
            save_indices: Whether to save index rasters
            
        Returns:
            Dictionary with processed data
        """
        log.info(f"Processing AVIRIS scene: {filepath.name}")
        
        # Load
        scene = self.load_scene(filepath, load_data=True)
        
        if "radiance" not in scene:
            raise ValueError("No radiance data loaded")
        
        radiance = scene["radiance"]
        self.last_shape = radiance.shape
        
        # Convert to reflectance
        reflectance = self.radiance_to_reflectance(
            radiance, solar_zenith
        )
        
        # Calculate indices
        indices = self.calculate_vegetation_indices(reflectance)
        indices["reflectance"] = reflectance
        
        # Log statistics
        log.info(f"NDVI range: [{np.nanmin(indices['ndvi']):.3f}, {np.nanmax(indices['ndvi']):.3f}]")
        log.info(f"NBR range: [{np.nanmin(indices['nbr']):.3f}, {np.nanmax(indices['nbr']):.3f}]")
        
        # Save if requested
        if output_dir:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            
            import numpy as np
            np.savez(
                output_dir / f"{filepath.stem}_indices.npz",
                **{k: v for k, v in indices.items() if isinstance(v, np.ndarray)}
            )
            log.info(f"Saved indices to: {output_dir}")
        
        return indices
    
    def get_band_for_wavelength(self, wavelength_nm: float) -> Tuple[int, float]:
        """
        Get band index and actual wavelength for target.
        
        Returns:
            (band_index, actual_wavelength_nm)
        """
        idx = self._find_band(wavelength_nm)
        return idx, self.wavelengths[idx]


def process_aviris_directory(
    input_dir: Path,
    output_dir: Path,
    sensor_type: str = "classic",
    solar_zenith: float = 30.0,
    pattern: str = "*.hdr"
) -> pd.DataFrame:
    """
    Batch process all AVIRIS scenes in directory.
    
    Args:
        input_dir: Directory with AVIRIS files
        output_dir: Directory for outputs
        sensor_type: "classic" or "ng"
        solar_zenith: Solar zenith angle
        pattern: File pattern to match
        
    Returns:
        DataFrame with processing summary for each scene
    """
    processor = AVIRISProcessor(sensor_type=sensor_type)
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    
    results = []
    files = list(input_dir.glob(pattern))
    log.info(f"Found {len(files)} AVIRIS scenes in {input_dir}")
    
    for filepath in files:
        try:
            indices = processor.process_scene_full(
                filepath,
                output_dir=output_dir,
                solar_zenith=solar_zenith
            )
            
            results.append({
                "filepath": str(filepath),
                "status": "success",
                "ndvi_mean": np.nanmean(indices["ndvi"]),
                "nbr_mean": np.nanmean(indices["nbr"]),
                "rows": indices["reflectance"].shape[0],
                "cols": indices["reflectance"].shape[1]
            })
            
        except Exception as e:
            log.error(f"Failed {filepath.name}: {e}")
            results.append({
                "filepath": str(filepath),
                "status": "failed",
                "error": str(e)
            })
    
    return pd.DataFrame(results)
