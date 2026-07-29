# token-account

Hermes 的 Sub2API 账户绑定、余额查询和充值 Skill，同时支持 Telegram 与微信。
同一台 Hermes 只安装一次，不需要为两个平台分别安装。

## 使用现有机器人

如果管理员已经部署好 Hermes，普通用户不需要安装 Skill，也不需要 GitHub。
管理员把机器人入口和绑定码发给用户，用户直接向机器人发送：

```text
绑定 HMS-XXXXXXXX
```

Hermes 会自动使用当前 Telegram 身份或微信身份，用户不要手工提供平台 ID、
UUID 或服务 Token。

## 安装到自己的 Hermes

你的公开 Sub2API 地址已经预填为 `http://104.248.211.46:18080`。把下面整段
内容连同真实绑定码直接发给对方的 Hermes：

```text
请直接执行安装或更新并完成绑定，不要只回复操作说明。

Skill 仓库：https://github.com/zhangsirf/token-account
绑定码：HMS-XXXXXXXX

执行要求：
1. 检查 ~/.hermes/skills/token-account。
2. 如果目录不存在，clone 完整仓库到该目录；不要只下载 SKILL.md。
3. 如果目录已经是该 Git 仓库，执行 git pull --ff-only 更新，不要重复克隆。
4. 执行 ~/.hermes/skills/token-account/scripts/install.sh。
5. 如果安装结果是 TOKEN_CONFIGURED=0，不要向普通用户索要 Token；只说明需要 Hermes 管理员配置 HERMES_INTEGRATION_TOKEN，然后停止绑定。
6. 配置正常时，执行 account_bridge.py bind HMS-XXXXXXXX。
7. 必须使用当前消息的 HERMES_SESSION_PLATFORM 和 HERMES_SESSION_USER_ID；不要要求我提供 Telegram ID、微信 open ID、UUID 或服务 Token。
8. Telegram 与微信共用这一份 Skill，不要安装两个副本。微信 weixin/wecom 身份自动按 wechat 绑定。
9. 完成后刷新 Skills；如果无法自动刷新，只告诉我发送 /reload-skills。
10. 最终只报告安装或更新结果、绑定结果和识别到的平台，不要显示 Token、请求头或原始接口响应。
```

独立部署仍需要 Hermes 管理员安全配置 `HERMES_INTEGRATION_TOKEN`。公开 GitHub
地址、API 地址与绑定码不能替代该服务端密钥，不要把密钥发给普通用户或提交到仓库。

命令行安装方式见 [SKILL.md](SKILL.md)。
