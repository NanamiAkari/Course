---
title: 第11讲 Shell 实现自动化部署
subtitle: Bash 核心语法、批量变更脚本架构、失败阈值中断与独立逆序回退
audience: 算力运维工程师入门
duration: 45 分钟
chapter: 第三章 自动化运维
course: 算力运维工程师
body_font: 宋体
heading_font: 黑体
---

# 第11讲 Shell 实现自动化部署

**本课程定位：** 面向自建智算中心运维。在前面的学习中，我们已经能在单台 Linux 服务器上通过命令行完成服务管理、存储扩容和基础巡检。但在真实机房里，运维人员面对的常常是数十台甚至上百台节点：如果每发布一次配置变更或安装一个监控组件，都要逐台登录服务器手工敲命令，不仅耗时，而且很容易因为漏掉某台机器或敲错一个参数引发线上事故。从本讲开始进入自动化运维，学习如何用 Shell 把多节点部署做成一套逐台执行、故障隔离、超阈值自动中止且支持独立回退的规范脚本。

## 本讲学习目标

学完本讲后，你应能：

- 理解自动化部署“可复制、可审计、可回退”三项核心价值，掌握 Bash 脚本的变量引用、命令行参数解析、条件判断、循环、函数返回值以及标准数据流重定向。
- 说明为什么批量变更脚本不能盲目开启遇错即停模式，学会用函数返回值隔离单节点故障并控制执行流程。
- 规范组织批量变更目录与权限，掌握 SSH 非交互批量连接三项核心参数，编写支持前置检查、软件包安装、配置下发和服务重启的批量部署脚本。
- 设计预演模式、幂等跳过、失败超阈值中断与五态结果汇总表，并编写独立回退脚本按变更记录逆序还原配置。
- 在 Ubuntu Server 22.04 LTS 实验环境中完成一次包含正常部署、故障注入、超阈值中断与逆序回退的完整演练，并交付脚本、日志、节点结果表与回滚记录。

## 11.1、Shell 编程基础入门

把手工操作写成 Shell 脚本，除了减少重复输入，更重要的是同时实现三项工程目标：**可复制**（同一份脚本发给不同同事，在不同批次的节点上执行出的结果完全一致）、**可审计**（哪一天、谁对哪些节点做了什么改动、哪些成功哪些失败，全部自动写入带时间戳的日志与结果表）以及**可回退**（变更前自动留好原配置备份，一旦新版本异常能按记录快速恢复原状）。

对于此前只敲过单条 Linux 命令的初学者，直接读上百行的批量部署脚本会很吃力。这一节按“写出第一份脚本 → 变量与引号 → 条件判断 → 循环与函数 → 参数传递 → 标准流与排错”六个台阶，先用短小、可直接敲进终端跑通的例子把 Bash 语法基础打牢，再进入后面的多节点自动化部署。

### 11.1.1、写出并运行第一个 Shell 脚本

Shell 脚本本质上是一个**按顺序存放 Linux 命令的纯文本文件**。平时你在终端里敲一行、回车执行一行；把这几行命令放进 `.sh` 文件交给 Bash，系统就会按从上到下的顺序自动逐行执行。下面先写一份最简单的 6 行脚本 `hello-ops.sh`：

```bash
#!/usr/bin/env bash
# 这是注释行：打印当前主机名和系统时间
echo "=== 主机基础信息 ==="
echo "当前主机: $(hostname)"
echo "当前时间: $(date '+%Y-%m-%d %H:%M:%S')"
```

这里有三个入门要点：第一，首行 `#!/usr/bin/env bash` 称为 **Shebang（解释器声明）**，告诉操作系统应当调用 `bash` 来运行这个文件；第二，除首行外，以 `#` 开头的内容都是给人看的注释，Bash 执行时会自动跳过；第三，`echo` 负责把文字打印到终端屏幕。

写好脚本后，常见有两种运行方式：

```bash
# 方式 1：直接交给 bash 解释器运行（不需要先改文件权限，适合临时调试）
bash hello-ops.sh

# 方式 2：赋予可执行权限后直接运行（生产脚本的标准用法，./ 表示当前目录）
chmod +x hello-ops.sh
./hello-ops.sh
```

执行后，终端会立刻输出类似下面的结果：

```text
=== 主机基础信息 ===
当前主机: os-node-01
当前时间: 2026-12-21 10:30:15
```

初学写脚本难免漏写引号或拼错关键字，推荐从第一份脚本起就养成用两个内置排错开关的习惯：**`bash -n hello-ops.sh`** 只做语法检查、不会真正执行命令，非常适合改完脚本先做静态体检；**`bash -x hello-ops.sh`** 会在运行时把每一行展开变量后的实际命令先打印出来再执行，哪里报错一眼就能定位。

### 11.1.2、变量、单双引号与命令替换

写脚本离不开**变量**——你可以把它理解成贴着名字的临时储物盒，用来保存主机名、路径或计数器。定义变量时有一条初学者最容易出错的语法规则：**等号 `=` 左右两边绝对不能留空格**。如果错写成 `NODE = os-node-01`，Bash 会误以为 `NODE` 是一条要执行的命令、`=` 是传给它的参数，从而直接报 `command not found`。

读取变量的值时要在前面加 `$`，并习惯套上花括号与双引号（如 `"${NODE}"`）。在 Bash 中，**单引号 `'...'` 与双引号 `"..."` 的行为完全不同**：单引号会把里面的所有字符原封不动当作普通文本，绝不展开变量；双引号则会把 `${变量名}` 替换成真实值，同时保护字符串里的空格不被拆散。此外，还可以用 **`$(命令)`（命令替换）** 把命令的输出存进变量，用 **`$(( 表达式 ))`** 做整数加减运算：

```bash
#!/usr/bin/env bash
NODE="os-node-01"
FAIL_CNT=0

# 对比单引号与双引号的差异
echo '单引号结果: ${NODE}'
echo "双引号结果: ${NODE}"

# 命令替换：把命令输出存入变量；整数算术：用 $(( ... )) 计数
NOW="$(date '+%Y-%m-%d')"
FAIL_CNT=$((FAIL_CNT + 1))
echo "日期=${NOW}，节点=${NODE}，失败计数=${FAIL_CNT}"
```

运行上述脚本会看到清晰的对比输出：

```text
单引号结果: ${NODE}
双引号结果: os-node-01
日期=2026-12-21，节点=os-node-01，失败计数=1
```

平时写脚本记住一条实用习惯：**除非刻意需要保留字面上的 `$` 符号，否则所有读取变量的地方统一写成双引号包裹的 `"${变量}"`**。这样哪怕目录名里带了空格（例如 `"/var/tmp/my backup"`），也不会被 Bash 错拆成两个路径。

### 11.1.3、条件判断与分支控制（`if`、`[[ ]]` 与 `case`）

脚本要能根据现场情况自动做决定，就需要**条件判断**。最基本的分支结构是 `if ... then ... elif ... else ... fi`（注意结尾的 `fi` 正好是 `if` 倒过来写）。先看一个检查配置文件是否存在并判断磁盘使用率的小例子：

```bash
#!/usr/bin/env bash
CONF_FILE="/etc/hosts"
DISK_PCT=88

if [[ ! -f "${CONF_FILE}" ]]; then
    echo "错误: 找不到配置文件 ${CONF_FILE}"
elif [[ "${DISK_PCT}" -ge 85 ]]; then
    echo "告警: 磁盘使用率达到 ${DISK_PCT}%，超过 85% 阈值"
else
    echo "正常: 配置存在且磁盘余量充足"
fi
```

运行后会输出 `告警: 磁盘使用率达到 88%，超过 85% 阈值`。在 Bash 中做条件判断，推荐使用双中括号 **`[[ ... ]]`** 替代老旧的单括号 `[ ... ]`（注意括号内侧与条件之间必须留空格）：`[[ ]]` 既不会因为变量为空而抛出语法错，还原生支持 `&&`（与）、`||`（或）和正则表达式匹配（`=~`）。例如，判断用户输入的失败阈值是不是纯正整数，只需一行：

```bash
if [[ ! "${MAX_FAIL}" =~ ^[[:digit:]]+$ ]] || [[ "${MAX_FAIL}" -lt 1 ]]; then
    echo "错误: 失败阈值必须为正整数（当前值: ${MAX_FAIL}）" >&2
    exit 2
fi
```

当需要对同一个变量匹配多种固定取值（比如根据状态码分别处理 `OK`、`SKIP`、`FAIL`）时，用 **`case ... esac`** 比一长串 `elif` 更清晰易读：

```bash
STATUS="SKIP"
case "${STATUS}" in
    OK)   echo "变更成功，记录回退清单" ;;
    SKIP) echo "配置已一致，跳过当前节点" ;;
    FAIL) echo "执行失败，累加失败计数" ;;
    *)    echo "未知状态: ${STATUS}" ;;
esac
```

表11-1 汇总了初学者写运维脚本最常用的条件测试运算符与语法写法，写脚本时可直接对照查阅。

表11-1、Bash 常用条件测试运算符与核心语法速查

