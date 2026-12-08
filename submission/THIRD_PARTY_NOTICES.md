# 第三方组件与许可

消费者页的**开场星空**由下列开源组件渲染；许愿页的银河为自研 Canvas 2D 引擎
（`src/web/galaxy.js`，随包发布）。两者都以本地文件形式随包分发，运行时不联网。

## 1. starflow

- 项目：https://github.com/Win-Hao/starflow
- 文件：`src/web/vendor/starflow.js`（其 `build:lib` 产物，内含下方两个依赖）
- 许可：MIT
- 用途：开场页的螺旋星系 / 星云、指针推斥与入场聚拢

```
MIT License

Copyright (c) 2024 Win-Hao

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 2. three.js

- 项目：https://github.com/mrdoob/three.js
- 许可：MIT（Copyright © 2010-2024 three.js authors）
- 用途：starflow 的渲染底层，已打包进 `vendor/starflow.js`

```
MIT License — see https://github.com/mrdoob/three.js/blob/dev/LICENSE
```

## 3. postprocessing

- 项目：https://github.com/pmndrs/postprocessing
- 许可：Zlib（Copyright © 2015 Raoul van Rüschen）
- 用途：starflow 的 Bloom / 镜头光晕，已打包进 `vendor/starflow.js`

## 字体与图形

- 页面字体为系统字体栈（system-ui / PingFang SC / Microsoft YaHei），不随包分发字体文件。
- 图标为字符符号（✦ ◈ ❀ ☾ ❋）与 CSS/Canvas 绘制，无第三方图标库。
- 许愿页的银河贴图为程序化生成，不含任何第三方图片素材。



## 5. 星愿闯关（NEON BREACH · 晴空断线 改编）

- 项目：https://SHBT2025.github.io/weilaifpsm4/ （README 注明由 MiniMax M4 在 MiniMax Code 中生成；其灵感来自 Saltline）
- 文件：`src/web/breach.html`（单文件，内联 three.js r128 与后处理管线，无外部素材、无联网）
- 内联组件：three.js r128（MIT）
- 改动：把文案与剧情改编为大促玩法（点亮促销塔、抢购机器人、发货平台）；敌人加挂礼盒丝带与「5折」价签；撤离成功时向外层页面 `postMessage` 评级与星愿碎片数
- 入口：开场页「星愿闯关」按钮

## 6. 心愿树（Wish Tree）

- 项目：https://github.com/dsjsunu-labs/wish-tree
- 文件：`src/web/wishtree.html`（单文件，无外部依赖、无联网），许可证全文见 `src/web/wishtree.LICENSE.txt`
- 许可：MIT（Copyright (c) 2026 dsjsunu）
- 改动：未修改其源码；外层 `src/web/tree.js` 通过共用的 localStorage 键 `wish-tree-wishes-v1` 在每次抽奖后追加一张吊牌
- 入口：许愿屏「心愿树」按钮

## 7. 页面小精灵「星灵」（参考 FabricPet）

- 项目：FabricPet（MIT，Copyright (c) 2026 FabricPet Contributors）
- 关系：仅借鉴其玩法设定（蛋→幼崽→少年→成年→长者五阶段进化、饥饿与心情、点击互动、表情符号形象）；**未复制其源码**，`src/web/sprite.js` / `sprite.css` 为纯 DOM + CSS 的自研实现，不含 Nostr、比特币钱包、RP1 等功能，运行时不联网
- 入口：消费者页右下角悬浮小精灵
