# 高质量例题设计与权威教材参考索引（按需加载）

> 用途：供阶段 1（调研备课）、阶段 2（设计正文例题与课后习题）及阶段 4（外部对标）按需查阅，平时不加载。

## 一、好例题的 4 条设计标准（拒绝“单步套公式乘除法”与“正文复读题”）

数学门槛保持在加减乘除，但思维上必须有工程增量。**严禁把紧邻正文刚刚举过的案例原封不动改写成例题，也严禁在题干中直接泄底答案**；每道正文例题或课后计算/排障题必须引入新情境或跨知识点联合判断，并至少满足以下 4 类之一：

1. **反直觉对比（破除常见误区）**：如主频高一倍却跑得一样快（408 / Patterson）；服务器功耗高 67% 但放在低 PUE 机房总电耗持平（Google《数据中心即计算机》）。
2. **双上限取小（定位真实瓶颈）**：同时给出算力上限与带宽上限，算完发现“只换算力翻倍的卡速度提升为 0”（Berkeley CS61C / CMU 15-418）。
3. **跨指标串联（从硬件参数直推业务体感）**：如由“模型权重大小 + 显存带宽”一步推出 Decode 输出速度上限与 TPOT 下限（Stanford CS336 / MIT 6.5940）。
4. **工程反推与盈亏平衡（贴合运维决策）**：由落盘耗时预算反推存储聚合带宽（Hugging Face Ultra-Scale Playbook）；由采购价、折旧、运维与云单价反推自建 vs 租云的利用率平衡点（Google WSC / TCO 模型）。

## 二、分模块权威教材与名校课程索引（随时可补充）

| 课程模块 / 章节 | 推荐对标经典教材、名校课程与工程手册 | 最值得借鉴的讲法与素材 |
| --- | --- | --- |
| **算力入门、硬件架构与性能模型**（第 1–4、39 讲） | 唐朔飞/袁春风《计算机组成原理》（408）、Hennessy & Patterson《计算机体系结构：量化研究方法》、Berkeley CS61C、CMU 15-418 | 定义式清晰、编号分点、主频/CPI 反直觉题、算力 vs 带宽双上限分析 |
| **机房供电、PUE 与 TCO 经济性**（第 2、10、39 讲） | Barroso, Hölzle & Ranganathan《The Datacenter as a Computer》（Google 开源教材） | 服务器折旧 + 运维 + PUE 联合建模、能量比例计算（Energy Proportionality）、机房基础设施摊销 |
| **网络基础与集群互联**（第 4–6、36 讲） | 谢希仁《计算机网络》、Kurose & Ross《计算机网络：自顶向下方法》 | 分层协议讲清边界与排障路径、带宽与时延分离计算、清晰报文与路由追踪例题 |
| **Linux 操作系统、虚拟化与自动化**（第 7–9、11–13 讲） | CSAPP《深入理解计算机系统》、Brendan Gregg《性能之巅（Systems Performance）》、MIT Missing Semester | 从内核资源视角讲清 CPU/内存/IO 指标、USE 排障方法论（利用率/饱和度/错误） |
| **容器、Kubernetes 与云原生**（第 14–24 讲） | Kubernetes 官方文档、Nigel Poulton《The Kubernetes Book》、张磊《深入剖析 Kubernetes》 | 声明式状态机与控制器循环、网络/存储抽象解耦、故障演练与排障决策树 |
| **可观测性与告警定位**（第 25–26、34 讲） | Google《SRE：Google 运维解密》&《SRE Workbook》、Brendan Gregg《性能之巅》 | 黄金四信号（延迟/流量/错误/饱和度）、SLI/SLO/错误预算、从症状到根因的分层排障 |
| **AI 算力池、推理优化与大模型集群**（第 27–35 讲） | Stanford CS336、MIT 6.5940（Efficient AI）、Google DeepMind《How to Scale Your Model》、Hugging Face《The Ultra-Scale Playbook》、vLLM/TensorRT-LLM 官方文档 | 显存与带宽算术、Prefill/Decode 阶段拆解、MFU 核算、Continuous Batching 与 PagedAttention 机制、检查点写盘带宽规划 |
