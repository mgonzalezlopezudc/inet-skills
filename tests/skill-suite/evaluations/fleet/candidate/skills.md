## Read build and test logs

Use `tail -n 20 debug.log release.log` to check several logs. On hosts with uutils 0.10.0, `tail -20` works with one file and can fail when a second file or an expanded glob supplies more names.
