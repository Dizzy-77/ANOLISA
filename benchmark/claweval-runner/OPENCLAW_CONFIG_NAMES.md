# OpenClaw config path names

`ce_runner.skill_generator` validates the OpenClaw config path in
`_validate_config_target()` (used by `prompt_task.py`, `resolve_openclaw_dir()`
and cleanup). Besides rejecting directory syntax, broken symlinks and
non-regular targets, it now refuses a final component that Windows would
silently retarget or rewrite:

- Reserved device names `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9` and
  `LPT1`–`LPT9`, matched case-insensitively on the first dot-separated
  component. On Windows `C:\...\nul.json` addresses the NUL device instead of a
  config file, so the OpenClaw gateway would read an empty document.
- A final component ending with a dot (`openclaw.`), which Windows stores as
  `openclaw`.

Lookalike names (`nul1.json`, `console.json`, `com10.json`, `aux-1.json`) remain
valid. This follows the same reserved-name rule `swe_runner` applies to run and
instance IDs and the ce_runner worker/runtime path validators.

## 中文说明

`skill_generator._validate_config_target()` 现在会拒绝 Windows 保留设备名
（`CON`、`PRN`、`AUX`、`NUL`、`COM1`–`COM9`、`LPT1`–`LPT9`，带扩展名同样
生效）以及以点结尾的配置文件路径，避免网关把配置读成空设备或被改写路径。
`nul1.json`、`console.json` 等近似名称仍然有效。
