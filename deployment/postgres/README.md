# 线上渠道库

服务器上的网页服务和以下命令都以 `backlinkmgr` 身份访问本机 PostgreSQL 17 的 `backlink_manager` 数据库。它们通过 Unix 套接字连接，由系统账号完成认证。无需公网数据库端口或数据库密码。

```sh
/opt/backlink-manager/bin/backlinks filters
/opt/backlink-manager/bin/backlinks channel launchfree
systemctl status backlink-manager.service backlink-backup.timer
```

服务配置见 [service.conf](service.conf)，命令入口见 [backlinks](backlinks)。线上环境明确指定 `BACKLINK_DB=postgresql`，连接失败时不会切到 SQLite。线上操作请用上面的入口。直接运行 Python 脚本默认使用离线库。

## 保存范围

PostgreSQL 保存渠道、修改历史、核验记录和导入元数据。每次更新渠道时，当前版本和修改历史在同一事务中提交。可在 [schema.sql](schema.sql) 查看表结构和权限。线上项目资料和投稿流水仍保存在 `/var/lib/backlink-manager/sites/` 内的项目文件中，有项目后需一并备份这个目录。电脑上的离线版单独保存数据。

## 备份与恢复

`backlink-backup.timer` 在每天北京时间 03:35 执行 [backup.py](backup.py)。最近 14 份每日数据库备份位于服务器的 `/var/backups/backlink-manager-pg/`。脚本检查备份可完整解读后再替换当日文件。该目录与数据库同机。

恢复演练应使用空的临时数据库，排序规则和字符分类设为 `C`，编码为 UTF-8。授予服务账号连接权限后，以 postgres 身份执行 `pg_restore --single-transaction --exit-on-error -d backlink_manager_check 备份文件`。在隔离库运行 [读写测试](../../tests/check_postgres.py) 会创建测试数据，不能用于生产库。

迁移时保留了 `/var/backups/backlink-manager/migration-pg/pre-pg.sqlite3` 和旧脚本。[migrate.py](migrate.py) 只在空库导入只读快照，提交前逐行对比四张表并衔接历史序号。加 `--verify-only` 只校验。迁移之后的新修改仅进入 PostgreSQL，恢复时优先使用最近的 PostgreSQL 备份。
