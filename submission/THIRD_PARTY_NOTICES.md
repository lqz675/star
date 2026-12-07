# 第三方组件声明 / Third-Party Notices

消费者页面（`src/web/index.html`）的星空背景由下列开源组件渲染。它们以本地文件形式随包分发，运行时不访问网络。

## 1. starflow

- 项目：https://github.com/Win-Hao/starflow
- 文件：`src/web/vendor/starflow.js`（其 `build:lib` 产物，内含下方两个依赖）
- 许可：MIT

```
MIT License

Copyright (c) the starflow authors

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

```
MIT License — see https://github.com/mrdoob/three.js/blob/dev/LICENSE
```

## 3. postprocessing

- 项目：https://github.com/pmndrs/postprocessing
- 许可：Zlib（npm 包声明为 `"license": "Zlib"`）

```
Zlib License

Copyright (c) the postprocessing authors

This software is provided 'as-is', without any express or implied warranty. In
no event will the authors be held liable for any damages arising from the use
of this software.

Permission is granted to anyone to use this software for any purpose, including
commercial applications, and to alter it and redistribute it freely, subject to
the following restrictions:

1. The origin of this software must not be misrepresented; you must not claim
   that you wrote the original software. If you use this software in a product,
   an acknowledgment in the product documentation would be appreciated but is
   not required.
2. Altered source versions must be plainly marked as such, and must not be
   misrepresented as being the original software.
3. This notice may not be removed or altered from any source distribution.
```

## 使用范围

- 仅用于消费者页面的背景渲染（`src/web/sky.js` 初始化），不影响发奖接口、运营工作台与 checker 结果；
- 无 WebGL 环境时页面回退到纯 CSS 星空，功能不受影响；
- 本赛题作品为虚构演示，未使用上述项目的任何品牌素材。
