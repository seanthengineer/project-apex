"""M09 Advanced Corner Performance Analysis (development; not independently validated).

M09.2 provides the measurement foundation only: typed measurement contracts and the evidence
gate that decides whether a corner-phase measurement (entry speed, braking onset, minimum
speed, throttle reapplication, exit speed, following-straight speed) may support a statement,
under the frozen protocol docs/research/m09/protocol.md and the M08A evidence rules.

Modules
  contracts      Measurement, MethodReading, SampleSupport, Qualification and related records
  evidence_gate  qualify_measurement, qualify_comparison and the alignment assessments

No FastF1 imports. No corner-level time advantage or causal interpretation is authorized.
"""

from apex.corner_analysis.contracts import (
    ANALYSIS_VERSION,
    PROTOCOL_VERSION,
    Measurement,
    MeasurementKey,
    MethodReading,
    Qualification,
    SampleSupport,
)
from apex.corner_analysis.evidence_gate import (
    EligibilityUpgradeError,
    qualify_comparison,
    qualify_measurement,
    record,
    require,
)

__all__ = ["ANALYSIS_VERSION", "PROTOCOL_VERSION", "EligibilityUpgradeError", "Measurement",
           "MeasurementKey", "MethodReading", "Qualification", "SampleSupport",
           "qualify_comparison", "qualify_measurement", "record", "require"]
