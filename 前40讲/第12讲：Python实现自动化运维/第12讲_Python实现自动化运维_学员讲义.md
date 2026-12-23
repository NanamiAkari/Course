---
title: 第12讲 Python 实现自动化运维
subtitle: Python 运维基础、psutil 数据采集、四态巡检与采处分离实战
audience: 算力运维工程师入门
duration: 45 分钟
chapter: 第三章 自动化运维
course: 算力运维工程师
body_font: 宋体
heading_font: 黑体
---

# 第12讲 Python 实现自动化运维

**本课程定位：** 面向自建智算中心运维。上一讲用 Shell 实现了多节点批量配置下发与回退，但在日常运维中，我们还会经常遇到另一类需求：同时采集处理器、内存、磁盘、服务和算力卡等多项指标，按不同阈值精确分类，把原始事实保存为结构化 JSON 方便其他程序回读，并在发生明确故障时执行受控恢复动作。这类任务如果全靠 Shell 拼接 `awk` 和文本切分，脚本很快就会变得脆弱难读。本讲从零基础 Python 语法起步，逐步完成一套基于 `psutil` 与标准库的四态自动巡检、采处分离处置与定时运行实战。

## 本讲学习目标

学完本讲后，你应能：

- 了解 Python 虚拟环境的作用，掌握变量、列表、字典、条件判断、循环、函数、异常处理、JSON 文件读写以及外部命令调用等运维常用基础语法。
- 使用 `psutil` 与标准库采集主机处理器、内存、磁盘、进程、系统服务及算力卡运行事实，避免采样间隔等常见采集错误。
- 掌握正常、异常、未知、采集失败四种巡检状态的划分依据、退出码约定与严重度汇总顺序，能够生成可回读的结构化巡检报告。
- 理解“采处分离”的工程原则，能够编写独立的受控故障处置脚本，仅针对已落盘的明确告警执行单次重启或安全清理，并在处置后强制复采验证。
- 在 Ubuntu Server 22.04 LTS 实验环境中完成 Python 巡检与处置实训，配置系统定时任务，交付源码、样例数据、异常记录与巡检报告。

## 12.1、Python 运维编程零基础入门

Shell 非常适合串联现有的 Linux 命令完成批量部署，但在处理复杂条件判断、嵌套键值对数据结构、跨平台资源指标和精细错误捕获时，**Python** 的可读性与可维护性明显更高。这一节按照“搭建隔离环境 → 基础数据类型 → 逻辑控制与函数 → 异常处理 → JSON 读写 → 调用系统命令”的顺序，用简短可直接运行的例子把运维常用语法打通。

### 12.1.1、虚拟环境搭建与第一个 Python 脚本

在生产服务器上写 Python 运维脚本，第一条习惯是**先建独立虚拟环境（`venv`），不要直接往系统全局 Python 里装第三方库**。这是因为 Ubuntu 系统自身的一些管理工具也依赖系统 Python，如果随意用 `sudo pip install` 升级或替换全局包，很容易破坏系统自带工具。把第三方库统一装进 `/opt/ops/venv` 目录后，运维脚本的依赖版本就与系统完全隔离开来。

在终端中创建虚拟环境并运行第一个 4 行脚本 `hello_ops.py`：

```bash
# 1. 安装 Python 3.11 虚拟环境模块并创建独立环境 /opt/ops/venv
sudo mkdir -p /opt/ops
sudo chown -R opsadmin:opsadmin /opt/ops
python3.11 -m venv /opt/ops/venv

# 2. 在虚拟环境中安装本讲所需的 psutil 采集库（锁定 7.x 主版本）
/opt/ops/venv/bin/pip install "psutil>=7.0,<8"
```

接下来新建 `/opt/ops/hello_ops.py`：

```python
import socket
from datetime import datetime

host = socket.gethostname()
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
print(f"[{now}] 节点 {host} Python 运维环境就绪")
```

直接用虚拟环境中的解释器运行它（不需要先手工激活环境，这种写法在后续定时任务里也最稳妥）：

```bash
/opt/ops/venv/bin/python /opt/ops/hello_ops.py
```

终端输出如下：

```text
[2026-12-23 10:15:02] 节点 os-node-01 Python 运维环境就绪
```

上面代码里的 `f"[...] ..."` 称为 **f-string（格式化字符串）**，在字符串前加上字母 `f` 后，花括号 `{host}`、`{now}` 中的变量值会自动填入对应位置，比传统字符串拼接清晰得多。

### 12.1.2、变量、列表与字典

运维巡检要记录成组的数据，Python 中最常用的两种容器是**列表（`list`，用方括号 `[]` 表示）**和**字典（`dict`，用花括号 `{}` 表示键值对照）**。列表用来按顺序存放多个同类对象（例如多个挂载点路径或服务名），字典用来描述一个对象的多项属性（例如某台节点的名字、CPU 使用率和状态）。

读取字典键值时，如果直接写 `node["gpu"]` 而该键恰好不存在，程序会立刻抛出 `KeyError` 崩溃；因此运维脚本中更推荐用 **`node.get("gpu", "未知")`** 安全取值，键不存在时自动返回指定的默认值：

```python
mounts = ["/", "/data"]
node_info = {
    "hostname": "os-node-01",
    "cpu_percent": 34.5,
    "mem_avail_mb": 6120,
}

print("待检查挂载点:", mounts[0], mounts[1])
print("主机名:", node_info["hostname"])
print("算力卡状态:", node_info.get("gpu_status", "UNKNOWN"))
```

运行结果如下：

```text
待检查挂载点: / /data
主机名: os-node-01
算力卡状态: UNKNOWN
```

### 12.1.3、条件判断、循环与函数

Python 不用大括号 `{}` 划分代码块，而是**严格依靠行首缩进（约定 4 个空格）**来表达层次关系，条件和循环语句末尾要加冒号 `:`。先看一个结合 `def` 函数、`if/elif/else` 分支和 `for` 循环做磁盘阈值判定的小例子：

```python
def judge_disk(use_pct, warn_threshold=85.0):
    if use_pct >= warn_threshold:
        return "ALERT"
    return "OK"

disks = [
    {"mount": "/", "use_pct": 42.0},
    {"mount": "/data", "use_pct": 91.5},
]

for item in disks:
    status = judge_disk(item["use_pct"])
    print(f"挂载点 {item['mount']}: {item['use_pct']}% -> {status}")
```

运行后输出：

```text
挂载点 /: 42.0% -> OK
挂载点 /data: 91.5% -> ALERT
```

与 Shell 函数只能返回 0～255 的整数状态码不同，Python 函数通过 `return` 可以直接返回字符串、数值、列表甚至整份嵌套字典，这使得把“单指标采集结果”组装成结构化报告非常自然。表12-1 整理了本讲高频使用的 Python 核心语法。

表12-1、Python 运维脚本高频核心语法速查

| 语法类别 | 推荐写法示例 | 核心作用与常见注意点 |
| --- | --- | --- |
| **字符串格式化** | `f"使用率: {pct:.1f}%"` | `:.1f` 保留 1 位小数，直观整洁 |
| **列表与遍历** | `for mnt in ["/", "/data"]:` | 按顺序遍历多台节点、多个目录或服务清单 |
| **字典安全取值** | `data.get("status", "UNKNOWN")` | 键不存在时返回默认值，防止触发 `KeyError` 崩溃 |
| **条件与函数** | `def check(val): ... return {...}` | 冒号开头、统一 4 空格缩进；可返回任意结构化对象 |
| **异常捕获** | `try: ... except OSError as exc:` | 捕获文件不存在、权限不足等系统错误，避免整脚本中断 |
| **上下文读写** | `with open(path, "r", encoding="utf-8") as f:` | `with` 语句块结束时自动关闭文件句柄，防资源泄漏 |

