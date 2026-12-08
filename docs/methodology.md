# \# Signal Processing and Computer Vision Methodology

# 

# \## 1. Experimental acquisition

# 

# The dataset consists of 30 paired digital-spirometry WAV and

# smartphone video recordings from two participants.

# 

# The protocol includes resting breathing, controlled slow and

# fast breathing, and recovery after one-minute exercise bouts.

# 

# All measurements were performed while seated.

# 

# A third person held the smartphone at approximately one meter

# from the participant, recording the torso from a frontal view.

# 

# WAV recordings were acquired using Audacity.

# 

# No nasal clip was used. A standardized nasal/oral breathing

# route was not documented for both participants.

# 

# The precise device model and calibrated relationship between

# sample amplitude and airflow or volume were not established.

# 

# Consequently, the analysis focuses on respiratory periodicity

# rather than calibrated spirometric amplitudes.

# 

# \## 2. WAV preprocessing

# 

# All four respiratory rate estimators receive the same

# preprocessed respiratory envelope.

# 

# \### 2.1 Signal loading

# 

# WAV samples are converted to floating-point values.

# Multichannel recordings are converted to mono.

# 

# Sampling frequencies are obtained from the file headers.

# 

# \### 2.2 Band-pass filtering

# 

# A fourth-order Butterworth band-pass filter is applied with

# cutoff frequencies of 100 and 1500 Hz.

# 

# Second-order sections and forward-backward filtering are used.

# 

# This is a zero-phase offline operation, not a causal

# real-time filter.

# 

# The passband isolates the respiratory-related signal energy

# observed in the acquired recordings.

# 

# \### 2.3 RMS envelope

# 

# The filtered waveform is divided into non-overlapping blocks

# of approximately 20 ms.

# 

# For block length L:

# 

# $$

# e\[k]=\\sqrt{\\frac{1}{L}\\sum\_{j=0}^{L-1}x\_b\[kL+j]^2}

# $$

# 

# where:

# 

# \- $x\_b$ is the filtered waveform.

# \- $L=\\operatorname{round}(f\_s/50)$.

# \- $f\_s$ is the original sampling frequency.

# 

# The resulting envelope has a sampling frequency of

# approximately 50 Hz.

# 

# \### 2.4 Smoothing and normalization

# 

# Gaussian smoothing is applied with a standard deviation

# of 0.1 seconds.

# 

# The envelope is then divided by its 95th percentile,

# when positive.

# 

# This reduces sensitivity to isolated amplitude extremes

# compared with maximum-based normalization.

# 

# \## 3. Respiratory rate estimators

# 

# \### 3.1 Peak detection

# 

# Local envelope maxima are detected using:

# 

# \- Minimum peak separation: 0.6 seconds.

# \- Minimum prominence: 0.2.

# 

# Respiratory rate is estimated from the median interval

# between successive detected peaks.

# 

# $$

# RR\_{Peaks}=

# \\frac{60}{\\operatorname{median}\_i((p\_{i+1}-p\_i)/f\_e)}

# $$

# 

# A limitation is that inspiration and expiration may both

# generate local maxima, producing harmonic doubling.

# 

# Unlike the other estimators, the implemented Peaks method

# does not explicitly restrict estimates to 6-80 breaths/min.

# 

# \### 3.2 Conventional autocorrelation

# 

# The envelope is mean-centered:

# 

# $$

# v\[k]=e\[k]-\\bar e

# $$

# 

# Autocorrelation is normalized by zero-lag energy:

# 

# $$

# r\[\\ell]=

# \\frac{

# \\sum\_{k=0}^{N-\\ell-1}v\[k]v\[k+\\ell]

# }{

# \\sum\_{k=0}^{N-1}v\[k]^2

# }

# $$

# 

# Positive local maxima corresponding to 6-80 breaths/min

# are considered.

# 

# The shortest candidate lag reaching at least 80% of the

# strongest positive candidate is selected.

# 

# The estimated respiratory rate is:

# 

# $$

# RR=\\frac{60f\_e}{\\ell}

# $$

# 

# \### 3.3 Welch spectral estimation

# 

# Power spectral density is estimated using Welch's method.

# 

# The implementation uses segments of at most 30 seconds

# and the remaining default SciPy Welch parameters.

# 

# The dominant frequency within the respiratory band

# is selected:

# 

# $$

# RR\_{Welch}=

# 60\\underset{f\\in\[0.1,80/60]}{\\operatorname{argmax}}

# \\widehat S\_{ee}(f)

# $$

# 

# The dominant spectral component may correspond to a

# harmonic rather than the fundamental respiratory frequency.

# 

# \### 3.4 Windowed normalized autocorrelation (Robust)

# 

# The proposed estimator combines:

# 

# \- Local temporal analysis.

# \- Square-root amplitude compression.

# \- Linear detrending.

# \- Overlap-energy normalization.

# \- Local correlation quality screening.

# \- Median aggregation.

# 

# The respiratory envelope is divided into 30-second

# windows with a 15-second step.

# 

# Each window is transformed using:

