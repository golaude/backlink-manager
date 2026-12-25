# 服务器版本

仓库里的 `backlink-manager/` 是能独立安装的离线版 Skill。线上服务在此基础上调整了界面中的数据源说明、请求编号、日志账号和服务器错误状态码。要还原线上源代码，请在单独的部署副本中从仓库根目录运行以下命令一次。

```sh
git apply --check deployment/server/server.patch
git apply deployment/server/server.patch
```

服务进程使用 `/opt/backlink-manager` 中的代码，通过本机端口 18765 提供接口。公网访问由反向代理处理，须在代理处配置登录验证、HTTPS、同源检查及转发请求头。仓库不包含凭据、证书或用户运行数据。

## 服务文件

- [systemd](./systemd/) 保存服务器的基础服务和定时任务。基础服务默认使用 SQLite，旧版备份脚本为 [backup-sqlite.py](./backup-sqlite.py)，对应服务器路径 `/etc/backlink-manager/backup.py`。
- 线上 PostgreSQL 另加载 [service.conf](../postgres/service.conf) 和 [backup.conf](../postgres/backup.conf)，分别位于 `backlink-manager.service.d/postgres.conf` 和 `backlink-backup.service.d/postgres.conf`。两个配置均在 `/etc/systemd/system/` 下。
- 数据库迁移、服务命令和备份说明见 [PostgreSQL 部署文件](../postgres/README.md)。更新代码时保留 `/var/lib/backlink-manager/sites/` 中的项目档案。