### 12.1.4、异常处理（`try / except`）

巡检脚本跑在真实服务器上，随时可能遇到预期之外的状况：某个配置里写的挂载点 `/data` 还没挂载、读取文件时缺少权限，或者外部命令执行超时。如果不做异常处理，Python 遇到任意一处报错就会直接终止运行，连前面已经采好的健康数据都来不及落盘。

使用 **`try ... except`** 可以把容易出错的采集动作包起来：正常时执行 `try` 块，一旦抛出特定异常（如 `OSError`、`FileNotFoundError`），立刻转入 `except` 块记录报错原因并把该项状态标为 `COLLECT_FAIL`，而不会波及其他指标的采集：

```python
import os

def read_file_size_mb(path):
    try:
        size_bytes = os.path.getsize(path)
        return {"status": "OK", "size_mb": round(size_bytes / (1024 * 1024), 2)}
    except OSError as exc:
        return {"status": "COLLECT_FAIL", "error": str(exc)}

print(read_file_size_mb("/etc/hosts"))
print(read_file_size_mb("/not/exist/app.log"))
```

运行后会分别得到 `{'status': 'OK', 'size_mb': ...}` 和 `{'status': 'COLLECT_FAIL', 'error': ...}`，程序平稳结束，没有崩溃退出。

### 12.1.5、文件与 JSON 结构化读写

因为 Python 字典与 **JSON（JavaScript Object Notation）** 格式几乎一一对应，所以运维脚本通常直接把整份巡检结果字典用标准库 `json` 写入磁盘文件。保存成 JSON 后，无论是人打开肉眼阅读，还是由后面的独立故障处置脚本回读解析，都不需要再用脆弱的文本切割去猜字段位置：

```python
import json
from pathlib import Path

report = {
    "hostname": "os-node-01",
    "overall_status": "ALERT",
    "checks": [{"name": "disk:/data", "status": "ALERT", "value": 91.5}],
}

out_file = Path("/tmp/sample_report.json")
# 写入 JSON：indent=2 保持缩进易读，ensure_ascii=False 保留中文
with out_file.open("w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

# 回读 JSON 为 Python 字典
with out_file.open("r", encoding="utf-8") as f:
    loaded = json.load(f)

print("回读状态:", loaded["overall_status"], "| 告警项:", loaded["checks"][0]["name"])
```

### 12.1.6、调用系统命令（`subprocess.run`）

除了调用 Python 库，运维脚本经常还要查询 `systemctl` 服务状态或 `nvidia-smi`、`hy-smi`、`npu-smi` 等硬件命令。Python 标准库推荐统一使用 **`subprocess.run()`**，并养成三项安全习惯：第一，把命令和参数拆成**列表**传入（如 `["systemctl", "is-active", "ssh"]`），不开启 `shell=True`，防止参数里混入特殊符号引发命令注入；第二，加上 **`capture_output=True, text=True`** 直接拿到字符串形式的标准输出与标准错误；第三，务必设置 **`timeout=5`** 防止外部命令卡死拖垮整个巡检任务：

```python
import subprocess

try:
    res = subprocess.run(
        ["systemctl", "is-active", "ssh"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    print("返回码:", res.returncode, "| 输出:", res.stdout.strip())
except subprocess.TimeoutExpired:
    print("命令执行超时，标记为 COLLECT_FAIL")
except FileNotFoundError:
    print("系统缺少 systemctl 命令")
```

## 12.2、使用 `psutil` 与标准库采集运维数据

打通了基础语法，接下来就把 Python 用到真实巡检场景中。本节说明如何借助 `psutil` 准确采集节点硬件与系统资源、如何用 `subprocess.run` 探测服务与算力卡事实，以及如何用四态模型和退出码把所有检查项汇总成明确的整机结论。

### 12.2.1、用 `psutil` 采集处理器、内存、磁盘与进程

**`psutil`**（Process and System Utilities）是 Python 生态中最常用的跨平台系统信息采集库，底层直接读取 `/proc` 和系统调用，免去了解析不同 Linux 发行版命令输出格式差异的烦恼。日常巡检高频使用的接口有四个：

第一，**处理器利用率 `psutil.cpu_percent(interval=1)`**。这里有一个容易忽略的细节：如果省略 `interval` 参数或传入 `interval=None`，函数第一次调用时因为没有前一次基准快照，**必然返回 `0.0`**，从而导致巡检脚本永远读到 CPU 为 0%。因此，巡检脚本中应当显式传入 `interval=1`（阻塞采样 1 秒求均值），或者配合 `os.getloadavg()` 读取 1 分钟平均负载并与 `psutil.cpu_count(logical=True)` 逻辑核数对照。

第二，**内存可用量 `psutil.virtual_memory()`**。与前面学习 `free -h` 时的原则一致，判断内存余量不能看 `free`，而要看 **`mem.available`**（随时可供应用申请的字节数，包含可回收页缓存）以及按 `(total - available) / total` 换算出的 **`mem.percent`**。由于返回单位是字节，展示时除以 `1024 * 1024` 转为 MB 或除以 `1024 ** 3` 转为 GB。

第三，**磁盘容量 `psutil.disk_usage(path)`**。传入挂载点路径（如 `"/"` 或 `"/data"`）即可获得 `total`、`used`、`free` 与 `percent`。如果传入的目录不存在或挂载异常，该函数会抛出 `OSError`，必须用 `try/except` 捕获并归类为采集失败。

第四，**进程与句柄巡检 `psutil.process_iter()`**。可以按进程名或状态筛选目标业务进程，统计进程数量、处理器与内存占用，辅助判断关键后台程序是否存活。

```python
import os
import psutil

cpu_pct = psutil.cpu_percent(interval=1)
load1 = os.getloadavg()[0]
cores = psutil.cpu_count(logical=True) or 1

mem = psutil.virtual_memory()
mem_avail_mb = round(mem.available / (1024 * 1024), 1)

disk = psutil.disk_usage("/")
print(f"CPU={cpu_pct}% (load1={load1:.2f}/{cores}核) | 可用内存={mem_avail_mb}MB | 根分区={disk.percent}%")
```

### 12.2.2、服务状态与算力卡信息采集

对于 `systemd` 托管的后台服务，直接通过 `subprocess.run(["systemctl", "is-active", service_name], ...)` 查询最为准确：输出为 `active` 且返回码为 `0` 表示服务正常（`OK`）；返回 `inactive` 或 `failed` 表示服务已停止或启动失败（`ALERT`）；如果命令超时或执行出错，则记为 `COLLECT_FAIL`。

对于智算中心节点上的**算力卡（GPU / DCU / NPU）**，巡检脚本需要先用标准库 `shutil.which()` 检查宿主机上安装了哪一种带内管理工具——依次探测 `nvidia-smi`、`hy-smi`（海光 DCU）或 `npu-smi`（华为昇腾）。如果找到了对应命令，就通过 `subprocess.run()` 采集卡在位状态、利用率和温度；而如果是在普通通用节点或**纯线上无卡实验虚拟机**上运行，既没有硬件算力卡也没有安装驱动工具，此时**既不能记为 `OK`（因为根本没测到卡），也不能误报为 `ALERT`（因为这台机器本来就没插卡）**，而应当如实标记为 **`UNKNOWN`**。

### 12.2.3、巡检四态与退出码分流

前面在只读巡检中我们区分了“正常（0）”和“告警（2）”，但一旦引入自动故障处理，二态模型就明显不够用了——因为“确认业务服务挂了”与“连查服务状态的命令自己超时了”，或者“这台机器本来就没插算力卡”，在工程含义上完全不同。因此，规范的 Python 巡检采用**巡检四态模型**，并为每种状态分配固定退出码（如图12-1 与表12-2 所示）。

