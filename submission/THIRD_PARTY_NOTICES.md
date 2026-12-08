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


## 4. 星系影像（许愿页背景）

- 对象：M101（风车星系，Pinwheel Galaxy）
- 来源：ESA/Hubble & NASA；原始数据项目负责人 K.D. Kuntz、F. Bresolin、J. Trauger、J. Mould、Y.-H. Chu；图像处理 Davide De Martin（ESA/Hubble）
- 原始文件：Wikimedia Commons `File:M101 hires STScI-PRC2006-10a.jpg`（ESA/Hubble `heic0602a`）
- 许可：**CC BY 4.0**（https://creativecommons.org/licenses/by/4.0/）
- 文件：`src/web/assets/galaxy-m101.webp`
- 处理（已注明改动）：以星系核为中心裁切为正方形、径向羽化边缘、压缩为 WebP，未改变星系结构
- 署名位置：页面左下角「星系影像：ESA/Hubble & NASA · M101（CC BY 4.0）」
