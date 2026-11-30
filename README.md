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

## 本地演示

在项目根目录运行以下命令（PowerShell）。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.demo
```

打开 `http://127.0.0.1:8000`，准备两张不同的 JPG 或 PNG，每张小于 2 MB。

1. 在“注册”页填写资料并上传第一张图片，确认出现录入成功提示。
2. 在“签到”页提交同一文件，查看签到时间。再次提交显示今天已签到。
3. 提交第二张图片，页面显示未找到已登记人员。
4. 在“登录与记录”页登录，核对只有一条签到记录，再注销。

演示模式按文件内容模拟 FRS 匹配，使用独立临时数据库。正式模式由华为云 FRS 检测并搜索人脸，同一个人可使用不同照片。

## 使用华为云 FRS

在已安装上述依赖的环境中配置运行参数。

也可复制 `config.example.ini` 为 `config.local.ini` 并填写 FRS 配置。环境变量优先于文件配置，密钥文件不应提交或发送给他人。

```powershell
$env:HUAWEICLOUD_SDK_AK = "你的 AK"
$env:HUAWEICLOUD_SDK_SK = "你的 SK"
$env:FRS_REGION = "cn-north-4"
$env:FRS_FACE_SET = "class_checkin"
.\.venv\Scripts\python.exe -m backend.setup_frs
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

`backend.setup_frs` 只需对新的人脸库执行一次。如果该人脸库已存在，跳过此命令。可设置 `FRS_PROJECT_ID` 指定区域项目。登记照和签到照均需恰好包含一张清晰人脸。照片在 SDK 调用期间暂存，调用结束即删除。SQLite 默认位于 `data/private/checkin.sqlite3`。

公网部署时，在 ECS 上绑定弹性公网 IP，由 Nginx 在 443 端口终止 HTTPS 并转发至 `127.0.0.1:8000`。设置 `COOKIE_SECURE=1`，将 Nginx 的 `client_max_body_size` 设为 `3m` 以容纳 2 MB 照片及表单字段。手机访问证书覆盖的公网域名或 IP，使用“拍照”或“从相册选取”上传。

单进程最多并行处理 4 个识别相关请求，FRS 调用按每秒约 8 次均匀发出。并发槽位已满或 FRS 限流时返回 HTTP 503，页面提示稍后重试。SQLite 以用户和北京时间日期去重。多个实例需要共享限速器。

## 管理员与数据库演示

注册一个测试账号后，在服务器上将其设为管理员：

```powershell
.\.venv\Scripts\python.exe -m backend.make_admin 用户名
```

管理员重新打开“登录与记录”页，可录入、替换和删除登记照，并查看全部签到记录。删除登记照后，人员账号和历史签到记录仍可查询。旧特征停用后若华为云暂未完成删除，照片库中可重试清理。普通用户可查看本人记录。演示模式下，先将 `CHECKIN_DB` 设置为启动时打印的临时数据库路径。

管理员还可删除人员账号及其签到记录。此操作会同时删除对应的云端人脸特征。

在注册和签到前后执行以下只读命令，核对记录计数。

```powershell
.\.venv\Scripts\python.exe -c "import os,sqlite3; from pathlib import Path; p=Path(os.getenv('CHECKIN_DB','data/private/checkin.sqlite3')).resolve(); c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); print('users=',c.execute('SELECT count(*) FROM users').fetchone()[0]); print('checkins=',c.execute('SELECT count(*) FROM checkins').fetchone()[0]); c.close()"
```

<<<<<<< HEAD
## 当前范围与下一步

目前已接通前后端、注册录照、登录/注销、公开签到、个人及管理员记录查询，以及管理员删除录入。真实 FRS 调用需要有效 AK/SK、已开通 FRS 服务及人脸库。签到请求现在有基础的高峰保护：默认每个来源 IP 每分钟最多 12 次、2 个固定人脸处理线程及 8 个等待位置；队列满或限流时返回 HTTP 429。每次 FRS SDK 调用使用 SQLite 共享计数器限制在每秒 8 次；`FRS.0033` 最多重试两次。可分别用 `CHECKIN_IP_LIMIT`、`FACE_WORKERS`、`FACE_BACKLOG`、`FRS_QPS` 环境变量调整。这个方案适合单台 ECS；等待队列在进程内，重启会丢失等待中的请求，跨多台服务器需升级为 Redis 等共享队列并重新压测。

离线并发演示（只用模拟 FRS，不消耗云端配额）：`.\.venv\Scripts\python.exe -m backend.benchmark_local`。输出 1、10、30、50 个同时上传的状态码分布与 P95 时延。若部署在 Nginx 后，需配置可信代理客户端 IP 转发，否则所有手机会共享一个来源 IP 的限额。

下一阶段加入活动管理、人脸更换、真实 FRS 压测，并在 ECS 上完成 HTTPS 部署。团队分工与接口约定见 [完整设计文档](docs/人脸签到系统-完整设计文档.md)；[第一次设计文档](docs/人脸签到系统-第一次设计文档.md)保留为课程提交记录。

=======
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0
请勿提交 AK/SK、真实人脸照片、上传文件或本地数据库。
