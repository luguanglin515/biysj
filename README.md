# 面向网络安全教学的可交互恩尼格玛密码机仿真与密码分析平台

玉溪师范学院工学院 信息安全专业 本科毕业设计（陆光林，2023010127，指导教师：刘西莹）

> 本仓库保存毕业设计全过程的数据材料：设计方案、开题报告、论文稿、实验数据与平台源码。

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `docs/恩尼格玛密码机_交互仿真与密码分析平台_毕业设计方案.md` | 毕业设计方案原文 |
| `docs/项目背景.md` | 题目背景与方案要点整理 |
| `docs/陆光林_选题开题报告.docx` | 选题与开题报告 |
| `docs/LaTeX写作模板.zip` | 玉溪师范学院论文/开题报告 LaTeX 模板 |
| `docs/实验记录.md` | 运行、模块核对与小范围测试的如实记录 |
| `enigma-platform/` | 平台源码（Vue 3 + Vite / FastAPI / SQLite） |
| `enigma-platform/docs/proposal/` | 开题报告生成脚本与各版本文档 |
| `enigma-platform/docs/thesis/` | 毕业论文（Word 版）源稿、图表、构建脚本与成品 |
| `enigma-platform/docs/thesis-latex/` | 毕业论文 LaTeX 版 |
| `enigma-platform/docs/demo.md` | 答辩演示脚本 |

## 平台功能

- **可交互密码机**：转子窗口、灯板、QWERTZ 键盘、拖拽插线板、配置面板，按键后信号路径逐段点亮
- **四转子 M4**：Beta/Gamma 希腊转子 + I~VIII 步进转子 + 薄反射器 B-Thin / C-Thin
- **拆解实验室 / X-Ray**：七层结构拆解、转子三层解剖、内部 26 根接线高亮
- **教学实验台**：8 组递进实验、实验记录与 Markdown 报告导出
- **破解工作台**：侦察 → 假设 → 搜索 → 验证，Crib 尺、Bombe Lite、Bombe 完整版
- **挑战与调查**：三关 + 10 个成就、前后测 + SUS 可用性量表

## 启动方式

见 `enigma-platform/README.md`（双击 `start.bat` 或分别启动前后端）。

## 测试

```bash
cd enigma-platform/backend
pytest
```

后端测试共 63 项，覆盖历史测试向量、环设置、缺口语义、双步进、双引擎一致性、Bombe、拆解数据自洽与 REST 接口。
