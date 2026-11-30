# Literature Review

## 1. Introduction

Respiratory rate (RR), defined as the number of respiratory cycles per minute, is a physiological parameter that provides information about respiratory activity at rest, during exercise, and throughout recovery.

This project investigates respiratory responses to different types of physical exercise and subsequent recovery using digital spirometry. Controlled slow and fast breathing conditions are also included to evaluate respiratory rate estimation across different breathing patterns.

The study combines physiological analysis, biomedical signal processing, and validation against video-based reference measurements.

## 2. Respiratory Response to Physical Exercise

Pulmonary minute ventilation depends on respiratory frequency and tidal volume. However, these two components may respond differently to physical exercise.

Nicolò et al. [1] investigated respiratory frequency and tidal volume during high-intensity interval training. Respiratory frequency responded rapidly to changes between exercise and recovery and was strongly associated with perceived exertion.

These findings motivate the analysis of respiratory rate as an independent physiological parameter and suggest that its temporal evolution may provide information that is not captured by a single average measurement.

Different types of muscular activity may also produce different respiratory responses.

Weippert et al. [2] compared isometric and dynamic muscle contractions in 22 healthy male participants. Despite comparable heart rates, respiratory frequency, minute ventilation, and oxygen consumption were significantly lower during isometric contractions.

Lässing et al. [3] investigated cardiopulmonary responses during squat exercises with different numbers of repetitions. Their protocol included exercise intervals of 60, 120, and 180 seconds and considered respiratory rate among the measured physiological parameters.

Based on these findings, three exercise conditions are considered in the present project:

- Plank: predominantly isometric exercise.
- Squats: dynamic resistance exercise.
- Jogging: rhythmic aerobic exercise.

Each exercise was performed for 60 seconds to standardize the duration of physical activity across conditions.

Although exercise duration was controlled, the exercises differ in muscular involvement, movement patterns, and potentially exercise intensity. Therefore, the observed respiratory responses cannot be attributed exclusively to the type of exercise.

## 3. Post-Exercise Respiratory Recovery

Respiratory activity may remain elevated after exercise as the body gradually returns towards resting conditions.

The rapid respiratory responses to workload transitions observed by Nicolò et al. [1] motivate the investigation of respiratory changes immediately after exercise and throughout recovery.

Lässing et al. [3] analyzed physiological measurements obtained during the first 60 seconds following squat exercises. This provides a methodological precedent for investigating the early post-exercise response using one-minute recordings.

Michaelson et al. [4] investigated the influence of body posture on recovery following high-intensity interval training. Respiratory measurements were obtained using a metabolic cart and spirometer during three-minute recovery intervals.

Their experimental protocol supports the use of three-minute observation periods for investigating early respiratory recovery.

In the present project, post-exercise measurements are compared with resting respiratory measurements to investigate:

- The increase in respiratory rate following exercise.
- Differences between exercise conditions.
- Changes in respiratory rate during recovery.
- The extent to which respiratory rate returns towards baseline.

A three-minute observation period does not necessarily capture complete physiological recovery. Therefore, recovery will be evaluated relative to the resting baseline and the available measurements.

## 4. Respiratory Signal Acquisition

Respiratory activity can be measured through different physical quantities, including airflow, respiratory volume, acoustic signals, and chest wall displacement.

Massaroni et al. [5] reviewed contact-based respiratory monitoring methods, discussing their measurement principles, characteristics, limitations, and applications.

Airflow-based techniques capture respiratory information through the movement of air during inspiration and expiration, whereas motion-based techniques measure physical changes associated with breathing.

The choice of measurement modality influences signal characteristics and the types of artifacts that may affect subsequent analysis.

In the present project, respiratory recordings exported in WAV format will be inspected to identify their sampling characteristics, waveform morphology, noise, and potential artifacts.

The physical meaning and units of the recorded samples must be established before interpreting signal amplitudes as physiological measurements.

Preprocessing techniques will consequently be selected according to the characteristics of the acquired signals.

## 5. Experimental Protocol and Recording Duration

### 5.1. Resting Measurements

Resting respiratory measurements provide a baseline against which exercise and recovery measurements can be compared.

Hill et al. [6] investigated the influence of counting duration and measurement awareness on respiratory rate estimation in 82 adult volunteers.

Respiratory cycles were counted from video extracts lasting 15, 30, and 60 seconds. Compared with 60-second counts, shorter counting intervals underestimated respiratory rate by an average of:

