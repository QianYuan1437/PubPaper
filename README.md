# PubPaper

[控制领域投稿导航](https://qianyuan1437.github.io/PubPaper/) 收录国内会议、国际会议和期刊。目录手工维护，征稿方式用于筛选。投稿前请核对当届通知、期刊指南及最新模板。

## 使用

- 按 `/` 聚焦搜索框。多个关键词以空格分隔，匹配时须全部出现。
- 类型、研究方向、征稿方式、IEEE 条件和收藏可以组合。卡片与表格共享筛选条件，重置时保留视图。
- 地址栏可直接分享，例如 [IEEE 期刊对照表](https://qianyuan1437.github.io/PubPaper/?type=journals&ieee=1&view=table) 和 [CBF 方向](https://qianyuan1437.github.io/PubPaper/?topic=cbf)。旧链接 `#china`、`#ieee-conf`、`#journals`、`#cbf` 仍可使用。
- 收藏列表与手动选择的浅色或深色偏好保存在当前浏览器。分享收藏筛选链接时，收件人看到的是自己浏览器中保存的条目。存储受限时当前页面仍可使用。
- 无需 JavaScript 即可浏览卡片与外部资源。

## 维护与部署

GitHub Pages 直接发布 `main` 分支的 `/docs`。本地可在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1 --directory docs`，然后访问 [本地页面](http://127.0.0.1:8000/)。

在 `docs/index.html` 对应分组中复制一条 `.venue-card`，修改名称、简介、征稿方式、时间提示、链接和无障碍名称。表格从卡片构建，无需单独编辑。条目属性如下。

| 属性 | 用途 |
| --- | --- |
| `data-code` | 稳定唯一标识，供收藏使用，不含逗号 |
| `data-entry-type` | 会议 `conference` 或期刊 `journal` |
| `data-status` | 滚动投稿 `open`、按届征稿 `rolling`、征稿待核实 `waiting` |
| `data-topics` | 空格分隔的方向标签，包含 `cbf`、`theory`、`application`、`process` 和 `ieee` 等 |
| `data-search` | 其他搜索词、英文全称与别名 |

增减条目时同步更新 `#summary` 的无脚本文本。外站换届后，请复查带年份的地址及模板格式，并更新涉及的卡片说明。部分出版社可能要求浏览器验证。CCDC 和 CPCC 的公开信息页面在本次检查中出现 HTTPS 证书错误，目录中仅会议介绍与指南使用其 HTTP 页面。两者的投稿系统均直接链接至 [中国科学院数学与系统科学研究院 CMS](https://cms.amss.ac.cn/)。请在确认官方 HTTPS 地址后再登录。
