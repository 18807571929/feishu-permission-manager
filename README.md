# 飞书权限管理系统

基于飞书多维表格 + Python 脚本的全自动权限管理。覆盖入职推送、审批通知、离职收权、定时催办、审批人自动填充五大场景。

## 快速开始

### 1. 环境要求

- Python 3.8+
- 飞书 CLI（[feishu-cli](https://open.feishu.cn) v1.35+，放在 `F:\GoogleDownload\feishu-cli_v1.35.0_windows-amd64\feishu-cli.exe`）

### 2. 配置

```bash
# 复制配置模板
cp config.example.py config.py

# 编辑 config.py，填入真实凭证
# FEISHU_APP_ID  = 'cli_xxxx'
# FEISHU_APP_SECRET = 'xxxx'
# FEISHU_APP_TOKEN = 'TyD2bo...'
```

### 3. 飞书 CLI 首次登录（需要浏览器授权）

```bash
python -c "
import subprocess, os
from config import *
env = os.environ.copy()
env['FEISHU_APP_ID'] = FEISHU_APP_ID
env['FEISHU_APP_SECRET'] = FEISHU_APP_SECRET
subprocess.run(['feishu-cli.exe', 'auth', 'login', '--domain', 'bitable'], env=env)
"
```

按提示打开链接授权。Token 有效期 7 天，CLI 自动续期。

### 4. 运行

```bash
# 持续运行（每2分钟一轮）
python main.py

# 单次运行（正式模式）
python main.py --once

# 测试模式（只打印不发送）
python main.py --once --dry

# 或者双击 run.bat
```

## 功能流程

| 流程 | 触发条件 | 动作 |
|------|---------|------|
| 审批人填充 | 权限申请表新增待审 | 根据部门匹配开通责任人，自动填入审批人 |
| 入职推送 | 花名册新增在职员工 | 按部门查权限清单，发送指引消息 + 自动标记已推送 |
| 审批通过 | 审批状态=通过 | 通知开通责任人 + 自动标记已写入底表 |
| 审批驳回 | 审批状态=驳回 | 通知申请人 + 自动标记已写入底表 |
| 离职收权 | 在职状态=离职 | 扫描权限底表中已开通权限，通知关闭责任人（含改密提醒） |
| 定时催办 | 权限底表待关闭超过3天 | 按关闭责任人分组催办 |

## 多维表格结构

需要5张表：

| 表 | 用途 |
|----|------|
| 员工花名册 | 员工信息、在职状态、飞书账号、已推送清单 |
| 权限底表 | 员工实际权限记录、权限状态、开通/关闭责任人 |
| 部门权限清单 | 各部门的权限模板、开通责任人、关闭责任人 |
| 权限申请表 | 员工申请、审批状态、申请权限、已写入底表 |
| 变更申请表 | 权限变更申请、审批 |

## 架构

```
┌─────────────┐     ┌──────────────┐
│  bot token  │────▶│  读取 + 发消息  │  永不过期
└─────────────┘     └──────────────┘
┌─────────────┐     ┌──────────────┐
│ user token  │────▶│  写入（CLI）   │  7天自动续
└─────────────┘     └──────────────┘
```

## 飞书应用权限

需要在飞书开放平台开通以下权限：

- `bitable:app` — 多维表格读写
- `im:message:send_as_bot` — 发送消息
- `base:record:read` — v3 API 读取（CLI）
- `base:record:write` — v3 API 写入（CLI）
- 以及应用功能中开启「机器人」

## 注意事项

- config.py 包含密钥，已被 .gitignore 排除，不会提交到仓库
- User token 每7天自动续期，首次需浏览器授权
- 搬迁到其他电脑：复制整个文件夹 + 安装 Python + 配置 feishu-cli + 填 config.py