![图12-1、巡检单指标四态判定与整机严重度汇总流程](assets/fig12-1-four-states.png)

整台主机往往同时巡检 CPU、内存、磁盘、服务和算力卡等 5～6 个单项，汇总成整机最终状态时，**必须按严重度 `4 > 2 > 3 > 0` 取最高级别**：

- 为什么 **`COLLECT_FAIL(4)` 排在最前面**？因为一旦连采集程序自身都出现报错、权限不足或命令超时，说明监控“眼睛瞎了”，本次巡检数据可能残缺不可信，必须第一时间拉响最高级别运维排查，而不是放任盲区存在。
- 为什么 **`ALERT(2)` 高于 `UNKNOWN(3)`**？因为某台普通通用节点缺少算力卡工具只会导致算力卡一项为 `UNKNOWN(3)`，但如果同时检测到该节点根分区写满达到 `ALERT(2)`，整机状态必须以明确故障 `ALERT(2)` 为准，绝不能被 `UNKNOWN` 盖住真实告警。

表12-2、Python 自动化巡检四态定义、退出码与处置策略

| 状态名称 | 退出码 | 严重度排序 | 典型触发场景 | 后续处理策略 |
| --- | --- | --- | --- | --- |
| **COLLECT_FAIL** | `4` | 第 1（最高） | 采集代码异常、路径不存在报错、外部命令超时或无权限 | 立即通知人工修好采集链路；**禁止触发自动重启/清理** |
| **ALERT** | `2` | 第 2 | 明确采集到真实数值且超出告警阈值（如服务停止、磁盘/日志超限） | 写入落盘 JSON，**仅此状态允许触发独立处置脚本** |
| **UNKNOWN** | `3` | 第 3 | 无算力卡/未装驱动、目标服务尚未注册等事实缺失场景 | 如实留档提醒核对环境；**禁止触发自动处置** |
| **OK** | `0` | 第 4（最低） | 全部检查项正常采集完毕且均处于健康阈值内 | 正常归档，无需干预 |

【例题】某同学为一台无算力卡的普通应用节点编写了巡检脚本，对 4 项指标采集后得到以下结果：
- 指标 A（CPU 利用率）：脚本中直接调用了一次 `psutil.cpu_percent()`（未传 `interval`），结果读出 `0.0%`，脚本判定为 `OK(0)`；
- 指标 B（`/data` 挂载点）：调用 `psutil.disk_usage("/data")` 时该目录尚未创建，代码捕获到 `FileNotFoundError`，记为 `COLLECT_FAIL(4)`；
- 指标 C（示例服务 `demo-ops.service`）：`systemctl is-active` 返回 `inactive`，记为 `ALERT(2)`；
- 指标 D（算力卡状态）：本机未安装任何算力卡工具，记为 `UNKNOWN(3)`。

请回答：（1）指标 A 的采集代码存在什么隐蔽问题？应如何修正？（2）按四态严重度排序规则，本次整机最终汇总状态和退出码分别是什么？如果运维人员修复了 `/data` 路径问题后再次巡检（其余 3 项结果不变），整机最终状态和退出码又会变成什么？

**解：**
（1）指标 A 的问题在于调用 `psutil.cpu_percent()` 时未传入 `interval`（默认 `None`），首次调用缺少前后时间差基准，必定返回失真的 `0.0%`，即使此时 CPU 已经满载也会漏报。修正方法为显式传入采样间隔，例如 `psutil.cpu_percent(interval=1)`。
（2）按严重度 `COLLECT_FAIL(4) > ALERT(2) > UNKNOWN(3) > OK(0)` 汇总：首次巡检包含 `0`、`4`、`2`、`3` 四种单项状态，最高严重度为 **`COLLECT_FAIL`**，整机退出码为 **`4`**。待修复 `/data` 路径后（假设 `/data` 变为 `OK(0)`），剩余单项状态为 `OK(0)`、`ALERT(2)` 与 `UNKNOWN(3)`，由于明确告警 `ALERT(2)` 严重度高于 `UNKNOWN(3)`，此时整机最终状态变为 **`ALERT`**，退出码为 **`2`**。

## 12.3、采处分离、受控处置与定时巡检

巡检发现异常后，能不能直接在巡检脚本的 `if pct >= 85:` 后面顺手写上一句 `systemctl restart` 或 `os.remove()`？答案是**绝对不行**。生产级自动化故障处理必须守住“采处分离、只认落盘告警、单次受控动作、处置后强制复采”四条原则。

### 12.3.1、采处分离与原始数据可回读

所谓**采处分离**，就是把“只读信息采集”与“变更类故障处置”彻底拆成两份职责独立、权限分离的脚本，中间通过落盘的结构化 JSON 文件传递事实（如图12-2 所示）：

![图12-2、采处分离架构与处置后强制复采验证流程](assets/fig12-2-collect-remediate.png)

把采集和处置拆开有三点直接收益：第一，**只读采集永远安全**，即使采集频率很高（例如每 5 分钟跑一次），也绝不会因为一次指标抖动或代码缺陷意外改动系统状态；第二，**原始事实可回读、可审计**，每次采集都把完整指标、时间戳、各单项状态和异常原因写入 `/var/log/opsadmin/inspect-时间戳.json`（同时保留软链或最新快照 `latest-inspect.json`），事后排查“当时为什么触发了重启”有据可查；第三，**处置入口严格受控**，独立的 `remediate_node.py` 只读取落盘的 JSON 报告，且**只对状态明确为 `ALERT` 的目标项动手**，遇到 `OK`、`UNKNOWN` 或 `COLLECT_FAIL` 一律跳过，绝不盲目操作。

### 12.3.2、受控处置边界与强制复采验证

即使确认落盘 JSON 里出现了 `ALERT`，自动处置脚本也绝不能无限制地反复重试或大范围删文件，必须设定三条明确边界：

1. **单次受控重启，绝不死循环**：针对目标服务异常停止（`ALERT`），处置脚本最多只执行**一次** `systemctl restart <服务名>`。如果服务是因为配置文件写错才起不来，反复重启既救不活服务还会刷爆日志；单次重启后交给复采验证判断是否恢复，若仍未恢复则直接记入异常记录并升级人工处理。
2. **按大小安全截断指定日志，绝不删除父目录或业务数据**：针对明确白名单内的超大测试/应用日志（例如超过设定阈值 50 MB），用打开文件截断为 0 字节的方式（等价于第 8 讲的 `truncate -s 0`，Python 中直接以 `open(log_path, "r+")` 调用 `f.truncate(0)`）原地释放空间，既保留原索引节点避免句柄泄漏，也严禁使用 `rm -rf` 误删目录。
3. **处置后强制复采验证**：执行完重启或清理动作后，处置脚本**不能凭 `returncode == 0` 就直接宣布恢复**，而必须等待片刻（如 2 秒）后重新调用 `/opt/ops/inspect_node.py` 做一次复采验证，比对复采后的目标项状态是否真正从 `ALERT` 转为 `OK`，并把“处置前状态 → 执行动作 → 复采后状态 → 是否需要人工介入”完整写入异常处置记录 `/var/log/opsadmin/remediate-时间戳.json`。

### 12.3.3、定时任务部署与虚拟环境调用要点

