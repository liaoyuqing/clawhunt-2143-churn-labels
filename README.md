# churn-labels · 流失标签生成器（calib.churn_label）

【S6-CAL-002】会员空间平台 · 健康分与匹配校准模块的**流失标签口径与生成脚本**。

本仓库定义校准模型所需的流失标签，并实现生成脚本输出 `calib.churn_label(company_pid, snapshot_date, label, label_reason, observed_until)`。所有示例企业、日期、事件均为**虚构测试数据**，不含任何真实个人信息或企业信息，也不出现客户名称。

## 技术栈与运行前提

- Python 3.11+
- SQLAlchemy 2.x（不引入其它运行时依赖）
- 主路径使用 **SQLite 内存库离线运行**，无需任何外部服务；配置为 PostgreSQL 16 时同一套模型直接可用。

## 目录结构

```
repo/
├── README.md
├── requirements.txt            # 运行时依赖
├── requirements-dev.txt        # 含 pytest 的开发依赖
├── pyproject.toml              # 包定义 + pytest 配置
├── .env.example                # 环境变量样例（仅变量名，无真值）
├── src/churn_labels/
│   ├── build_churn_labels.py   # 标签生成主逻辑 + 命令行入口
│   ├── policy.py               # 天数与 label_reason 取值常量
│   ├── models.py               # S2-CRM 源表与 calib.churn_label 模型
│   ├── analysis.py             # 月度统计 / 分组切分 / 双口径评估
│   ├── config.py               # 环境变量读取与校验
│   └── seed.py                 # 从 fixture 装载虚构数据
├── scripts/build_demo.py       # 离线演示：装载→生成→持久化→统计
├── tests/
│   ├── fixtures/manual_timeline.json   # 10 家企业手工时间线 + 手算标签
│   ├── test_ac1_manual_timeline.py
│   ├── test_ac2_window_open.py
│   └── test_group_split.py
└── docs/口径说明.md             # 口径说明文档（2 正例 + 4 排除 + 统计表）
```

## 安装

```
python -m venv .venv
. .venv/Scripts/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .                 # 以可编辑方式安装包，之后可用 python -m churn_labels
```

## 环境变量

所有环境相关配置只从**环境变量**读取，代码内无口令字面量、无固定回退。变量清单见 [`.env.example`](.env.example)：

- `DATABASE_URL`：SQLAlchemy 连接串；**留空则使用 SQLite 内存库离线运行**。
- `DATA_CUTOFF`：可选的 ISO 日期；留空时由源数据中最新事件自动推导。
- `RANDOM_SEED`：分组切分的随机种子，默认 42。

如填错日期格式会在启动时立即报错退出，不会静默降级。

## 运行与测试

离线演示（装载 10 家虚构企业 → 生成标签 → 写入 calib.churn_label → 打印月度统计、双口径评估与全表）：

```
python scripts/build_demo.py
```

也可用命令行入口（离线模式需带 `--demo` 以装载虚构样本）：

```
python -m churn_labels --demo --print
```

单元测试：

```
python -m pytest -q
```

## 标签口径（摘要）

以每个月度快照日为起点、90 天观察窗、到期后 30 天续约宽限期：

- **正例（label=1，流失）**：R1 到期未续（窗内到期且 30 天内无续约，`label_reason=no_renewal`）；R2 员工确认流失（`confirmed_churn`）；注销/迁出（`non_recoverable`，仍记 label=1）。
- **负例（label=0，未流失）**：观察窗内既未到期未续、也无确认流失，`label_reason=negative`。
- **排除（label 为空，不进训练/评估）**：E1 入会 30 天引导期内；E2 快照日会籍已终止；E3 观察窗未结束（`observed_until` 晚于数据截止日）。
- **观察窗**：闭区间 `[snapshot_date, snapshot_date+90 天]`，快照日当天起算、窗外不计；宽限期 `[expiry, expiry+30 天]` 闭区间。
- 同企业多快照全部保留，切分按 `company_pid` 分组避免泄漏。

完整规则、观察窗与边界定义、每月正负样本统计表见 [docs/口径说明.md](docs/口径说明.md)。

## 与 S2-CRM 的对接点

本单依赖 S2-CRM（CRM 核心对象）。仓库内 `crm.company` / `crm.membership` / `crm.renewal` / `crm.churn_event` / `crm.snapshot_company` 为按对接约定编写的**接口桩/数据模型**（见 `src/churn_labels/models.py`）。接入真实 CRM 时，只需让实际库中同名表或视图具备这些字段：

- `membership.end_date`：会籍到期日；
- `renewal.renewal_date`：续约会籍生成日；
- `churn_event.event_date` + `reason` + `confirmed`：员工确认的流失事件；
- `snapshot_company`：每月快照，提供 `joined_at` 与 `membership_active`。

生成脚本对上述表只读，产物写入独立的 `calib.churn_label`，不修改源表。

## 测试与验收

`tests/fixtures/manual_timeline.json` 内置 10 家虚构企业的手工时间线与**手算标签**，`test_ac1_manual_timeline.py` 断言生成结果与之逐行一致（AC1）；`test_ac2_window_open.py` 断言观察窗未结束样本 `label` 为空且不进评估集（AC2）；`test_group_split.py` 断言按企业分组切分无泄漏。口径文档的 2 正例 + 4 排除由 `docs/口径说明.md` 自证（AC3）。
