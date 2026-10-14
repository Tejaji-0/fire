# Data Source Access Status

Verified October 10, 2026 without printing or storing secret values.

| Source | Status | Intended use |
| --- | --- | --- |
| NASA Earthdata | Configured and authenticated through Windows `_netrc` | Satellite observation, vegetation, and soil-moisture products |
| Copernicus CDS | Configured; `cdsapi` client initializes with credentials | ERA5/ERA5-Land weather and soil variables |
| OpenTopography | Rotated user-scoped key authenticated successfully; current VS Code agent requires user-scope injection or a full application restart | Terrain and slope/aspect acquisition |
| Earth Engine | EECU quota exhausted | Do not retry until quota is restored |

## Frozen decisions

- Initial deployment region: Western CONUS.
- Target: WFIGS wildfire discovery, not inferred ignition.
- Public downloads/APIs may be processed locally.
- Reserve 2025 as an untouched evaluation year.
- Additional storage budget: 20 GB.
- Working experiment deadline: two hours.

## OpenTopography setup, only if needed

1. Create or sign in to an OpenTopography account and obtain an API key.
1. In a private PowerShell terminal, run:

```powershell
setx OPENTOPOGRAPHY_API_KEY "YOUR_KEY"
```

1. Restart VS Code so the new environment variable is available.
1. Never paste the key into chat, source code, configuration files, or Git.

The previously exposed key was revoked and replaced. The replacement value was
validated through a status-only request and is not stored in this repository.

OpenTopography is optional; USGS public terrain sources can avoid this credential.