为了让巡检脚本自动周期性运行并持续留档，可以直接沿用 `/etc/cron.d/` 系统定时任务机制（例如 `/etc/cron.d/ops-inspect`，权限 `644`、属主 `root:root`、文件名不含点号）。配置 Python 定时任务时，最容易忽略的一点是**必须填写虚拟环境中的 Python 绝对路径** `/opt/ops/venv/bin/python`，而不能只写 `python3`——因为系统默认 `/usr/bin/python3` 里没有安装 `psutil`，在 `cron` 中直接调用会立即报 `ModuleNotFoundError: No module named 'psutil'`：

```text
# /etc/cron.d/ops-inspect
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

*/10 * * * * opsadmin /opt/ops/venv/bin/python /opt/ops/inspect_node.py >> /var/log/opsadmin/cron-inspect.log 2>&1
```

【例题】某团队在上线 Python 自动化巡检与恢复脚本时，遇到了两起典型事故：
（1）值班期间节点瞬间磁盘负载偏高，巡检脚本查询 `demo-ops.service` 时 `systemctl` 命令 5 秒超时未返回；由于脚本没有区分 `COLLECT_FAIL` 与 `ALERT`，误把非零返回当成服务宕机，直接触发了强制重启，导致原本正在正常处理请求的业务进程被意外打断。
（2）另一台节点上运维人员改错了 `demo-ops.service` 的配置参数，服务每次启动 1 秒后即退出；由于该团队把定时处置脚本设成每 5 分钟无条件重启一次且没有记录复采失败升级，整整一晚服务被无意义重启了上百次，直到次日业务方投诉才被发现。

请结合“四态模型”与“采处分离”原则，分别说明两起事故的直接原因与规范改进方案。

**解：**
（1）第一起事故源于**混淆了采集失败与业务告警**。命令 5 秒超时只说明“当前未能采到服务真实状态”，应当在捕获 `subprocess.TimeoutExpired` 后记为 `COLLECT_FAIL(4)` 而非 `ALERT(2)`；同时处置脚本必须严格遵守“只认落盘 `ALERT`”原则，遇到 `COLLECT_FAIL` 只向上告警提示排查采集通道，绝不向状态不明的运行服务发起重启。
（2）第二起事故源于**缺少“单次受控动作 + 强制复采验证 + 失败升级人工”机制**。面对确定性的配置错误，无条件定时重启属于无效重复干预。改进方案为：处置脚本单次重启后等待数秒强制调用 `inspect_node.py` 复采；若复采后该项仍为 `ALERT`，立刻在异常处置记录中标记 `NEED_MANUAL` 并推送人工告警，同时记录冷却或锁标志防止下一周期继续无意义重启，直到人工修复配置并确认恢复。

## 12.4、完整巡检与故障处置源码精读

下面给出本讲实训使用的两份标准源码：只读采集脚本 `/opt/ops/inspect_node.py` 与独立受控处置脚本 `/opt/ops/remediate_node.py`。这两份脚本全部基于 12.1 节讲过的语法写成，没有使用晦涩语法糖，你可以逐段对照前面学过的知识点读懂每一行。

### 12.4.1、只读采集脚本（`/opt/ops/inspect_node.py`）

```python
#!/opt/ops/venv/bin/python
"""只读节点巡检脚本：采集节点、服务、测试日志与算力卡事实，输出四态 JSON 与退出码。"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psutil

# 巡检四态退出码与严重度权重：4 > 2 > 3 > 0
STATUS_EXIT = {
    "OK": 0,
    "ALERT": 2,
    "UNKNOWN": 3,
    "COLLECT_FAIL": 4,
}
SEVERITY_RANK = {
    "OK": 0,
    "UNKNOWN": 1,
    "ALERT": 2,
    "COLLECT_FAIL": 3,
}


def check_cpu(warn_pct: float) -> dict:
    try:
        pct = psutil.cpu_percent(interval=1)
        load1 = round(os.getloadavg()[0], 2)
        cores = psutil.cpu_count(logical=True) or 1
        status = "ALERT" if pct >= warn_pct else "OK"
        return {
            "name": "cpu",
            "status": status,
            "cpu_percent": pct,
            "load1": load1,
            "cores": cores,
            "threshold": warn_pct,
        }
    except Exception as exc:
        return {"name": "cpu", "status": "COLLECT_FAIL", "error": str(exc)}


def check_memory(min_avail_mb: float) -> dict:
    try:
        mem = psutil.virtual_memory()
        avail_mb = round(mem.available / (1024 * 1024), 1)
        status = "ALERT" if avail_mb < min_avail_mb else "OK"
        return {
            "name": "memory",
            "status": status,
            "available_mb": avail_mb,
            "percent": mem.percent,
            "threshold_min_mb": min_avail_mb,
        }
    except Exception as exc:
        return {"name": "memory", "status": "COLLECT_FAIL", "error": str(exc)}


def check_disk(mount_path: str, warn_pct: float) -> dict:
    try:
        usage = psutil.disk_usage(mount_path)
        status = "ALERT" if usage.percent >= warn_pct else "OK"
        return {
            "name": f"disk:{mount_path}",
            "status": status,
            "mount": mount_path,
            "percent": usage.percent,
            "free_gb": round(usage.free / (1024 ** 3), 2),
            "threshold": warn_pct,
        }
    except OSError as exc:
        return {
            "name": f"disk:{mount_path}",
            "status": "COLLECT_FAIL",
            "mount": mount_path,
            "error": str(exc),
        }


def check_service(service_name: str) -> dict:
    try:
        res = subprocess.run(
            ["systemctl", "is-active", service_name],
            capture_output=True,
            text=True,
            timeout=5,
        )
        state = res.stdout.strip() or res.stderr.strip()
        if res.returncode == 0 and state == "active":
            status = "OK"
        elif state in ("inactive", "failed", "deactivating"):
            status = "ALERT"
        else:
            status = "UNKNOWN"
        return {
            "name": f"service:{service_name}",
            "service": service_name,
            "status": status,
            "state": state,
        }
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {
            "name": f"service:{service_name}",
            "service": service_name,
            "status": "COLLECT_FAIL",
            "error": str(exc),
        }


def check_log_size(log_path: str, max_mb: float) -> dict:
    p = Path(log_path)
    if not p.exists():
        return {
            "name": f"logfile:{log_path}",
            "path": log_path,
            "status": "UNKNOWN",
            "detail": "日志文件尚未生成",
        }
    try:
        size_mb = round(p.stat().st_size / (1024 * 1024), 2)
        status = "ALERT" if size_mb >= max_mb else "OK"
        return {
            "name": f"logfile:{log_path}",
            "path": log_path,
            "status": status,
            "size_mb": size_mb,
            "threshold_mb": max_mb,
        }
    except OSError as exc:
        return {
            "name": f"logfile:{log_path}",
            "path": log_path,
            "status": "COLLECT_FAIL",
            "error": str(exc),
        }


def check_accelerator() -> dict:
    """探测常见算力卡工具；纯线上无卡主机如实返回 UNKNOWN。"""
    candidates = [
        ("nvidia", "nvidia-smi", ["nvidia-smi", "--query-gpu=name,utilization.gpu,temperature.gpu", "--format=csv,noheader"]),
        ("hygon", "hy-smi", ["hy-smi", "--showtemp", "--showuse"]),
        ("ascend", "npu-smi", ["npu-smi", "info"]),
    ]
    for vendor, tool, cmd in candidates:
        if shutil.which(tool):
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if res.returncode == 0:
                    return {
                        "name": "accelerator",
                        "vendor": vendor,
                        "status": "OK",
                        "summary": res.stdout.strip().splitlines()[:2],
                    }
                return {
                    "name": "accelerator",
                    "vendor": vendor,
                    "status": "COLLECT_FAIL",
                    "error": res.stderr.strip() or f"exit={res.returncode}",
                }
            except (subprocess.TimeoutExpired, OSError) as exc:
                return {"name": "accelerator", "vendor": vendor, "status": "COLLECT_FAIL", "error": str(exc)}

    return {
        "name": "accelerator",
        "vendor": "none",
        "status": "UNKNOWN",
        "detail": "当前节点未检测到算力卡管理工具（无卡环境）",
    }


def summarize_overall(checks: list) -> str:
    worst = "OK"
    for item in checks:
        st = item.get("status", "UNKNOWN")
        if SEVERITY_RANK.get(st, 1) > SEVERITY_RANK[worst]:
            worst = st
    return worst


def main() -> int:
    parser = argparse.ArgumentParser(description="只读节点四态巡检脚本")
    parser.add_argument("--service", default="demo-ops.service", help="待检查的 systemd 服务名")
    parser.add_argument("--disk", default="/", help="待检查的挂载点路径")
    parser.add_argument("--logfile", default="/var/log/opsadmin/demo-app.log", help="待检查的测试日志路径")
    parser.add_argument("--log-max-mb", type=float, default=50.0, help="测试日志大小告警阈值(MB)")
    parser.add_argument("--out-dir", default="/var/log/opsadmin", help="巡检 JSON 与报告输出目录")
    args = parser.parse_args()

    now = datetime.now()
    ts_str = now.strftime("%Y-%m-%d %H:%M:%S")
    ts_file = now.strftime("%Y%m%d-%H%M%S")

    checks = [
        check_cpu(warn_pct=85.0),
        check_memory(min_avail_mb=512.0),
        check_disk(args.disk, warn_pct=85.0),
        check_service(args.service),
        check_log_size(args.logfile, max_mb=args.log_max_mb),
        check_accelerator(),
    ]
    overall = summarize_overall(checks)
    exit_code = STATUS_EXIT[overall]

    report = {
        "timestamp": ts_str,
        "hostname": socket.gethostname(),
        "overall_status": overall,
        "exit_code": exit_code,
        "checks": checks,
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"inspect-{ts_file}.json"
    latest_path = out_dir / "latest-inspect.json"

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    with latest_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"========== [{ts_str}] Inspect: {report['hostname']} ==========")
    for c in checks:
        print(f"  [{c['status']:<12}] {c['name']}")
    print(f"[RESULT] overall={overall} (exit={exit_code}) | json={json_path}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
```