| 类别 | 常用写法示例 | 含义与常见注意点 |
| --- | --- | --- |
| **文件与目录测试** | `[[ -f "${F}" ]]` / `[[ -d "${D}" ]]` / `[[ -r "${F}" ]]` | 判断是否为普通文件 / 目录 / 可读；前面加 `!` 表示取反 |
| **整数大小比较** | `-eq`（等于）、`-ne`（不等）、`-gt`（大于）、`-ge`（≥）、`-lt`（小于） | 整数比较用字母运算符，不要误用 `>`（在部分语境下会变成重定向） |
| **字符串比较** | `[[ "${A}" == "${B}" ]]`、`[[ -z "${A}" ]]`、`[[ -n "${A}" ]]` | `==`/`!=` 比相等与不等；`-z` 判断为空串，`-n` 判断非空 |
| **正则格式校验** | `[[ "${MAX_FAIL}" =~ ^[[:digit:]]+$ ]]` | 校验纯数字等格式；注意右侧正则表达式不要加双引号 |
| **逻辑组合** | `[[ -f "${F}" && "${CNT}" -ge 1 ]]` | `&&` 表示同时满足，`\|\|` 表示满足其一即可 |
| **变量与算术** | `"${NODE}"`、`CNT=$((CNT + 1))` | 赋值等号两边无空格；取值加双引号防拆词；整数运算用 `$(( ))` |

### 11.1.4、循环结构与函数封装（`for`、`while` 与 `return`）

面对多台服务器，逐台重复执行相同操作就要依靠**循环**。最常见的两类循环各有分工：

第一类是 **`for` 循环**，适合遍历已知的一组节点名或文件列表：

```bash
#!/usr/bin/env bash
for node in app-node-01 app-node-02 app-node-03; do
    echo "正在检查节点: ${node}"
done
```

第二类是 **`while` 循环逐行读取清单文件**。生产环境通常把目标主机名单单独存在 `node-list.txt` 里，推荐采用 `while IFS= read -r` 固定写法逐行读取（其中 `IFS=` 防止行首尾空白被吞，`-r` 防止反斜杠被转义，`|| [[ -n "${node}" ]]` 保证末行即使没有回车换行也不会被漏读）：

```bash
while IFS= read -r node || [[ -n "${node}" ]]; do
    # 跳过空行与以 # 开头的注释行
    [[ -z "${node}" || "${node}" == \#* ]] && continue
    echo "读取到目标节点: ${node}"
done < /opt/deploy/node-list.txt
```

随着脚本变长，把“检查单台主机”“写一条日志”这类可复用的逻辑拆成**函数**会让代码清晰得多。Bash 函数的括号里不需要声明参数名，函数内部直接用 `$1`、`$2` 读取调用时传入的第 1 个、第 2 个参数，并用 **`local`** 把变量限定在函数内部，防止误改外层的同名变量：

```bash
check_file() {
    local target="$1"
    if [[ -f "${target}" ]]; then
        echo "文件存在: ${target}"
        return 0
    else
        echo "文件缺失: ${target}"
        return 1
    fi
}

# 调用函数并根据其返回状态做判断
if check_file "/etc/hosts"; then
    echo "检查通过"
else
    echo "检查未通过"
fi
```

初学者最容易混淆的一点是函数里的 **`return` 与 `exit`**：**`return <状态码>`** 只结束当前函数并把 0～255 的状态码交回调用方，主脚本会继续往下跑下一台节点；而 **`exit <状态码>`** 会立刻终止整个脚本进程。因此，在批量循环调用的函数内部遇到单台节点报错时，必须使用 `return 1`，不能误用 `exit 1`。

### 11.1.5、命令行参数传递与 `getopts` 选项解析

学会了函数之后，再看如何从命令行给整个脚本传参数。最直接的方法是使用**位置参数**：脚本名本身是 `$0`，紧跟在后面的第 1 个、第 2 个参数分别是 `$1`、`$2`，传入参数的总个数是 `$#`，全部参数列表是 `$@`。例如：

```bash
#!/usr/bin/env bash
# 运行示例: ./show-args.sh app-node-01 8080
echo "脚本名称: $0"
echo "第 1 个参数(主机): ${1:-未提供}"
echo "第 2 个参数(端口): ${2:-80}"
echo "共传入 $# 个参数"
```

这里的 `${2:-80}` 表示“如果第 2 个参数没传，就默认取 `80`”，写起来既简洁又能避免漏传参数报错。不过，当脚本选项多起来（例如同时支持 `-n` 预演开关、`-t 2` 失败阈值、`-f 清单路径`）时，靠 `$1`、`$2` 死记顺序很容易传错。此时就可以用 Bash 内置的 **`getopts`** 按选项字母规范解析：

```bash
#!/usr/bin/env bash
DRY_RUN=0
MAX_FAIL=1
NODE_FILE="/opt/deploy/node-list.txt"

while getopts ":nt:f:h" opt; do
    case "${opt}" in
        n) DRY_RUN=1 ;;
        t) MAX_FAIL="${OPTARG}" ;;
        f) NODE_FILE="${OPTARG}" ;;
        h)
            echo "用法: $0 [-n 预演] [-t 失败阈值] [-f 节点清单]"
            exit 0
            ;;
        :)
            echo "错误: 选项 -${OPTARG} 缺少参数值" >&2
            exit 2
            ;;
        \?)
            echo "错误: 不支持的选项 -${OPTARG}" >&2
            exit 2
            ;;
    esac
done
```

拆开看选项字符串 `":nt:f:h"` 就很容易记住：字母后面带冒号（如 `t:`、`f:`）说明这个选项后面必须跟参数值（自动存入 `${OPTARG}`）；不带冒号（如 `n`、`h`）表示纯开关选项；最开头的冒号让脚本自己接管漏参（`:`）和非法选项（`\?`）的中文报错提示。

### 11.1.6、标准数据流、退出码与谨慎使用 `set -e`

每一个在 Linux 中运行的命令或脚本进程，默认都会打开三条标准数据流（如图11-1 (a) 所示）：**标准输入（`stdin`，文件描述符 0）**负责接收键盘或文件输入；**标准输出（`stdout`，文件描述符 1）**负责输出正常执行结果；**标准错误（`stderr`，文件描述符 2）**专门用来输出报错与告警信息。命令结束时，还会向父进程返回一个 0～255 的整数**退出码（`$?`）**，约定 `0` 表示执行成功，非 `0` 表示失败。

![图11-1、Linux 进程标准数据流、退出码与管道重定向机制](assets/fig11-1-stdstreams-pipeline.png)

在编写自动化部署脚本时，理解图11-1 (b) 所示的管道与重定向规则尤为重要：第一，把命令输出追加写入日志文件时，必须同时重定向标准错误（如 `>> "${LOG_FILE}" 2>&1`），否则报错信息会直接飘到终端屏幕而不会留进日志；第二，当多条命令用管道 `|` 串联时，默认 `$?` 只反映管道最右侧最后一条命令的退出码，因此建议在脚本开头加上 `set -o pipefail`，只要管道中任意一段失败，整条管道就会返回非零状态；第三，配合 `set -u`（引用未定义变量时立即报错），可以提前暴露拼错变量名的低级故障。

但是，**在批量变更脚本中切忌盲目开启 `set -e`（遇到任意命令返回非零即直接退出脚本）**。不少教程习惯在脚本头部随手写上 `set -euo pipefail`，这在单机简单脚本里很省事，但在面向多台节点的批量部署脚本里却会带来两个问题：第一，如果第 1 台节点因为临时网络抖动导致 SSH 返回非零，`set -e` 会让整个脚本立刻退出，既无法隔离故障继续验证其他节点，也来不及把结果汇总表和 `changed` 清单写完整；第二，`set -e` 在函数调用、`if` 条件和 `&&`/`||` 组合中的生效规则存在不少容易误判的例外。因此，批量部署脚本更规范的做法是开启 `set -uo pipefail`，**不开 `set -e`**，而是在单节点部署函数内部对每一步关键命令显式检查退出码并以 `return 1` 向上汇报，再由主循环统一统计失败次数、写入结果表并判断是否触发阈值中断。

【例题】某同学为 5 台应用节点编写了一段简单的配置批量检查脚本片段（如下），试跑时连续出现三个问题：遇到名称带空格的备份目录报错；当第 2 台主机短暂不可达时，整个脚本直接退出，第 3～5 台主机既没有检查也没有任何输出；第 1 台主机虽然在函数里失败，却因为用了 `exit 1` 导致无法生成汇总统计。请找出代码中的 4 处语法或逻辑隐患，并写出规范改写版本。

```bash
#!/usr/bin/env bash
set -e
BACKUP_DIR="/var/tmp/my backup"
MAX_FAIL=$1

if [ $MAX_FAIL -gt 3 ]; then
    echo "阈值过大"
fi

check_node() {
    ls $BACKUP_DIR >/dev/null 2>&1 || exit 1
    ssh "$1" "systemctl is-active nginx" || exit 1
}

for host in $(cat /opt/deploy/node-list.txt); do
    check_node $host
done
```

**解：** 这段脚本存在 4 处典型隐患：
1. **顶部盲目开启 `set -e` 且函数内误用 `exit 1`**：一旦某台节点 SSH 超时或服务异常，脚本立刻整体中断，无法做到单节点失败隔离，也无法记录后续节点状态和汇总报告。应改为 `set -uo pipefail`（不开 `set -e`），函数内部出错改为 `return 1`。
2. **变量未加双引号导致空格路径拆词与空变量语法报错**：`ls $BACKUP_DIR` 会被拆成 `ls /var/tmp/my` 和 `backup` 两个路径而报错；如果未传 `$1`，`[ $MAX_FAIL -gt 3 ]` 会因为左边为空直接抛出语法错误。应统一使用 `"${BACKUP_DIR}"`、`"${MAX_FAIL}"`，并改用 `[[ ]]` 配合正则 `^[[:digit:]]+$` 做参数校验。
3. **用 `for host in $(cat ...)` 读文件且未给 SSH 加非交互参数**：`$(cat ...)` 遇到空行、注释或带空格行容易解析异常，且裸 `ssh` 遇到新主机指纹或密码提示会无限期卡死。应改为 `while IFS= read -r host` 逐行读取，并加上 `-n` 与非交互三参数。
4. **缺少循环级失败计数与结果记录**：调用函数后应通过 `if check_node "${host}"; then ... else ... fi` 显式承接返回值，分别记录 `OK` 或 `FAIL` 并累加失败计数。

