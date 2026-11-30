# VNDK-30 compatibility snapshot

- Flattened APEX: `com.android.vndk.v30` in stock `system_ext.img`.
- 32-bit libraries: **284**, 46,609,912 bytes.
- 64-bit libraries: **284**, 65,318,864 bytes.
- APEX public-key SHA-256: `7988175789751f247f79c7d76e2334cc3621796a7516c90bbe65e8b0f6f1f4d3`.
- Critical 64-bit HAL direct dependencies covered: **70/70**.
- Closure result: **PASS**.

## Declared library lists

| List | Entries |
|---|---:|
| `llndk.libraries.30.txt` | 22 |
| `vndkcore.libraries.30.txt` | 254 |
| `vndkprivate.libraries.30.txt` | 5 |
| `vndkproduct.libraries.30.txt` | 0 |
| `vndksp.libraries.30.txt` | 36 |

## Integration decision

Use a build-generated, tag-matched VNDK-30 compatibility APEX in AOSP 14. The stock flattened APEX is evidence and a closure oracle, not a blind copy candidate.
AOSP's VNDK snapshot/prebuilt project remains a full-build prerequisite. Importing this 112-MiB flattened directory into the research tree would duplicate firmware data and would not establish APEX signing or linker-namespace correctness.