在无卡实验机一切正常时，上述脚本落盘的 `latest-inspect.json` 结构清晰直观，可直接由程序或人工回读（此时因算力卡项为 `UNKNOWN`，整机返回 `UNKNOWN(3)`；一旦服务停止或日志超阈值，整机立刻升级为 `ALERT(2)`）：

```json
{
  "timestamp": "2026-12-23 10:30:01",
  "hostname": "os-node-01",
  "overall_status": "ALERT",
  "exit_code": 2,
  "checks": [
    {"name": "cpu", "status": "OK", "cpu_percent": 6.2, "load1": 0.28, "cores": 4, "threshold": 85.0},
    {"name": "service:demo-ops.service", "service": "demo-ops.service", "status": "ALERT", "state": "inactive"},
    {"name": "accelerator", "vendor": "none", "status": "UNKNOWN", "detail": "当前节点未检测到算力卡管理工具（无卡环境）"}
  ]
}
```

### 12.4.2、独立受控处置脚本（`/opt/ops/remediate_node.py`）

下面的处置脚本严格落实采处分离：只读取指定的落盘 JSON 文件，仅处理白名单内状态为 **`ALERT`** 的服务或测试日志，最多执行单次受控动作，最后强制调用 `inspect_node.py` 复采验证并写入异常处置记录：

```python
#!/opt/ops/venv/bin/python
"""独立受控处置脚本：只认落盘 JSON 中的 ALERT，单次重启或按大小截断日志，并强制复采验证。"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ALLOWED_SERVICES = {"demo-ops.service"}
ALLOWED_LOG_PREFIX = "/var/log/opsadmin/"


def restart_service_once(service_name: str) -> dict:
    if service_name not in ALLOWED_SERVICES:
        return {"action": "skip", "reason": f"服务 {service_name} 不在自动重启白名单内"}
    try:
        res = subprocess.run(
            ["sudo", "systemctl", "restart", service_name],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return {
            "action": "restart_once",
            "target": service_name,
            "returncode": res.returncode,
            "stderr": res.stderr.strip(),
        }
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"action": "restart_once", "target": service_name, "error": str(exc)}


def truncate_log_once(log_path: str) -> dict:
    resolved = str(Path(log_path).resolve())
    if not resolved.startswith(ALLOWED_LOG_PREFIX) or not resolved.endswith(".log"):
        return {"action": "skip", "reason": f"路径 {resolved} 不在安全清理白名单内"}
    try:
        with open(resolved, "r+", encoding="utf-8") as f:
            f.truncate(0)
        return {"action": "truncate_zero", "target": resolved, "returncode": 0}
    except OSError as exc:
        return {"action": "truncate_zero", "target": resolved, "error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(description="独立受控故障处置脚本")
    parser.add_argument("--report", default="/var/log/opsadmin/latest-inspect.json", help="落盘巡检 JSON 路径")
    parser.add_argument("--out-dir", default="/var/log/opsadmin", help="处置记录输出目录")
    args = parser.parse_args()

    report_path = Path(args.report)
    if not report_path.is_file():
        print(f"错误: 找不到落盘巡检文件 {report_path}", file=sys.stderr)
        return 2

    with report_path.open("r", encoding="utf-8") as f:
        before_data = json.load(f)

    actions = []
    for item in before_data.get("checks", []):
        # 铁则：只认 ALERT，绝不对 OK / UNKNOWN / COLLECT_FAIL 动手
        if item.get("status") != "ALERT":
            continue
        name = item.get("name", "")
        if name.startswith("service:"):
            actions.append(restart_service_once(item["service"]))
        elif name.startswith("logfile:"):
            actions.append(truncate_log_once(item["path"]))

    if not actions:
        print(f"[INFO] 报告 {report_path.name} 中无可自动处置的 ALERT 项，跳过处置。")
        return 0

    # 等待 2 秒后强制调用巡检脚本复采验证
    time.sleep(2)
    subprocess.run(
        ["/opt/ops/venv/bin/python", "/opt/ops/inspect_node.py", "--out-dir", args.out_dir],
        check=False,
    )
    latest_path = Path(args.out_dir) / "latest-inspect.json"
    with latest_path.open("r", encoding="utf-8") as f:
        after_data = json.load(f)

    after_map = {c["name"]: c["status"] for c in after_data.get("checks", [])}
    still_alert = [
        item["name"]
        for item in before_data.get("checks", [])
        if item.get("status") == "ALERT" and after_map.get(item["name"]) != "OK"
    ]

    ts_file = datetime.now().strftime("%Y%m%d-%H%M%S")
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_report": str(report_path),
        "actions": actions,
        "after_overall_status": after_data.get("overall_status"),
        "unresolved_alerts": still_alert,
        "need_manual": len(still_alert) > 0,
    }
    rec_path = Path(args.out_dir) / f"remediate-{ts_file}.json"
    with rec_path.open("w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)

    print(f"[REMEDIATE] 已执行 {len(actions)} 项单次处置 | 未恢复项={still_alert} | 记录={rec_path}")
    return 1 if still_alert else 0


if __name__ == "__main__":
    sys.exit(main())
```

## 12.5、综合实训：Python 开源工具自动化巡检

本实训在单台 Ubuntu Server 22.04 LTS 实验虚拟机上即可 100% 复现。通过四个步骤，完成环境初始化、只读四态巡检、受控故障处置与复采、以及定时巡检配置，最终留存四类交付物：**源码、样例数据（JSON）、异常处置记录和巡检报告**。