规范改写后的核心结构如下：

```bash
#!/usr/bin/env bash
set -uo pipefail
BACKUP_DIR="/var/tmp/my backup"
MAX_FAIL="${1:-1}"

if [[ ! "${MAX_FAIL}" =~ ^[[:digit:]]+$ ]] || [[ "${MAX_FAIL}" -lt 1 ]]; then
    echo "错误: 失败阈值必须为正整数" >&2
    exit 2
fi

check_node() {
    local host="$1"
    [[ -d "${BACKUP_DIR}" ]] || return 1
    ssh -n -o BatchMode=yes -o ConnectTimeout=5 \
        -o StrictHostKeyChecking=accept-new "${host}" \
        "systemctl is-active --quiet nginx" || return 1
    return 0
}

FAIL_CNT=0
while IFS= read -r host || [[ -n "${host}" ]]; do
    [[ -z "${host}" || "${host}" == \#* ]] && continue
    if check_node "${host}"; then
        echo "${host},OK"
    else
        echo "${host},FAIL"
        FAIL_CNT=$((FAIL_CNT + 1))
    fi
done < /opt/deploy/node-list.txt
```

## 11.2、批量部署脚本架构与 SSH 非交互执行

掌握了基础语法之后，下一步要把零散命令组织成一套工程化的批量部署框架。生产环境里的批量变更不能随手把脚本丢在个人家目录里执行，而需要规范目录权限、固定远程连接参数，并清晰定义每台节点的执行结果状态。

### 11.2.1、批量变更四件套与目录权限规范

在运维发布机上，建议把批量部署工具统一存放在 **`/opt/deploy/`** 目录下，将目录属主设为 **`opsadmin:opsadmin`**、权限收敛为 **`750`**（仅属主可读写执行、同组只读执行、其他用户无任何权限），避免非授权账号篡改部署脚本或查看节点清单。目录内包含核心三类文件，连同落盘在 **`/var/log/deploy/`** 的执行结果文件，合称批量变更四件套：

1. **`/opt/deploy/node-list.txt`**：纯文本目标节点清单，每行写一台主机名或 IP，支持以 `#` 开头写注释行。
2. **`/opt/deploy/deploy.sh`**：批量部署主脚本，负责参数校验、前置检查、逐台变更、失败隔离、超阈值中断与汇总输出。
3. **`/opt/deploy/rollback.sh`**：独立回退脚本，专职读取变更记录并按逆序还原配置，不与正向部署逻辑揉在一起。
4. **`/var/log/deploy/` 审计结果目录**：每次执行自动按时间戳（如 `20261221-143000`）生成三类留痕文件——详细过程日志 `deploy-时间戳.log`、结构化全节点五态结果表 **`result-时间戳.csv`**，以及仅记录真正变更成功节点的 **`changed-时间戳.txt`**。

### 11.2.2、SSH 非交互批量连接三参数与循环防吞输入

批量脚本在后台或循环中依次通过 SSH 登录多台目标机时，最怕遇到三种“卡死”情况：某台机器没配好免密公钥，SSH 停在 `password:` 交互提示处死等；某台机器已经关机或防火墙丢包，SSH 默认等待数十秒甚至几分钟才超时；或者首次连接新上架机器时停在 `Are you sure you want to continue connecting (yes/no)?` 询问界面。

为了彻底消除人工交互卡死，同时不破坏最基本的防中间人篡改校验，批量脚本中的 SSH 调用必须固定携带**非交互三参数**：

- **`-o BatchMode=yes`**：明确声明处于批处理非交互模式，只要密钥认证失败就直接返回非零退出码，绝不弹出密码输入框卡住整批任务。
- **`-o ConnectTimeout=5`**：把 TCP 建连超时收紧到 5 秒，目标机宕机或网络不通时快速失败并把控制权交回主循环。
- **`-o StrictHostKeyChecking=accept-new`**：首次连接全新目标节点时自动接受并记录其主机公钥指纹，但如果某台曾连过的老节点指纹突然发生变化，依然会果断拒绝连接以防范欺骗攻击（相比完全关闭校验的 `no` 安全得多）。

此外，在 `while IFS= read -r NODE` 循环体内部调用 `ssh` 时，**务必加上 `-n` 参数**（或写 `</dev/null`）。如果不加 `-n`，`ssh` 命令默认会读取标准输入，把外层 `while` 循环准备读的 `node-list.txt` 剩余几行节点名全部“吞掉”，导致循环只执行完第 1 台主机就莫名其妙提前结束——这是初学者写批量 SSH 脚本最容易踩到的隐蔽故障之一。

### 11.2.3、逐台执行、失败隔离与五态结果汇总

面对多台节点，批量部署脚本的执行骨架如图11-2 所示：主循环每次只从 `node-list.txt` 取出一台节点，依次判断是否已触发阈值中断、是否开启预演模式、目标机是否已满足预期状态，最后才进入单节点部署函数。函数内部按顺序完成**前置检查（连通性、磁盘与权限）→ 目标机 `cp -p` 备份原配置 → 软件包安装或校验 → 配置下发 → 服务启动或重载与状态复核**；任何一步出错都立即 `return 1` 退出当前节点，绝不拖垮整个主循环。

![图11-2、批量部署脚本逐台控制流与五态分支](assets/fig11-2-batch-flow-five-states.png)

每台节点处理完成后，主循环都会把该节点的精确状态追加写入 `/var/log/deploy/result-时间戳.csv`。为了方便审计核对与事后排障，脚本严格使用表11-2 定义的**五态枚举**，不混用模糊字样。

表11-2、批量变更五态结果定义与后续处置规则

| 状态枚举 | 含义说明 | 是否写入 `changed-时间戳.txt` | 是否计入失败阈值 | 后续运维动作 |
| --- | --- | --- | --- | --- |
| **OK** | 本次实际完成了配置/软件包变更且服务验证正常 | **是** | 否 | 变更成功；若整批触发回退，按逆序优先还原 |
| **DRY** | 处于 `-n` 预演模式，仅核对连通性与计划动作，未改动目标机 | 否 | 否 | 核对无误后去掉 `-n` 发起正式发布 |
| **SKIP** | 目标节点配置与目标版本已经完全一致，幂等跳过 | 否 | 否 | 保持现状；回退时绝不误动这类原本已正常的节点 |
| **FAIL** | 连通性、装包、下发或服务重启任一环节失败 | 否 | **是**（`FAIL_CNT + 1`） | 隔离查看详细日志定位原因，不写入 `changed` |
| **未执行** | 前序节点累计失败达到阈值后触发中止，保护后续剩余节点 | 否 | 否 | 待排查修复前序故障或完成回退后，再重新评估发布 |

## 11.3、停止条件、变更留痕与独立逆序回退

批量自动化是一把双刃剑：脚本正确时，1 分钟能把变更推完 50 台主机；脚本或新配置有缺陷时，如果没有刹车机制，同样会在 1 分钟内把 50 台主机全部搞挂。因此，批量变更脚本必须配套**预演、幂等、失败阈值刹车与独立逆序回退**四道保护。

### 11.3.1、预演模式、幂等跳过与超阈值中断

正式发布前，应当先用 `-n` 参数执行一次**预演（Dry-Run）**。预演模式同样会读取 `node-list.txt`、检查目标清单格式与节点 SSH 连通性，并打印每台节点“将要安装什么包、备份和下发哪个配置文件”，但跳过所有写盘与重启操作，将可达节点在结果表中记为 `DRY`。确认清单范围、权限和连通性全部符合预期后，再去掉 `-n` 正式执行。

正式执行过程中，脚本需要具备基本的**幂等性（Idempotency）**——即同一份脚本重复运行多次，最终结果与运行一次完全相同，不会把配置重复追加多遍或无故反复重启正常服务。实现配置幂等最简单可靠的方法，是在下发前比对本地待发配置与目标机现行配置的 `sha256sum` 校验和：如果两者完全一致且目标服务已处于 `active` 状态，则直接返回约定码（如 `10`），由主循环将该节点标记为 `SKIP` 且不写入 `changed` 清单。

**失败阈值中断**用于在出现异常时及时停止批量发布。脚本通过 `-t <阈值>` 接收最大容忍失败数（例如小规模 4 节点演练可设 `-t 1` 或 `-t 2`）。每当有节点返回 `FAIL`，计数器 `FAIL_CNT` 加 1；只要 `FAIL_CNT` 达到 `MAX_FAIL`，主循环立刻把中止标记 `ABORTED` 置为 `1`。此后循环继续读完 `node-list.txt` 中剩余节点，但不再发起任何远程连接，而是统一将其在 `result-时间戳.csv` 中记录为 **`未执行`**。这样做有两个好处：一是及时控制故障影响范围，避免错误扩散到更多节点；二是结果表里依然完整保留了清单中每一台节点的最终状态，方便事后核对总台数。

### 11.3.2、目标机 `cp -p` 备份与独立逆序回退机制

当发布中途触发阈值中断，或者发布完成后业务侧复测发现新配置存在缺陷，就需要立刻把系统恢复到变更前的状态。工程上回退设计必须遵循三条准则（如图11-3 所示）：

第一，**变更前在目标机本地使用 `cp -p` 保留原文件备份**。每次改写目标配置文件前，先执行 `cp -p "${REMOTE_CONF}" "${REMOTE_CONF}.bak.${TS}"`。参数 `-p` 会完整保留原文件的属主、属组、权限位与修改时间——很多服务对配置文件权限十分敏感（例如只能由特定账号只读），如果用普通 `cp` 丢失了原有属主或权限位，即便内容还原了，服务重启时依然可能报权限错误。

