# M06 figure gallery: Cross-circuit registration accuracy

I evaluate how accurately telemetry-derived passing times reproduce official timing-line intervals across **12 circuits**. This is a development analysis. It does not independently validate corner-time estimates or remove the documented source-leakage concern.

## Figure gallery

### Figure 01: Reconstruction error in official sector duration for the studied methods

[![Reconstruction error in official sector duration for the studied methods.](figures/m06_01_primary_duration_rms.png)](figures/m06_01_primary_duration_rms.png)

*Reconstruction error in official sector duration for the studied methods.*

### Figure 02: Paired comparison between the simple trajectory method and frozen Method D

[![Paired comparison between the simple trajectory method and frozen Method D.](figures/m06_02_paired_k0_vs_d.png)](figures/m06_02_paired_k0_vs_d.png)

*Paired comparison between the simple trajectory method and frozen Method D.*

### Figure 03: Diagnostic tests for the proposed reconstruction mechanism

[![Diagnostic tests for the proposed reconstruction mechanism.](figures/m06_03_mechanism_h1.png)](figures/m06_03_mechanism_h1.png)

*Diagnostic tests for the proposed reconstruction mechanism.*

### Figure 04: Sensitivity of timing reconstruction to relative feed lag

[![Sensitivity of timing reconstruction to relative feed lag.](figures/m06_04_relative_lag.png)](figures/m06_04_relative_lag.png)

*Sensitivity of timing reconstruction to relative feed lag.*

### Figure 05: Constructed scenario where line-level agreement conceals local timing error

[![Constructed scenario where line-level agreement conceals local timing error.](figures/m06_05_adversarial_scenario.png)](figures/m06_05_adversarial_scenario.png)

*Constructed scenario where line-level agreement conceals local timing error. This is a diagnostic scenario, not observed car-time truth.*

### Figure 06: A controlled test of the mechanism and anchor assumptions

[![A controlled test of the mechanism and anchor assumptions.](figures/m06_06_e2_mechanism_gate.png)](figures/m06_06_e2_mechanism_gate.png)

*A controlled test of the mechanism and anchor assumptions.*

### Figure 07: Effect of alternative clock offsets on reconstruction accuracy

[![Effect of alternative clock offsets on reconstruction accuracy.](figures/m06_07_offset_sensitivity.png)](figures/m06_07_offset_sensitivity.png)

*Effect of alternative clock offsets on reconstruction accuracy.*

### Figure 08: Circuit-level comparison of errors and uncertainty across the development panel

[![Circuit-level comparison of errors and uncertainty across the development panel.](figures/m06_08_cross_circuit.png)](figures/m06_08_cross_circuit.png)

*Circuit-level comparison of errors and uncertainty across the development panel.*

### Figure 09: Circuit geometry and sample context across the analyzed tracks

[![Circuit geometry and sample context across the analyzed tracks.](figures/m06_09_circuit_atlas.png)](figures/m06_09_circuit_atlas.png)

*Circuit geometry and sample context across the analyzed tracks.*

### Figure 10: A detailed example of timing reconstruction failure

[![A detailed example of timing reconstruction failure.](figures/m06_10_failure_anatomy.png)](figures/m06_10_failure_anatomy.png)

*A detailed example of timing reconstruction failure.*

### Figure 11: An illustrative qualifying lap pair with reconstructed station and official sector context

[![An illustrative qualifying lap pair with reconstructed station and official sector context.](figures/m06_11_driver_comparison.png)](figures/m06_11_driver_comparison.png)

*An illustrative qualifying lap pair with reconstructed station and official sector context.*

### Figure 12: How registration methods rank across observed circuits

[![How registration methods rank across observed circuits.](figures/m06_12_method_ranking.png)](figures/m06_12_method_ranking.png)

*How registration methods rank across observed circuits.*

### Figure 13: Distribution of timing error on the common supported observations

[![Distribution of timing error on the common supported observations.](figures/m06_13_error_distributions.png)](figures/m06_13_error_distributions.png)

*Distribution of timing error on the common supported observations.*

### Figure 14: Whether reported uncertainty ranges are consistent with observed errors

[![Whether reported uncertainty ranges are consistent with observed errors.](figures/m06_14_uncertainty_calibration.png)](figures/m06_14_uncertainty_calibration.png)

*Whether reported uncertainty ranges are consistent with observed errors.*

### Figure 15: Sensitivity to station shifts, masks and lap-boundary assumptions

[![Sensitivity to station shifts, masks and lap-boundary assumptions.](figures/m06_15_sensitivity.png)](figures/m06_15_sensitivity.png)

*Sensitivity to station shifts, masks and lap-boundary assumptions.*

### Figure 16: Negative controls and checks against data leakage or invalid inference

[![Negative controls and checks against data leakage or invalid inference.](figures/m06_16_falsification.png)](figures/m06_16_falsification.png)

*Negative controls and checks against data leakage or invalid inference.*

### Figure 17: An example of a plausible reconstruction that fails a more demanding check

[![An example of a plausible reconstruction that fails a more demanding check.](figures/m06_17_plausible_but_wrong.png)](figures/m06_17_plausible_but_wrong.png)

*An example of a plausible reconstruction that fails a more demanding check.*

### Figure 18: Synthetic proof that errors at corners can cancel at sector boundaries

[![Synthetic proof that errors at corners can cancel at sector boundaries.](figures/m06_18_sector_vs_corner.png)](figures/m06_18_sector_vs_corner.png)

*Synthetic proof that errors at corners can cancel at sector boundaries. It is not independent validation of local F1 timing.*

### Figure 19: The proposed two-lap time-resolution benchmark compared with development error

[![The proposed two-lap time-resolution benchmark compared with development error.](figures/m06_19_b50_context.png)](figures/m06_19_b50_context.png)

*The proposed two-lap time-resolution benchmark compared with development error.*

## Research documentation

The [M06 research chapter](../../../research/m06/README.md) introduces the question and conclusions. The [technical report](report.md) provides the mathematical formulation, sample definitions and numerical findings. The [validation tests](../../../tests/validation/README.md) explain the checks applied to the implementation.
