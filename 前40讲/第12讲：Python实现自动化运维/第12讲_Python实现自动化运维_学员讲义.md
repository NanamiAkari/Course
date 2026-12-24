---
title: 第12讲 Python 实现自动化运维
subtitle: Python 运维基础、psutil 数据采集、四态巡检与故障处置实战
audience: 算力运维工程师入门
duration: 45 分钟
chapter: 第三章 自动化运维
course: 算力运维工程师
body_font: 宋体
heading_font: 黑体
---

# 第12讲 Python 实现自动化运维

**本课程定位：** 面向自建智算中心运维。上一讲用 Shell 实现了多节点批量配置下发与回退，但在日常运维中，我们还会经常遇到另一类需求：同时采集处理器、内存、磁盘、服务和算力卡等多项指标，按不同阈值精确分类，把原始事实保存为结构化 JSON 方便其他程序回读，并在发生明确故障时执行受控恢复动作。这类任务如果全靠 Shell 拼接 `awk` 和文本切分，脚本很快就会变得脆弱难读。本讲从 Python 运维基础语法起步，逐步梳理基于 `psutil` 与标准库的四态巡检思路、采集与处置分离设计以及定时运行方法。

## 本讲学习目标

学完本讲后，你应能：

- 了解 Python 虚拟环境的作用，掌握变量、列表、字典、条件判断、循环、函数、异常处理、JSON 文件读写以及外部命令调用等运维常用基础语法。
- 使用 `psutil` 与标准库采集主机处理器、内存、磁盘、进程、系统服务及算力卡运行事实，避免采样间隔等常见采集错误。
- 掌握正常、异常、未知、采集失败四种巡检状态的划分依据、退出码约定与严重度汇总顺序，能够输出可回读的结构化巡检报告。
- 理解采集与处置分离的工程思路，能够设计独立的受控故障处置流程，仅针对已落盘的明确告警执行单次重启或安全清理，并在处置后强制复采验证。
- 在 Ubuntu Server 22.04 LTS 实验环境中完成 Python 巡检与处置演练，配置系统定时任务，交付源码、样例数据、异常记录与巡检报告。

## 12.1、Python 运维编程基础入门

Shell 非常适合串联现有的 Linux 命令完成批量部署，但在处理复杂条件判断、嵌套键值对数据结构、跨平台资源指标和精细错误捕获时，**Python** 的可读性与可维护性明显更高。这一节按由浅入深的顺序，通过简短示例依次介绍虚拟环境、常用数据结构、流程控制、异常处理、JSON 读写以及外部命令调用等运维基础语法。

### 12.1.1、虚拟环境搭建与第一个 Python 脚本

在生产服务器上编写 Python 运维脚本时，通常需要先创建独立的**虚拟环境（`venv`）**，避免直接向系统全局 Python 安装第三方库。这是因为 Ubuntu 系统的部分管理工具本身依赖系统自带的 Python，如果直接用 `sudo pip install` 升级或替换全局包，很容易影响系统组件的正常运行。把第三方库安装到独立虚拟环境（如示例目录 `/opt/ops/venv`）后，运维脚本依赖的第三方库就会与系统自带 Python 环境隔离开来。

在 Ubuntu Server 22.04 LTS 上创建虚拟环境时，系统默认预装 Python 3.10 且不自带 `venv` 所需的扩展包，直接执行创建命令往往会提示缺少 `-venv` 软件包。下面的示意命令展示了创建虚拟环境并安装 `psutil`（锁定 7.x 版本）的基本步骤（具体目录名称可按团队规范自行规划）：

```bash
# 1. 创建运维工作目录与独立虚拟环境（以 /opt/ops/venv 为示意）
#    Ubuntu 22.04 若需使用 Python 3.11，可先安装 python3.11 与 python3.11-venv；
#    使用系统默认版本时，先执行 sudo apt update && sudo apt install -y python3-venv
python3 -m venv /opt/ops/venv

# 2. 在虚拟环境中安装 psutil 采集库
/opt/ops/venv/bin/pip install --upgrade pip
/opt/ops/venv/bin/pip install "psutil>=7.0,<8"
```

接下来写一个 4 行示意脚本 `hello_ops.py` 验证环境：

```python
import socket
from datetime import datetime

host = socket.gethostname()
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
print(f"[{now}] 节点 {host} Python 运维环境就绪")
```

直接用虚拟环境中的 Python 解释器运行该脚本（无需先激活环境，在定时任务里也更可靠）：

```bash
/opt/ops/venv/bin/python hello_ops.py
```

终端输出示例：

```text
[2026-12-23 10:15:02] 节点 os-node-01 Python 运维环境就绪
```

上面代码里的 `f"......"` 称为 **f-string（格式化字符串）**，在字符串前加上字母 `f` 后，花括号 `{host}`、`{now}` 中的变量值会自动填入对应位置，比传统字符串拼接清晰得多。

### 12.1.2、变量、列表与字典

运维巡检要记录成组的数据，Python 中最常用的两种容器是**列表（`list`，用方括号 `[]` 表示）**和**字典（`dict`，用花括号 `{}` 表示键值对照）**。列表用来按顺序存放多个同类对象（例如多个挂载点路径或服务名），字典用来描述一个对象的多项属性（例如某台节点的名字、CPU 使用率和状态）。

读取字典键值时，如果直接写 `node["gpu"]` 而该键恰好不存在，程序会立刻抛出 `KeyError` 崩溃；因此运维脚本中更推荐用 `node.get("gpu", "未知")` 安全取值，键不存在时自动返回指定的默认值：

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

Python 不用大括号 `{}` 划分代码块，而是**严格依靠行首缩进（约定 4 个空格）**来表达层次关系，条件和循环语句末尾要加冒号。先看一个结合 `def` 函数、`if/elif/else` 分支和 `for` 循环做磁盘阈值判定的小例子：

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

与 Shell 函数只能返回 0～255 的整数状态码不同，Python 函数通过 `return` 可以直接返回字符串、数值、列表甚至整份嵌套字典，非常适合用来组装结构化巡检报告。实际工程代码里常能看到 `def judge_disk(use_pct: float) -> str:` 这类写法，其中的 `: float` 与 `-> str` 是**类型提示**，便于阅读者了解参数和返回值类型，不会影响运行。表12-1 汇总了运维脚本高频使用的基础语法。