- 2.19 breaths/min for 15-second intervals.
- 0.95 breaths/min for 30-second intervals.

These findings support the use of approximately 60-second recordings for resting respiratory rate measurements.

The authors also observed that awareness of respiratory monitoring could influence the measured breathing rate. This represents a potential limitation when participants are aware that their breathing is being recorded.

### 5.2. Controlled Slow and Fast Breathing

Controlled slow and fast breathing measurements are included to evaluate respiratory rate estimation over different frequency ranges.

A nominal recording duration of 90 seconds provides additional respiratory cycles compared with shorter recordings, which is particularly important during slow breathing.

The expected number of respiratory cycles in a recording is:

    N_cycles = RR * T / 60

where RR is expressed in breaths per minute and T is the recording duration in seconds.

For example, at 6 breaths/min, a 30-second recording contains approximately three respiratory cycles, whereas a 90-second recording contains approximately nine.

Recording duration also determines the nominal frequency bin spacing of the discrete Fourier transform without zero-padding:

    delta_f = 1 / T

Expressed in breaths per minute:

    delta_RR = 60 / T

| Recording duration | Frequency bin spacing |
|--------------------|-----------------------|
| 30 s               | 2.00 breaths/min      |
| 60 s               | 1.00 breaths/min      |
| 90 s               | 0.67 breaths/min      |
| 180 s              | 0.33 breaths/min      |

Frequency bin spacing is not equivalent to estimation error, since accuracy also depends on noise, signal morphology, spectral leakage, and the estimation method.

The selected duration of approximately 90 seconds represents a practical experimental choice intended to provide sufficient respiratory cycles and spectral resolution.

Using the same nominal duration for slow and fast breathing also facilitates comparison between conditions.

### 5.3. Exercise Duration and Post-Exercise Measurements

Each exercise was performed for 60 seconds.

Using a common exercise duration reduces variability associated with differences in activity duration and facilitates comparison between the three exercise conditions.

Lässing et al. [3] included 60-second squat exercise intervals and analyzed the first minute of recovery following each exercise interval.

Charlton et al. [7] also acquired physiological recordings before and immediately after treadmill exercise to investigate respiratory rate estimation across different physiological conditions.

These studies support the inclusion of early post-exercise measurements in the present protocol.

Approximately 60-second recordings are used to characterize the early respiratory response following physical exercise.

However, their average respiratory rate represents the response over the recorded interval rather than the instantaneous respiratory rate at exercise completion.

The delay between exercise completion and measurement acquisition must therefore be considered when interpreting the results.

### 5.4. Recovery Measurements

Recovery recordings with nominal durations of approximately 180 seconds are included where available.

Michaelson et al. [4] used three-minute recovery intervals with respiratory measurements obtained every minute.

This provides a methodological precedent for investigating respiratory changes over comparable observation periods.

The selected duration represents a practical compromise between observing respiratory recovery and maintaining a manageable measurement session.

The recordings will be used to investigate the return towards resting respiratory activity without assuming that complete recovery occurs within three minutes.

### 5.5. Analysis Window Duration

A single respiratory rate estimate for an entire recovery recording may conceal changes in respiratory activity.

Charlton et al. [7] evaluated respiratory rate estimation algorithms using consecutive 32-second analysis windows.

Similarly, Bae et al. [9] investigated camera-based respiratory rate estimation using 30-second recordings.

Based on these methodological precedents, 30-second analysis windows will be evaluated for the temporal analysis of recovery recordings.

A continuous 180-second recording can be divided into six non-overlapping 30-second windows.

This approach provides greater temporal information than a single respiratory rate estimate for the entire recording.

However, shorter windows contain fewer respiratory cycles and provide poorer nominal spectral resolution. The suitability of the window duration will therefore be evaluated experimentally.

### 5.6. Protocol Considerations

The nominal experimental durations are summarized below.

| Condition                         | Duration |
|-----------------------------------|----------|
| Resting respiratory measurement   | 60 s     |
| Controlled slow breathing         | 90 s     |
| Controlled fast breathing         | 90 s     |
| Plank exercise                    | 60 s     |
| Squat exercise                    | 60 s     |
| Jogging exercise                  | 60 s     |
| Early post-exercise measurement   | 60 s     |
| Recovery recording                | 180 s    |
| Proposed analysis window          | 30 s     |

