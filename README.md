# 外链渠道库与产品打榜

技能在 [backlink-manager](./backlink-manager/SKILL.md)。可直接对助手说“为我的网站准备投稿资料，优先免费、有普通直链、可以自动提交的相关目录，排除已投和必须互链的网站”。准备清单不会实际发送。需要实际发布时请明确项目和授权范围。

## 交给 Bot

让 Bot 克隆本仓库，加载 [backlink-manager](./backlink-manager/) 整个目录，并阅读 [执行说明](./docs/bot-instructions.txt)。使用 Codex 时，可将这个目录安装到 `~/.codex/skills/backlink-manager/`。凭据通过运行环境单独配置。

## 查询每个网站的投递进度

点击网页的“新建项目”，填入网址即可建档。Bot 也可以通过 [项目接口](./backlink-manager/references/channels.md#4-线上建档与进度) 调用 `POST /api/projects`，提交 `{"url":"https://example.com/","name":"Example"}`。重复创建不会覆盖进度。再用 `GET /api/projects/{site}` 查询项目历史，其中 `site` 取自建档响应。需要填写完整资料时参阅[建档说明](./backlink-manager/references/prepare.md)。

网页上选择项目即可看到该项目在各平台的状态。勾选“只看未投”可排除已处理的渠道。进入平台的“历史记录”能看到各项目的历次投递、备注、链接和复查日期，按域名区分。

在已授权的服务器上，用以下命令查询一个网站的当前任务和到期复查项，以及尚未投过的免费渠道。将示例域名换成自己的项目域名。

```bash
/opt/backlink-manager/bin/backlinks show https://example.com/
/opt/backlink-manager/bin/backlinks channels --project example.com --preset free --unused
```

通过平台接口获得的发布回执由 `launch` 自动记录。用浏览器或其他方式投递后，Bot 需要通过[进度登记命令](./backlink-manager/references/publish.md)、网页“记投稿”或[结果接口](./backlink-manager/references/channels.md)写入结果。仅打开第三方网站不会留下投递记录。

同一服务器的网页和命令行共用 `/var/lib/backlink-manager/sites/<项目编号>/record.json`。项目档案需要单独备份，PostgreSQL 的渠道库备份不包含这些文件。

## 打开工作台

线上请使用 [外链工作台](https://backlinks.golaude.com/)。服务器网页和服务器命令 `/opt/backlink-manager/bin/backlinks` 共用 PostgreSQL 渠道库。详见 [数据库与备份](./deployment/postgres/README.md)。

在 Mac 上双击 [启动外链库.command](./启动外链库.command)，或在项目目录运行以下命令。网页只在本机访问。终端退出后可重新打开，数据保留。

```bash
python3 -B backlink-manager/scripts/backlinks.py serve
```

打开 [本机工作台](http://127.0.0.1:8765/)。新站用“发现新站”录入，点击平台后在“核验更新”修改规则，在“记投稿”里给已建档项目登记结果，也可以同时修改平台规则。选择已有项目并勾选“只看未投”，会按历史记录与共享入口去重。

## 目录与数据

- [渠道查询、采集、更新与服务接口](./backlink-manager/references/channels.md)
- [核验方法与来源](./backlink-manager/references/sources.md)
- [准备产品资料](./backlink-manager/references/prepare.md)
- [提交和跟进](./backlink-manager/references/publish.md)
- [免登录接口和打榜](./backlink-manager/references/launch.md)
- [服务器版本和部署配置](./deployment/server/README.md)

本机离线版默认使用 SQLite，数据目录为 `~/Documents/外链管理`，不会自动同步到服务器。更换电脑时，除技能外请单独迁移这个数据目录。停止服务与写入后再备份。

## 回归检查

脚本使用 Python 3。浏览器检查另需 Playwright 和 Chromium。两个测试入口都会创建临时目录，不写入正式项目，不向外部平台发稿。

```bash
python3 -B tests/test_channels.py
python3 -B tests/check_service.py
```