表12-1、Python 运维脚本高频基础语法速查

| 语法类别 | 推荐写法示例 | 核心作用与常见注意点 |
| --- | --- | --- |
| **字符串格式化** | `f"使用率: {pct:.1f}%"` | `:.1f` 保留 1 位小数，直观整洁 |
| **列表与遍历** | `for mnt in ["/", "/data"]:` | 按顺序遍历多台节点、多个目录或服务清单 |
| **字典安全取值** | `data.get("status", "UNKNOWN")` | 键不存在时返回默认值，防止触发 `KeyError` 崩溃 |
| **条件与函数** | `def check(val): ... return {...}` | 冒号开头、统一 4 空格缩进；可返回任意结构化对象 |
| **异常捕获** | `try: ... except OSError as exc:` | 捕获文件不存在、权限不足等系统错误，避免整脚本中断 |
| **上下文读写** | `with open(path, "r", encoding="utf-8") as f:` | `with` 语句块结束时自动关闭文件句柄，防资源泄漏 |

### 12.1.4、异常处理（`try / except`）

巡检脚本跑在真实服务器上，随时可能遇到预期之外的状况：某个配置里写的挂载点还没挂载、读取文件时缺少权限，或者外部命令执行超时。如果不做异常处理，Python 遇到任意一处报错就会直接终止运行，连前面已经采好的健康数据都来不及保存。

使用 `try ... except` 可以把容易出错的采集动作包起来：正常时执行 `try` 块，一旦抛出指定异常（如 `OSError`、`FileNotFoundError`），立刻转入 `except` 块记录报错原因并把该项状态标为 `COLLECT_FAIL`，而不会波及其他指标的采集。编写时尽量捕获具体的异常类型（如 `OSError`、`psutil.Error`），避免用过于宽泛的 `except Exception` 掩盖脚本本身的拼写错误：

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

### 12.1.5、路径操作与 JSON 结构化读写

现代 Python 推荐使用标准库 `pathlib.Path` 处理文件路径，例如用 `p.exists()` 判断文件是否存在、用 `p.stat().st_size` 读取文件字节数、用 `p.parent.mkdir(parents=True, exist_ok=True)` 创建目录。

因为 Python 字典与 **JSON（JavaScript Object Notation）** 格式几乎一一对应，运维脚本通常直接把巡检结果字典用标准库 `json` 写入磁盘文件。保存成 JSON 后，无论是人工查阅，还是由独立的故障处置脚本回读解析，都不需要再用脆弱的文本切割去猜字段位置：

```python
import json
from pathlib import Path

report = {
    "hostname": "os-node-01",
    "overall_status": "ALERT",
    "checks": [{"name": "disk:/data", "status": "ALERT", "value": 91.5}],
}

out_file = Path("sample_report.json")
# 写入 JSON：indent=2 保持缩进易读，ensure_ascii=False 保留中文
with out_file.open("w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

# 回读 JSON 为 Python 字典
with out_file.open("r", encoding="utf-8") as f:
    loaded = json.load(f)

print("回读状态:", loaded["overall_status"], "| 告警项:", loaded["checks"][0]["name"])
```

### 12.1.6、调用外部命令与命令行参数解析

除了调用 Python 库，运维脚本经常还要查询 `systemctl` 服务状态或 `nvidia-smi`、`hy-smi`、`npu-smi` 等硬件命令。Python 标准库推荐使用 `subprocess.run()`，调用时注意以下要点：把命令和参数拆成**列表**传入（如 `["systemctl", "is-active", "ssh"]`），不开启 `shell=True`，防止参数中混入特殊符号引发命令注入；加上 `capture_output=True, text=True` 直接获取字符串形式的标准输出与标准错误；设置 `timeout=5` 防止外部命令卡死拖垮整个巡检任务：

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

此外，运维脚本需要从命令行接收可配置参数（如指定待检查的挂载点或告警阈值）时，常用标准库 `argparse` 解析选项并自动生成 `--help` 帮助；同时习惯把脚本入口写在 `if __name__ == "__main__":` 代码块中，确保只有直接运行脚本时才执行主流程：

```python
import argparse

def main():
    parser = argparse.ArgumentParser(description="参数解析示意")
    parser.add_argument("--disk", default="/", help="待检查的挂载点")
    parser.add_argument("--warn", type=float, default=85.0, help="告警阈值(%)")
    args = parser.parse_args()
    print(f"目标挂载点={args.disk}，告警阈值={args.warn}%")

if __name__ == "__main__":
    main()
```

## 12.2、使用 `psutil` 与标准库采集运维数据

熟悉了基础语法后，就可以用 Python 采集真实主机的运维事实。本节说明如何用 `psutil` 准确读取硬件与系统资源、如何用 `subprocess.run` 探测服务和算力卡状态，以及如何通过四态模型汇总整机健康结论。

### 12.2.1、用 `psutil` 采集处理器、内存、磁盘与进程

`psutil`（Process and System Utilities）是 Python 生态中最常用的跨平台系统信息采集库，底层直接读取 `/proc` 和系统调用，免去了解析不同发行版命令输出差异的麻烦。日常巡检高频使用的接口如下：

第一，**处理器利用率 `psutil.cpu_percent(interval=1)`**。如果省略 `interval` 或传入 `interval=None`，函数第一次调用因为没有前一次基准快照，**必然返回 `0.0`**，导致巡检脚本永远读到 CPU 为 0%。因此，巡检中应当显式传入 `interval=1`（阻塞采样 1 秒求均值），并可配合 `os.getloadavg()` 与 `psutil.cpu_count(logical=True)` 核对平均负载。

第二，**内存可用量 `psutil.virtual_memory()`**。与 `free -h` 的原则一致，判断内存余量不能看 `free`，而要看 `mem.available`（随时可供应用申请的字节数，包含可回收页缓存）以及按 `(total - available) / total` 换算出的 `mem.percent`。由于返回单位是字节，展示时除以 `1024 * 1024` 转为 MB 或除以 `1024 ** 3` 转为 GB。