The protocol is informed by previous research and signal processing considerations but is not a direct replication of a single published study.

Factors such as exercise intensity, repetition count, participant posture, resting periods, and acquisition delays may influence respiratory measurements.

Actual recording durations and available experimental information will be documented during dataset preparation.

## 6. Respiratory Rate Estimation Methods

Charlton et al. [7] conducted an extensive assessment of respiratory rate estimation algorithms based on electrocardiography and photoplethysmography.

Although ECG and PPG differ from digital spirometry, the estimation methods applied to extracted respiratory waveforms provide a useful methodological foundation for respiratory rate estimation from other physiological signals.

Based on their work, three estimation methods are considered.

### 6.1. Time-Domain Peak Detection

Time-domain methods identify individual respiratory cycles through characteristic points in the respiratory waveform.

Given consecutive respiratory events occurring at times t_i, the respiratory cycle duration is:

    T_i = t_(i+1) - t_i

Respiratory rate can then be estimated as:

    RR = 60 / mean(T_i)

This approach provides information about individual respiratory intervals, making it particularly useful for investigating changes during recovery.

However, noise, irregular breathing, and multiple local maxima within a respiratory cycle may result in incorrect event detection.

### 6.2. Frequency-Domain Estimation

Frequency-domain methods identify periodic components within a respiratory signal.

The Fast Fourier Transform (FFT) provides a computationally efficient method for obtaining the frequency-domain representation.

Respiratory rate is estimated from the dominant respiratory frequency:

    RR = 60 * f_peak

Spectral estimation is particularly suitable for signals containing relatively stable periodic patterns.

However, non-stationary breathing, harmonics, and short analysis windows may complicate the identification of the fundamental respiratory frequency.

### 6.3. Autocorrelation-Based Estimation

Autocorrelation measures the similarity between a signal and delayed versions of itself.

For a periodic respiratory waveform, maxima in the autocorrelation function may correspond to the duration of a respiratory cycle.

Respiratory rate can be estimated from the identified respiratory period:

    RR = 60 / T_peak

Unlike direct peak detection, this approach does not require the explicit identification of every individual respiratory cycle.

Its performance may nevertheless be affected by irregular breathing, harmonics, and limited recording duration.

### 6.4. Algorithm Comparison

The experimental conditions include different respiratory frequencies, breathing patterns, and potentially non-stationary respiratory activity.

Consequently, no single estimation method is assumed to perform optimally under all conditions.

The three methods will be compared against video-based reference measurements to evaluate their accuracy and robustness, particularly during post-exercise recovery.

## 7. Video-Based Reference Measurements

Respiratory activity produces physical movements of the chest and abdominal regions that can be observed through video recordings.

Shamantseva et al. [8] investigated respiratory cycle measurements using marker-based optical motion capture and compared their results against spirometry.

Most of the investigated motion-based methods showed respiratory rate differences of no more than 0.5 breaths/min and coefficients of determination of at least 0.94.

These results demonstrate the potential of respiratory movement analysis as an alternative measurement modality.

However, their specialized motion capture equipment and physical markers limit the direct applicability of their reported accuracy to conventional videos.

Bae et al. [9] investigated respiratory rate estimation using smartphone cameras and upper-body motion analysis.

Their respiratory validation study involved 50 participants. The better-performing algorithm achieved a mean absolute error of 0.78 breaths/min, using manually counted breaths from two independent observers as reference measurements.

Together with the video-based counting methodology investigated by Hill et al. [6], these findings motivate the use of manual respiratory cycle annotations in the present project.

Respiratory cycles will be annotated independently of the spirometry estimates.

The video and spirometry recordings must cover equivalent temporal intervals, particularly during recovery, when respiratory rate may change rapidly.

If recording start times or durations differ, comparisons will be restricted to the common temporal interval whenever temporal alignment can be established.

Video measurements are considered reference estimates rather than error-free ground truth because their reliability depends on recording quality, movement visibility, temporal alignment, and annotation consistency.

## 8. Statistical Validation

The evaluation of respiratory rate estimation methods requires an assessment of both numerical accuracy and agreement between measurement modalities.

Bland and Altman [10] describe methods for evaluating agreement when multiple paired measurements are obtained from individual participants.

This is particularly relevant to the present study because several respiratory conditions and recovery measurements are available for each participant.

The following evaluation metrics will be considered:

