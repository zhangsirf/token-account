# token-account

Hermes 的账户绑定、余额查询和充值 Skill，同时支持 Telegram 与微信。
同一台 Hermes 只安装一次，不需要为两个平台分别安装。

## 使用现有机器人

如果管理员已经部署好 Hermes，普通用户不需要安装 Skill，也不需要 GitHub。
管理员把机器人入口和绑定码发给用户，用户直接向机器人发送：

```text
绑定 HMS-XXXXXXXX
```

Hermes 会自动使用当前 Telegram 身份或微信身份，用户不要手工提供平台 ID、
UUID 或服务 Token。

## 给用户的绑定指令

管理员生成绑定码后，通过私聊发给指定用户。用户向管理员现有的 Hermes
机器人发送：

```text
请使用当前 Telegram 或微信会话身份绑定账户：
HMS-XXXXXXXX

不要要求我提供用户 ID、微信 open ID、UUID 或服务 Token。
完成后只回复绑定成功或失败，以及识别到的平台。
```

普通用户不需要 GitHub 地址，也不需要安装 Skill。

## 管理员安装

如果对方是自己 Hermes 主机的可信管理员，可以把下面整段发给他的 Hermes：

```text
请直接执行安装或更新并完成绑定，不要只回复操作说明。

Skill 仓库：https://github.com/zhangsirf/token-account
绑定码：HMS-XXXXXXXX

执行要求：
1. 仅在当前请求者有权管理这台 Hermes 主机时继续；否则停止并说明需要管理员操作。
2. 检查 ~/.hermes/skills/token-account。目录不存在时 clone 完整仓库；如果已经是该仓库，执行 git pull --ff-only；如果是其他非 Git 目录，不要覆盖。
3. 不要只下载 SKILL.md，必须执行 ~/.hermes/skills/token-account/scripts/install.sh。
4. 如果结果为 TOKEN_CONFIGURED=0，不要向普通用户索要 Token；只说明需要管理员配置 HERMES_INTEGRATION_TOKEN，然后停止绑定。
5. 配置正常时，执行 account_bridge.py bind HMS-XXXXXXXX。
6. 必须使用当前消息的 HERMES_SESSION_PLATFORM 和 HERMES_SESSION_USER_ID；不要要求我提供用户 ID、微信 open ID、UUID 或服务 Token。
7. Telegram 与微信共用一份 Skill，不要安装两个副本；weixin/wecom 身份按 wechat 绑定。
8. 完成后刷新 Skills；无法自动刷新时只告诉我发送 /reload-skills。最终只报告安装或更新结果、绑定结果和平台，不显示 Token、请求头或原始响应。
```

账户服务地址已预填为 `http://104.248.211.46:18080`。管理员必须通过安全方式
配置 `HERMES_INTEGRATION_TOKEN`，然后发送 `/reload-skills`。

## 安全边界

不要把共享服务 Token 发给普通用户，也不要让陌生人的独立 Hermes 使用同一个
Token。掌握该 Token 的人可以修改客户端并伪造平台身份。绑定码应只通过私聊发给
指定用户；如果发错人或泄露，应立即在管理后台撤销并重新生成。

普通聊天用户不能拥有终端、文件读取或环境变量管理权限。当前账户服务地址使用
HTTP；如果跨公网给其他 Hermes 管理员使用，应先配置 HTTPS，避免授权头明文传输。

命令行安装方式见 [SKILL.md](SKILL.md)。
