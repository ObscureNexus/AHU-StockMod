# HCT compatibility Soong build

- Decision: **PASS**.
- Build: **AP2A.240805.005.S4**, Android **14** / SDK **34**.
- Scope: seven explicitly selected modules; no system image, OTA package or device write.
- Safety: the service backend remains hardware-disabled; the replay table is read-only test input.
- Stock integrity: all three presigned APK imports are byte-identical to the hash-bound private inputs.

| Module | Output kind | Size | SHA-256 |
|---|---|---:|---|
| `hct-car-framework-compat` | installed | 34914 | `2c20841dfacd0d6bcff025f5d70164761be74176d44f16d236351a8b5c4c58ca` |
| `hct-car-compat-core` | intermediate static library | 5975 | `3cd4340ccd533e39690c5f35798f920e5f7a5f81193e1cb2dcf3ed63916eb2e4` |
| `hct-car-readonly-replay` | installed | 384 | `a83bf3b4ca904865d3683c27ce470d76691422fd0eff8b74e5140b359950c7e2` |
| `HctCarCompatService` | installed | 24990 | `4ec2140a1510bb017808137a36233bae8346bda2330fe8deee190f5d4bbe6fdc` |
| `HCTControlInfo` | installed presigned stock APK | 2907448 | `3abccf7cc4ecb4243232ae377da1b124eb6487b747a0eeae1bac45f545953209` |
| `HCTControlSettings` | installed presigned stock APK | 2880697 | `7b8a9d9825301a5abd4f5eb539ad7d55f25d9af51d3f9f3f2c90c120e9fefed5` |
| `HCTWheelStudy` | installed presigned stock APK | 879812 | `062c0e40a9fc571279e9259c302a006a089b67a3b15ed1dfd912c365baf6cbb3` |

The static `hct-car-compat-core` JAR is an intermediate by design and is embedded in `HctCarCompatService`; the other six artifacts are installed into the generic ARM64 staging tree. This validates Soong compilation and packaging only. It does not prove an exact-device product, VINTF/SELinux image closure, bootability or hardware behavior.
