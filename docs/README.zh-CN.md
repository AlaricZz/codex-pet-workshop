# Codex 桌宠制作工具

用 Blender 将自己的模型渲染成 Codex 桌宠，也可以直接把其他软件导出的透明 PNG 打成安装包。桌面端播放一张 WebP 图集。示例 Bobbin 是原创的线缆检修机甲，场景中的几何体和材质均可编辑。

[English](../README.md) · [下载 Bobbin 安装包](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin.zip)

![Bobbin 桌宠动作预览](bobbin.gif)

## 直接安装

解压 `bobbin.zip`，将内含 `pet.json` 的 `bobbin` 文件夹放进 `~/.codex/pets/`。Windows 的通常位置是 `%USERPROFILE%\.codex\pets\`。设过 `CODEX_HOME` 的用户请放在该目录下的 `pets` 内。打开 Codex 的「设置 → 宠物」，刷新并选中 Bobbin，点击「显示宠物」。

## 从源码制作

准备 Python 3.10 或以上版本以及 Blender。示例用 Blender 5.3 的 CPU 渲染器验证。在仓库根目录运行：

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
pet-workshop build examples/bobbin/project.json -o dist/bobbin.zip
pet-workshop validate dist/bobbin.zip
pet-workshop preview dist/bobbin.zip -o dist/bobbin.gif
```

Windows PowerShell 使用 `.venv\Scripts\Activate.ps1` 激活环境，Blender 安装位置特殊时可在 `build` 命令后加 `--blender "可执行文件路径"`。先看姿态可加 `--scale 1 --samples 3`，正式渲染默认为两倍采样尺寸。

## 更换模型

把自己的 `my-robot.glb` 和下方 `project.json` 放在同一个目录。运行 `pet-workshop build 目录/project.json -o dist/my-robot.zip`。

```json
{
  "id": "my-robot",
  "displayName": "我的机甲",
  "model": "my-robot.glb",
  "front": "-Y"
}
```

没有骨架的模型也能使用整体转身、侧倾和跳动。若头、手、腿是独立零件，可参考 [Bobbin 的关节配置](../examples/bobbin/project.json)，将对应的转轴对象填入 `joints`。若是带骨骼的角色，可以将自己的动作放在 `.blend` 的时间线上，在 `timeline` 中指定帧号。模型的正面按导入 Blender 后的坐标填写，支持 `-Y`、`+Y`、`-X`、`+X`，上方为 Z 轴。

已有透明帧时可运行 `pet-workshop pack project.json frames -o dist/my-robot.zip`。完整帧顺序、命名和时间线示例见[帧布局说明](frames.md)。

工具代码和文档使用 [GPL-3.0-or-later](../LICENSE)。Bobbin 的模型、材质和画面使用 [CC BY 4.0](../examples/bobbin/LICENSE)，可商用，分发时须保留[署名](../examples/bobbin/CREDITS.txt)并说明改动。自己制作的角色按该角色的素材权利分发。