### 12.5.1、实验环境与模拟业务准备

首先确认 Python 3.11 环境（若系统默认版本为 3.10，可按下方提示安装 `python3.11-venv` 或使用本机 `python3` 建立虚拟环境），创建 `/opt/ops/venv` 并准备一个可控示例服务 `demo-ops.service` 及测试日志：

```bash
# 1. 创建目录并准备独立虚拟环境与 psutil（>=7.0,<8）
sudo mkdir -p /opt/ops /var/log/opsadmin
sudo chown -R opsadmin:opsadmin /opt/ops /var/log/opsadmin
python3.11 -m venv /opt/ops/venv || python3 -m venv /opt/ops/venv
/opt/ops/venv/bin/pip install --upgrade pip
/opt/ops/venv/bin/pip install "psutil>=7.0,<8"

# 2. 创建用于实训的轻量示例服务 demo-ops.service 与初始测试日志
sudo tee /etc/systemd/system/demo-ops.service >/dev/null <<'EOF'
[Unit]
Description=Demo Service for Python Ops Lab 12

[Service]
Type=simple
ExecStart=/bin/sleep infinity
Restart=on-failure
RestartSec=3s

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now demo-ops.service
echo "init log line" > /var/log/opsadmin/demo-app.log
```

### 12.5.2、分步实训操作

**环节 1：语法校验与 `psutil` 快速采集验证**

将 12.4 节的两份源码分别保存到 `/opt/ops/inspect_node.py` 和 `/opt/ops/remediate_node.py`，先做语法编译检查和 `psutil` 单行采集验证：

```bash
chmod 750 /opt/ops/inspect_node.py /opt/ops/remediate_node.py

# 1. 使用 py_compile 做静态语法检查（无输出且退出码为 0 即通过）
/opt/ops/venv/bin/python -m py_compile /opt/ops/inspect_node.py /opt/ops/remediate_node.py

# 2. 单行验证 psutil 版本与实时采样
/opt/ops/venv/bin/python -c 'import psutil; print(psutil.__version__, psutil.cpu_percent(interval=1), psutil.virtual_memory().percent)'
```

**环节 2：执行首次只读巡检，验证四态输出与 JSON 回读**

先运行一次正常态巡检，观察四态退出码，并验证落盘 JSON 可被程序准确回读；再故意传入一个不存在的挂载点验证 `COLLECT_FAIL(4)`：

```bash
# 1. 正常运行只读巡检（无卡实验机中算力卡返回 UNKNOWN，整机退出码应为 3）
/opt/ops/venv/bin/python /opt/ops/inspect_node.py
echo "首次巡检退出码: $?"

# 2. 检查落盘 JSON 并用 Python 简短命令回读
cat /var/log/opsadmin/latest-inspect.json
/opt/ops/venv/bin/python -c 'import json; d=json.load(open("/var/log/opsadmin/latest-inspect.json")); print(d["hostname"], d["overall_status"], len(d["checks"]))'

# 3. 故意传入不存在的挂载点，验证 COLLECT_FAIL(4) 优先级最高
/opt/ops/venv/bin/python /opt/ops/inspect_node.py --disk /not-exist-mnt
echo "采集失败退出码: $?"
```

预期结果：首次巡检在无卡虚拟机上输出 `overall=UNKNOWN (exit=3)`；传入不存在挂载点时输出 `overall=COLLECT_FAIL (exit=4)`，且若此时尝试运行 `remediate_node.py`，脚本会明确提示无可处置的 `ALERT` 并安全跳过。

**环节 3：注入两类故障触发 `ALERT(2)`，验证单次处置与强制复采**

先停掉 `demo-ops.service` 并往 `/var/log/opsadmin/demo-app.log` 写入 60 MB 测试数据（超过 50 MB 阈值），运行采集脚本落盘 `ALERT(2)`，随后运行独立处置脚本完成重启、截断与自动复采验证：

```bash
# 1. 注入故障：停止示例服务 + 写入 60 MB 测试日志
sudo systemctl stop demo-ops.service
dd if=/dev/zero of=/var/log/opsadmin/demo-app.log bs=1M count=60 status=none
ls -lh /var/log/opsadmin/demo-app.log

# 2. 运行只读巡检，确认整机升级为 ALERT(2) 并写入 latest-inspect.json
/opt/ops/venv/bin/python /opt/ops/inspect_node.py
echo "注入故障后巡检退出码: $?"

# 3. 运行独立受控处置脚本（单次重启服务 + 原地截断日志 + 自动复采）
/opt/ops/venv/bin/python /opt/ops/remediate_node.py
echo "处置脚本退出码: $?"

# 4. 核对处置记录 JSON、服务状态与日志文件大小（应已归零）
cat "$(ls -t /var/log/opsadmin/remediate-*.json | head -n 1)"
systemctl is-active demo-ops.service
ls -lh /var/log/opsadmin/demo-app.log
```

预期结果：步骤 2 返回退出码 `2`（`ALERT`）；步骤 3 执行完单次重启和日志归零后自动复采，`demo-ops.service` 恢复 `active`，`demo-app.log` 变为 `0` 字节，异常处置记录中 `unresolved_alerts` 为空且 `need_manual` 为 `false`。

**环节 4：配置 `/etc/cron.d/` 定时巡检与验证**

把只读巡检脚本挂进系统定时任务（演练验证阶段先设每分钟 `* * * * *`，核验通过后再改回每 10 分钟 `*/10 * * * *`）：

```bash
sudo tee /etc/cron.d/ops-inspect >/dev/null <<'EOF'
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

* * * * * opsadmin /opt/ops/venv/bin/python /opt/ops/inspect_node.py >> /var/log/opsadmin/cron-inspect.log 2>&1
EOF
sudo chown root:root /etc/cron.d/ops-inspect
sudo chmod 644 /etc/cron.d/ops-inspect

# 等待 70 秒后核对定时巡检日志与新生成的 JSON 报告
sleep 70
tail -n 15 /var/log/opsadmin/cron-inspect.log
ls -lt /var/log/opsadmin/inspect-*.json | head -n 5
```

### 12.5.3、常见报错排查与环境清理

实训中如遇到报错，可对照表12-3 排查。

表12-3、Python 自动化巡检实训常见报错与处理方法

