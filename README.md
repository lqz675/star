# 星愿池 Starwish · O4 一键小游戏

大促互动玩法 + 一句话生成活动配置 + 统一发奖服务。星愿池消费者页面、运营工作台与 `POST /api/draw` 发奖接口在同一份 Python 标准库服务里，开箱即跑、无需构建、运行时不联网。

![消费者页](docs/hero.png)

## 三屏流程

| 1 开场 | 2 许愿 |
|---|---|
| ![开场](docs/screen-intro.png) | ![许愿](docs/screen-wish.png) |
| 星辰聚拢，鼠标移动会推开星尘 | 整页银河（自研 3 旋臂程序化星系 + 实时公转星层）；点星核展开「定制星愿符」卡片，点卡片外收起 |

| 3 结果 | 4 个人 |
|---|---|
| ![结果](docs/screen-result.png) | ![个人](docs/screen-me.png) |
| 点击空白收起，卡片化为流星飞入右上角 | 星愿日历、星愿册解锁与最近星愿，整屏不滚动 |

许愿时星系先加速，再整体爆散：

![星辰爆散](docs/screen-bang.png)

主按钮采用 AI Studio 风格的沿边流光（`@property` + 圆锥渐变，双彗尾 + 悬停加速）：

![边缘流光](docs/cta-edge.png)



## 作品组成

| 组成 | 入口 | 说明 |
|---|---|---|
| 消费者页面 | `http://127.0.0.1:8000/` | 三段式流程：开场（星辰聚拢）→ 许愿（可拖拽/悬停的星池、星尘爆散、结果卡）→ 个人（日历、星愿册、最近星愿） |
| 星愿闯关 | 开场页「🎯 星愿闯关」 | 内嵌大促主题 FPS 关卡：点亮三座促销塔并撤离，领取一次许愿机会，累计星愿碎片 |
| 心愿树 | 许愿屏「🌲 心愿树」 | 每次许愿自动在树上挂一张吊牌，还可挂照片、写愿望、换五种风格 |
| 页面小精灵 | 消费者页右下角 | 「星灵」：可拖动、会说话，随许愿 / 闯关成长，碎片可投喂，蛋→长者五阶段进化 |
| 运营工作台 | `http://127.0.0.1:8000/admin` | 一句话生成、修改、复用、校验、差异、版本、回滚、统计 |
| 发奖服务 | `POST /api/draw`、`GET /api/stats`、`POST /api/reset` | 单进程多线程 + 全局锁，零超发、统计一致 |

## 快速开始

```bash
cd submission
python3 src/server.py --port 8000    # Windows 用 python
```

打开 <http://127.0.0.1:8000/>，运营工作台在 `/admin`。不需要安装任何依赖。

## 目录

```
submission/            提交目录（服务、页面、评测输出、证据、视频）
├─ src/                服务、配置生成器、前端页面与星空引擎
├─ eval_outputs/       G01–G08、M01–M04、X01–X02 共 14 条评测输出
├─ ai_log/             与输出一一对应的生成日志
├─ checkers/           官方 checker 报告
├─ screenshots/        证据截图
├─ demo/               演示视频
└─ THIRD_PARTY_NOTICES.md
tools/                 官方 checker、submission_check、评测输入
同步说明.md             打包说明与复验命令
```

## 验收结果

- 官方 `checker.py`（官方参数、换种子复跑）：通过，错误率 0.000%，P95 20–30 ms；
- `--audit` 与 `--strict`：通过；
- `submission_check.py --inputs tools/inputs.json`：0 错误 0 提示。

## 第三方组件

新增的 星愿闯关（改编自 NEON BREACH）与 心愿树（MIT）的来源与许可见 [submission/THIRD_PARTY_NOTICES.md](submission/THIRD_PARTY_NOTICES.md) 第 5、6 节。

开场页星空由 MIT 许可的 [starflow](https://github.com/Win-Hao/starflow) 渲染（内置 three.js 与 postprocessing）；许愿页银河为自研 3 旋臂程序化生成，实时星层为自研 Canvas 2D。详见 [submission/THIRD_PARTY_NOTICES.md](submission/THIRD_PARTY_NOTICES.md)。

## 声明

本作品为虚构演示：站点、活动、奖品、用户与品牌均为虚构，不含真实个人信息与密钥。
