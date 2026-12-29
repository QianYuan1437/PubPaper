# PubPaper

[控制领域投稿导航](https://qianyuan1437.github.io/PubPaper/) 收录国内会议、国际会议和期刊。目录由人工维护，部分会议的初稿截止日每天自动同步。投稿前请核对当届通知、期刊指南及最新模板。

## 使用

- 按 `/` 聚焦搜索框。多个关键词以空格分隔，匹配时须全部出现。
- 类型、研究方向、征稿方式、IEEE 条件和收藏可以组合。卡片与表格共享筛选条件，重置时保留视图。
- 地址栏可直接分享，例如 [IEEE 期刊对照表](https://qianyuan1437.github.io/PubPaper/?type=journals&ieee=1&view=table) 和 [CBF 方向](https://qianyuan1437.github.io/PubPaper/?topic=cbf)。旧链接 `#china`、`#ieee-conf`、`#journals`、`#cbf` 仍可使用。
- 收藏列表与手动选择的浅色或深色偏好保存在当前浏览器。分享收藏筛选链接时，收件人看到的是自己浏览器中保存的条目。存储受限时当前页面仍可使用。
- 无需 JavaScript 即可浏览卡片与外部资源。

## 维护与部署

[PubPaper 每日更新与发布](https://github.com/QianYuan1437/PubPaper/actions/workflows/pubpaper.yml) 计划在北京时间每天 07:23 运行，也可从 Actions 的 Run workflow 选择 main 立即运行。检查报告在该次运行的 Summary 中。

- 每天读取 CDC 单投、CCTA 全文、ACC 初稿和 ECC 论文的当届官网日程，忽略已删除的旧日期。官网显示的日期不做时区换算，超过日期一个完整自然日后才标为已截止。仍请核对官网的截止时刻、时区与延期公告。
- 日期不唯一、届次不符或访问失败时保留该项原文。全部来源均不可用时任务失败，线上页面保持原样。外链按地址去重检查，遇到验证或访问限制仅在报告中提示。
- 日期或状态发生变化才提交 `docs/index.html`。工作流直接部署 `docs/` 到 GitHub Pages。向 main 推送页面、脚本、测试或工作流改动时只运行测试和发布，无需依赖外站。
- 换届时手动核实并更换卡片的第一个官网链接、相关资源、`data-year` 与原有提示，保留 `data-deadline`，在 `scripts/refresh.py` 核对栏目名与选择器，并更新 `tests/` 的样例。其他会议和期刊仍由人工维护。

本地使用 Python 3.11 和 `beautifulsoup4==4.14.3`，运行 `python -B -m unittest discover -b -s tests` 测试，运行 `python -B scripts/refresh.py` 检查外链并写入日期。

本地可在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1 --directory docs`，然后访问 [本地页面](http://127.0.0.1:8000/)。

在 `docs/index.html` 对应分组中复制一条 `.venue-card`，修改名称、简介、征稿方式、时间提示、链接和无障碍名称。表格从卡片构建，无需单独编辑。条目属性如下。

| 属性 | 用途 |
| --- | --- |
| `data-code` | 稳定唯一标识，供收藏使用，不含逗号 |
| `data-entry-type` | 会议 `conference` 或期刊 `journal` |
| `data-status` | 滚动投稿 `open`、按届征稿 `rolling`、征稿待核实 `waiting` |
| `data-topics` | 空格分隔的方向标签，包含 `cbf`、`theory`、`application`、`process` 和 `ieee` 等 |
| `data-search` | 其他搜索词、英文全称与别名 |

增减条目时同步更新 `#summary` 的无脚本文本。外站换届后，请复查带年份的地址及模板格式，并更新涉及的卡片说明。部分出版社可能要求浏览器验证。CCDC 和 CPCC 的公开信息页面在本次检查中出现 HTTPS 证书错误，目录中仅会议介绍与指南使用其 HTTP 页面。两者的投稿系统均直接链接至 [中国科学院数学与系统科学研究院 CMS](https://cms.amss.ac.cn/)。请在确认官方 HTTPS 地址后再登录。
