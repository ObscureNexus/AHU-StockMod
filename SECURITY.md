# Security

## Reporting a problem
Please open an issue in this repository for bugs and for security-relevant findings (for example a way the tool could write to a unit without confirmation, or a key or firmware file ending up in a package or in the repository). Do not attach private signing keys, firmware images or device identifiers to an issue.

Contact for anything that should not go into a public issue: info@obscurenexus.com

## What the tool does and does not do
- It works offline on a copy of the manufacturer's package and never changes the stock file.
- It never touches the MCU.
- The only place where it writes to a unit is the K706 Install step and `roco-push`; every action is confirmed separately. See `RESCUE_K706.md` before using it.
- Signing keys are created per user in `~/.config/ahu-stockmod/keys`. They are not part of the program and must not be published; back them up with `roco-keys --backup`.

## Hardware
Flashing a head unit can leave it unbootable. Pinouts and recovery methods differ between units; the routes in `RESCUE_K706.md` are collected from the stock firmware and another tool's manual and have not been tried by the maintainers.
