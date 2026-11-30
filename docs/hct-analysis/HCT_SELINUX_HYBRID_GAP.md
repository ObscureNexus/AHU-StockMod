# SELinux gap analysis for the AOSP-14 hybrid

## Confirmed baseline

- The stock vendor policy targets platform SELinux version `30.0`.
- The local AOSP 14 r75 policy source contains `private/compat/30.0` with the
  mapping, compatibility and ignore files required for an Android-11 vendor.
- The vendor policy contains a dedicated `hal_mtc_mfi_default` domain and an
  executable label for `android.hardware.mtc.mfi@1.0-service`.
- The MFi domain can register through hwservicemanager, call system_server and
  access USB plus generic device character nodes.
- `/dev/ttyS*` receives the platform `serial_device` label and `/dev/ttyHS0`
  receives `hci_attach_dev`. The HCT-specific `/dev/mtc-*`, `/dev/ttyV*`,
  `/dev/goc_serial`, `/dev/ttyHS2` and `/dev/ttyHS3` names have no explicit
  file-context entries in the recovered policy and therefore fall back to broad
  generic device labeling.

## Critical gap

Both the recovered boot image and the live diagnostic report
`androidboot.selinux=permissive`. The diagnostic contains AVC denials with
`permissive=1`, confirming that policy violations are logged but not enforced.
Consequently, successful stock behavior does **not** prove that the same vendor
and HCT services will operate under an enforcing AOSP-14 policy.

The stock init layer compounds this by setting several MCU and serial nodes to
mode `0666` or `0777`. Those chmod rules do not replace SELinux policy and must
not be copied as the final security design.

## Hybrid policy

1. Preserve AOSP 14 enforcing mode as the target. The stock permissive kernel
   argument is retained only as evidence and is not assigned to the future
   `BOARD_KERNEL_CMDLINE`.
2. Keep the vendor policy at compatibility level 30 through AOSP's official
   mapping; do not edit the compiled stock vendor policy blindly.
3. Define narrow types for MCU, AV/CVBS, 360-camera and FSC serial endpoints in
   the device policy only after the responsible process/domain is identified.
4. Grant device access to a small native/Binder broker rather than to arbitrary
   platform or untrusted applications.
5. Use captured enforcing AVC logs during a parked bench bring-up to refine
   rules. Never generate broad allow rules automatically from permissive logs.
6. Treat `hal_mtc_mfi_default` as a separately preserved vendor HAL. It does not
   authorize the Android HCT manager or compatibility service to access MCU
   nodes.

## Current decision

The versioned platform/vendor policy boundary is structurally viable because
AOSP 14 retains the 30.0 mapping. Enforcing runtime compatibility remains
**unproven** and is a first-boot gate, not a reason to switch the hybrid to
permissive mode permanently.