第二，**回退脚本必须独立于部署脚本（`rollback.sh`）**。把回退拆成单独脚本，专门以 `/var/log/deploy/changed-时间戳.txt` 作为唯一输入，有两个明显优势：一是故障应急时操作简单明确，不会因为传错部署脚本参数而误触发正向重装；二是 `changed-时间戳.txt` 只记录了本次真正返回 `OK` 并改动过配置的节点，从而天然跳过 `SKIP`、`FAIL` 和 `未执行` 节点，避免在未改动的机器上误删配置制造二次故障。

第三，**按 `changed-时间戳.txt` 逆序还原**。使用 `tac` 命令（按行倒序输出文件）读取 `changed-时间戳.txt`，让最后变更成功的节点最先还原、最先变更的节点最后还原（例如正向部署 `01 → 02`，逆序回退 `02 → 01`）。每台节点用 `cp -p` 把 `.bak.${TS}` 覆盖还原回原配置文件路径，随后重启服务并检查 `systemctl is-active`，同时把回退结果独立写入 `/var/log/deploy/rollback-时间戳.csv` 留档。

![图11-3、正向批量部署与基于 changed 清单的独立逆序回退对照](assets/fig11-3-reverse-rollback.png)

【例题】某次对 6 台应用节点（按 `node-list.txt` 顺序为 `app-01` 至 `app-06`）执行批量配置发布，脚本设置失败阈值 `-t 2`，本次运行时间戳为 `20261221-150000`。执行过程如下：
- `app-01` 配置与新模板一致且服务已处于运行态；
- `app-02`、`app-03` 均完成 `cp -p` 备份、配置下发与服务重启，验证正常；
- `app-04` 因 SSH 连接 5 秒超时未能连上；
- `app-05` 配置下发后执行服务重启失败，返回非零退出码；
- `app-06` 随后进入主循环检查。

请回答：（1）写出 `result-20261221-150000.csv` 中 6 台节点各自对应的五态结果；（2）`changed-20261221-150000.txt` 中包含哪几台节点？（3）若运维负责人决定立刻执行独立回退脚本 `rollback.sh`，实际回退的节点顺序是什么？为什么 `app-01` 和 `app-04` 不应出现在回退列表中？

**解：**
（1）6 台节点在 `result-20261221-150000.csv` 中的五态结果依次为：
- `app-01`：**`SKIP`**（配置已一致且服务正常，幂等跳过）；
- `app-02`：**`OK`**（变更成功）；
- `app-03`：**`OK`**（变更成功）；
- `app-04`：**`FAIL`**（SSH 超时，累计 `FAIL_CNT = 1`，未达阈值 2，故障隔离继续执行下一台）；
- `app-05`：**`FAIL`**（服务重启失败，累计 `FAIL_CNT = 2`，触达阈值 `-t 2`，触发中断标记）；
- `app-06`：**`未执行`**（因前序已触发阈值中断，不再操作该节点以保护剩余主机）。

（2）`changed-20261221-150000.txt` 仅记录本次实际返回 `OK` 的节点，因此只包含两行，按正向顺序依次为：`app-02`、`app-03`。

（3）执行 `rollback.sh` 时按 `changed-20261221-150000.txt` 逆序还原，实际回退顺序为：**先回退 `app-03`，再回退 `app-02`**。`app-01` 是 `SKIP` 节点，本次根本未改动过配置也没有生成本次时间戳的备份文件，不应回退；`app-04` 连 SSH 都没接通，目标机未做任何变更，同样不在回退范围内（至于已部分写入后重启失败的 `app-05`，部署函数本身或现场排障应单独定位其具体报错，不与成功节点混同批量覆盖）。

## 11.4、完整批量部署与回退脚本精读

在动手搭建实训环境之前，先通读本讲使用的两份标准脚本模板：`/opt/deploy/deploy.sh` 与 `/opt/deploy/rollback.sh`。阅读时重点对照前面 11.1～11.3 节讲到的四个设计点：`getopts` 与正则参数校验、SSH 非交互三参数加 `-n`、函数 `return` 分流五态结果、以及 `cp -p` 备份与 `tac` 逆序回退。

### 11.4.1、批量部署主脚本（`/opt/deploy/deploy.sh`）

下面的脚本以“在各目标节点核对并安装轻量工具包 `jq`（或按需替换为 `prometheus-node-exporter`）、下发版本化配置文件 `/etc/ops-deploy/app.conf` 并重启示例服务 `demo-app.service`”为例。脚本同时兼容单机模拟模式（当 `node-list.txt` 的第 2 列提供了独立配置路径与服务名时自动按节点区分，未提供第 2 列时则使用统一的默认生产路径）：