第三，**磁盘容量 `psutil.disk_usage(path)`**。传入挂载点路径（如 `"/"` 或 `"/data"`）即可获得 `total`、`used`、`free` 与 `percent`。在 Linux 上，该接口的 `percent` 扣除了约 5% 的 `root` 保留块（与 `df` 命令口径一致），因此读数会比直接拿 `used / total` 算出的比例略高约 5%；如果传入目录不存在或挂载异常，该函数会抛出 `OSError`，必须用 `try/except` 捕获并归类为采集失败。

第四，**进程巡检 `psutil.process_iter()`**。可以按需提取 `pid`、`name`、`status` 字段统计系统进程数、排查僵尸进程或确认关键进程存活。遍历瞬间某个短命进程可能刚好退出，因此应配合捕获 `psutil.NoSuchProcess` 与 `psutil.AccessDenied`：

```python
import os
import psutil

cpu_pct = psutil.cpu_percent(interval=1)
load1 = os.getloadavg()[0]
cores = psutil.cpu_count(logical=True) or 1

mem = psutil.virtual_memory()
mem_avail_mb = round(mem.available / (1024 * 1024), 1)
disk = psutil.disk_usage("/")

# 遍历进程统计总数与僵尸进程数
total_procs, zombie_procs = 0, 0
for proc in psutil.process_iter(["pid", "name", "status"]):
    try:
        total_procs += 1
        if proc.info["status"] == psutil.STATUS_ZOMBIE:
            zombie_procs += 1
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        continue

print(f"CPU={cpu_pct}% (load1={load1:.2f}/{cores}核) | 可用内存={mem_avail_mb}MB | 根分区={disk.percent}% | 进程={total_procs}(僵尸={zombie_procs})")
```

### 12.2.2、服务状态与算力卡信息采集

查询 `systemd` 托管的后台服务时，如果只用 `systemctl is-active <服务名>`，遇到**尚未注册或拼错名字**的服务，其标准输出依然是 `inactive`，很容易把未安装服务误判为故障告警。更严谨的方法是调用 `systemctl show -p LoadState,ActiveState --value <服务名>` 同时读取加载态与运行态：当 `LoadState` 为 `not-found` 时，如实标记为 `UNKNOWN`；当 `LoadState` 为 `loaded` 且 `ActiveState` 为 `active` 时记为 `OK`，`ActiveState` 为 `inactive` 或 `failed` 时记为 `ALERT`；若命令超时或执行出错，则记为 `COLLECT_FAIL`。

对于智算中心节点上的**算力卡（GPU / DCU / NPU）**，巡检脚本可以先用标准库 `shutil.which()` 依次检查宿主机是否存在 `nvidia-smi`、`hy-smi`（海光 DCU）或 `npu-smi`（华为昇腾）。找到对应工具后，通过 `subprocess.run()` 采集卡健康状态、利用率和温度；而在普通通用节点或无卡实验虚拟机上，由于本机既无算力卡也无驱动工具，既不能记为 `OK`，也不应误报为 `ALERT`，而应当如实标记为 `UNKNOWN`。

### 12.2.3、巡检四态与退出码分流

在自动化巡检场景下，仅区分“正常”和“告警”是不够的——因为“确认业务服务停止”与“查服务状态的命令超时”或“无卡节点未装算力卡驱动”的含义截然不同。因此，规范的 Python 巡检采用**四态模型**，并为每种状态分配固定的退出码（如图12-1 与表12-2 所示）。

![图12-1、巡检单指标四态判定与整机严重度汇总流程](assets/fig12-1-four-states.png)

整台主机往往同时检查 CPU、内存、磁盘、服务和算力卡等多个单项，汇总成整机最终状态时，**按严重度 `4 > 2 > 3 > 0` 取最高级别**：

- `COLLECT_FAIL(4)` 优先级最高：一旦采集程序自身出现报错、无权限或命令超时，说明监控链路已经失效，采集数据不可信，必须最优先通知人工排查采集问题。
- `ALERT(2)` 高于 `UNKNOWN(3)`：普通无卡节点的算力卡一项为 `UNKNOWN(3)` 属于正常差异，但如果此时该节点同时出现磁盘写满或服务停止的 `ALERT(2)`，整机状态必须以明确故障 `ALERT(2)` 为准，避免真实告警被 `UNKNOWN` 掩盖。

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
- 指标 C（示例业务服务）：已注册加载，但运行态为 `inactive`，记为 `ALERT(2)`；
- 指标 D（算力卡状态）：本机未安装任何算力卡工具，记为 `UNKNOWN(3)`。

请回答：（1）指标 A 的采集代码存在什么隐蔽问题？应如何修正？（2）按四态严重度排序规则，本次整机最终汇总状态和退出码分别是什么？如果运维人员修复了 `/data` 路径问题后再次巡检（其余 3 项结果不变），整机最终状态和退出码又会变成什么？

**解：**
（1）指标 A 的问题在于调用 `psutil.cpu_percent()` 时未传入 `interval`（默认 `None`），首次调用缺少前后时间差基准，必定返回失真的 `0.0%`，即使此时 CPU 已经满载也会漏报。修正方法为显式传入采样间隔，例如 `psutil.cpu_percent(interval=1)`。
（2）按严重度 `COLLECT_FAIL(4) > ALERT(2) > UNKNOWN(3) > OK(0)` 汇总：首次巡检包含 `0`、`4`、`2`、`3` 四种单项状态，最高严重度为 `COLLECT_FAIL`，整机退出码为 `4`。待修复 `/data` 路径后（假设 `/data` 变为 `OK(0)`），剩余单项状态为 `OK(0)`、`ALERT(2)` 与 `UNKNOWN(3)`，由于明确告警 `ALERT(2)` 严重度高于 `UNKNOWN(3)`，此时整机最终状态变为 `ALERT`，退出码为 `2`。

## 12.3、采集与处置分离、受控恢复与定时巡检

巡检发现异常时，不要在采集脚本的阈值判断后面直接追加重启服务或删除文件的命令。生产环境的自动化故障处理，核心是把“看状态”和“改状态”彻底分开：采集脚本只负责读取数据并把结果写入文件；处置操作由独立程序完成，只对文件中明确标注为 `ALERT` 的项目执行一次受控恢复，并在操作结束后重新采集一次，确认故障是否真的消除。

