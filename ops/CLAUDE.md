# ops — this project's own scripts

Not part of upstream Easel.

- `easel-start/`: brings Easel up on this PC and says plainly whether each part answered (`bash ops/easel-start/easel-start.sh` in WSL, or double-click `easel-start.cmd`). It never stops or restarts anything, because stopping Easel ends whatever job it is running. `easel-web-window.vbs` runs the web workspace (localhost:7860) with no window, so it takes no taskbar space; its output is in `/tmp/easel-web.log` inside WSL.
- `libtv-update-gate/`: a free, read-only check of whether LibTV has published something Easel has not seen (`python ops/libtv-update-gate/libtv_gate.py check`), plus the note a Claude Code session gets when it opens here. It never installs anything and never moves the pins; those change only through a booked issue after the owner's yes.
- `profile-check/`: lists files under `profiles/` that git is ignoring, so a new file Easel writes there is not silently left out of git.
- `wsl-setup/`: rebuilds the WSL machine setup Easel needs, safe to run twice, with a PASS or FAIL check after each step (`bash ops/wsl-setup/setup.sh`). Its `setup.sh` is the only way LibTV's program is installed, pinned by sha256. The folder also holds the per-step checks, a credential leak check, a before-and-after fingerprint and the LibTV vendored-files comparison.