```bash
#!/usr/bin/env bash
# 批量部署主脚本：/opt/deploy/deploy.sh
# 支持：前置检查、预演(-n)、失败阈值(-t)、幂等跳过、cp -p 备份与五态汇总

set -uo pipefail

DRY_RUN=0
MAX_FAIL=1
NODE_FILE="/opt/deploy/node-list.txt"
SRC_CONF="/opt/deploy/app.conf.new"
LOG_DIR="/var/log/deploy"
PKG_NAME="jq"

usage() {
    echo "用法: $0 [-n 预演模式] [-t 失败阈值(正整数)] [-f 节点清单] [-c 源配置文件]"
}

while getopts ":nt:f:c:h" opt; do
    case "${opt}" in
        n) DRY_RUN=1 ;;
        t) MAX_FAIL="${OPTARG}" ;;
        f) NODE_FILE="${OPTARG}" ;;
        c) SRC_CONF="${OPTARG}" ;;
        h) usage; exit 0 ;;
        :) echo "错误: 选项 -${OPTARG} 缺少参数值" >&2; exit 2 ;;
        \?) echo "错误: 不支持的选项 -${OPTARG}" >&2; exit 2 ;;
    esac
done

# 1. 参数与本地前置文件校验（使用 [[ ]] 与正则 ^[[:digit:]]+$）
if [[ ! "${MAX_FAIL}" =~ ^[[:digit:]]+$ ]] || [[ "${MAX_FAIL}" -lt 1 ]]; then
    echo "错误: 失败阈值必须为正整数（当前: ${MAX_FAIL}）" >&2
    exit 2
fi
if [[ ! -r "${NODE_FILE}" ]]; then
    echo "错误: 无法读取节点清单 ${NODE_FILE}" >&2
    exit 2
fi
if [[ ! -r "${SRC_CONF}" ]]; then
    echo "错误: 无法读取源配置文件 ${SRC_CONF}" >&2
    exit 2
fi

mkdir -p "${LOG_DIR}"
TS="$(date '+%Y%m%d-%H%M%S')"
LOG_FILE="${LOG_DIR}/deploy-${TS}.log"
RESULT_CSV="${LOG_DIR}/result-${TS}.csv"
CHANGED_FILE="${LOG_DIR}/changed-${TS}.txt"

echo "timestamp,node,status,detail" > "${RESULT_CSV}"
: > "${CHANGED_FILE}"

# SSH 非交互三参数 + -n 防止吞掉 while 循环输入
SSH_OPTS=(
    -n
    -o BatchMode=yes
    -o ConnectTimeout=5
    -o StrictHostKeyChecking=accept-new
)
SCP_OPTS=(
    -o BatchMode=yes
    -o ConnectTimeout=5
    -o StrictHostKeyChecking=accept-new
)

SRC_SHA="$(sha256sum "${SRC_CONF}" | awk '{print $1}')"

log_msg() {
    local msg="$1"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ${msg}" | tee -a "${LOG_FILE}"
}

record_csv() {
    local node="$1" status="$2" detail="$3"
    echo "$(date '+%Y-%m-%d %H:%M:%S'),${node},${status},${detail}" >> "${RESULT_CSV}"
}

# 单节点部署函数：约定返回码 0=OK, 10=SKIP, 20=DRY, 1=FAIL
deploy_one_node() {
    local node="$1"
    local remote_conf="$2"
    local svc_name="$3"

    # 前置检查：SSH 连通性与目标目录检查
    if ! ssh "${SSH_OPTS[@]}" "${node}" "true" >>"${LOG_FILE}" 2>&1; then
        DEPLOY_DETAIL="SSH连接或免密认证失败"
        return 1
    fi

    # 预演模式：仅校验连通性与计划动作，不修改目标机
    if [[ "${DRY_RUN}" -eq 1 ]]; then
        DEPLOY_DETAIL="预演通过(计划下发 ${remote_conf} 并重启 ${svc_name})"
        return 20
    fi

    # 幂等检查：比对远端配置哈希与服务运行态
    local remote_sha svc_state
    remote_sha="$(ssh "${SSH_OPTS[@]}" "${node}" \
        "[[ -f '${remote_conf}' ]] && sha256sum '${remote_conf}' | awk '{print \$1}' || echo NONE" 2>>"${LOG_FILE}")"
    svc_state="$(ssh "${SSH_OPTS[@]}" "${node}" \
        "systemctl is-active '${svc_name}' 2>/dev/null || echo inactive" 2>>"${LOG_FILE}")"

    if [[ "${remote_sha}" == "${SRC_SHA}" && "${svc_state}" == "active" ]]; then
        DEPLOY_DETAIL="配置哈希一致且服务运行正常"
        return 10
    fi

    # 步骤 1：核对并按需安装软件包
    if ! ssh "${SSH_OPTS[@]}" "${node}" \
        "dpkg -s '${PKG_NAME}' >/dev/null 2>&1 || (sudo apt-get update -qq && sudo apt-get install -y -qq '${PKG_NAME}')" \
        >>"${LOG_FILE}" 2>&1; then
        DEPLOY_DETAIL="软件包 ${PKG_NAME} 安装失败"
        return 1
    fi

    # 步骤 2：目标机 cp -p 保留权限时间戳备份原配置
    if ! ssh "${SSH_OPTS[@]}" "${node}" \
        "sudo mkdir -p \"\$(dirname '${remote_conf}')\" && if [[ -f '${remote_conf}' ]]; then sudo cp -p '${remote_conf}' '${remote_conf}.bak.${TS}'; fi" \
        >>"${LOG_FILE}" 2>&1; then
        DEPLOY_DETAIL="目标机备份原配置失败"
        return 1
    fi

    # 步骤 3：下发新配置并原子落位
    local tmp_remote="/tmp/app.conf.${TS}.tmp"
    if ! scp "${SCP_OPTS[@]}" "${SRC_CONF}" "${node}:${tmp_remote}" >>"${LOG_FILE}" 2>&1; then
        DEPLOY_DETAIL="SCP下发配置文件失败"
        return 1
    fi
    if ! ssh "${SSH_OPTS[@]}" "${node}" \
        "sudo mv '${tmp_remote}' '${remote_conf}' && sudo chmod 644 '${remote_conf}'" \
        >>"${LOG_FILE}" 2>&1; then
        DEPLOY_DETAIL="落盘配置文件失败"
        return 1
    fi

    # 步骤 4：重启服务并复核 active 状态
    if ! ssh "${SSH_OPTS[@]}" "${node}" \
        "sudo systemctl restart '${svc_name}' && systemctl is-active --quiet '${svc_name}'" \
        >>"${LOG_FILE}" 2>&1; then
        DEPLOY_DETAIL="服务 ${svc_name} 重启或健康检查失败"
        return 1
    fi

    DEPLOY_DETAIL="配置已更新并完成服务复核(备份:${remote_conf}.bak.${TS})"
    return 0
}

FAIL_CNT=0
OK_CNT=0
SKIP_CNT=0
DRY_CNT=0
UNRUN_CNT=0
ABORTED=0

log_msg "开始批量部署 | 时间戳=${TS} | DRY_RUN=${DRY_RUN} | MAX_FAIL=${MAX_FAIL} | 清单=${NODE_FILE}"

while IFS= read -r line || [[ -n "${line}" ]]; do
    # 跳过空行与注释行
    [[ -z "${line}" || "${line}" == \#* ]] && continue

    # 支持单列(主机名)或三列(主机名 目标配置路径 服务名)
    read -r NODE REMOTE_CONF SVC_NAME <<< "${line}"
    REMOTE_CONF="${REMOTE_CONF:-/etc/ops-deploy/app.conf}"
    SVC_NAME="${SVC_NAME:-demo-app.service}"

    if [[ "${ABORTED}" -eq 1 ]]; then
        record_csv "${NODE}" "未执行" "前序累计失败达到阈值(${MAX_FAIL})已中止"
        log_msg "[未执行] ${NODE} - 超阈值中止"
        UNRUN_CNT=$((UNRUN_CNT + 1))
        continue
    fi

    DEPLOY_DETAIL=""
    deploy_one_node "${NODE}" "${REMOTE_CONF}" "${SVC_NAME}"
    RC=$?

    case "${RC}" in
        0)
            record_csv "${NODE}" "OK" "${DEPLOY_DETAIL}"
            echo "${NODE} ${REMOTE_CONF} ${SVC_NAME}" >> "${CHANGED_FILE}"
            log_msg "[OK] ${NODE} - ${DEPLOY_DETAIL}"
            OK_CNT=$((OK_CNT + 1))
            ;;
        10)
            record_csv "${NODE}" "SKIP" "${DEPLOY_DETAIL}"
            log_msg "[SKIP] ${NODE} - ${DEPLOY_DETAIL}"
            SKIP_CNT=$((SKIP_CNT + 1))
            ;;
        20)
            record_csv "${NODE}" "DRY" "${DEPLOY_DETAIL}"
            log_msg "[DRY] ${NODE} - ${DEPLOY_DETAIL}"
            DRY_CNT=$((DRY_CNT + 1))
            ;;
        *)
            record_csv "${NODE}" "FAIL" "${DEPLOY_DETAIL}"
            log_msg "[FAIL] ${NODE} - ${DEPLOY_DETAIL}"
            FAIL_CNT=$((FAIL_CNT + 1))
            if [[ "${FAIL_CNT}" -ge "${MAX_FAIL}" ]]; then
                ABORTED=1
                log_msg "告警: 累计失败数达到阈值(${FAIL_CNT}/${MAX_FAIL})，后续节点标记为未执行"
            fi
            ;;
    esac
done < "${NODE_FILE}"

log_msg "批量部署结束 | OK=${OK_CNT} DRY=${DRY_CNT} SKIP=${SKIP_CNT} FAIL=${FAIL_CNT} 未执行=${UNRUN_CNT}"
log_msg "结果表: ${RESULT_CSV} | 变更记录: ${CHANGED_FILE}"

[[ "${FAIL_CNT}" -gt 0 ]] && exit 1
exit 0
```

### 11.4.2、独立逆序回退脚本（`/opt/deploy/rollback.sh`）

下面的回退脚本只接收本次部署生成的 `changed-时间戳.txt` 路径，自动提取备份时间戳并用 `tac` 按逆序逐台把 `.bak.${TS}` 还原回原位置、重启服务并生成回滚结果表：

```bash
#!/usr/bin/env bash
# 独立逆序回退脚本：/opt/deploy/rollback.sh
# 仅读取 changed-时间戳.txt，按后变先退原则用 cp -p 还原目标机备份并复核服务

set -uo pipefail

CHANGED_FILE=""
LOG_DIR="/var/log/deploy"

while getopts ":c:h" opt; do
    case "${opt}" in
        c) CHANGED_FILE="${OPTARG}" ;;
        h) echo "用法: $0 -c /var/log/deploy/changed-时间戳.txt"; exit 0 ;;
        :) echo "错误: 选项 -${OPTARG} 缺少参数值" >&2; exit 2 ;;
        \?) echo "错误: 不支持的选项 -${OPTARG}" >&2; exit 2 ;;
    esac
done

if [[ -z "${CHANGED_FILE}" || ! -r "${CHANGED_FILE}" ]]; then
    echo "错误: 请通过 -c 指定可读的 changed-时间戳.txt 文件" >&2
    exit 2
fi

# 从文件名 changed-YYYYMMDD-HHMMSS.txt 中提取对应备份时间戳
BASE_NAME="$(basename "${CHANGED_FILE}")"
TS="${BASE_NAME#changed-}"
TS="${TS%.txt}"
if [[ -z "${TS}" || "${TS}" == "${BASE_NAME}" ]]; then
    echo "错误: 无法从文件名 ${BASE_NAME} 解析备份时间戳" >&2
    exit 2
fi

mkdir -p "${LOG_DIR}"
RB_LOG="${LOG_DIR}/rollback-${TS}.log"
RB_CSV="${LOG_DIR}/rollback-${TS}.csv"
echo "timestamp,node,status,detail" > "${RB_CSV}"

SSH_OPTS=(
    -n
    -o BatchMode=yes
    -o ConnectTimeout=5
    -o StrictHostKeyChecking=accept-new
)

log_rb() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "${RB_LOG}"
}

rollback_one_node() {
    local node="$1"
    local remote_conf="$2"
    local svc_name="$3"
    local bak_file="${remote_conf}.bak.${TS}"

    if ! ssh "${SSH_OPTS[@]}" "${node}" "[[ -f '${bak_file}' ]]" >>"${RB_LOG}" 2>&1; then
        RB_DETAIL="未找到备份文件 ${bak_file}"
        return 1
    fi
    if ! ssh "${SSH_OPTS[@]}" "${node}" \
        "sudo cp -p '${bak_file}' '${remote_conf}' && sudo systemctl restart '${svc_name}' && systemctl is-active --quiet '${svc_name}'" \
        >>"${RB_LOG}" 2>&1; then
        RB_DETAIL="还原配置或重启服务 ${svc_name} 失败"
        return 1
    fi
    RB_DETAIL="已用 ${bak_file} 逆序还原并确认服务 active"
    return 0
}

log_rb "开始逆序回退 | 变更清单=${CHANGED_FILE} | 备份时间戳=${TS}"

if [[ ! -s "${CHANGED_FILE}" ]]; then
    log_rb "提示: ${CHANGED_FILE} 为空，本次无成功变更节点需要回退"
    exit 0
fi

RB_OK=0
RB_FAIL=0

# 使用 tac 倒序读取，实现后变先退
while IFS= read -r line || [[ -n "${line}" ]]; do
    [[ -z "${line}" ]] && continue
    read -r NODE REMOTE_CONF SVC_NAME <<< "${line}"
    REMOTE_CONF="${REMOTE_CONF:-/etc/ops-deploy/app.conf}"
    SVC_NAME="${SVC_NAME:-demo-app.service}"

    RB_DETAIL=""
    if rollback_one_node "${NODE}" "${REMOTE_CONF}" "${SVC_NAME}"; then
        echo "$(date '+%Y-%m-%d %H:%M:%S'),${NODE},ROLLBACK_OK,${RB_DETAIL}" >> "${RB_CSV}"
        log_rb "[ROLLBACK_OK] ${NODE} - ${RB_DETAIL}"
        RB_OK=$((RB_OK + 1))
    else
        echo "$(date '+%Y-%m-%d %H:%M:%S'),${NODE},ROLLBACK_FAIL,${RB_DETAIL}" >> "${RB_CSV}"
        log_rb "[ROLLBACK_FAIL] ${NODE} - ${RB_DETAIL}"
        RB_FAIL=$((RB_FAIL + 1))
    fi
done < <(tac "${CHANGED_FILE}")

log_rb "逆序回退结束 | 成功=${RB_OK} 失败=${RB_FAIL} | 回滚记录=${RB_CSV}"
[[ "${RB_FAIL}" -gt 0 ]] && exit 1
exit 0
```

