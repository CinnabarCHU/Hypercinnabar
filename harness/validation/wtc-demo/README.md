# Wavelet coherence: three records, two timescales

From the repository root with upstream/master at dcba4279168745b563e0535b954297023dd62fc7:
`addpath('harness/validation/wtc-demo'); run_wtc_demo`. Numerical MATLAB test; no provider or model credentials. Uses the Acycle acmaster analyzer with 300 AR(1) pairs per comparison. Checks R², COI, cross-wavelet and periods against upstream wtcML (no upstream significance comparison). See Grinsted et al. (2004), https://doi.org/10.5194/npg-11-561-2004 .

- Cheng et al. (2016), https://doi.org/10.1038/nature18591 . NOAA/WDS https://doi.org/10.25921/xv05-8s73 accessed 2026-12-12. china_1ka.tsv: published cave composite (not insolation-corrected anomalies), arithmetic mean at exact duplicate ages, then time average of piecewise linear interpolation in centered 1 kyr bins, first bin clipped at the original start. No extrapolation. 0–640 ka BP.
- LR04: Lisiecki & Raymo (2005), https://doi.org/10.1029/2004PA001071 . Use upstream Acycle LR04stack5320ka.txt on both age axes. age_map.tsv contains only first two columns to 2600 ka of https://www.lorraine-lisiecki.com/LR04_constsed_Lisiecki2010.txt (Lisiecki 2010, https://doi.org/10.1038/ngeo828 ). Linear interpolation on each age axis to 1 kyr. The alternate chronology is not new observations or a fully independent chronology.
- La2004: Laskar et al. (2004), https://doi.org/10.1051/0004-6361:20041335 . Acycle La04.mat columns 1, 3, 4: age, obliquity and precession. The precession index is not a specific daily insolation. Use published signs. Ages increase into the past.

Bands 18–24 and 36–46 kyr. Summaries pool time-scale cells with period <= COI and weight cells equally on the log scale grid. Coverage is pointwise only, not an independent count or a global significance test. Phase = arg(X conj(Y)). LR04 is orbitally tuned. Do not infer independent causation or a unique time delay from WTC.
