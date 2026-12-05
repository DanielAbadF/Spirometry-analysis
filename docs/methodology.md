# Signal Processing Methodology

## Audio processing

The WAV recordings are loaded as floating-point mono signals. The audio
is filtered with a fourth-order Butterworth band-pass filter (100–1500 Hz)
using forward-backward filtering. RMS amplitude is calculated over consecutive,
non-overlapping 20 ms windows, yielding an envelope sampled at approximately
50 Hz for the acquired 48 kHz recordings. The envelope is smoothed with a
Gaussian filter (standard deviation 0.1 s) and normalized by its 95th percentile.

Respiratory rate is estimated using peak detection, autocorrelation, Welch
spectral analysis, and a robust windowed autocorrelation method (30 s windows,
15 s step). These are unchanged from the existing implementation.

## Video reference

A thoracic ROI is selected on the first resized frame of the chosen video
interval (maximum width 480 pixels). Sparse Lucas–Kanade tracks outside an
expanded ROI are checked by forward–backward consistency. A similarity
transform is estimated with RANSAC and periodically updated keyframes. This
assumes that most consistent external features belong to the static scene.
The ROI is propagated by the camera transform; the patch is warped into its
original coordinate system. Signed Farnebäck dense flow is then computed
between consecutive aligned patches at approximately 10 Hz. Horizontal and
vertical mean flow are extracted from the whole ROI and its four quadrants.

If sparse registration fails, spatially separated textured tiles outside the
ROI are compared. Consistent photometric stability permits an identity
transform; consensus among phase-correlation translations permits a
translation-only update. These fallback samples are recorded and flagged
for review. Without sufficient evidence, the sample is rejected. Large
frame-to-frame displacements (above 5 resized pixels per sample) are also
rejected. Three seconds without reliable registration stop the current
extraction run. A later manual ROI selection can restart it. Bounded missing
intervals of up to 0.5 s are linearly interpolated only for filtering; peaks
near missing samples and periods crossing missing samples are excluded.
Longer gaps and ROI restarts separate segments. Each segment requires at
least 20 s of observed samples and one usable period. Coverage counts only
observed samples. Segment boundaries and interpolation counts are recorded.
The pooled temporal estimate uses the median of within-segment periods only;
no periods are counted across gaps. The spectral estimate is an observed-sample-weighted
mean of segment spectral estimates. The motion
channels are band-pass filtered (0.1–1.5 Hz). The channel with highest spectral
concentration around its dominant in-band frequency is used to generate
candidate respiratory events. Candidates are flagged for review using
heuristic spectral, interval and tracking consistency criteria. No audio
estimates are used in this procedure.

Candidate events are not ground truth. Ideally comparison intervals are visually checked and annotated at one
consistent respiratory phase per cycle. In this dataset manual review is
partial; the remaining reference events are automatic candidates.
The ROI is not independently tracked relative to the background: posture
changes, occlusion, parallax, moving background objects and large changes of
framing may invalidate the estimate. The user can reselect the ROI at a later video timestamp; restarts are saved
for reproducibility and the valid segments are retained. The tracking diagnostics
and optional local ROI previews support visual inspection.

## Validation

Video time is defined as audio time plus the documented synchronization
offset. A contiguous overlapping artifact-free interval is selected per pair.
Reference rate is 60 times the number of complete respiratory cycles divided
by elapsed time between the first and last reference events in that interval.
All audio estimators are recomputed on that same interval, with preprocessing
performed on the full WAV before cropping. Intervals shorter than 30 s between
boundary events are not used, ensuring the robust estimator has a full window.

The initial candidate evaluation reports MAE, RMSE, bias, descriptive Bland–Altman limits and the fraction of
estimates near twice or half the reference rate. Metrics use the same
complete-case subset for all four methods; method availability and skipped
recordings are reported separately. Repeated recordings from the same two
participants are not independent; agreement metrics are descriptive and not
population-level inference. The candidate-only validation is exploratory.

## Reference quality and synchronization sensitivity

Candidate audio–video offsets were obtained from multiband acoustic envelope
correlation; offsets are not independently verified. The original comparison
uses 14 automatic video references. The initial screened set contains seven
references (two saved visual confirmations, one reported confirmation and
four automatic visual-consensus references). Pixel intensity changes over a
tracked 8 × 8 spatial grid provide complementary frequency estimates.

The experimental harmonic video variant pools spatial spectra, screens
possible subharmonics of the dominant peak, forms a signed PCA projection
and detects events after frequency-selective filtering. The original seven
references remain unchanged. Two additional candidates meet the diagnostic
quality gate and agree within 2 RPM with the intensity estimate; two
lower-confidence cases are included only in the extended exploratory set.
These post-development selection rules do not constitute independent
validation. Offset sensitivity is assessed at ±1, ±2 and ±5 s and at zero
on fixed event support.

## Noise experiment

Zero-mean Gaussian white noise is scaled to the requested realized power
ratio using the variance of the original mono WAV and added before
preprocessing. SNRs are 20, 10, 5, 0 and −5 dB, with 20 realizations per
level and seed 42. The same noise realization is used for all methods.
Stability is measured against each method's original full-recording
estimate for 30 WAVs; reference-relative error uses the original 14
candidate intervals. Availability and common-case error are reported.
The experiment evaluates additive white noise, not all real artifacts;
band-pass filtering changes effective SNR.

## Recovery experiment

The local normalized ACF component of Robust is evaluated in 30 s windows
with a 5 s step. ACF and Welch are diagnostic comparisons; disagreement
does not automatically remove or correct a local estimate. The 10 continuous
and 10 late-recovery recordings are analyzed separately. Baselines are
matched by participant, session and recording date. Missing or mismatched
baselines prevent calculation of baseline-relative metrics. Descriptive
slopes, first/last window RR, availability and positive area above baseline
between window centers summarize the curves. The recording start is not
necessarily the exact end of exercise. Overlapping windows are dependent,
and local harmonic errors can mimic physiological change.

See [Literature Review](literature.md) for background and
[VALIDATION.md](../VALIDATION.md) for reproduction instructions.