# 

# $$

# u\[k]=\\operatorname{detrend}(\\sqrt{\\max(e\[k],0)})

# $$

# 

# The overlap-normalized autocorrelation is:

# 

# $$

# \\rho\[\\ell]=

# \\frac{

# \\sum\_{k=0}^{N-\\ell-1}u\[k]u\[k+\\ell]

# }{

# \\sqrt{

# \\left(\\sum\_{k=0}^{N-\\ell-1}u\[k]^2\\right)

# \\left(\\sum\_{k=0}^{N-\\ell-1}u\[k+\\ell]^2\\right)

# }

# }

# $$

# 

# Candidate lag selection:

# 

# 1\. Restrict lags to the 6-80 breaths/min range.

# 2\. Restrict the maximum lag to one-third of the window.

# 3\. Identify local autocorrelation maxima.

# 4\. Reject the window if the strongest candidate is below 0.2.

# 5\. Select the shortest candidate reaching at least 90%

# &#x20;  of the strongest candidate.

# 6\. Convert the selected lag to respiratory rate.

# 

# The final recording-level estimate is:

# 

# $$

# RR\_{Robust}=

# \\operatorname{median}\_{j\\in\\mathcal V}

# \\left(\\frac{60f\_e}{\\ell\_j}\\right)

# $$

# 

# where $\\mathcal V$ contains the valid local windows.

# 

# \### 3.5 Motivation and limitations

# 

# Local analysis accommodates temporal changes in breathing.

# 

# Overlap-energy normalization accounts for the different

# energies of the signal portions compared at each lag.

# 

# Median aggregation reduces the influence of a minority

# of erroneous local estimates.

# 

# However:

# 

# \- Systematic harmonic errors remain possible.

# \- A single valid window provides no aggregation benefit.

# \- The parameters are empirical engineering choices.

# \- No independent ablation experiment isolates the

# &#x20; contribution of each modification.

# 

# On the 28 accepted clean reference intervals, all 140

# full windows produce valid local estimates.

# 

# The median number of windows per recording is four,

# with a range of one to eleven.

# 

# \## 4. Computer vision pipeline

# 

# \### 4.1 Thoracic ROI

# 

# A thoracic region of interest is manually selected.

# 

# Frames are resized to a maximum width of 480 pixels

# for processing.

# 

# The selected ROI defines the region from which

# respiratory motion is extracted.

# 

# \### 4.2 Background feature tracking

# 

# Sparse Lucas-Kanade optical flow tracks image features

# outside an expanded thoracic ROI.

# 

# Forward-backward consistency is used to reject

# unreliable feature correspondences.

# 

# \### 4.3 Camera motion compensation

# 

# A similarity transformation is estimated using RANSAC.

# 

# The transformation aligns the current frame with the

# reference coordinate system.

# 

# This reduces motion caused by the handheld camera

# before analyzing local thoracic displacement.

# 

# The approach assumes that sufficiently consistent

# external features belong to the static background.

# 

# \### 4.4 Registration fallbacks

# 

# When sparse feature registration is unreliable,

# alternative strategies use:

# 

# \- Photometric stability of background regions.

# \- Phase correlation between textured background tiles.

# \- Consensus among estimated background translations.

# 

# An identity or translation-only transformation may

# be accepted when supported by the observed background.

# 

# Otherwise, the motion sample is rejected.

# 

# Large frame-to-frame displacements are also rejected.

# 

# Sustained registration failure terminates the current

# extraction segment. A manually selected ROI can restart

# processing at a later timestamp.

# 

# \### 4.5 Dense optical flow

# 

# Signed Farneback optical flow is computed between

# consecutive aligned thoracic patches at approximately

# 10 Hz.

# 

# Horizontal and vertical mean flow are extracted from:

# 

# \- The complete thoracic ROI.

# \- Upper-left quadrant.

# \- Upper-right quadrant.

# \- Lower-left quadrant.

# \- Lower-right quadrant.

# 

# This produces ten signed motion channels.

# 

# Each channel is band-pass filtered between 0.1 and 1.5 Hz.

# 

# \### 4.6 Respiratory event estimation

# 

# The `tracked\_v3` detector selects the channel with

# the greatest spectral concentration around its

# dominant in-band frequency.

# 

# The dominant frequency guides respiratory peak spacing.

# 

# Short missing intervals of up to 0.5 seconds may be

# interpolated for filtering.

# 

# Events near invalid samples and periods crossing rejected

# intervals are excluded.

# 

# Longer gaps and ROI restarts separate the recording

# into distinct segments.

# 

# Periods are never calculated across segment boundaries.

# 

# \### 4.7 Experimental harmonic refinement

# 

# A separate experimental variant investigates harmonic

# ambiguity using:

# 

# 1\. Spatial spectral pooling across ROI quadrants.

# 2\. Lower-frequency candidate screening.

# 3\. Signed principal component projection.

# 4\. Frequency-selective filtering.

# 5\. Respiratory event detection.

# 6\. Diagnostic quality screening.

# 

# The quality gate considers coverage, number of observed

