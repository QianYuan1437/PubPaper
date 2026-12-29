# PubPaper

[控制领域投稿导航](https://qianyuan1437.github.io/PubPaper/) 收录国内会议、国际会议和期刊。每天核对会议届次、初稿日程和期刊投稿资源。投稿前请核对当届通知、期刊指南及最新模板。

## 使用

- 按 `/` 聚焦搜索框。多个关键词以空格分隔，匹配时须全部出现。
- 类型、研究方向、征稿方式、IEEE 条件和收藏可以组合。卡片与表格共享筛选条件，重置时保留视图。
- 地址栏可直接分享，例如 [IEEE 期刊对照表](https://qianyuan1437.github.io/PubPaper/?type=journals&ieee=1&view=table) 和 [CBF 方向](https://qianyuan1437.github.io/PubPaper/?topic=cbf)。旧链接 `#china`、`#ieee-conf`、`#journals`、`#cbf` 仍可使用。
- 收藏列表与手动选择的浅色或深色偏好保存在当前浏览器。分享收藏筛选链接时，收件人看到的是自己浏览器中保存的条目。存储受限时当前页面仍可使用。
- 无需 JavaScript 即可浏览卡片与外部资源。

## 维护与部署

[PubPaper 每日更新与发布](https://github.com/QianYuan1437/PubPaper/actions/workflows/pubpaper.yml) 计划在北京时间每天 07:23 运行，也可从 Actions 的 Run workflow 选择 main 立即运行。检查报告在该次运行的 Summary 中。

自动采集覆盖全部 10 场会议和 11 本期刊。报告逐项列出本次识别的字段，未能确认的资料不会被当作新信息发布。网页保留最近一次确认的同届内容。

| 范围 | 核对来源与更新规则 |
| --- | --- |
| CCC、CAC、CCDC、CPCC | 查专委会目录或固定官网标题核实届次，读取初稿日程、投稿系统、指南与模板。CCC 只读取官网公开数据中的文字，不执行站外脚本。 |
| CDC、CCTA、ACC、ECC | 通过 PaperPlaza、[AACC](https://a2c2.org/events/future-events) 和 [EUCA](https://euca-ecc.org/ecc/) 发现下届域名，再核对站点标题。初稿与联合投稿、终稿分开识别。建设中的新站只展示预览链接。 |
| ASCC、IFAC | 读取 [亚洲控制学会公告](https://www.acacontrol.org/conference/ascc-news) 与 [IFAC 日历](https://ifac-control.org/conferences/)，依实际公布的届次更新。独立站尚未上线时展示主办方公告。 |
| IEEE、Elsevier、Wiley 期刊 | 比对刊名、出版方作者指南、投稿系统标识或登录页刊名，独立核对出版方模板。 |
| 控制理论与应用、控制工程 | 核对编辑部页面、期刊下载区或学校目录。需要验证时不自动登录。 |

- 确认换届后清除旧届日期、模板和投稿链接。只有官方日程可以明确区分初稿和其他类别，且日期唯一，才会写入截止日。日期使用官网的原始日历日，按北京时间再留一个完整自然日后标记已截止。准确时刻、时区、延期及特刊征稿请查官方通知。
- 不能自动读取的图文、验证码、临时故障及未识别版式会导致字段缺失或保留旧值。外链检查仅报告状态。所有来源均未提供有效字段时终止发布。
- 仅当目录有变化时提交 `docs/index.html`。推送网页、脚本、测试或工作流时执行离线测试并发布。定时运行和手动运行还会采集数据。GitHub Pages 由 Actions 直接发布 `docs/`。
- 修改收录范围时同步核对 `scripts/` 下的相应采集器和离线样例。会议卡片的时间说明使用 `data-deadline` 绑定条目标识，`data-year` 标明届次。第一个资源链接必须为官网或主办方公告。

本地使用 Python 3.11 和 `beautifulsoup4==4.14.3`，运行 `python -B -m unittest discover -b -s tests` 测试，运行 `python -B -m scripts.refresh` 采集并写入目录。

本地可在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1 --directory docs`，然后访问 [本地页面](http://127.0.0.1:8000/)。

在 `docs/index.html` 对应分组中复制一条 `.venue-card`，修改名称、简介、征稿方式、时间提示、链接和无障碍名称。表格从卡片构建，无需单独编辑。条目属性如下。

| 属性 | 用途 |
| --- | --- |
| `data-code` | 稳定唯一标识，供收藏使用，不含逗号 |
| `data-entry-type` | 会议 `conference` 或期刊 `journal` |
| `data-status` | 滚动投稿 `open`、按届征稿 `rolling`、征稿待核实 `waiting` |
| `data-topics` | 空格分隔的方向标签，包含 `cbf`、`theory`、`application`、`process` 和 `ieee` 等 |
| `data-search` | 其他搜索词、英文全称与别名 |

增减条目时同步更新 `#summary` 的无脚本文本。自动更新后可在运行报告中复查缺失字段。CCDC、CPCC 和《控制工程》部分公开资料页暂用 HTTP，页面链接提示中会注明。请仅在已确认的官方 HTTPS 系统登录或提交稿件。
