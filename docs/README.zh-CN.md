# Codex 桌宠制作工具

用 Blender 将自己的模型渲染成 Codex 桌宠，也可以直接把其他软件导出的透明 PNG 打成安装包。桌面端播放一张 WebP 图集。示例 Bobbin 是原创的线缆检修机甲，场景中的几何体和材质均可编辑。

[**在线试玩**](https://alariczz.github.io/codex-pet-workshop/) · [下载 Bobbin 安装包](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin.zip) · [English](../README.md)

![Bobbin 桌宠动作预览](bobbin.gif)

在演示页切换 9 种动作，选 **Follow cursor** 后移动鼠标、轻点舞台或用方向滑块测试 16 个视线方位。**Open local pet** 可以打开自己制作的 v2 ZIP 或透明 PNG、WebP 图集，文件在浏览器本地读取。

## 直接安装

解压 `bobbin.zip`，将内含 `pet.json` 的 `bobbin` 文件夹放进 `~/.codex/pets/`。Windows 的通常位置是 `%USERPROFILE%\.codex\pets\`。设过 `CODEX_HOME` 的用户请放在该目录下的 `pets` 内。打开 Codex 的「设置 → 宠物」，刷新并选中 Bobbin，点击「显示宠物」。

## 从源码制作

准备 Python 3.10 或以上版本以及 Blender。示例用 Blender 5.3 的 CPU 渲染器验证。在仓库根目录运行：

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
pet-workshop proof examples/bobbin/project.json -o dist/bobbin-proof.png
pet-workshop build examples/bobbin/project.json -o dist/bobbin.zip
pet-workshop validate dist/bobbin.zip
pet-workshop preview dist/bobbin.zip -o dist/bobbin.gif
```

Windows PowerShell 使用 `.venv\Scripts\Activate.ps1` 激活环境，Blender 安装位置特殊时可在 `build` 命令后加 `--blender "可执行文件路径"`。先看姿态可加 `--scale 1 --samples 3`，正式渲染默认为两倍采样尺寸。

## 更换模型

若只想制作自己的角色，在 Python 虚拟环境里运行下面的命令即可安装工具。也可以先解压 [Bobbin 可编辑模型包](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin-model-kit.zip)，用其中的 `bobbin/project.json` 试渲染。

~~~sh
python -m pip install https://github.com/AlaricZz/codex-pet-workshop/releases/download/v0.2.1/codex_pet_workshop-0.2.1-py3-none-any.whl
~~~

准备好自己的模型后运行下面三步。

```sh
pet-workshop init models/my-robot.glb --name "我的机甲"
pet-workshop proof models/project.json
pet-workshop build models/project.json -o dist/my-robot.zip
```

`init` 在模型旁创建配置。打开 `dist/my-robot-proof.png` 可以看到正面、挥手、向左看和向右看四张试片。试片使用成品的取景范围。如果朝向有误，修改配置里的 `front` 并重跑 `proof`。配置示例如下。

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

中文模型名会生成带稳定后缀的 ID。渲染前会检查 glTF 的外部贴图和缓冲文件。`.blend` 支持按集合实例的实际位置取景，同一时间线帧在一次构建内只渲染一次。`validate` 会指出几乎透明或过小的帧，微型像素宠仍可正常打包。

工具代码和文档使用 [GPL-3.0-or-later](../LICENSE)。Bobbin 的模型、材质和画面使用 [CC BY 4.0](../examples/bobbin/LICENSE)，可商用，分发时须保留[署名](../examples/bobbin/CREDITS.txt)并说明改动。自己制作的角色按该角色的素材权利分发。