### 12.3.1、采集与处置分离及原始数据可回读

**采集与处置分离**是指将只读信息采集与变更类故障处置拆分为彼此独立、权限分离的脚本，中间通过落盘的结构化 JSON 文件传递状态事实（如图12-2 所示）。

![图12-2、采集与处置分离流程及处置后复采验证](assets/fig12-2-collect-remediate.png)

将采集与处置拆开后，运维流程会更安全、也更容易排查问题。一方面，只读采集不会修改系统状态，即使按高频率定时运行，也不会因为指标短暂波动引发误重启；另一方面，每次采集都会把完整指标、运行参数、时间戳、各项状态和异常原因写入带时间戳的结构化 JSON 文件（同时通过先写临时文件再用 `os.replace()` 原子替换的方式更新最新快照，防止定时写入与读取并发时读到不完整内容），事后追溯重启原因有据可查。独立的处置脚本则只读取落盘后的 JSON 文件，并且只处理状态明确为 `ALERT` 的目标项，遇到 `OK`、`UNKNOWN` 或 `COLLECT_FAIL` 时仅做记录，不触发变更动作。

### 12.3.2、受控处置边界与强制复采验证

即使确认落盘 JSON 里出现了 `ALERT`，自动处置脚本也必须严格限制执行范围，防止把局部异常放大成大面积故障：

1. **单次受控重启，不无限重试**：针对白名单内已停止的服务（`ALERT`），处置脚本最多只执行一次非交互式重启（如 `sudo -n systemctl restart <服务名>`，加 `-n` 保证无免密权限时立刻报错退出而不卡死等待密码）。如果服务是因为配置文件写错才起不来，反复重启既救不活服务还会刷爆日志；单次重启后交给复采判断，未恢复则升级人工排查。
2. **按大小安全截断白名单日志，不删目录**：针对白名单内超过大小阈值的测试或应用日志，使用 `os.truncate(log_path, 0)` 原地归零，既能释放空间又保留原索引节点，严禁使用删除目录类的高危操作。需注意原地截断最适合以追加模式（`O_APPEND`）持续写入的日志；非追加模式写入的进程截断后可能出现稀疏空洞，这类服务更适合配合 `logrotate` 或服务重载清理。
3. **处置后按原参数强制复采验证**：执行完重启或清理后，不能仅凭命令返回 `0` 就认定故障已消除，而必须等待片刻后把落盘 JSON 中记录的原巡检参数透传给采集脚本再测一次，核对目标项是否真正从 `ALERT` 转为 `OK`，并把“处置前状态 → 执行动作 → 复采后状态 → 是否需要人工介入”写入独立的异常处置记录文件。

### 12.3.3、定时任务部署与虚拟环境调用要点

为了让只读巡检周期性运行，可按 `/etc/cron.d/` 系统定时任务规范配置（权限 `644`、属主 `root:root`、文件名不含点号）。配置 Python 定时任务时，必须填写虚拟环境中 Python 解释器的绝对路径（例如 `/opt/ops/venv/bin/python`），而不能只写 `python3`——因为系统默认 Python 中没有安装虚拟环境里的 `psutil`，直接调用会报 `ModuleNotFoundError`：

```text
# 定时巡检配置示意（如 /etc/cron.d/ops-inspect）
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

*/10 * * * * opsadmin /opt/ops/venv/bin/python /opt/ops/inspect_node.py >> /var/log/opsadmin/cron-inspect.log 2>&1
```

【例题】某团队在上线 Python 自动化巡检与恢复脚本时，遇到了两起典型事故：
（1）值班期间节点瞬间磁盘负载偏高，巡检脚本查询目标服务时 `systemctl` 命令 5 秒超时未返回；由于脚本没有区分 `COLLECT_FAIL` 与 `ALERT`，误把非零返回当成服务宕机，直接触发了强制重启，导致原本正在正常处理请求的业务进程被意外打断。
（2）另一台节点上运维人员改错了业务服务的配置参数，服务每次启动 1 秒后即退出；由于该团队把定时处置脚本设成每 5 分钟无条件重启一次且没有记录复采失败升级，整整一晚服务被无意义重启了上百次，直到次日业务方投诉才被发现。

请结合“四态模型”及采集与处置分离原则，分别说明两起事故的直接原因与规范改进方案。

**解：**
（1）第一起事故源于**混淆了采集失败与业务告警**。命令 5 秒超时只说明“当前未能采到服务真实状态”，应当在捕获 `subprocess.TimeoutExpired` 后记为 `COLLECT_FAIL(4)` 而非 `ALERT(2)`；同时处置脚本必须严格遵守“只认落盘 `ALERT`”原则，遇到 `COLLECT_FAIL` 只向上告警提示排查采集通道，绝不向状态不明的运行服务发起重启。
（2）第二起事故源于**缺少“单次受控动作 + 强制复采验证 + 失败升级人工”机制**。面对确定性的配置错误，无条件定时重启属于无效重复干预。改进方案为：处置脚本单次重启后等待数秒强制调用采集脚本复采；若复采后该项仍为 `ALERT`，立刻在异常处置记录中标记需人工介入并推送告警，同时记录冷却或锁标志防止下一周期继续无意义重启，直到人工修复配置并确认恢复。

## 12.4、巡检与处置脚本的核心流程设计

在编写具体代码之前，先通过 **Python 风格伪代码**理清只读巡检与独立处置两段程序的主干逻辑。伪代码省略了模块导入、命令行参数声明和固定目录路径等样板细节，突出控制流、异常隔离与数据流转，方便迁移到不同的服务器和目录规划中。

### 12.4.1、只读巡检脚本伪代码

