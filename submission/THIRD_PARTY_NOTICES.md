# 第三方组件与许可

本作品**未内置任何第三方运行时代码**：消费者页的星系与爆炸效果为自研 Canvas 2D 引擎
（`src/web/galaxy.js`，随包发布），页面无构建步骤、运行时不联网、不加载 CDN。

## 字体与图形

- 页面使用的字体为系统字体栈（system-ui / PingFang SC / Microsoft YaHei），不随包分发字体文件。
- 所有图标为字符符号（✦ ◈ ❀ ☾ ❋）与 CSS 绘制，无第三方图标库。
- 所有奖品、品牌、用户数据均为虚构，不含真实商标素材。

## 开发期参考（未包含其代码）

设计与实现过程中参考过以下开源项目的公开文档与效果（仅作思路参考，代码未拷贝、未打包）：

- [starflow](https://github.com/Win-Hao/starflow)（MIT）：早期版本的星空效果验证，现行版本已替换为自研引擎，仓库中不再包含其代码。
- [three.js](https://github.com/mrdoob/three.js)（MIT）、[postprocessing](https://github.com/pmndrs/postprocessing)（Zlib）：仅用于上述早期验证，现行版本不再依赖。

如后续重新引入第三方代码，会在此文件补充项目、版本、许可证与对应文件路径。
