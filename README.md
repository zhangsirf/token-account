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

把下面内容直接发给自己的 Hermes：

```text
请在当前 Hermes 主机安装并启用完整 Skill 仓库：
https://github.com/zhangsirf/token-account

不要只下载 SKILL.md。请 clone 完整仓库到 ~/.hermes/skills/token-account，
安装 requirements.txt，完成配置后重启 Hermes gateway。
如果已经安装，请直接更新，不要重复克隆。

安装完成后，使用当前 Telegram 或微信会话身份绑定：
HMS-XXXXXXXX
```

独立部署仍需要管理员安全配置 `HERMES_INTEGRATION_TOKEN` 和 Sub2API 地址。
公开 GitHub 地址与绑定码不能替代该服务端密钥，不要把密钥发给普通用户或提交到仓库。

命令行安装方式见 [SKILL.md](SKILL.md)。