```python
SEVERITY = {"OK": 0, "UNKNOWN": 1, "ALERT": 2, "COLLECT_FAIL": 3}
EXIT_CODE = {"OK": 0, "ALERT": 2, "UNKNOWN": 3, "COLLECT_FAIL": 4}

def check_service(name):
    cmd = ["systemctl", "show", "-p", "LoadState,ActiveState", "--value", name]
    try:
        load_state, active_state = run_cmd(cmd, timeout=5).splitlines()
        if load_state == "not-found":
            return {"type": "service", "target": name, "status": "UNKNOWN"}
        status = "OK" if active_state == "active" else "ALERT"
        return {"type": "service", "target": name, "status": status}
    except (TimeoutError, OSError) as err:
        return {"type": "service", "target": name,
                "status": "COLLECT_FAIL", "error": str(err)}

def inspect_node(params):
    checks = [
        check_cpu(params.cpu_warn),  # cpu_percent(interval=1)
        check_memory(params.mem_min_mb),  # virtual_memory().available
        check_disk(params.disk, params.disk_warn),  # disk_usage(path)
        check_service(params.service),  # LoadState + ActiveState
        check_logfile(params.logfile, params.log_max_mb),
        check_accelerator(),  # nvidia-smi / hy-smi / npu-smi
    ]

    # 按严重度 4 > 2 > 3 > 0 汇总整机状态
    overall = max(checks, key=lambda c: SEVERITY[c["status"]])["status"]
    report = {
        "timestamp": now_str(),
        "hostname": get_hostname(),
        "params": params,
        "overall_status": overall,
        "exit_code": EXIT_CODE[overall],
        "checks": checks,
    }

    save_json(archive_path(report["timestamp"]), report)  # 归档留痕
    atomic_replace_json(latest_snapshot_path, report)  # os.replace 原子更新
    exit(report["exit_code"])
```

上述流程落盘后的结构化 JSON 巡检样例示意如下（其中 `params` 记录了本次运行的阈值与目标，供后续处置脚本复采时原样沿用）：

```json
{
  "timestamp": "2026-12-23 10:30:01",
  "hostname": "os-node-01",
  "params": {
    "service": "demo-ops.service",
    "disk": "/",
    "logfile": "/var/log/opsadmin/demo-app.log",
    "log_max_mb": 50.0
  },
  "overall_status": "ALERT",
  "exit_code": 2,
  "checks": [
    {"type": "cpu", "target": "cpu", "status": "OK", "cpu_percent": 6.2, "load1": 0.28},
    {"type": "service", "target": "demo-ops.service", "status": "ALERT", "state": "inactive"},
    {"type": "accelerator", "target": "accelerator", "status": "UNKNOWN", "detail": "无算力卡管理工具"}
  ]
}
```

### 12.4.2、独立受控处置脚本伪代码

```python
ALLOWED_SERVICES = {"demo-ops.service"}

def remediate_node(report_path):
    report = load_json(report_path)
    actions = []

    for item in report["checks"]:
        if item["status"] != "ALERT":
            continue  # 仅处置明确 ALERT，跳过其余三态

        if item["type"] == "service" and item["target"] in ALLOWED_SERVICES:
            ok = restart_service(item["target"], timeout=15)  # sudo -n 重启
            actions.append({"target": item["target"],
                            "action": "restart", "ok": ok})

        elif item["type"] == "logfile" and is_allowed_log(item["target"]):
            os.truncate(item["target"], 0)  # 原地归零，保留索引节点
            actions.append({"target": item["target"],
                            "action": "truncate", "ok": True})

    if not actions:
        exit(0)

    # 等待后透传原参数强制复采，核对是否恢复 OK
    sleep(2)
    run_inspect(params=report["params"])
    recheck = load_json(latest_snapshot_path)

    unresolved = [
        act["target"] for act in actions
        if get_status(recheck, act["target"]) != "OK"
    ]
    save_json(remediate_log_path(), {
        "source_report": report_path,
        "actions": actions,
        "unresolved": unresolved,
        "need_manual": len(unresolved) > 0,
    })
    exit(1 if unresolved else 0)
```

## 12.5、综合实训：Python 开源工具自动化巡检

本实训在单台 Ubuntu Server 22.04 LTS 实验虚拟机上即可完成。你可以先按 12.1 节的方法搭好虚拟环境与模拟业务，再对照 12.4 节的伪代码骨架实现并运行自己的巡检与处置脚本，最终整理并提交**源码、样例 JSON 数据、异常处置记录和巡检报告**（以下目录和文件名均为实训示意，可按个人实验目录微调）。

### 12.5.1、实验环境与模拟业务准备

按 12.1.1 节建好虚拟环境并安装 `psutil` 后，在实验机上准备一个可控示例服务、一份初始测试日志，以及仅限该示例服务的最小权限免密 `sudo` 规则：

```bash
# 1. 准备脚本与日志示意目录
sudo mkdir -p /opt/ops /var/log/opsadmin
sudo chown -R opsadmin:opsadmin /opt/ops /var/log/opsadmin

# 2. 创建用于演练的轻量示例服务与初始测试日志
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

# 3. 配置最小权限免密 sudo（仅允许重启该示例服务）并校验语法
echo "opsadmin ALL=(root) NOPASSWD: /usr/bin/systemctl restart demo-ops.service" \
    | sudo tee /etc/sudoers.d/opsadmin-lab12 >/dev/null
sudo chmod 440 /etc/sudoers.d/opsadmin-lab12
sudo visudo -cf /etc/sudoers.d/opsadmin-lab12
```

### 12.5.2、分步实训任务与验收要点

**环节 1：编码实现与静态语法校验**

依据 12.4.1 与 12.4.2 的伪代码流程，结合 12.1～12.2 节的 `psutil`、`subprocess.run`、`json`、`os.replace` 与 `os.truncate` 核心接口，编写只读巡检脚本（如 `inspect_node.py`）和独立处置脚本（如 `remediate_node.py`），完成后先做静态语法编译校验：

```bash
# 静态检查 Python 语法（无报错且退出码为 0 即通过）
/opt/ops/venv/bin/python -m py_compile /opt/ops/inspect_node.py /opt/ops/remediate_node.py

# 单行验证虚拟环境中 psutil 版本与实时采样
/opt/ops/venv/bin/python -c 'import psutil; print(psutil.__version__, psutil.cpu_percent(interval=1), psutil.virtual_memory().percent)'
```

**环节 2：验证四态分流与 JSON 原始数据回读**

分别在正常无卡环境、传入不存在的服务名以及传入不存在的挂载点等场景下运行巡检脚本，确认退出码严格满足 `4 > 2 > 3 > 0`，并能用 Python 正常回读落盘 JSON：

