# Session transcript identifiers

`ce_runner.session_files` resolves an OpenClaw session id to one direct
`<sessionId>.jsonl` transcript inside the agent sessions directory. Session ids
come from the gateway's `sessions.json` index and from the transcript headers,
so they are checked before the path is built.

## Accepted identifiers

`valid_session_id()` accepts a non-blank, printable string that names a single
path segment: no leading or trailing whitespace, no `/ \ : < > " | ? *`
characters, no `.` or `..`, and no `.trajectory` suffix (trajectory files are
not request transcripts). Ordinary ids such as `claweval-T001-1700000000` and
`session_abc.1` continue to work.

## Rejected Windows device names

On Windows the names `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9` and
`LPT1`–`LPT9` address devices rather than files, and the rule applies with any
extension. `valid_session_id()` therefore also rejects an id whose first
dot-separated component is one of those names (case-insensitive), such as
`nul`, `CON` or `aux.session`. Without this check `<sessionId>.jsonl` would
resolve to the device instead of a transcript file, so a gateway session named
`nul` could never be read back and the trial silently lost its session
evidence. Names that merely resemble a device (`nul1`, `console`, `com10`) stay
valid.

## Regression coverage

`tests/test_session_files_valid_id.py` covers the existing rejected and
accepted forms, the reserved device names with and without an extension, the
non-reserved look-alikes, and a `SessionSnapshot` lookup that must not resolve a
device session id.

## 中文说明

`session_files` 会把网关会话 id 映射为 `sessions` 目录下唯一的
`<sessionId>.jsonl`。除了制表、路径分隔符、Windows 非法字符、`.`/`..` 和
`.trajectory` 后缀之外，Windows 还会把 `CON`、`PRN`、`AUX`、`NUL`、
`COM1`–`COM9`、`LPT1`–`LPT9`（带任意扩展名同样生效）解释为设备名。
现在这类名字会被拒绝，避免 `<sessionId>.jsonl` 指向设备而读不到会话记录；
`nul1`、`console`、`com10` 等近似名称仍然有效。
