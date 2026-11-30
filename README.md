# 人脸签到系统

三人团队课程项目。服务器端采用 Python + FastAPI，手机端采用原生 HTML/CSS/JavaScript，华为云 FRS 负责云端人脸检测、录入和一对多搜索，SQLite 保存用户及签到记录。

## 目录

```text
backend/       API、SQLite、FRS SDK 接入
frontend/      手机网页
tests/         不调用真实云服务的端到端接口测试
docs/          设计文档
data/private/   本地数据库与临时照片（自动创建，不进入 Git）
```

## 本地启动（PowerShell）

先打开项目根目录下的 `config.local.ini`，在 `ak =` 和 `sk =` 后填写自己的华为云访问密钥。这个文件已被 Git 忽略，不能提交或发送给队友；队友各自复制 `config.example.ini` 为 `config.local.ini` 后填写自己的配置。环境变量如果存在，会优先于文件中的同名配置，供 ECS 部署使用。

```powershell
cd D:\Codes\26autumn\CloudComputation\face-checkin
.\.venv\Scripts\python.exe -m backend.setup_frs
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

当前电脑已经有 `.venv` 和依赖。队友首次克隆项目时需先执行 `python -m venv .venv`、`.\.venv\Scripts\python.exe -m pip install -r requirements.txt`，并创建自己的 `config.local.ini`。

先在华为云 FRS 控制台、与配置一致的 `cn-north-4` 区域开通“人脸检测 V2”和“人脸搜索 V2”；创建人脸库以人脸搜索服务已开通为前提。`backend.setup_frs` 只需对新的人脸库执行一次；如果人脸库已存在，脚本会提示并继续使用。浏览器打开 `http://127.0.0.1:8000`。在注册页面填写信息并上传单人照片；注册成功后可以登录、注销。签到页面无需登录，已登记照片应返回成功或已签到，未登记照片应返回未找到人员。登记照会临时写到 `data/private/` 供 SDK 上传，调用结束即删除；数据库保留 FRS 人脸 ID，不保存原图。

需要在手机上测试时，服务器必须能被手机访问；公网部署时配置 HTTPS 和 `$env:COOKIE_SECURE = "1"`。直接用 `--host 0.0.0.0` 仅用于受控局域网开发，公网应放在 Nginx 后面并配置安全组。

## 管理员与数据库演示

注册一个测试账号后，在服务器上将其设为管理员：

```powershell
.\.venv\Scripts\python.exe -m backend.make_admin 用户名
```

管理员重新打开或刷新“登录与记录”页，可查看已登记人员和全部签到记录，并可在人员列表点击“删除录入”。确认后会先删除华为云 FRS 中对应的人脸特征，再删除本地账号、会话和签到记录；此操作不可撤销。普通用户只能查看自己的记录。要截取数据库变化，可在注册、签到前后执行以下只读命令：

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('data/private/checkin.sqlite3'); print('users=', c.execute('select count(*) from users').fetchone()[0]); print('checkins=', c.execute('select count(*) from checkins').fetchone()[0])"
```

## 当前范围与下一步

目前已接通前后端、注册录照、登录/注销、公开签到、个人及管理员记录查询，以及管理员删除录入。真实 FRS 调用需要有效 AK/SK、已开通 FRS 服务及人脸库。签到请求现在有基础的高峰保护：默认每个来源 IP 每分钟最多 12 次、2 个固定人脸处理线程及 8 个等待位置；队列满或限流时返回 HTTP 429。每次 FRS SDK 调用使用 SQLite 共享计数器限制在每秒 8 次；`FRS.0033` 最多重试两次。可分别用 `CHECKIN_IP_LIMIT`、`FACE_WORKERS`、`FACE_BACKLOG`、`FRS_QPS` 环境变量调整。这个方案适合单台 ECS；等待队列在进程内，重启会丢失等待中的请求，跨多台服务器需升级为 Redis 等共享队列并重新压测。

离线并发演示（只用模拟 FRS，不消耗云端配额）：`.\.venv\Scripts\python.exe -m backend.benchmark_local`。输出 1、10、30、50 个同时上传的状态码分布与 P95 时延。若部署在 Nginx 后，需配置可信代理客户端 IP 转发，否则所有手机会共享一个来源 IP 的限额。

下一阶段加入活动管理、人脸更换、真实 FRS 压测，并在 ECS 上完成 HTTPS 部署。团队分工与接口约定见 [完整设计文档](docs/人脸签到系统-完整设计文档.md)；[第一次设计文档](docs/人脸签到系统-第一次设计文档.md)保留为课程提交记录。

请勿提交 AK/SK、真实人脸照片、上传文件或本地数据库。
