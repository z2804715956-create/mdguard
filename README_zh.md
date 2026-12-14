# mdguard

[English README](README.md)

**`mdguard`** 是一个**零第三方依赖**的分子动力学输入参数静态检查（Lint）与模拟结果快速诊断工具，原生支持 **GROMACS**（`.mdp`、`.xvg`）与 **LAMMPS**（`in.*`、`log.lammps`）。

在把任务提交到超算队列之前自动捕获常见参数隐患（缺少键长约束、已废弃的 `group` 截断方案、重复时间积分 `fix`、不合理的控温弛豫时间等），并在模拟结束后一键汇总各阶段平衡漂移、5 块平均标准误（SEM）与 `NaN`/`Inf` 异常。

## 核心特性

- **纯标准库实现**：仅依赖 Python `>=3.10`，无需安装 NumPy/MDAnalysis，可在离线超算登录节点直接运行。
- **物理与工程规则校验**：内置 GROMACS (`GMX001`–`GMX007`) 与 LAMMPS (`LMP001`–`LMP006`) 常见错误与警告规则，定位到具体行号并给出修改建议。
- **日志与时间序列统计**：支持 `log.lammps` 多段 `run` 自动分段统计与半程漂移告警，支持 `.xvg` 跳过前段平衡期（`--skip`）后的均值、标准差与块平均 SEM 计算。
- **适合自动化与 CI**：支持 `--strict` 与 `--json` 输出。

## 安装

```bash
pip install mdguard
```

或从源码本地安装：

```bash
git clone https://github.com/z2804715956-create/mdguard.git
cd mdguard
pip install -e .
```

## 快速使用

```bash
# 检查 GROMACS .mdp 或 LAMMPS 输入脚本
mdguard lint examples/bad.mdp examples/in.bad

# 将警告也视为失败并输出 JSON
mdguard lint md.mdp --strict --json

# 诊断 LAMMPS log.lammps 热力学输出
mdguard log log.lammps

# 丢弃前 20% 平衡期数据并统计 GROMACS .xvg
mdguard xvg examples/energy.xvg --skip 0.2
```

## 开源协议与贡献

- 贡献指南请参见 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 安全漏洞反馈请参见 [SECURITY.md](SECURITY.md)。
- 本项目采用 [MIT License](LICENSE) 开源。