# periods, spectral concentration, projected variance,

# local spectral support and harmonic ambiguity.

# 

# This variant is evaluated independently of the original

# detector's final manual-reference agreement.

# 

# It must not be interpreted as eliminating all harmonic errors.

# 

# \## 5. Audiovisual synchronization

# 

# The WAV and video audio are converted to mono and

# resampled to 8 kHz.

# 

# Log-RMS acoustic envelopes are extracted at 100 Hz

# in four frequency bands:

# 

# \- 100-300 Hz.

# \- 300-700 Hz.

# \- 700-1500 Hz.

# \- 1500-3000 Hz.

# 

# Smoothed and detrended features are compared using

# normalized cross-correlation.

# 

# The initial pass uses 20-second windows and requires

# consistent offset evidence across multiple windows.

# 

# The second pass aggregates 6-second blocks and evaluates

# held-out blocks.

# 

# The synchronization convention is:

# 

# $$

# t\_{video}=t\_{WAV}+\\delta

# $$

# 

# No independent hardware synchronization signal was recorded.

# 

# Unresolved offsets use nominal zero alignment and are

# included in separate sensitivity analyses.

# 

# \## 6. Manual reference estimation

# 

# Independent manual phase annotations define respiratory

# events through inspiration-to-expiration transitions.

# 

# The reference rate is calculated from uninterrupted

# same-phase events:

# 

# $$

# RR\_{manual}=\\frac{60(N-1)}{t\_N-t\_1}

# $$

# 

# All WAV-based estimators are evaluated on the corresponding

# manual-reference interval.

# 

# Preprocessing is performed on the full WAV before

# extracting the comparison interval.

# 

# The reference represents the reciprocal of the mean

# inter-event interval, which need not equal a median-based

# estimate when breathing is nonstationary.

# 

# See \[VALIDATION.md](../VALIDATION.md) for reference

# acceptance, synchronization categories and evaluation metrics.

# 

# \## 7. Additive noise experiments

# 

# Zero-mean Gaussian noise is generated and scaled to

# the requested realized input SNR.

# 

# $$

# \\tilde{x}\[n]=x\[n]+\\alpha z\[n]

# $$

# 

# $$

# \\alpha=\\sqrt{

# \\frac{P\_x}{P\_z10^{SNR\_{dB}/10}}

# }

# $$

# 

# where:

# 

# \- $P\_x$ is the mean-centered WAV signal power.

# \- $P\_z$ is the mean-centered generated noise power.

# 

# Noise is added before preprocessing.

# 

# The experiments evaluate:

# 

# \- Stability relative to original estimates on 30 WAVs.

# \- Accuracy relative to 28 accepted manual references.

# 

# Five input SNR levels and 20 realizations per level

# are evaluated using random seed 42.

# 

# The same noise realization is used across the four

# estimators within each experiment.

# 

# Band-pass filtering changes the effective SNR.

# 

# These experiments do not simulate every possible

# physiological, environmental or motion artifact.

# 

# \## 8. Recovery analysis

# 

# The local normalized autocorrelation estimator is

# evaluated using:

# 

# \- Window duration: 30 seconds.

# \- Step duration: 5 seconds.

# \- Window overlap: 83.3%.

# 

# Estimates are associated with window centers rather

# than interpreted as instantaneous respiratory rates.

# 

# Continuous and late-recovery recordings are analyzed

# separately.

# 

# Recovery summaries include:

# 

# \- First and last valid local respiratory rates.

# \- Median and maximum respiratory rates.

# \- Estimator availability.

# \- Linear respiratory rate slope.

# \- Baseline-relative quantities when a matching

# &#x20; resting measurement exists.

# 

# Baseline matching uses participant, session and date.

# 

# The beginning of a recording does not necessarily

# correspond to the exact end of exercise.

# 

# Local harmonic errors may resemble physiological

# changes. Overlapping windows are also statistically

# dependent.

# 

# \## 9. Implementation

# 

# | Module | Responsibility |

# | --- | --- |

# | `src/io.py` | WAV loading |

# | `src/preprocessing.py` | Filtering and envelope extraction |

# | `src/estimation.py` | Peaks, ACF and Welch estimators |

# | `src/robust\_estimation.py` | Windowed normalized ACF |

# | `src/optical\_flow.py` | Camera compensation and motion extraction |

# | `src/visualization.py` | Signal visualization |

# 

# The implementation uses Python, NumPy, SciPy, pandas,

# OpenCV and Matplotlib.

# 

# FFmpeg and FFprobe support multimedia processing

# and audiovisual synchronization.

# 

# \## 10. Scientific scope

# 

# The methodology was developed and evaluated using

# the same two-participant dataset.

# 

# Manual visual references are independent of automatic

# rate estimates but are not calibrated physiological

# ground truth.

# 

# The findings are descriptive and exploratory.

# 

# Clinical validation would require independent reference

# measurements, standardized acquisition and evaluation

# on a larger held-out population.

# 

# See \[Literature Review](literature.md) for the scientific

# background.