```bash
# 1. 正常无卡环境巡检（算力卡为 UNKNOWN，整机退出码应为 3）
/opt/ops/venv/bin/python /opt/ops/inspect_node.py
echo "无卡正常态退出码: $?"

# 2. 传入未注册服务名，验证 LoadState=not-found 记为 UNKNOWN 而非误报 ALERT
/opt/ops/venv/bin/python /opt/ops/inspect_node.py --service not-exist.service
echo "未注册服务退出码: $?"

# 3. 传入不存在挂载点，验证 COLLECT_FAIL(4) 优先级最高且不会触发自动处置
/opt/ops/venv/bin/python /opt/ops/inspect_node.py --disk /not-exist-mnt
echo "采集失败退出码: $?"
/opt/ops/venv/bin/python /opt/ops/remediate_node.py

# 4. 用 Python 回读最新落盘 JSON 验证结构完整
/opt/ops/venv/bin/python -c 'import json; d=json.load(open("/var/log/opsadmin/latest-inspect.json")); print(d["hostname"], d["overall_status"], len(d["checks"]))'
```

**环节 3：注入故障触发 `ALERT(2)`，验证受控处置与强制复采**

手动停止示例服务并向测试日志写入 60 MB 数据（超过 50 MB 阈值），依次运行巡检与独立处置脚本，验证单次重启、日志归零以及复采恢复：

```bash
# 1. 注入故障：停止示例服务 + 写入 60 MB 测试日志
sudo systemctl stop demo-ops.service
dd if=/dev/zero of=/var/log/opsadmin/demo-app.log bs=1M count=60 status=none

# 2. 运行巡检，确认返回退出码 2（ALERT）
/opt/ops/venv/bin/python /opt/ops/inspect_node.py
echo "故障注入后退出码: $?"

# 3. 运行独立处置脚本（自动完成单次重启、截断日志与按原参数复采）
/opt/ops/venv/bin/python /opt/ops/remediate_node.py
echo "处置脚本退出码: $?"

# 4. 核对处置记录、服务运行态与日志文件大小（应已归零）
systemctl is-active demo-ops.service
ls -lh /var/log/opsadmin/demo-app.log
```

**环节 4：配置定时巡检与演练后清理**

按 12.3.3 节示意创建 `/etc/cron.d/` 定时任务（演练验证时可先设每分钟 `* * * * *`，等待约 70 秒核对定时日志与新生成的 JSON 报告，验证通过后再改回每 10 分钟或清理）。演练结束并归档交付物后，清理临时服务、定时任务与免密规则：

```bash
sudo rm -f /etc/cron.d/ops-inspect /etc/sudoers.d/opsadmin-lab12
sudo systemctl disable --now demo-ops.service
sudo rm -f /etc/systemd/system/demo-ops.service
sudo systemctl daemon-reload
rm -f /var/log/opsadmin/demo-app.log
```

### 12.5.3、常见报错排查

演练过程中如遇异常，可对照表12-3 排查。

表12-3、Python 自动化巡检实训常见报错与处理方法

