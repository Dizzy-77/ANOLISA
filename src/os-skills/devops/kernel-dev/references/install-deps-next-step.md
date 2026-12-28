# install-deps.sh 下一步提示

`scripts/install-deps.sh` 的结束提示会指向与脚本位于同一目录的 `check-env.sh`。

- 从 skill 目录执行 `sudo ./scripts/install-deps.sh` 时，提示为 `Run './scripts/check-env.sh' to verify the environment.`，可直接复制执行。
- 从 `scripts/` 目录执行 `sudo ./install-deps.sh` 时，提示为 `Run './check-env.sh' to verify the environment.`。
- 路径由 `BASH_SOURCE[0]` 所在目录拼接，不依赖当前工作目录；安装完成与安装不完整（缺少 Kbuild 目录）两条结束路径使用同一提示。

回归测试见 `src/os-skills/tests/test_kernel_dev_install_deps.py`。
