# 宝宝取名助手

一个用 **uni-app + Vue 3** 和 **FastAPI** 开发的中文取名应用。输入姓氏、性别、名字字数和偏好，后端通过 LangChain 调用 DeepSeek，推荐名字并解释出处与寓意。

> **试试这样取名**  
> 姓林，名字两个字，性别不限。希望有山水意境，读起来轻快，尽量不用生僻字。

| 示例姓名 | 出处 | 寓意 |
| --- | --- | --- |
| 林清泉 | 王维《山居秋暝》中的“清泉石上流” | 取山间泉水的清澈与流动之意，寄托心境澄明、富有活力的期许。 |

上表为展示示例。每批目标为 5 个合格姓名。点击 **换一批** 会在当前页面排除最近展示的 200 个姓名。模型可能误引诗文，选用前建议核对原文。

[启动后端](#启动后端) · [配置完整功能](#配置完整功能) · [运行前端](#运行前端) · [调用取名接口](#调用取名接口) · [上线前检查](#上线前检查)

## 启动后端

使用 Python 3.12 或更高版本。以下命令以 Windows PowerShell 和 Python 3.13 为例。只想查看接口文档时，可以先跳过数据库、邮件和模型配置。

```powershell
git clone https://github.com/HeNovaX/ai-name-generator.git
cd ai-name-generator/backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

打开 [Swagger UI](http://127.0.0.1:8000/docs) 查看接口。访问 [根路径](http://127.0.0.1:8000/) 应返回 `{"message":"Hello World"}`。这一步只验证 Web 服务能加载。按 `Ctrl+C` 停止服务后继续配置。

macOS 和 Linux 可用 `python3.13 -m venv .venv` 创建环境，后续将 `.\.venv\Scripts\python.exe` 换成 `.venv/bin/python`。以下后端命令都在 `backend/` 目录执行。

## 配置完整功能

### 1. 准备 MySQL

在 MySQL 客户端中创建数据库，并为应用账号授予该库的建表和读写权限。

```sql
CREATE DATABASE IF NOT EXISTS ai_names CHARACTER SET utf8mb4;
```

### 2. 配置本地凭据

仓库当前直接在 Python 文件中设置配置值，**单独创建 `.env` 不会生效**。下面是一种本地接入方式，需同时完成配置文件和代码调整。仓库已忽略 `.env`，请勿将真实凭据写入 Git 跟踪的文件。

安装读取配置所用的包，并生成一个随机 JWT 密钥。

```powershell
.\.venv\Scripts\python.exe -m pip install python-dotenv
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

新建 `backend/.env`，按本地环境替换以下示例值。将上一步生成的字符串填入 `JWT_SECRET_KEY`。

```dotenv
DB_URI=mysql+aiomysql://db_user:db_password@127.0.0.1:3306/ai_names?charset=utf8mb4
MAIL_USERNAME=your_account@qq.com
MAIL_FROM=your_account@qq.com
MAIL_PASSWORD=replace_with_smtp_authorization_code
JWT_SECRET_KEY=replace_with_generated_secret
DEEPSEEK_API_KEY=replace_with_your_api_key
```

在 [settings/__init__.py](backend/settings/__init__.py) 中移除数据库、邮件和 JWT 配置的原有赋值，加入以下代码。保留原来的 `timedelta` 导入、令牌有效期、发件人名称和 SMTP 连接设置。当前示例使用 QQ 邮箱的 `smtp.qq.com`、端口 `587` 和 STARTTLS，需先开通 SMTP 并获取授权码。

```python
from pathlib import Path
from dotenv import dotenv_values, load_dotenv

path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(path)
config = dotenv_values(path)
DB_URI = config["DB_URI"]
MAIL_USERNAME = config["MAIL_USERNAME"]
MAIL_FROM = config["MAIL_FROM"]
MAIL_PASSWORD = config["MAIL_PASSWORD"]
JWT_SECRET_KEY = config["JWT_SECRET_KEY"]
```

[取名服务](backend/core/agent.py) 在第一次请求时读取环境变量 `DEEPSEEK_API_KEY`，也可设置 `DEEPSEEK_MODEL` 覆盖默认的 `deepseek-flash`。上面的 `load_dotenv` 让应用可使用本地配置文件。也可以直接设置进程环境变量，无需修改模型代码。模型需支持工具调用。

### 3. 初始化数据表并启动服务

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

首次迁移会创建 `user` 和 `email_code` 两张业务表。迁移脚本与应用共用 `settings.DB_URI`。

## 运行前端

1. 使用 [HBuilderX](https://www.dcloud.io/hbuilderx.html) 打开 [fronted/](fronted/) 目录。仓库中的目录名拼写为 `fronted`。
2. 查看 [http/http.js](fronted/http/http.js)。开发环境默认访问 `http://127.0.0.1:8000`。生成请求直接发往 `/name/`。发布前请设置生产地址。
3. 运行到浏览器，记下前端页面的来源（协议、主机和端口）。如果前后端来源不同，请按下方示例配置跨域。
4. 从注册页获取邮件验证码并注册。用户名建议使用 3–12 个字符，密码为 6–20 个字符。登录后输入取名偏好，点击 **起名**。

浏览器跨域联调时，在 [backend/main.py](backend/main.py) 的 `app = FastAPI()` 后添加以下代码。将 `http://localhost:5173` 换成浏览器实际显示的前端来源。`localhost` 和 `127.0.0.1` 属于不同主机。

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
```

## 调用取名接口

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/auth/code?email=...` | 向指定邮箱发送 4 位验证码 |
| POST | `/auth/register` | 提交 `username`、`email`、`password`、`confirm_password` 和 `code` |
| POST | `/auth/login` | 提交 `email` 和 `password`，返回 `user` 和 `token` |
| POST | `/name/` | 携带登录令牌，生成候选姓名 |

可直接在 [Swagger UI](http://127.0.0.1:8000/docs) 测试。登录后复制响应中的 `token` 值，点击 **Authorize**，粘贴令牌本身。手动请求时使用 `Authorization: Bearer <token>`。

向 `POST /name/` 发送以下 JSON。首次取名时 `exclude` 留空，换一批时可传入本次会话中已经展示的完整姓名。

```json
{
  "surname": "林",
  "gender": "不限",
  "length": "两字",
  "style": "清新自然",
  "taboo_chars": ["伟", "华"],
  "preferred_chars": ["清", "宁"],
  "source_type": "唐诗",
  "avoid_rare": true,
  "other": "希望有山水意境，读起来轻快",
  "exclude": []
}
```

`gender` 接受“男”“女”“不限”，`length` 接受“单字”“两字”“不限”。响应中的 `names` 是数组，每项包含 `name`（姓名）、`reference`（出处）和 `moral`（寓意）。字段定义见 [请求模型](backend/schemas/name.py) 和 [结果模型](backend/schemas/agent.py)。

### 生成规则与补全

- 保留原有请求字段。新偏好均可省略。姓氏填 1–2 个汉字。字数与避讳字只作用于名字部分。偏好字与避讳字各最多 30 个单字，不可重叠。`exclude` 最多接受 200 个完整姓名。
- 风格、偏好字、典故来源与避免生僻字为提示词偏好。接口检查出处非空和寓意的基本长度，不核验典故真伪。
- 后端用 4 个示例引导模型，逐项检查结构、姓氏、字数、重复、排除名单及避讳字。若 5 个中有 2 个不合格，保留其余 3 个并只请求补齐 2 个。首次生成后最多追加 2 轮补全。
- 返回 `names` 和 `session_id`。首次可省略会话 UUID，换批时原样传回。页面在本地累积排除名单，重新起名或重置后开始新会话。服务端不持久化历史，单传 UUID 不会去重。
- 不足 5 个时只展示合格结果并附 `warning`。无合格结果返回 502，输入冲突返回 422，未配置密钥或上游服务不可用且没有可用结果时返回 503。

### 测试与效果评估

在 `backend/` 下执行。离线测试使用模拟模型响应，无需数据库或真实密钥。

```powershell
python -m unittest discover -s tests -v
python -m evaluation.run
```

第二条命令只校验 [固定样例](backend/evaluation/cases.json)。如需付费对比，在进程环境中设置 `DEEPSEEK_API_KEY` 后执行 `python -m evaluation.run --live`。脚本会把 8 条合成请求发送给 DeepSeek，依次比较规则提示、少样本提示、少样本加结构化输出、结构化输出加局部补全。前两组要求纯 JSON，所有组使用相同的本地验收规则。

每组以请求总数为分母。`first_parse` 和 `last_parse` 统计首轮及末轮原始结果能否通过结构校验，末轮可能只需补一个姓名。`first_full` 与 `final_full` 统计首轮及最终累计凑齐 5 个合格姓名的比例。上游故障单列并计入分母。小样本用于排查差异，不能代表实际用户的生成质量。

## 上线前检查

- **邮箱验证**：当前注册接口只检查验证码长度，尚未调用 `check_email_code` 验证匹配关系和有效期。迁移脚本还对邮箱设置了唯一约束，重复发送前需处理已有记录。
- **服务地址**：[请求模块](fronted/http/http.js) 的生产地址默认为空。发布前需配置自己的 HTTPS 后端地址，否则客户端不会发出请求。
- **凭据和测试入口**：更换曾提交到仓库的真实凭据，移除或限制 `/mail/test` 等测试接口。真实取名请求会将填写的偏好发送给模型服务，请避免输入敏感信息。
