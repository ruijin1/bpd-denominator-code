# 数据放置说明（请勿将真实数据提交到公开仓库）

本目录用于放置 CHNN site_72 原始导出文件。**这些文件含患者标识，受 CHNN 数据使用协议（DUA）约束，
不应放入公开代码仓库（GitHub/Zenodo）。** 代码本身不含任何患者数据，可单独公开。

## 需要放置的文件

将以下 CSV 放入本目录（文件名需与之一致）：

| 文件名 | 用途 | 关键字段 |
|---|---|---|
| `site_72_admrec.csv` | 病案首页主干 | CaseID, disBPD, Cost, sex, DateOfAdmission, DischargeDate |
| `site_72_admission.csv` | 入院信息 | CaseID, DateOfBirth, BirthWeight, ObstetricEstGAWeeks, ObstetricEstGADays, NeonatalEstGAWeeks, clinicalGAWeeks, Apgar1, Apgar5, TypeOfMultiples |
| `site_72_mother.csv` | 母亲/产前信息 | CaseID, MaternalAge, ART, Chorio, ReceiveAC, ... |
| `site_72_admPE.csv` | 入院危重度 | CaseID, Tscore, AdmissionFiO2, ... |
| `site_72_respsupport.csv` | **呼吸支持事件（未修正日期的原始导出）** | CaseID, Itemid, itemtype, Startdate, Enddate, Expanddays |
| `site_72_BPD.csv` | BPD 自报状态 | CaseID, W36Incubator, W36Box, W36None, ... |
| `site_72_discharge.csv` | 出院去向 | CaseID, Destination, DischargeAgainstMA |

> 说明：`site_72_respsupport.csv` 必须是**日期修正前**的原始导出。第 01 步会依据
> `CORRECTIONS`（按事件主键 Itemid 匹配，不含任何患者标识）把它修正为用于分级的版本。

## 字段 schema 要点

- `CaseID`：婴儿内部标识（本代码只用作分组键，不打印其取值）。
- `Itemid`：呼吸支持事件主键（唯一标识一条事件记录）。
- `itemtype`：呼吸支持方式，取值见 `common.py` 的 `JENSEN`/`WEIGHT` 映射。
- `Startdate` / `Enddate`：事件起止日期。
- `disBPD`：登记表中的二分类 BPD 字段（1=BPD，0=无）。
- `Destination`：出院去向（1=回家，2=死亡，3=姑息，7=转院）。
- `DischargeAgainstMA`：放弃治疗自动出院标记（1=是）。

## 获取数据

数据需经 CHNN 协调中心审批后获取。审批通过后，将导出的 `site_72_*.csv` 原样放入本目录，
并把 `config.py` 中的 `DATA_DIR` 指向本目录即可复现全部数字。