| 报错现象 | 直接原因 | 处理方法 |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'psutil'` | 调用了系统默认的 `/usr/bin/python3` 而非虚拟环境 `/opt/ops/venv/bin/python` | 在终端和 `/etc/cron.d/ops-inspect` 中显式写全 `/opt/ops/venv/bin/python` |
| `psutil.cpu_percent()` 始终返回 `0.0` | 未传入采样间隔 `interval`，首次非阻塞调用无时间差基准 | 改为 `psutil.cpu_percent(interval=1)` |
| `PermissionError` 无法写入 `/var/log/opsadmin/` | 目录属主仍为 `root`，而定时任务以 `opsadmin` 身份运行 | 执行 `sudo chown -R opsadmin:opsadmin /var/log/opsadmin` |
| `remediate_node.py` 重启服务报 `sudo` 需密码 | 非交互环境下 `opsadmin` 未配置定向免密重启权限 | 在实验机用 `visudo` 仅授权 `opsadmin` 免密执行 `systemctl restart demo-ops.service` |
| 定时任务过了两分钟仍无新 JSON 生成 | `/etc/cron.d/` 文件名含点号、权限非 `644` 或末尾缺换行 | 核对文件名为 `/etc/cron.d/ops-inspect`、权限 `644`、`root:root` 并检查 `/var/log/syslog` |

归档交付物（源码、样例 JSON、异常处置记录与巡检报告）后，按以下步骤清理演练残留：

```bash
sudo rm -f /etc/cron.d/ops-inspect
sudo systemctl disable --now demo-ops.service
sudo rm -f /etc/systemd/system/demo-ops.service
sudo systemctl daemon-reload
rm -f /var/log/opsadmin/demo-app.log
```

<!-- pagebreak -->

## 12.6、本讲回顾与课后习题

回顾全讲内容，Python 借助虚拟环境、字典/JSON 原生表达、异常处理与标准库调用，非常适合承担结构化运维巡检任务（12.1 节）。在数据采集阶段，使用 `psutil` 准确读取处理器（须传 `interval=1`）、可用内存（`available`）、磁盘容量与进程，再结合 `subprocess.run` 探测服务和算力卡状态，统一按 `OK(0)`、`ALERT(2)`、`UNKNOWN(3)`、`COLLECT_FAIL(4)` 四态与 `4 > 2 > 3 > 0` 严重度汇总输出结构化 JSON（12.2 节）。在故障处置与定时运行阶段，严格坚持“采处分离”原则：采集脚本保持只读、原始数据可回读，独立的处置脚本只认落盘 JSON 中的 `ALERT`，执行单次受控重启或原地截断日志并强制复采验证，最后通过 `/etc/cron.d/` 调用虚拟环境解释器实现例行自动巡检（12.3～12.5 节）。表12-4 汇总了本讲各项学习目标对应的工程判断。

表12-4、本讲学习目标与对应工程判断

| 学习目标 | 应能做出的工程判断 |
| --- | --- |
| 掌握 Python 运维语法 | 独立创建 `venv` 隔离依赖；用 `dict.get()` 防 `KeyError`；用 `try/except` 防单点报错崩溃；用 `json` 读写结构化数据、`subprocess.run` 列表传参并设超时 |
| 准确采集运维数据 | `psutil.cpu_percent(interval=1)` 避开首次 `0.0%`；内存看 `available`；无算力卡节点如实返回 `UNKNOWN` 而非 `ALERT` |
| 运用四态与严重度汇总 | 记准 `OK(0)`、`ALERT(2)`、`UNKNOWN(3)`、`COLLECT_FAIL(4)` 退出码及 `4 > 2 > 3 > 0` 汇总优先级 |
| 实施采处分离与定时巡检 | 采集只读留 JSON，处置独立只认 `ALERT`、单次动作并强制复采；`cron` 必须写 `/opt/ops/venv/bin/python` 绝对路径 |

### 12.6.1、课后习题

**一、单项选择题（共 3 题）**

**1.** 运维人员编写 Python 巡检脚本时，使用 `psutil` 采集服务器处理器与内存状态。下列写法与判读最规范的是（ ）。

A. 直接把 `psutil` 用 `sudo pip install` 装到系统全局 Python 中，脚本里调用 `psutil.cpu_percent()` 不传参数即可获取精准实时占用

B. 在独立虚拟环境 `/opt/ops/venv` 中安装 `psutil`，调用 `psutil.cpu_percent(interval=1)` 采集处理器利用率，并用 `psutil.virtual_memory().available` 评估可用内存余量

C. 判断内存是否充足时只看 `psutil.virtual_memory().free`，只要 `free` 小于 512 MB 就立刻自动重启服务器

D. 调用外部命令 `systemctl` 时直接拼字符串并设置 `shell=True`，不设置超时时间以免误中断

**2.** 某台节点的 Python 巡检脚本共检查了 5 项指标：CPU 为 `OK(0)`、内存为 `OK(0)`、服务 A 为 `ALERT(2)`、算力卡因本机未插卡为 `UNKNOWN(3)`、磁盘 `/data` 因权限不足抛出 `PermissionError` 记为 `COLLECT_FAIL(4)`。按照本讲四态严重度排序规则，该次巡检整机汇总状态与退出码应为（ ）。

A. `OK`，退出码 `0`

B. `UNKNOWN`，退出码 `3`

C. `ALERT`，退出码 `2`

D. `COLLECT_FAIL`，退出码 `4`

**3.** 关于“采处分离”与自动故障处置脚本的设计原则，下列做法最规范的是（ ）。

A. 把采集逻辑与重启服务写进同一个定时脚本，只要查询服务返回非零（含命令超时）就立刻连续重启 5 次

B. 发现测试日志文件超过 50 MB 时，在 Python 中直接调用 `shutil.rmtree("/var/log/opsadmin")` 清空整个目录

C. 采集脚本只读并将四态结果落盘为 JSON；独立的处置脚本只针对落盘文件中明确为 `ALERT` 的白名单项执行单次重启或原地截断日志，随后强制复采验证并记录结果

D. 把 `/etc/cron.d/ops-inspect` 的执行命令写成 `python3 /opt/ops/inspect_node.py`，依赖系统默认环境自动寻找第三方库

**二、多项选择题（共 1 题，有 2～3 个正确答案）**

**4.** 在将 Python 巡检脚本落盘为 JSON 并用 `subprocess.run()` 调用外部命令时，以下属于推荐的工程实践的有（ ）。

A. 用 `with open(path, "w", encoding="utf-8") as f:` 配合 `json.dump(..., indent=2, ensure_ascii=False)` 保存可读且可回读的原始报告

B. 在 `subprocess.run()` 中传入命令参数列表（如 `["systemctl", "is-active", svc]`）并设置 `capture_output=True, text=True, timeout=5`

C. 使用 `try / except (subprocess.TimeoutExpired, OSError)` 捕获超时与系统错误，将对应项记为 `COLLECT_FAIL` 而不让整套巡检崩溃

D. 在循环里遇到单个服务状态未知（`UNKNOWN`）时，直接调用 `sys.exit(0)` 跳过其余全部指标

**三、判断题（共 1 题，判断对错并说明理由）**

**5.** （判断对错并说明理由）在一台未安装 GPU/DCU 算力卡的通用计算节点上运行 Python 巡检脚本时，因为探测不到 `nvidia-smi` 或 `hy-smi`，应当将算力卡检查项直接标为 `ALERT(2)` 以便引起运维重视；另外，在配置 `/etc/cron.d/` 定时任务时，只要前面已经把脚本放入 `/opt/ops/`，命令里直接写 `python3 /opt/ops/inspect_node.py` 就能自动加载 `/opt/ops/venv` 里安装的 `psutil`。

**答：**

____________________________

**四、情景简答题（共 3 题）**

**6.** 某台监控节点的巡检脚本中，需要检查指定路径 `/data/app/runtime.log` 的文件大小是否超过 100 MB。请用 Python 写出一个健壮的函数 `check_runtime_log(path, max_mb=100.0)`，要求：（1）如果文件不存在，返回状态 `UNKNOWN`；（2）如果因权限不足等抛出 `OSError`，捕获异常并返回 `COLLECT_FAIL` 及错误信息；（3）若正常读取到大小，按阈值返回 `OK` 或 `ALERT` 并附带 `size_mb` 字段。

**答：**

____________________________

____________________________

**7.** 某团队准备给一个核心推理服务增加自动恢复逻辑：只要巡检报告中该服务状态不为 `OK`，处置脚本就立刻执行 `systemctl restart` 并记为处置成功。请指出这个方案存在的两处严重设计缺陷，并说明按本讲“采处分离”原则应如何修改。

**答：**

____________________________

____________________________

**8.** 运维人员按要求把 `inspect_node.py` 配进了 `/etc/cron.d/ops-inspect.py`，内容为 `*/5 * * * * opsadmin python3 /opt/ops/inspect_node.py >> /var/log/opsadmin/cron.log 2>&1`，但等待半小时后日志既无更新也无新 JSON 生成。请结合本讲与定时任务规范，指出该配置中至少三处导致失效或报错的原因，并写出修正后的完整配置与权限设置命令。

**答：**

____________________________

____________________________

<!-- pagebreak -->

## 12.7、参考答案与解析

**一、单项选择题解析**

**1. 答案：B。** 独立虚拟环境可避免污染系统全局 Python，`psutil.cpu_percent(interval=1)` 避开首次调用返回 `0.0%` 的陷阱，内存余量应看 `available` 而非 `free`（B 正确，A、C 错）；`subprocess.run` 应使用参数列表加超时保护，避免 `shell=True` 注入与无超时卡死（D 错）。

**2. 答案：D。** 按四态严重度排序 `COLLECT_FAIL(4) > ALERT(2) > UNKNOWN(3) > OK(0)`，当采集过程本身出现 `PermissionError` 导致 `COLLECT_FAIL(4)` 时，整机最终状态取最高严重度 **`COLLECT_FAIL`**，退出码为 **`4`**（D 正确）。

**3. 答案：C。** 采处分离要求采集只读留 JSON，独立处置脚本只针对白名单中明确为 `ALERT` 的项执行单次重启或安全截断日志，并在处置后强制复采验证（C 正确）。A 项混淆超时与告警且盲目连启 5 次；B 项删除整个日志目录风险极高；D 项未写虚拟环境 Python 绝对路径会报找不到 `psutil`。

**二、多项选择题解析**

**4. 答案：A、B、C。** 用 `with open` 写可读 JSON（A 正确）、`subprocess.run` 列表传参加超时（B 正确）、捕获超时与系统错误记为 `COLLECT_FAIL`（C 正确）均为标准做法。D 项遇到单项 `UNKNOWN` 直接退出会漏检其余关键指标，且错误返回退出码 `0`。

**三、判断题解析**

**5. 答案：错误。** 第一，无算力卡通用节点缺少算力卡管理工具属于正常硬件差异而非故障，应当如实标为 `UNKNOWN(3)`，若误标为 `ALERT(2)` 会制造大量无效告警噪音甚至误触发自动处置。第二，`cron` 不会自动激活虚拟环境，必须显式写入 `/opt/ops/venv/bin/python /opt/ops/inspect_node.py`，否则系统默认 `python3` 无法导入安装在虚拟环境中的 `psutil`。

**四、情景简答题参考要点**

**6. 参考要点：**

```python
from pathlib import Path