## 11.5、综合实训：Shell 脚本编写与批量部署演练

本实训在 Ubuntu Server 22.04 LTS 实验环境中完成，沿用日常运维账号 `opsadmin`。通过四个连贯环节，你需要亲手跑通基础语法验证、批量部署预演与正式发布、单节点故障隔离与超阈值中断、以及独立逆序回退，最终留存四类交付物：**脚本文件、执行日志、五态节点结果表和回滚记录**。

### 11.5.1、实验环境准备（支持多机与单机两种方式）

首先在运维发布机上准备 `/opt/deploy/` 与 `/var/log/deploy/` 目录并配置权限，同时确保已生成 SSH 密钥对：

```bash
# 1. 创建批量变更四件套目录并按规范设置权限 750 与属主 opsadmin
sudo mkdir -p /opt/deploy /var/log/deploy
sudo chown -R opsadmin:opsadmin /opt/deploy /var/log/deploy
sudo chmod 750 /opt/deploy

# 2. 若 opsadmin 尚未生成 SSH 密钥，先生成 ed25519 密钥对（一路回车免密词）
[[ -f ~/.ssh/id_ed25519 ]] || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
```

接下来根据手头实验机数量二选一准备目标节点：

- **方式 A（推荐，2～4 台互通的 Ubuntu 22.04 节点）**：假设目标节点为 `192.168.10.21`、`192.168.10.22`、`192.168.10.23` 与 `192.168.10.24`。在发布机上用 `ssh-copy-id opsadmin@<目标IP>` 分发公钥，并在各目标节点确认 `opsadmin` 具备对应配置目录与 `systemctl restart` 的免密 `sudo` 权限，随后把 4 个 IP 逐行写入 `/opt/deploy/node-list.txt`。
- **方式 B（单台 Ubuntu 22.04 实验虚拟机本地完整复现）**：如果只有一台虚拟机，可以把本机 SSH 环回映射成 3 台逻辑节点（`app-node-01`、`app-node-02`、`app-node-04`）外加 1 台指向不可达端口的故障节点（`app-node-03`），配合 `systemd` 模板服务 `demo-app@.service`，无需额外机器即可 100% 跑通真实 SSH 批量部署、失败隔离与逆序回退：

```bash
# 仅方式 B（单机）执行：1. 配置本机 SSH 免密与 4 个逻辑节点别名
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys

cat > ~/.ssh/config <<'EOF'
Host app-node-01 app-node-02 app-node-04
    HostName 127.0.0.1
    User opsadmin
    Port 22

Host app-node-03
    HostName 127.0.0.1
    User opsadmin
    Port 2299
EOF
chmod 600 ~/.ssh/config

# 2. 准备 3 个逻辑节点初始配置（版本 v1.0）及对应的 systemd 模板服务
sudo mkdir -p /etc/ops-deploy
for n in app-node-01 app-node-02 app-node-04; do
    echo "APP_VERSION=v1.0" | sudo tee "/etc/ops-deploy/${n}.conf" >/dev/null
done

sudo tee /etc/systemd/system/demo-app@.service >/dev/null <<'EOF'
[Unit]
Description=Demo App Instance %i

[Service]
Type=simple
ExecStart=/bin/bash -c 'grep -q "^APP_VERSION=" /etc/ops-deploy/%i.conf || exit 1; exec sleep infinity'
Restart=on-failure
RestartSec=2s

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
for n in app-node-01 app-node-02 app-node-04; do
    sudo systemctl enable --now "demo-app@${n}.service"
done

# 3. 写入三列节点清单（主机别名 目标配置路径 对应服务名）
cat > /opt/deploy/node-list.txt <<'EOF'
# 单机模拟 4 节点清单（app-node-03 故意指向未监听端口模拟故障）
app-node-01 /etc/ops-deploy/app-node-01.conf demo-app@app-node-01.service
app-node-02 /etc/ops-deploy/app-node-02.conf demo-app@app-node-02.service
app-node-03 /etc/ops-deploy/app-node-03.conf demo-app@app-node-03.service
app-node-04 /etc/ops-deploy/app-node-04.conf demo-app@app-node-04.service
EOF
```

### 11.5.2、分步实训操作

**环节 1：部署脚本语法自检与参数校验演练**

将 11.4 节的 `deploy.sh` 与 `rollback.sh` 分别写入 `/opt/deploy/deploy.sh` 和 `/opt/deploy/rollback.sh`，赋予可执行权限，先做静态语法检查和非法参数拦截测试：

```bash
chmod 750 /opt/deploy/deploy.sh /opt/deploy/rollback.sh

# 1. 使用 bash -n 做纯语法静态检查（无报错且退出码为 0 即通过）
bash -n /opt/deploy/deploy.sh
bash -n /opt/deploy/rollback.sh

# 2. 准备待下发的新版配置模板（版本升级至 v2.0）
cat > /opt/deploy/app.conf.new <<'EOF'
APP_VERSION=v2.0
LOG_LEVEL=info
EOF

# 3. 故意传入非法阈值（abc 与 0），验证 [[ ]] 与正则 ^[[:digit:]]+$ 正常拦截
/opt/deploy/deploy.sh -t abc || echo "非法参数拦截退出码: $?"
/opt/deploy/deploy.sh -t 0   || echo "非正整数拦截退出码: $?"
```

预期结果：`bash -n` 无任何语法报错；传入 `-t abc` 与 `-t 0` 时脚本均拒绝执行并返回退出码 `2`。

**环节 2：预演模式（`DRY`）与失败隔离部署（`OK` + `FAIL`）**

先加 `-n` 参数预演一遍，核对哪些节点可达、哪些节点故障；随后设置失败阈值 `-t 2` 执行正式发布，验证 `app-node-03` 失败后不会拖垮 `app-node-04`：

```bash
# 1. 先执行 Dry-Run 预演（不修改任何目标机配置）
/opt/deploy/deploy.sh -n -t 2

# 查看预演生成的五态结果表，应看到 01/02/04 为 DRY、03 为 FAIL
cat "$(ls -t /var/log/deploy/result-*.csv | head -n 1)"

# 2. 去掉 -n 正式部署（阈值设为 2：允许 1 台失败并继续部署第 4 台）
/opt/deploy/deploy.sh -t 2 || true

# 3. 核验正式结果表、changed 清单以及目标机配置与备份文件
LATEST_CSV="$(ls -t /var/log/deploy/result-*.csv | head -n 1)"
LATEST_CHG="$(ls -t /var/log/deploy/changed-*.txt | head -n 1)"
cat "${LATEST_CSV}"
echo "--- changed 清单 ---"
cat "${LATEST_CHG}"
ls -l /etc/ops-deploy/
```

预期结果：`result-*.csv` 中 `app-node-01`、`app-node-02`、`app-node-04` 为 `OK`，`app-node-03` 为 `FAIL`；`changed-*.txt` 只记录了 3 台成功节点（不含 `app-node-03`）；`/etc/ops-deploy/` 下保留了带时间戳的 `.bak.*` 备份文件。

**环节 3：重复执行验证幂等（`SKIP`）与超阈值中断（`未执行`）**

先不改配置直接再跑一次验证幂等跳过，再把配置升级到 `v2.1` 并把阈值收紧为 `-t 1`，观察 `app-node-03` 失败后 `app-node-04` 如何被自动保护为 `未执行`：

```bash
# 1. 不改配置重跑一次，验证已更新节点自动走 SKIP 幂等跳过
/opt/deploy/deploy.sh -t 2 || true
cat "$(ls -t /var/log/deploy/result-*.csv | head -n 1)"

# 2. 准备 v2.1 新配置并将阈值收紧为 -t 1，触发超阈值中止
cat > /opt/deploy/app.conf.new <<'EOF'
APP_VERSION=v2.1
LOG_LEVEL=debug
EOF
/opt/deploy/deploy.sh -t 1 || true

# 3. 核验本次结果表：01/02 为 OK，03 为 FAIL（触达阈值=1），04 自动标记为“未执行”
ABORT_CSV="$(ls -t /var/log/deploy/result-*.csv | head -n 1)"
ABORT_CHG="$(ls -t /var/log/deploy/changed-*.txt | head -n 1)"
cat "${ABORT_CSV}"
echo "--- 本次仅 01/02 写入 changed ---"
cat "${ABORT_CHG}"
```

预期结果：第 1 次重跑时 `01`、`02`、`04` 均标记为 `SKIP`；第 2 次收紧 `-t 1` 后，`01`、`02` 升级为 `v2.1` 记为 `OK`，`03` 失败记为 `FAIL` 并触发阈值中止，`04` 保持 `v2.0` 不变且在结果表中记为 `未执行`。

**环节 4：运行独立回退脚本按逆序还原并复核服务**

针对环节 3 中途触发中止的那次变更，把对应的 `changed-*.txt` 传给 `/opt/deploy/rollback.sh`，观察它严格按 `app-node-02 → app-node-01` 逆序把配置还原回 `v2.0`，且不动 `03` 与 `04`：

