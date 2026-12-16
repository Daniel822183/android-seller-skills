# Android Seller Skills

两个可以分开安装的中文 Codex 技能。适合在自己的安卓手机上辅助操作和准备小红书「个人售卖」商品。非官方项目，与平台无隶属关系。

| 技能 | 用途 | 可独立运行的工具 |
| --- | --- | --- |
| [android-screen-pilot](skills/android-screen-pilot/SKILL.md) | 真机界面定位、中文输入核对、异常停手 | 单台 USB 安卓机标签计数、有限的单步导航与跳转验证 |
| [xhs-personal-seller](skills/xhs-personal-seller/SKILL.md) | 从素材整理到商品创建、自动发货检查和个人页展示核对 | 离线检查清单、图片文件和公开文本中的常见敏感内容 |

## 安装

检查代码后，按需在终端运行其中一条或两条命令。需要 Node.js 和 npm。

```sh
npx skills add Daniel822183/android-seller-skills --skill android-screen-pilot -a codex -g
npx skills add Daniel822183/android-seller-skills --skill xhs-personal-seller -a codex -g
```

也可把所需的技能目录复制到 `~/.codex/skills/`。开启新会话后调用。脚本仅使用 Python 3.9+ 标准库。手机操作另需 [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) 和已授权的 USB 真机。[scrcpy](https://github.com/Genymobile/scrcpy) 可选。离线商品检查无需连接手机。

## 从只读开始

> 使用 $android-screen-pilot，帮我检查小红书当前页面有没有「个人售卖」入口，先不要点击。

> 使用 $xhs-personal-seller 检查这套壁纸的公开素材、兼容说明、价格和库存。先生成商品草稿，等待我确认。

从仓库根目录运行示例和离线测试：

```sh
python3 skills/xhs-personal-seller/scripts/preflight.py --example
python3 -B -m unittest discover -s skills/android-screen-pilot/tests
python3 -B -m unittest discover -s skills/xhs-personal-seller/tests
```

## 能力边界

这些技能把一次安卓实机操作中的经验整理成可复用的检查和步骤。应用界面可能随版本、账号和地区变化。提交、展示、发布笔记是不同的动作。脚本不会批量发帖、自动签协议、处理登录验证或直接提交交易。完整流程需要有手机操作能力的助手、本人授权及实际页面核对。请遵守平台规则，避免无人值守经营。

公开图片需要另外查看内容和隐私信息。请在仓库外保存自己的素材、清单和配置。不要把手机截图、发货链接、提取码或个人信息提交到这里。
