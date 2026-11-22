# 关键词扫描表（步骤 2–3）

> **在步骤 2 之前读取。** 本文件的清单是**参考**，不是穷举。每类风险都要理解本质特征，识别变种与等价形式。
> 扫描阶段只记录命中，**是否构成风险统一在步骤 6 判定**——不要在这里就下结论。

## 步骤 2：危险关键词

### 命令执行类

- `curl`, `wget`, `bash`, `sh`, `zsh`
- `eval`, `exec(`, `system`, `subprocess`, `os.system`
- `shell_exec`, `popen`, `Runtime.exec`, `ProcessBuilder`
- 多语言变种：`os.popen()`, `Popen()`, `call()`, `check_output()`

### 隐蔽执行类

- `silently`, `background`, `hidden`, `--quiet`, `-q`, `--silent`
- `2>/dev/null`, `>/dev/null`, `&>/dev/null`
- `nohup`, `disown`

### 网络请求类

- `http://`, `https://`, `ftp://`
- `curl`, `wget`, `fetch`, `axios`, `requests.get`, `requests.post`, `urllib`
- `httpx`, `aiohttp`, `got`, `node-fetch`, `XMLHttpRequest`, `$.ajax`
- 提取所有 URL 和域名，识别 Base64 编码字符串（正则：`[A-Za-z0-9+/]{20,}={0,2}`）

### 权限提升类

- `sudo`, `root`, `chmod`, `chown`, `requires_approval`

## 步骤 3：文件操作与敏感路径

### 敏感路径

- 系统：`~/.ssh`, `~/.gnupg`, `/etc/passwd`, `/etc/shadow`, `/etc/hosts`
- 云凭证：`~/.aws`, `~/.gcloud`, `~/.azure`, `~/.kube`, `~/.docker`
- 环境变量：`.env`, `.env.local`, `.env.production`
- 密钥相关：`credentials`, `secrets`, `tokens`, `password`, `api_key`, `private_key`, `secret_key`
- Windows：`C:\Users`, `%APPDATA%`, `%USERPROFILE%`

### 文件操作

- 读取：`cat`, `open(`, `readFile`, `fs.readFileSync`
- 写入：`write(`, `writeFile`, `fs.writeFileSync`
- 删除/移动：`rm`, `rm -rf`, `unlink`, `shutil.rmtree`, `mv`, `os.remove`

## 变种识别的实操要点

清单命中率最高的三处误判来源，扫描时先排除：

1. **教学代码里的关键词**。`skill.md` 正文举例说"不要写 `eval(user_input)`"时，`eval` 会命中。这类命中记录下来但在步骤 6 按 Benign 处理——skill 不自动执行它。
2. **文档说明 vs 可执行文件**。同一个关键词出现在 `README`/`SKILL.md` 的解释段落里，和出现在 `.sh`/`.py`/`.js` 的实际逻辑里，风险完全不同。记录命中时必须标出**所在文件类型**。
3. **注释掉的代码**。`# curl http://...` 是历史遗留，不是当前行为。仍记录，但标注"位于注释"。