```bash
# 1. 运行独立逆序回退脚本
/opt/deploy/rollback.sh -c "${ABORT_CHG}"

# 2. 检查回滚记录表、各节点当前版本号与服务运行态
cat "$(ls -t /var/log/deploy/rollback-*.csv | head -n 1)"
head -n 3 /etc/ops-deploy/app-node-*.conf
systemctl is-active demo-app@app-node-01.service demo-app@app-node-02.service demo-app@app-node-04.service
```

预期结果：`rollback-*.csv` 依次记录 `app-node-02`（第 1 步）与 `app-node-01`（第 2 步）为 `ROLLBACK_OK`；三台可达节点配置版本重新统一为 `APP_VERSION=v2.0`，服务均为 `active`。

### 11.5.3、常见报错排查与环境清理

演练过程中如果出现异常，可先对照表11-3 定位处理。

表11-3、Shell 批量部署实训常见报错与排查方法

| 报错现象 | 直接原因 | 处理方法 |
| --- | --- | --- |
| `Permission denied (publickey)` | 目标机 `~/.ssh/authorized_keys` 未写入公钥，或文件权限过宽（不是 `600`） | 核对目标机 `~/.ssh` 为 `700`、`authorized_keys` 为 `600`，用 `ssh -v` 检查加载的密钥路径 |
| 循环只执行完第 1 台节点就提前结束 | `while read` 循环内部调用 `ssh` 时忘记加 `-n` 参数，导致 `ssh` 吞掉了后续输入行 | 在 `SSH_OPTS` 数组或 `ssh` 命令中显式加上 `-n`（或尾部追加 `</dev/null`） |
| `sudo: a password is required` | 目标机未给 `opsadmin` 配置免密 `sudo`，而在 `BatchMode=yes` 下无法交互输密码 | 在实验机用 `sudo visudo -f /etc/sudoers.d/opsadmin-lab11` 为演练命令配置定向免密权限 |
| `Host key verification failed` | 目标机重装系统导致 SSH 主机指纹变化，`StrictHostKeyChecking=accept-new` 主动拦截 | 确认属合法重装后，执行 `ssh-keygen -R <目标主机>` 清除旧指纹再重连 |
| 回退提示 `未找到备份文件` | 传入了错误批次的 `changed-*.txt`，或目标机上次属于 `SKIP` 未生成备份 | 核对 `/var/log/deploy/` 下对应批次文件名与目标机 `.bak.<时间戳>` 文件是否匹配 |

保存好四类实训交付物（脚本、日志、`result-*.csv`、回滚记录）后，若采用方式 B 单机演练，可按以下顺序清理测试服务与临时配置：

```bash
for n in app-node-01 app-node-02 app-node-04; do
    sudo systemctl disable --now "demo-app@${n}.service"
done
sudo rm -f /etc/systemd/system/demo-app@.service
sudo systemctl daemon-reload
sudo rm -rf /etc/ops-deploy
```

<!-- pagebreak -->

## 11.6、本讲回顾与课后习题

回顾全讲内容，把手工多机运维转化为 Shell 自动化脚本，是为了实现可复制、可审计、可回退的批量变更能力。编写运维脚本时，需要规范使用双引号引用变量、`getopts` 解析选项、`[[ ]]` 与正则做参数校验，并通过标准数据流重定向保留完整报错日志；在批量场景中不盲目开启 `set -e`，而改用函数 `return` 隔离单节点失败（11.1 节）。在此基础上，按 `/opt/deploy/` 权限 `750` 组织批量变更四件套，为 SSH 固定配置非交互三参数与 `-n`，把每台节点归入 `OK`、`DRY`、`SKIP`、`FAIL`、`未执行` 五态汇总表（11.2 节）。为了控制风险，发布前先做 `-n` 预演，发布中结合幂等跳过、失败超阈值中断和目标机 `cp -p` 备份，异常时通过独立的 `rollback.sh` 读取 `changed-时间戳.txt` 按逆序精准还原（11.3～11.5 节）。表11-4 汇总了本讲各项学习目标对应的工程判断。

表11-4、本讲学习目标与对应工程判断

| 学习目标 | 应能做出的工程判断 |
| --- | --- |
| 掌握 Shell 运维脚本语法 | 变量加双引号防拆词；用 `[[ ]]` 与 `^[[:digit:]]+$` 校验参数；用 `getopts` 解析选项；用 `set -uo pipefail` 配合函数 `return` 替代盲目 `set -e` |
| 搭建批量部署与 SSH 通道 | 按 `750` 与 `opsadmin` 规范管理 `/opt/deploy/` 四件套；SSH 固定 `BatchMode=yes`、`ConnectTimeout=5`、`StrictHostKeyChecking=accept-new` 及 `-n` |
| 设置停止条件与五态汇总 | 发布前先 `-n` 预演（`DRY`），比对配置哈希做幂等跳过（`SKIP`），累计失败触达阈值后将后续节点记为 `未执行` 并全量写入 `result-时间戳.csv` |
| 实施独立逆序回退 | 变更前目标机用 `cp -p` 留备份，仅把 `OK` 节点写入 `changed-时间戳.txt`；故障时运行独立 `rollback.sh` 借助 `tac` 逆序还原并复核服务 |

### 11.6.1、课后习题

**一、单项选择题（共 3 题）**

**1.** 运维人员编写了一个批量向 20 台服务器下发配置的 Bash 脚本，在主循环内调用单节点部署函数 `deploy_node`。关于错误处理方式，下列说法最规范的是（ ）。

A. 在脚本第一行直接开启 `set -e`，且在函数失败时写 `exit 1`，保证第 1 台机器出错后立即退出，避免浪费时间

B. 开启 `set -uo pipefail`（不开 `set -e`），在 `deploy_node` 内显式检查关键命令退出码并用 `return 1` 返回，由主循环累加失败次数并决定是否触发阈值中断

C. 忽略所有命令的退出码，把所有节点循环跑完后再人工登录每台机器逐一肉眼检查

D. 只要把所有命令用管道 `|` 串联起来，不加任何选项也能自动捕获管道最前段命令的失败状态

**2.** 在 `while IFS= read -r host` 循环中通过 SSH 批量登录远程节点执行检查时，脚本刚跑完第 1 台主机就正常退出了，清单里剩下的 9 台主机完全没有执行，且没有任何报错提示。导致该现象最常见的原因是（ ）。

A. SSH 命令中配置了 `-o ConnectTimeout=5`

B. SSH 命令中配置了 `-o BatchMode=yes`

C. 循环体内的 `ssh` 命令未加 `-n`（也未重定向 `</dev/null`），导致 `ssh` 把 `while` 循环的标准输入剩余行全部读走了

D. 脚本使用了 `[[ ]]` 而不是 `[ ]` 做条件判断

**3.** 关于批量变更脚本的目录权限、目标机备份与独立回退设计，下列做法最规范的是（ ）。

A. 把 `/opt/deploy/` 权限设为 `777` 方便全机房任意账号随时修改脚本，备份配置时直接用普通 `cp` 覆盖

B. 将回退逻辑与正向部署合并成一条不带参数的命令，回退时无条件把 `node-list.txt` 里的所有机器（含 `SKIP` 与 `未执行`）全部覆盖回滚

C. 将 `/opt/deploy/` 权限收敛为 `750`（属主 `opsadmin:opsadmin`），变更前目标机用 `cp -p` 保留权限时间戳备份，回退由独立 `rollback.sh` 读取 `changed-时间戳.txt` 逆序还原

D. 在 `StrictHostKeyChecking=no` 模式下关闭全部主机指纹校验，并省略结果汇总表以节省磁盘空间

**二、多项选择题（共 1 题，有 2～3 个正确答案）**

**4.** 在批量部署脚本中为 SSH 配置非交互三参数时，下列对各参数作用的描述正确的有（ ）。

A. `BatchMode=yes` 禁止弹出交互式密码输入提示，免密认证失败时直接返回非零状态，防止脚本卡死

B. `ConnectTimeout=5` 将连接超时限制为 5 秒，目标机宕机或网络不通时快速失败，避免拖慢整批执行

C. `StrictHostKeyChecking=accept-new` 首次连接新节点时自动接受指纹，但已记录老节点指纹突然变化时仍会拒绝连接

D. `BatchMode=yes` 会自动帮没有配置 SSH 密钥的节点免密登录

**三、判断题（共 1 题，判断对错并说明理由）**

**5.** （判断对错并说明理由）在批量部署脚本中，使用 `>> /var/log/deploy/deploy.log` 重定向输出，就可以把远程命令的标准输出和报错信息全部完整写进日志文件；另外，只要把配置模板下发到目标机后执行完 `systemctl restart`，就无需再校验服务状态，直接将该节点记为 `OK` 写入 `changed` 清单即可。

**答：**

____________________________

**四、情景简答题（共 3 题）**

**6.** 某次批量发布脚本支持 `-t <失败阈值>` 参数，脚本内部需要验证该参数必须为正整数（不能是字母、负数或空值）。（1）请写出使用 `[[ ]]` 与正则 `^[[:digit:]]+$` 校验该参数的 Bash 代码片段；（2）为什么在运维脚本中更推荐用 `[[ ]]` 而不是传统的 `[ ]`，且读取变量时为什么要始终加双引号（如 `"${NODE}"`）？

**答：**

____________________________

____________________________

**7.** 某运维小组对 8 台推理辅助节点（`node-01`～`node-08`）执行批量配置更新，设定失败阈值 `-t 2`。执行过程记录如下：`node-01`、`node-02` 原配置已与新模板一致且服务正常；`node-03` 变更成功；`node-04` 因磁盘满导致配置落盘失败；`node-05` 变更成功；`node-06` 重启服务后检查处于 `failed` 状态；`node-07` 与 `node-08` 随后进入循环。请回答：（1）写出 `result-时间戳.csv` 中 8 台节点各自的状态枚举；（2）若此时决定执行 `rollback.sh`，实际会被回退的是哪几台节点、按什么先后顺序执行？

