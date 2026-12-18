# BiGym 2.0 复现记录

本次复现包含两项工作。在 Windows 的 WSL2 Ubuntu 上部署 BiGym2 网页遥控，并在同一套仿真环境中逐步重放一条官方 VR 示范。上游由 Imperial College London 的作者团队发布。 [上游仓库](https://github.com/swirl-uk/BiGym2) · [论文](https://arxiv.org/abs/2610.07594v3) · [遥控手册](https://bigym2.github.io/docs/teleop.html)

## 复现结果

[![Unitree G1 正在打开厨房顶层抽屉，点击查看 MP4](drawer-preview.jpg)](drawer-top-open.mp4)

[打开视频文件](drawer-top-open.mp4) · [逐步比对结果 JSON](drawer-top-open.json) · [复现脚本](replay_drawer.py)

视频由本地仿真重新渲染，时长约 11 秒。复现脚本恢复官方 `drawer_top_open` 示范的初始仿真与控制器状态，随后执行示范记录的 553 条动作。回放直接使用记录动作，因此复用初始机载图像，另外渲染第三人称画面。

| 检查项 | 本地结果 |
| --- | --- |
| 示范种子 | `4` |
| 关节状态 `qpos` | 553 / 553 步精确一致，最大绝对误差为 `0.0` |
| GR00T-WBC 下肢控制器输出 | 553 / 553 步精确一致 |
| 任务结果 | 成功打开抽屉，机器人全程未摔倒 |
| 网页遥控 | 页面、摄像头流、行走、重置、MP4 录制均通过本地检查 |
| 上游定向测试 | 17 项通过，另有 1 项联网测试按默认配置跳过 |

复现范围为网页遥控部署与一条官方示范回放。论文中的策略训练、100 个种子的完整评测以及完整上游测试套件均未重跑。 [官方评测协议](https://bigym2.github.io/docs/official_configuration.html)

## 部署遥控页面

本机使用 Windows + WSL2 Ubuntu，Python 3.12.15、MuJoCo 3.8.1、ONNX Runtime 1.28.0。以下命令在 Linux 或 WSL 的终端中运行，需要已安装 `git`、`uv` 和 EGL 运行库。录制还需要 `ffmpeg`。

```bash
git clone https://github.com/zhishui315/BiGym2.git
cd BiGym2
uv sync --locked --python 3.12 --extra teleop
MUJOCO_GL=egl uv run --no-sync bigym-teleop --task drawer_top_close --seed 1
```

在同一台电脑的浏览器中打开 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。点击 **Outside view** 查看第三人称画面。底部 **Walk** 控制移动，两侧面板控制手腕和夹爪，**Reset** 重置场景。无显示器的 Linux 环境可使用 EGL。原机使用软件 EGL 渲染网页，画面更新慢于实时。

本次部署固定上游源码 `b46d0903c64c1aca48ff61cc5d8876e285144b38`。原机 WSL 到 PyPI 的连接超时，因此在 Windows 下载 `uv.lock` 对应的 Linux wheels，核对 SHA-256 后在 WSL 离线安装。运行时指纹来自 GitHub 源码归档，所以 JSON 中的 `bigym_git_sha` 为空。 [固定源码](https://github.com/swirl-uk/BiGym2/tree/b46d0903c64c1aca48ff61cc5d8876e285144b38)

## 重跑示范与导出视频

脚本从固定的数据集版本读取第一条示范。只下载 `drawer_top_open` 的元数据与首个数据分片，约 100 MB。

```bash
dataset=/tmp/bigym2-reproduction
revision=4c3e4414aaf74540899de0b9e82239ef927c9710
uv run --no-sync hf download SWIRL-Lab/bigym-g1-native60 \
  --repo-type dataset --revision "$revision" \
  --include 'drawer_top_open/metadata.json' \
  --include 'drawer_top_open/meta/*' \
  --include 'drawer_top_open/data/chunk-000/file-000.parquet' \
  --local-dir "$dataset"

printf '%s  %s\n' \
  9531331c5025e8b4e1585edb9ba0dcd07a23b8ebb39485ed9a295f5bd7c7c324 \
  "$dataset/drawer_top_open/data/chunk-000/file-000.parquet" | sha256sum -c -

MUJOCO_GL=egl uv run --no-sync python reproduction/replay_drawer.py \
  "$dataset/drawer_top_open" --report "$dataset/replay-result.json"
```

如需生成第三人称视频，在上一条命令末尾添加 `--frames "$dataset/frames"`，然后执行以下命令。帧目录须为空。

```bash
ffmpeg -framerate 25 -i "$dataset/frames/frame-%06d.png" \
  -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart \
  "$dataset/drawer-top-open.mp4"
```

本机的复现数据经可访问的 Hugging Face 镜像取得，文件校验值与官方固定修订一致。上游项目、模型及数据的许可与署名见各自发布页。 [固定数据集版本](https://huggingface.co/datasets/SWIRL-Lab/bigym-g1-native60/tree/4c3e4414aaf74540899de0b9e82239ef927c9710/drawer_top_open) · [许可](../LICENSE) · [第三方署名](../THIRD_PARTY_NOTICES.md)