- Mean Absolute Error (MAE).
- Root Mean Squared Error (RMSE).
- Mean signed error (bias).
- Bland-Altman agreement analysis.

MAE provides an interpretable measure of estimation error in breaths per minute.

RMSE assigns greater importance to large errors, while bias indicates systematic overestimation or underestimation.

Bland-Altman analysis provides additional information about agreement between the estimated and reference respiratory rates.

Repeated measurements from the same participant cannot be treated as independent observations. This limitation will be considered when selecting statistical methods and interpreting the results.

If the dataset size does not support reliable inferential analysis, the results will be presented descriptively.

## 9. Research Scope

The reviewed literature supports the investigation of respiratory responses following exercise, the analysis of post-exercise recovery, and the estimation of respiratory rate using established signal processing techniques.

The present project combines these aspects in a single experimental framework involving:

- Resting respiratory activity.
- Controlled slow and fast breathing.
- Respiratory responses following plank, squats, and jogging.
- Post-exercise respiratory recovery.
- Comparison of respiratory rate estimation methods.
- Validation against video-based reference measurements.

The project does not aim to introduce a novel respiratory rate estimation algorithm or establish clinical validity.

Instead, it investigates the practical performance of established biomedical signal processing techniques using an independently collected experimental dataset.

## References

[1] Nicolò, A., Marcora, S. M., Bazzucchi, I.,
& Sacchetti, M. (2017).
Differential control of respiratory frequency and tidal
volume during high-intensity interval training.
Experimental Physiology, 102(8), 934-949.
https://doi.org/10.1113/EP086352

[2] Weippert, M., Behrens, M., Gonschorek, R.,
Bruhn, S., & Behrens, K. (2015).
Muscular contraction mode differently affects autonomic
control during heart rate matched exercise.
Frontiers in Physiology, 6, 156.
https://doi.org/10.3389/fphys.2015.00156

[3] Lässing, J., Hummelmann, S., Kramer, M.,
Laufs, U., Fikenzer, S., & Falz, R. (2025).
Repetition-dependent acute cardiopulmonary responses
during intensity-matched squats in males.
Experimental Physiology, 110(8), 1114-1128.
https://doi.org/10.1113/EP092363

[4] Michaelson, J. V., Brilla, L. R., Suprak, D. N.,
McLaughlin, W. L., & Dahlquist, D. T. (2019).
Effects of Two Different Recovery Postures during
High-Intensity Interval Training.
Translational Journal of the American College of
Sports Medicine, 4(4), 23-27.
https://doi.org/10.1249/TJX.0000000000000079

[5] Massaroni, C., Nicolò, A., Lo Presti, D.,
Sacchetti, M., Silvestri, S., & Schena, E. (2019).
Contact-Based Methods for Measuring Respiratory Rate.
Sensors, 19(4), 908.
https://doi.org/10.3390/s19040908

[6] Hill, A., Kelly, E., Horswill, M. S.,
& Watson, M. O. (2018).
The effects of awareness and count duration on adult
respiratory rate measurements: An experimental study.
Journal of Clinical Nursing, 27(3-4), 546-554.
https://doi.org/10.1111/jocn.13861

[7] Charlton, P. H., Bonnici, T., Tarassenko, L.,
Clifton, D. A., Beale, R., & Watkinson, P. J. (2016).
An assessment of algorithms to estimate respiratory
rate from the electrocardiogram and photoplethysmogram.
Physiological Measurement, 37(4), 610-626.
https://doi.org/10.1088/0967-3334/37/4/610

[8] Shamantseva, N. D., Klishkovskaia, T. A.,
Ananyev, S. S., Aksenov, A. Y., & Moshonkina, T. R. (2023).
Efficacy of Marker-Based Motion Capture for Respiratory
Cycle Measurement: A Comparison with Spirometry.
Sensors, 23(24), 9736.
https://doi.org/10.3390/s23249736

[9] Bae, S., et al. (2022).
Prospective validation of smartphone-based heart rate
and respiratory rate measurement algorithms.
Communications Medicine, 2, 40.
https://doi.org/10.1038/s43856-022-00102-x

[10] Bland, J. M., & Altman, D. G. (2007).
Agreement Between Methods of Measurement with Multiple
Observations Per Individual.
Journal of Biopharmaceutical Statistics, 17(4), 571-582.
https://doi.org/10.1080/10543400701329422