def check_runtime_log(path: str, max_mb: float = 100.0) -> dict:
    p = Path(path)
    if not p.exists():
        return {"name": f"logfile:{path}", "status": "UNKNOWN", "detail": "文件不存在"}
    try:
        size_mb = round(p.stat().st_size / (1024 * 1024), 2)
        status = "ALERT" if size_mb >= max_mb else "OK"
        return {"name": f"logfile:{path}", "status": status, "size_mb": size_mb}
    except OSError as exc:
        return {"name": f"logfile:{path}", "status": "COLLECT_FAIL", "error": str(exc)}
```

**7. 参考要点：**

- **两处设计缺陷**：① 把“状态不为 `OK`”全等同于需要重启，会把 `UNKNOWN`（状态未知）和 `COLLECT_FAIL`（如命令超时或权限报错）也误判为服务宕机并强行重启，可能打断原本健康的在线服务；② 缺少“处置后强制复采验证”，仅凭 `restart` 返回成功就宣布恢复，无法发现因配置错误导致进程重启后秒退的隐性故障。
- **规范改进方式**：处置脚本必须严格**只认落盘 JSON 中的 `ALERT`**（遇 `UNKNOWN`/`COLLECT_FAIL` 仅告警不动作）；对白名单服务最多执行**单次重启**，等待数秒后强制重新调用 `inspect_node.py` 复采核验；若复采后仍为 `ALERT`，立刻在处置记录中标记需人工介入并升级告警。

**8. 参考要点：**

- **三处失效或报错原因**：① `/etc/cron.d/` 下文件名 `ops-inspect.py` 包含点号 `.`，Debian/Ubuntu 系 `cron` 会直接静默忽略该文件；② 任务命令写成 `python3` 而非虚拟环境绝对路径 `/opt/ops/venv/bin/python`，运行后找不到虚拟环境内的 `psutil` 模块而报错退出；③ 若未确认文件权限为 `644`、属主为 `root:root` 或 `/var/log/opsadmin` 目录未赋予 `opsadmin` 写权限，同样会导致任务拒绝执行或写日志失败。
- **修正配置与权限命令**：删除含点号文件，新建 `/etc/cron.d/ops-inspect`，写入：
  ```text
  SHELL=/bin/bash
  PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

  */5 * * * * opsadmin /opt/ops/venv/bin/python /opt/ops/inspect_node.py >> /var/log/opsadmin/cron.log 2>&1
  ```
  并执行 `sudo chown root:root /etc/cron.d/ops-inspect && sudo chmod 644 /etc/cron.d/ops-inspect`（文件末尾留空行）以及 `sudo chown -R opsadmin:opsadmin /var/log/opsadmin`。

<!-- pagebreak -->

## 12.8、核心术语与学习记录

### 12.8.1、核心术语表

表12-5、本讲术语

| 术语 | 本讲中的含义 |
| --- | --- |
| `venv`（虚拟环境） | Python 内置的依赖隔离目录（如 `/opt/ops/venv`），避免第三方库污染操作系统全局 Python |
| `dict` 与 `json` | Python 键值对字典与标准文本数据交换格式，用于将巡检事实结构化落盘并支持程序回读 |
| `try / except` | Python 异常处理语法，捕获文件缺失、权限不足或命令超时等报错，防止单点异常中断整套巡检 |
| `subprocess.run()` | Python 标准库调用外部命令的安全接口，推荐列表传参并配置 `capture_output=True` 与 `timeout` |
| `psutil` | 跨平台系统资源采集库，可读取 CPU、内存、磁盘与进程信息；采集 CPU 须显式传 `interval` |
| 巡检四态与严重度 | `OK(0)`、`ALERT(2)`、`UNKNOWN(3)`、`COLLECT_FAIL(4)` 四种明确状态，汇总优先级 `4 > 2 > 3 > 0` |
| 采处分离 | 只读采集与变更处置拆分为两份独立脚本，通过落盘 JSON 解耦，处置脚本只认明确 `ALERT` |
| 强制复采验证 | 单次受控处置（重启或截断日志）完成后，必须重新运行采集脚本核实目标项是否真正恢复 `OK` |

文中 IP、域名、路径与参数为教学示例，生产环境以本单位规划为准。

### 12.8.2、学习疑问记录

**写下一项希望在后续课程中进一步理解的问题**

____________________________

<!-- md-only -->

## 附：主要参考资料（仅 Markdown 保留，不印入 Word/PDF）

以下官方文档与经典入门教材用于本讲知识核对与教学编排（检索与整理于 2026 年 12 月 23 日）：

- Python 3.11 官方文档：`venv`、`json`、`pathlib`、`subprocess`、`argparse` 标准库参考手册。
- `psutil` 官方文档（https://psutil.readthedocs.io/）：`psutil.cpu_percent(interval=...)`、`psutil.virtual_memory()`、`psutil.disk_usage()` 与 `psutil.process_iter()` 口径核对。
- Al Sweigart，《Automate the Boring Stuff with Python》与 Noah Gift 等，《Python for DevOps》：采用「字典 → JSON → subprocess」零基础递进教学顺序。
- `assets/fig12-1-four-states.png`、`assets/fig12-2-collect-remediate.png`（均保留 `.svg` 源码）按本讲极简工科流程图规范绘制。

<!-- /md-only -->
