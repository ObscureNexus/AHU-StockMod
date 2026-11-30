# Device framework matrix candidate

- Decision: **GENERATED FOR REVIEW — NOT ACTIVATION EVIDENCE**.
- Source instances: **78** across **57** HAL names and **63** name/version clauses.
- Provenance: every entry occurs both in the preserved LF2 vendor manifests and in the assembled analysis-product `checkvintf` gap.
- Required entries: **0**; every clause is `optional="true"` as required for a device framework compatibility matrix.

This matrix is a reviewed-input candidate, not proof that the corresponding Qualcomm/HCT services work with AOSP 14. It only declares that these stock-vendor instances are allowed for this device family. Runtime clients, SELinux, VNDK, native libraries and hardware behavior remain separate gates.