**答：**

____________________________

____________________________

**8.** 在生产环境对多台服务器下发新配置文件前，为什么要求在目标机使用 `cp -p` 而不是普通 `cp` 做原配置备份？同时，如果某台新上架节点原本没有旧配置文件，后续回退时直接执行 `cp -p "${bak}" "${conf}"` 会遇到什么情况，脚本应如何提前防范？

**答：**

____________________________

____________________________

<!-- pagebreak -->

## 11.7、参考答案与解析

**一、单项选择题解析**

**1. 答案：B。** 批量变更脚本需要单节点故障隔离与全局结果汇总，因此应开启 `set -uo pipefail`（不开 `set -e`），在单节点函数内用 `return 1` 汇报失败，交由主循环统计失败次数并控制阈值中断（B 正确）。A 项 `set -e` 加 `exit 1` 会导致首台失败即整批退出，无法隔离与汇总；C 项忽略退出码会掩盖故障；D 项默认管道 `$?` 只反映最末段命令状态，需配合 `set -o pipefail`。

**2. 答案：C。** `while IFS= read -r host` 从标准输入读取清单文件；如果循环体里的 `ssh` 未加 `-n`（或 `</dev/null`），`ssh` 会默认读取标准输入，把清单剩余行全部吞掉，导致循环只跑完第 1 台就安静结束（C 正确）。A、B、D 均不会引发“安静跳过后续行”的现象。

**3. 答案：C。** `/opt/deploy/` 应按最小权限设为 `750`、`opsadmin:opsadmin`，变更前用 `cp -p` 保留原属主与权限位，回退由独立 `rollback.sh` 仅读取 `changed-时间戳.txt` 逆序还原（C 正确）。A 项 `777` 存在严重篡改风险且普通 `cp` 丢失权限位；B 项无条件回滚 `SKIP` 和 `未执行` 节点会造成误伤；D 项 `StrictHostKeyChecking=no` 丧失防篡改校验。

**二、多项选择题解析**

**4. 答案：A、B、C。** `BatchMode=yes` 禁止交互输密、免密失败立即报错退出（A 正确，D 错）；`ConnectTimeout=5` 限制 5 秒超时快失败（B 正确）；`StrictHostKeyChecking=accept-new` 兼顾首次连接免交互与已存指纹防篡改（C 正确）。

**三、判断题解析**

**5. 答案：错误。** 第一，`>> /var/log/deploy/deploy.log` 默认只重定向标准输出（FD 1），标准错误（FD 2）不会写入文件，必须写作 `>> /var/log/deploy/deploy.log 2>&1` 才能把报错一并留档。第二，某些后台服务（如配置了 `Type=simple` 的 systemd 单元）在执行 `systemctl restart` 时即使进程随后秒退也可能瞬间返回 0，因此重启后必须补充 `systemctl is-active` 或端口/健康核验，确认服务真实可用后才能记为 `OK` 并写入 `changed` 清单。

**四、情景简答题参考要点**

**6. 参考要点：**

- **（1）参数校验代码片段**：
  ```bash
  if [[ ! "${MAX_FAIL}" =~ ^[[:digit:]]+$ ]] || [[ "${MAX_FAIL}" -lt 1 ]]; then
      echo "错误: 失败阈值必须为正整数" >&2
      exit 2
  fi
  ```
- **（2）推荐 `[[ ]]` 与双引号的原因**：`[[ ]]` 不会因为变量为空或含空格而触发语法报错，且原生支持正则匹配（`=~`）与 `&&`/`||` 逻辑组合；读取变量始终加双引号（`"${NODE}"`）可以防止路径或内容中的空格触发单词拆分，以及防止 `*` 等通配符被意外展开。

**7. 参考要点：**

- **（1）8 台节点五态结果**：`node-01` 为 `SKIP`、`node-02` 为 `SKIP`、`node-03` 为 `OK`、`node-04` 为 `FAIL`（`FAIL_CNT=1`）、`node-05` 为 `OK`、`node-06` 为 `FAIL`（`FAIL_CNT=2`，触达阈值 `-t 2`）、`node-07` 为 `未执行`、`node-08` 为 `未执行`。
- **（2）逆序回退范围与顺序**：`changed-时间戳.txt` 仅记录 `node-03` 与 `node-05`，因此 `rollback.sh` 逆序执行时**先回退 `node-05`，再回退 `node-03`**；其余 `SKIP`、`FAIL` 与 `未执行` 节点均不参与回退。

**8. 参考要点：**

- **使用 `cp -p` 的原因**：`cp -p` 会完整保留原配置文件的属主、属组、权限位（如 `640` / `600`）与时间戳；若用普通 `cp`，以 `sudo` 备份再还原后文件属主可能变成 `root:root` 或权限位变化，导致非特权业务账号（如 `deploy`）重启时无权读取配置文件。
- **新节点无旧配置时的防范**：若目标机原先不存在该配置文件，变更前不会生成 `.bak.<时间戳>` 文件，直接执行 `cp -p` 回退会报文件不存在错误。防范做法是在 `rollback.sh` 中先检查备份文件是否存在（`[[ -f "${bak_file}" ]]`）；如果希望连“全新新增文件”也支持回退，可在 `changed-时间戳.txt` 中追加标记该节点变更前是否存在原文件（例如 `NEW` vs `MOD`），对 `NEW` 节点回退时改为安全移走新增配置并停止服务。

<!-- pagebreak -->

## 11.8、核心术语与学习记录

### 11.8.1、核心术语表

表11-5、本讲术语

| 术语 | 本讲中的含义 |
| --- | --- |
| `getopts` | Bash 内置的命令行选项解析工具，用来规范解析 `-n`、`-t` 等开关及带值参数 |
| `[[ ]]` 条件判断 | Bash 扩展条件判断语法，防空变量报错，原生支持正则表达式（`=~`）与逻辑组合 |
| 标准数据流（`stdin`/`stdout`/`stderr`） | Linux 进程默认打开的三条通道（FD 0/1/2），留完整日志需用 `2>&1` 合并错误流 |
| `set -uo pipefail` | 运维脚本常用安全选项：禁用未定义变量并开启管道失败传递（批量场景不盲目加 `-e`） |
| 幂等性（Idempotency） | 脚本重复执行多次与执行一次达到相同状态，已满足条件的节点记为 `SKIP` 跳过 |
| 预演模式（Dry-Run） | 仅做连通性核对与计划打印而不修改目标机配置的试跑模式，节点记为 `DRY` |
| 批量变更五态 | 节点执行结果的五种明确枚举：`OK`、`DRY`、`SKIP`、`FAIL`、`未执行` |
| SSH 非交互三参数 | `BatchMode=yes`、`ConnectTimeout=5`、`StrictHostKeyChecking=accept-new`，防止批量连接卡死 |
| 失败阈值中断 | 累计失败节点数达到设定上限时自动停止操作后续节点并将其记为 `未执行` 的风险控制机制 |
| 独立逆序回退 | 由独立 `rollback.sh` 读取 `changed-时间戳.txt`，用 `tac` 按后变先退顺序还原 `cp -p` 备份 |

文中 IP、域名、路径与参数为教学示例，生产环境以本单位规划为准。

### 11.8.2、学习疑问记录

**写下一项希望在后续课程中进一步理解的问题**

____________________________

<!-- md-only -->

## 附：主要参考资料（仅 Markdown 保留，不印入 Word/PDF）

以下权威手册、开源教材与开源图源用于本讲知识核对与插图制作（检索与整理于 2026 年 12 月 21 日）：

- GNU Bash Reference Manual（`bash(1)`）与 Greg's Wiki BashGuide / ShellCheck 最佳实践。用于 `[[ ]]` 正则校验、`getopts`、`while IFS= read -r`、`set -uo pipefail` 以及批量循环不盲目开启 `set -e` 的工程口径核对。
- OpenSSH 官方手册：`ssh_config(5)`、`ssh(1)`、`scp(1)`。用于 `BatchMode=yes`、`ConnectTimeout=5`、`StrictHostKeyChecking=accept-new` 及循环内 `ssh -n` 防吞标准输入机制核对。
- MIT *The Missing Semester of Your CS Education*（Lecture 2: Shell Tools and Scripting）与 William Shotts，《The Linux Command Line》（Part 4: Writing Shell Scripts）、鸟哥《Linux 私房菜（基础学习篇）》第 12 章《学习 Shell Scripts》。用于零基础入门阶梯编排（第一份脚本、单双引号差异、命令替换、条件测试、循环、函数、`bash -n`/`bash -x` 排错与标准流教学）。
- Wikimedia Commons 开源原生 SVG 图源（按本讲深松绿与暖米灰统一教材配色重排并中文适配，同目录保留 `.svg` 源码）：
  - `File:Stdstreams-notitle.svg`（原作者 Danielpr85 / TuukkaH，Public Domain，https://commons.wikimedia.org/wiki/File:Stdstreams-notitle.svg）与 `File:Pipeline.svg`（原作者 XcepticZP / TuukkaH，Public Domain，https://commons.wikimedia.org/wiki/File:Pipeline.svg）原位汉化并组合为 `assets/fig11-1-stdstreams-pipeline.png`（`assets/fig11-1-stdstreams-pipeline.svg`）；
  - `assets/fig11-2-batch-flow-five-states.png` 与 `assets/fig11-3-reverse-rollback.png`（均保留 `.svg` 源码）为按极简工科流程图规范绘制的五态分支图与正向/逆序回退对照图。

<!-- /md-only -->
