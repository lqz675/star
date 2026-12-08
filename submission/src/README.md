# 星愿池 · 运行说明

## 启动

在 `submission/` 根目录执行：

```bash
python3 src/server.py --port 8000
```

Windows 上把 `python3` 换成 `python`。Python 端只需要 3.9+ 标准库；开场星空内置 MIT 许可的 starflow（`web/vendor/starflow.js`），许愿页银河为自研 Canvas 2D（`web/galaxy.js`），不需要联网安装。

- 消费者页面：http://127.0.0.1:8000/
- 运营工作台：http://127.0.0.1:8000/admin
- 健康检查：http://127.0.0.1:8000/api/health
- 星愿闯关（FPS 小游戏）：开场页入口，通关后领取一次许愿机会，并累计「星愿碎片」（个人页，满 100 解锁「碎片星海」徽章）\n- 心愿树：许愿屏入口，每次许愿自动挂一张吊牌（localStorage，不经服务端）\n- 页面小精灵「星灵」：右下角悬浮，可拖动；许愿 / 闯关 / 挂吊牌涨经验，用星愿碎片投喂，五阶段进化（状态存 localStorage，不经服务端）
- 默认活动配置：`src/demo_config.json`
- 统一接口：`POST /api/draw`、`GET /api/stats`、`POST /api/reset`
- 可选 reset 令牌：设置环境变量 `O4_RESET_TOKEN` 后，`/api/reset` 需要请求头 `X-Reset-Token`

## 小游戏与心愿树（前端扩展）

- web/breach.html、web/breach.js：射击关卡，同源 iframe 嵌入；通关只是前端体验门槛，抽奖次数仍由服务端每日上限控制。
- web/wishtree.html、web/tree.js：心愿树，与抽奖结果通过 localStorage 联动。
- 这些只是新增静态文件，不改动 /api/draw、/api/stats、/api/reset 的行为。
- 来源与许可见 THIRD_PARTY_NOTICES.md 第 5、6 节。

## checker 之后

官方 checker 会把服务切换到过期的测试活动。继续手动体验时，重启服务，或把 `src/demo_config.json` POST 到 `/api/reset` 恢复演示活动：

```bash
python3 - <<'PY'
import json, urllib.request
cfg = json.load(open("src/demo_config.json", encoding="utf-8"))
req = urllib.request.Request("http://127.0.0.1:8000/api/reset",
                             data=json.dumps(cfg).encode("utf-8"),
                             headers={"Content-Type": "application/json"}, method="POST")
print(urllib.request.urlopen(req).read().decode())
PY
```

## 开发辅助脚本

- `src/generate_eval.py`：重新生成 14 条评测输出与 `ai_log/`（需要官方资料包的 `06_需求评测集/inputs.json`）；
- `src/make_snapshots.py`：生成 M02 进行中修改的前后统计快照（需要先启动服务）；
- `src/config_gen.py`：离线一句话配置解析、补全声明、校验与差异；
- `src/server.py`：统一接口、运营接口、静态页面与版本管理。

所有活动、站点、奖品、用户与文案均为虚构数据；提交目录中没有密钥或 `.env` 文件。
