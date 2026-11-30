# Stock kernel / FCM-5 analysis

- Captured kernel: **4.14.190**, 4935 parsed Kconfig entries.
- Applicable FCM-5 groups: **5**; skipped conditional groups: 3.
- Required configs: **260/260** matched.
- Static FCM kernel result: **PASS**.

This checks the captured `/proc/config.gz` against the kernel clauses in the stock FCM-5 matrix. It is not a substitute for Android's `checkvintf` runtime check.

## Official AOSP 14 r75 source check

- Minimum LTS: **4.14.180**; runtime version compatible: **True**.
- Requirements: **260/260** matched.
- Requirement set equals the stock assembled FCM-5 kernel clauses: **True**.
- Result: **PASS**.

## Feature inventory

| Area | Values |
|---|---|
| architecture and compat | `ARM64=y, 64BIT=y, COMPAT=y, ARMV8_DEPRECATED=y, CP15_BARRIER_EMULATION=y, SETEND_EMULATION=y, SWP_EMULATION=y` |
| android ipc and namespaces | `ANDROID=y, ANDROID_BINDER_IPC=y, ANDROID_BINDERFS=y, ANDROID_BINDER_DEVICES=binder,hwbinder,vndbinder, ASHMEM=y, NAMESPACES=y, PID_NS=n, NET_NS=y, UTS_NS=y, IPC_NS=n` |
| security | `SECURITY=y, SECURITY_SELINUX=y, SECURITY_SELINUX_BOOTPARAM=n, SECURITY_SELINUX_DEVELOP=y, AUDIT=y, SECCOMP=y, SECCOMP_FILTER=y, BPF_JIT=y, BPF_JIT_ALWAYS_ON=y` |
| storage and verified boot | `BLK_DEV_DM=y, DM_VERITY=y, DM_VERITY_FEC=y, DM_CRYPT=y, EXT4_FS=y, EXT4_FS_POSIX_ACL=y, F2FS_FS=y, F2FS_FS_POSIX_ACL=y, OVERLAY_FS=y, SQUASHFS=n` |
| cgroups | `CGROUPS=y, CGROUP_BPF=y, CGROUP_CPUACCT=y, CGROUP_FREEZER=y, CGROUP_SCHED=y, MEMCG=y, CPUSETS=y` |
| hardware frameworks | `DRM=y, FB=y, BACKLIGHT_CLASS_DEVICE=y, INPUT_TOUCHSCREEN=y, SND=y, USB=y, USB_GADGET=y, CFG80211=y, WLAN=y` |

## FCM mismatches

None in the applicable 4.14 groups.

## Interpretation

The stock 4.14 kernel is suitable as a preservation baseline for a first hybrid bring-up only. Passing FCM-5 does not prove Android 14 userspace compatibility, QLED/touch correctness, or enforcing SELinux operation. The prebuilt boot kernel and its DTBO should remain unchanged for the first bench image.