| 报错现象 | 直接原因 | 处理方法 |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'psutil'` | 调用了系统默认 `python3` 而非虚拟环境中的解释器 | 在终端与定时任务中显式写全虚拟环境 Python 的绝对路径 |
| `psutil.cpu_percent()` 始终返回 `0.0` | 未传入采样间隔 `interval`，首次非阻塞调用无时间差基准 | 改为 `psutil.cpu_percent(interval=1)` |
| 未安装的服务被误报成 `ALERT` | 仅用 `systemctl is-active` 查询，未注册服务同样输出 `inactive` | 改用 `systemctl show -p LoadState,ActiveState --value` 先判 `not-found` |
| `sudo -n` 报需要密码并立刻退出 | 未给运维账号配置对应服务的定向免密 `sudo` 规则 | 按 12.5.1 仅授权重启指定示例服务，并用 `visudo -cf` 校验语法 |
| 定时任务无新日志或 JSON 生成 | `/etc/cron.d/` 文件名含点号、权限非 `644` 或目录无写权限 | 核对无点号文件名、权限 `644`/`root:root` 及日志目录属主 |

<!-- pagebreak -->

## 12.6、本讲回顾与课后习题

回顾全讲内容，Python 借助独立虚拟环境、字典与 JSON 的自然映射、精细异常处理以及外部命令安全调用，非常适合编写结构化运维巡检程序（12.1 节）。在数据采集阶段，使用 `psutil` 读取处理器（须传 `interval=1`）、可用内存（`available`）、磁盘容量与进程，配合 `systemctl show` 与算力卡工具探测区分加载态与运行态，并统一按 `OK(0)`、`ALERT(2)`、`UNKNOWN(3)`、`COLLECT_FAIL(4)` 四态与 `4 > 2 > 3 > 0` 严重度汇总落盘（12.2 节）。在故障处置与定时运行阶段，坚持采集与处置分离原则：采集保持只读并原子更新快照，独立处置脚本只针对落盘 JSON 中的白名单 `ALERT` 执行单次受控恢复，再按原参数强制复采验证，最后通过定时任务调用虚拟环境解释器完成例行巡检（12.3～12.5 节）。表12-4 汇总了本讲各项学习目标对应的工程判断。

表12-4、本讲学习目标与对应工程判断

| 学习目标 | 应能做出的工程判断 |
| --- | --- |
| 掌握 Python 运维语法 | 用 `venv` 隔离第三方依赖；用 `dict.get()` 防 `KeyError`；捕获具体异常防单点崩溃；用 `json` 读写结构化数据、`subprocess.run` 列表传参并设超时 |
| 准确采集运维数据 | `psutil.cpu_percent(interval=1)` 避开首次 `0.0%`；内存看 `available`；用 `systemctl show` 区分未注册服务（`UNKNOWN`）与已停止服务（`ALERT`）；无卡节点如实返回 `UNKNOWN` |
| 运用四态与严重度汇总 | 记准 `OK(0)`、`ALERT(2)`、`UNKNOWN(3)`、`COLLECT_FAIL(4)` 退出码及 `4 > 2 > 3 > 0` 汇总优先级 |
| 实施采集与处置分离及定时巡检 | 采集只读并原子落盘 JSON，处置独立只认 `ALERT`、单次动作并按原参数复采；定时任务必须写虚拟环境 Python 的绝对路径 |

### 12.6.1、课后习题

**一、单项选择题（共 3 题）**

**1.** 运维人员编写 Python 巡检脚本时，使用 `psutil` 采集服务器处理器与内存状态。下列写法与判读最规范的是（ ）。

A. 直接把 `psutil` 用 `sudo pip install` 装到系统全局 Python 中，脚本里调用 `psutil.cpu_percent()` 不传参数即可获取精准实时占用

B. 在独立虚拟环境中安装 `psutil`，调用 `psutil.cpu_percent(interval=1)` 采集处理器利用率，并用 `psutil.virtual_memory().available` 评估可用内存余量

C. 判断内存是否充足时只看 `psutil.virtual_memory().free`，只要 `free` 小于 512 MB 就立刻自动重启服务器

D. 调用外部命令 `systemctl` 时直接拼字符串并设置 `shell=True`，不设置超时时间以免误中断

**2.** 某台节点的 Python 巡检脚本共检查了 5 项指标：CPU 为 `OK(0)`、内存为 `OK(0)`、服务 A 为 `ALERT(2)`、算力卡因本机未插卡为 `UNKNOWN(3)`、磁盘 `/data` 因权限不足抛出 `PermissionError` 记为 `COLLECT_FAIL(4)`。按照本讲四态严重度排序规则，该次巡检整机汇总状态与退出码应为（ ）。

A. `OK`，退出码 `0`

B. `UNKNOWN`，退出码 `3`

C. `ALERT`，退出码 `2`

D. `COLLECT_FAIL`，退出码 `4`

**3.** 关于采集与处置分离以及自动故障处置的设计原则，下列做法最规范的是（ ）。

A. 把采集逻辑与重启服务写进同一个定时脚本，只要查询服务返回非零（含命令超时）就立刻连续重启 5 次

B. 发现测试日志文件超过阈值时，在 Python 中直接删除整个日志父目录以快速腾出空间

C. 采集脚本只读并将四态结果落盘为 JSON；独立处置脚本只针对落盘文件中明确为 `ALERT` 的白名单项执行单次重启或原地截断日志，随后按原参数强制复采验证

D. 在系统定时任务中直接写 `python3` 启动巡检脚本，依赖系统默认环境自动寻找虚拟环境里的第三方库

**二、多项选择题（共 1 题，有 2～3 个正确答案）**

**4.** 在编写 Python 巡检脚本并调用外部命令时，以下属于推荐做法的有（ ）。

A. 用 `with open(..., "w", encoding="utf-8")` 写可读 JSON，并通过临时文件加 `os.replace()` 原子更新最新快照

B. 在 `subprocess.run()` 中传入命令参数列表并设置 `capture_output=True, text=True, timeout=5`

C. 使用 `try / except (subprocess.TimeoutExpired, OSError)` 捕获超时与系统错误，将对应项记为 `COLLECT_FAIL` 而不让整套巡检崩溃

D. 在循环里遇到单个指标为 `UNKNOWN` 时，直接调用 `sys.exit(0)` 跳过其余全部指标

**三、判断题（共 1 题，判断对错并说明理由）**

**5.** （判断对错并说明理由）巡检一台尚未安装某服务的节点时，直接用 `systemctl is-active` 只要看到输出 `inactive`，就可以直接判定该服务宕机并记为 `ALERT(2)`；另外，在配置 `/etc/cron.d/` 定时任务时，只要前面已经建好了虚拟环境，任务命令里直接写 `python3` 就能自动加载虚拟环境里安装的 `psutil`。

**答：**

____________________________

**四、情景简答题（共 3 题）**

**6.** 某台监控节点的巡检脚本需要检查指定日志文件大小是否超过 100 MB。请写出该检查逻辑的伪代码或简短 Python 函数，要求：（1）如果文件不存在，返回状态 `UNKNOWN`；（2）如果因权限不足等抛出 `OSError`，捕获异常并返回 `COLLECT_FAIL` 及错误信息；（3）若正常读取到大小，按阈值返回 `OK` 或 `ALERT` 并记录当前大小。

**答：**

____________________________

____________________________

**7.** 某团队准备给一个核心推理服务增加自动恢复逻辑：只要巡检报告中该服务状态不为 `OK`，处置脚本就立刻执行重启并记为处置成功。请指出这个方案存在的设计缺陷，并说明按本讲采集与处置分离的思路应如何修改。

**答：**

____________________________

____________________________

**8.** 运维人员把巡检脚本配进了 `/etc/cron.d/ops-inspect.py`，命令写成 `*/5 * * * * opsadmin python3 /opt/ops/inspect_node.py >> /var/log/opsadmin/cron.log 2>&1`，但等待半小时后日志既无更新也无新 JSON 生成。请结合本讲与定时任务规范，指出该配置中可能导致失效或报错的常见原因，并写出修正后的配置与权限设置思路。

**答：**

____________________________

____________________________

<!-- pagebreak -->

## 12.7、参考答案与解析

**一、单项选择题解析**

**1. 答案：B。** 独立虚拟环境可避免污染系统全局 Python，`psutil.cpu_percent(interval=1)` 避开首次调用返回 `0.0%` 的陷阱，内存余量应看 `available` 而非 `free`（B 正确，A、C 错）；`subprocess.run` 应使用参数列表加超时保护，避免 `shell=True` 注入与无超时卡死（D 错）。

**2. 答案：D。** 按四态严重度排序 `COLLECT_FAIL(4) > ALERT(2) > UNKNOWN(3) > OK(0)`，当采集过程本身出现 `PermissionError` 导致 `COLLECT_FAIL(4)` 时，整机最终状态取最高严重度 `COLLECT_FAIL`，退出码为 `4`（D 正确）。

**3. 答案：C。** 采集与处置分离要求采集只读留 JSON，独立处置脚本只针对白名单中明确为 `ALERT` 的项执行单次重启或安全截断日志，并在处置后按原参数强制复采验证（C 正确）。A 项混淆超时与告警且盲目连启 5 次；B 项删除整个日志目录风险极高；D 项未写虚拟环境 Python 绝对路径会报找不到 `psutil`。

**二、多项选择题解析**

**4. 答案：A、B、C。** 写可读 JSON 并原子替换快照（A 正确）、`subprocess.run` 列表传参加超时（B 正确）、捕获超时与系统错误记为 `COLLECT_FAIL`（C 正确）均为标准做法。D 项遇到单项 `UNKNOWN` 直接退出会漏检其余关键指标，且错误返回退出码 `0`。

**三、判断题解析**

**5. 答案：错误。** 第一，对未注册/未安装的服务运行 `systemctl is-active` 同样会输出 `inactive`，直接记为 `ALERT(2)` 会产生误报；应通过 `systemctl show -p LoadState,ActiveState --value` 先判断 `LoadState` 是否为 `not-found`（是则记为 `UNKNOWN(3)`）。第二，`cron` 不会自动激活虚拟环境，必须显式写入虚拟环境中 Python 解释器的绝对路径，否则系统默认 `python3` 无法导入安装在虚拟环境中的 `psutil`。

**四、情景简答题参考要点**

**6. 参考要点：**

```python
from pathlib import Path

