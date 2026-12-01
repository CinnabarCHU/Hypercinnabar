"""Locate the callable wrappers and source-attributed MATLAB implementations."""
from pathlib import Path


def role_paths(matlab: Path):
    public = matlab / '+acmaster'
    roles = {(f.parent.name[1:], f.stem): (f, f) for f in public.glob('+*/*.m')}
    # Case-only package names would overwrite each other's analyzer on macOS.
    spectral = public / '+spectralmoments'
    for method, role, wrapper, impl in (
        ('SpectralMoments', 'analyzer', public/'SpectralMoments.m', 'modernSpectralMoments'),
        ('spectralmoments', 'analyzer', spectral/'analyzer.m', 'windowedSpectralMoments'),
        ('spectralmoments', 'helper', spectral/'helper.m', 'windowedSpectralDefaults'),
    ):
        implementation = matlab / '+accompat' / (impl + '.m')
        assert wrapper.is_file() and implementation.is_file()
        roles[method, role] = (wrapper, implementation)
    return roles
