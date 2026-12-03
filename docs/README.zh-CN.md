# 把自己的 3D 模型做成 Codex 桌宠

`model-to-codex-pet` 是一个 Codex skill。提供 GLB、glTF 或 Blender 场景后，它会用原模型和材质渲染试片，检查动作，再交付桌宠 ZIP、动作 GIF 和视线图。桌面运行时播放 WebP 图集，Blender 只在制作时启动。

[安装到 Codex](#安装和使用) · [下载 ZIP](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/model-to-codex-pet.zip) · [桌宠作品展](https://alariczz.github.io/codex-pet-workshop/#gallery) · [在线试玩 Bobbin](https://alariczz.github.io/codex-pet-workshop/#preview) · [English](../README.md)

## 桌宠作品展

[![七只桌宠：Bobbin、Pocket Mark 42、小格鲁特、火烈鸟、反浩克、Briar Fox 和迈尔斯·莫拉莱斯。](gallery/overview.webp)](https://alariczz.github.io/codex-pet-workshop/#gallery)

点开角色就能看它的代表动作。小格鲁特会左右摆肩，Briar Fox 听到动静会停步回头。每段动画都取自对应的桌宠成品。[在线点播七只桌宠](https://alariczz.github.io/codex-pet-workshop/#gallery) · [模型作者与素材署名](gallery/CREDITS.md)

## 安装和使用

在准备交给 Codex 的项目目录里运行下面的命令。它使用 Node.js，把 skill 安装到当前项目的 `.agents/skills/` 下。

```sh
npx skills add AlaricZz/codex-pet-workshop --skill model-to-codex-pet --agent codex
```

也可以用 Codex 直接打开本仓库，或下载 ZIP 后解压到项目的 `.agents/skills/` 下。需要在多个项目中使用时，把技能目录放进 `~/.agents/skills/`。[技能源码](../.agents/skills/model-to-codex-pet) · [Codex 技能目录](https://learn.chatgpt.com/docs/build-skills)

在目标项目中打开聊天，附上模型，输入：

> 用 $model-to-codex-pet 把这个模型做成桌宠。保留原材质，检查正面、挥手和跑步，给我安装包和动作预览。

首次渲染需要 Python 3.10 或以上版本、NumPy、Pillow 和 Blender。技能自带运行脚本，Python 依赖可以装在当前项目的虚拟环境里。多文件 glTF 请连同外部纹理、缓冲区一起提供。[环境配置](../.agents/skills/model-to-codex-pet/references/setup.md)

## 能做什么动作

- 有可用骨架或机械转轴的角色可以挥手、迈步和独立转头。技能会看试片，检查手有没有挡脸、脚步是否分开，以及挂件是否随身体移动。
- 动物可以用模型自带的行进或飞行片段。问候、跳跃和视线可以由整体动作表达。道具可以倾斜和转动。
- 需要精确控制每个状态时，可以提交 Blender 时间线或透明 PNG 帧。保存后的工程记录模型路径、朝向和动作设置，供下次复现。[模型设置](../.agents/skills/model-to-codex-pet/references/models.md) · [图集与时间线](../.agents/skills/model-to-codex-pet/references/atlas.md)

精修时，先为角色挑两个能一眼认出的动作。比如让维修机器人举起钳口招呼，工作时一手扶稳、另一手拧紧。技能附有可运行的 Blender 示例，可以打开生成的工程逐帧改动作。[动作设计与示例](../.agents/skills/model-to-codex-pet/references/acting.md)

新模型用整套动作的实际网格轮廓取景。运行 `pet.py audit pet.zip --json --sheet actions.png` 能从成品读出待机宽高、有效像素数和 73 帧的最小边距，并导出原尺寸对照。Codex 每格为 192 × 208 像素，细长角色的留白与动作的伸展范围都会影响桌面观感。

只有文字设定或参考图时，可以从桌面端「设置 → 宠物 → 创建宠物」进入官方 `hatch-pet`。[OpenAI 桌宠说明](https://learn.chatgpt.com/docs/pets)

## 体验原创机甲

技能附带可编辑的线缆检修机器人 [Bobbin](../.agents/skills/model-to-codex-pet/assets/bobbin)。可以让 Codex 用它试做，也可以下载[现成的 Bobbin 桌宠](https://github.com/AlaricZz/codex-pet-workshop/releases/latest/download/bobbin.zip)，解压到 Codex 宠物目录并在设置中刷新。网页播放器可以预览本地 ZIP 的动作与 16 个视线方向。

代码与文档使用 [GPL-3.0-or-later](../LICENSE)，Bobbin 的模型和画面使用 [CC BY 4.0](../.agents/skills/model-to-codex-pet/assets/bobbin/LICENSE)。分发 Bobbin 时请保留[署名](../.agents/skills/model-to-codex-pet/assets/bobbin/CREDITS.txt)。