def check_runtime_log(path, max_mb=100.0):
    p = Path(path)
    if not p.exists():
        return {"status": "UNKNOWN", "detail": "文件不存在"}
    try:
        size_mb = round(p.stat().st_size / (1024 * 1024), 2)
        status = "ALERT" if size_mb >= max_mb else "OK"
        return {"status": status, "size_mb": size_mb}
    except OSError as exc:
        return {"status": "COLLECT_FAIL", "error": str(exc)}
```

**7. 参考要点：**

- **设计缺陷**：① 把“状态不为 `OK`”全等同于需要重启，会把 `UNKNOWN`（状态未知）和 `COLLECT_FAIL`（如命令超时或权限报错）也误判为服务宕机并强行重启，可能打断原本健康的在线服务；② 缺少“处置后强制复采验证”，仅凭 `restart` 返回成功就宣布恢复，无法发现因配置错误导致进程重启后秒退的隐性故障。
- **改进方式**：处置脚本必须严格**只认落盘 JSON 中的 `ALERT`**（遇 `UNKNOWN`/`COLLECT_FAIL` 仅告警不动作）；对白名单服务最多执行**单次非交互重启**，等待数秒后按原巡检参数重新调用采集脚本复采核验；若复采后仍为 `ALERT`，立刻在处置记录中标记需人工介入并升级告警。

**8. 参考要点：**

- **常见失效或报错原因**：① `/etc/cron.d/` 下文件名 `ops-inspect.py` 包含点号 `.`，Debian/Ubuntu 系 `cron` 会直接静默忽略该文件；② 任务命令写成 `python3` 而非虚拟环境解释器的绝对路径，运行后找不到虚拟环境内的 `psutil` 模块而报错退出；③ 若任务文件权限不是 `644`、属主不是 `root:root`，或日志目录未赋予执行账号写权限，同样会导致任务拒绝执行或写日志失败。
- **修正思路**：去掉文件名中的点号（如 `/etc/cron.d/ops-inspect`），将命令中的 `python3` 替换为虚拟环境绝对路径（如 `/opt/ops/venv/bin/python`），确保任务文件属主为 `root:root`、权限为 `644` 且末尾留空行，同时确认日志目录对执行账号可写。

<!-- pagebreak -->

## 12.8、核心术语与学习记录

### 12.8.1、核心术语表

表12-5、本讲术语

| 术语 | 本讲中的含义 |
| --- | --- |
| `venv`（虚拟环境） | Python 内置的依赖隔离目录，用于隔离运维脚本的第三方库与系统自带 Python |
| `dict` 与 `json` | Python 键值对字典与标准文本数据交换格式，用于将巡检事实结构化落盘并支持程序回读 |
| `try / except` | Python 异常处理语法，捕获文件缺失、权限不足或命令超时等报错，防止单点异常中断整套巡检 |
| `subprocess.run()` | Python 标准库调用外部命令的安全接口，推荐列表传参并配置 `capture_output=True` 与 `timeout` |
| `psutil` | 跨平台系统资源采集库，可读取 CPU、内存、磁盘与进程信息；采集 CPU 须显式传 `interval` |
| 巡检四态与严重度 | `OK(0)`、`ALERT(2)`、`UNKNOWN(3)`、`COLLECT_FAIL(4)` 四种明确状态，汇总优先级 `4 > 2 > 3 > 0` |
| 采集与处置分离 | 只读采集与变更处置拆分为两份独立脚本，通过落盘 JSON 解耦，处置脚本只认明确 `ALERT` |
| 强制复采验证 | 单次受控处置（重启或截断日志）完成后，必须按原参数重新运行采集脚本核实目标项是否恢复 `OK` |

文中 IP、域名、路径与参数为教学示例，生产环境以本单位规划为准。

### 12.8.2、学习疑问记录

**写下一项希望在后续课程中进一步理解的问题**

____________________________

<!-- md-only -->

## 附：主要参考资料（仅 Markdown 保留，不印入 Word/PDF）

以下官方文档与经典入门教材用于本讲知识核对与教学编排（检索与整理于 2026 年 12 月 24 日）：

- Python 3.11 官方文档：`venv`、`json`、`pathlib`、`subprocess`、`argparse`、`os.replace` 与 `os.truncate` 标准库参考手册。
- `psutil` 官方文档（https://psutil.readthedocs.io/）：`psutil.cpu_percent(interval=...)`、`psutil.virtual_memory()`、`psutil.disk_usage()` 与 `psutil.process_iter()` 口径核对。
- `systemd` 官方手册（`systemctl(1)`）与 Michael Kerrisk，《Linux/UNIX 系统编程手册》：服务 `LoadState` / `ActiveState` 区分、文件截断与原子替换口径核对。
- Al Sweigart，《Automate the Boring Stuff with Python》与 Noah Gift 等，《Python for DevOps》：采用「字典 → JSON → subprocess」零基础递进教学顺序。
- `assets/fig12-1-four-states.png`、`assets/fig12-2-collect-remediate.png`（均保留 `.svg` 源码）按本讲极简工科流程图规范绘制。

<!-- /md-only -->
