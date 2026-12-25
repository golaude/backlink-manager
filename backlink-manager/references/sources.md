# 外链库核验方法与资料来源

以下为不同批次的历史快照。平台规则、投稿资格、页面与链接属性会随时变化。下列数字是该日快照。

## 2026 年 12 月 22 日全库快照

[全部外链网站](./全部外链网站.csv) 的 5,227 条独立域名记录涵盖上次 5,014 个候选域名，并合并旧版 23 条目录、初查、正式清单和新增线索。历史资料不足的保留域名暂名、待分类和未知字段。初始快照有 953 个暂名和 347 个待分类，旧版投稿无明确项目归属的未算作实绩。GitHub 专题与 Reddit 版块不当作独立网站。

[本次 GitHub 采集](./GitHub目录采集.csv) 含 9 个仓库的 9,942 条解析结果，保留来源、名称、网址、费用和链接线索。按站去重与过滤后从这一批补入 131 个新候选。仓库数据和样本只作线索。另从公开目录表等补录了 8 家。使用 [awesome-submitlist](https://github.com/alvinunreal/awesome-submitlist)、[seo-backlink-directory](https://github.com/foodpm/seo-backlink-directory)、[backlinkflow](https://github.com/imsankz/backlinkflow)、[awesome-directories-list](https://github.com/prajwal89/awesome-directories-list)、[Startup-Launch-List](https://github.com/volodstaimi/Startup-Launch-List)、[awesome-directories](https://github.com/awesome-directories/awesome-directories)、[free-directory-submissions](https://github.com/maxlibin/free-directory-submissions)、[awesome-dofollow-backlink-directories](https://github.com/paulboguta/awesome-dofollow-backlink-directories) 和 [awesome-backlinks](https://github.com/refined-so/awesome-backlinks)。仅提取目录元数据。MEZ 补充数据来自 [mezmer90](https://github.com/mezmer90/saas-directories)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用并对名称和分类作归一化。

- 对 127 家曾观察到普通直链的站点再次读取公开入口和样本，检查网址字段及真实外链，未绕过验证，未进行真实提交。ShipDesk 免费档涉及投票要求，暂停使用，免费入口数从 234 变为 233。可随时用服务查看最新状态。
- [三条件优先队列](./三条件优先队列.csv) 初始 5 家，要求免费档明确提供普通直链、有网址输入框、第三方样本直达产品且未见限制标记。包括 [AI Tool Seekers](https://aitoolseekers.com/submit)、[LaunchFree](https://launchfree.io/submit.html)、[Get Seen](https://get-seen.live/submit)、[OrbLaunch](https://orblaunch.com/launch) 和 [FinderLaunch](https://finderlaunch.com/submit)。申报步骤、人工确认和产品适配另行核实。无意愿修改官网或付费时不走附加条件档。
- [待复核表](./三条件待复核.csv) 保存有网址框及普通链接样本、免费档链接待遇待确认的站点。样本和实投分列。设计站 [DesignMunk](https://designmunk.com/submit/) 的免费档是受限链接，不能用付费样本证明免费档可得普通直链。
- [G2 官方统一平台说明](https://www.g2.com/resources/success/unified-platform-explained) 涵盖 G2、Capterra、GetApp 与 Software Advice。[Capterra](https://www.capterra.com/vendors/) 和 [Software Advice](https://www.softwareadvice.com/vendors/) 供应商入口指向 G2 申请。[G2 审核规范](https://documentation.g2.com/help/docs/finding-or-listing-a-product-on-g2) 要求先查重、审核、认领。只合并申请，不推断四站同时上线或免费外链待遇。

初始质量评级以可验证的垂直受众、收录规则与公开样本为据，无访问量或权威评分背书。优先分采用加分和扣分。高质量加 40，中等加 15，已有有效项目加 35，公开样本加 10，普通直链样本加 10，满足三项加 10，可自动加 8。失效扣 18，受阻或失败扣 8，未核验或超过 90 天扣 10。最低为零。该分数只用于投递次序。更新后的平台以本机渠道库为准。

## 2026 年 12 月 21 日历史核验

首轮来源有 12 个 GitHub 仓库，提取 11,268 条原始记录，清理后留下 3,159 个新候选主域名。此后从更多开源合集和公开目录补查。前一批筛查了 4,327 个独立域名，新增 138 家。补查后共筛查 5,014 个独立域名，累计新增 189 家，加上原有 45 家共 234 家有免费路径。原 202 条复核和首次 52 站初查另存为历史快照，重复出现的域名不再加计。免费档既含直接发布，也含普通排队。

### 补充复核

- 读取 [Alexander Tkachenko 的目录资料表](https://media.atkachenko.com/directories/directories.csv) 的 3,420 行，编号 TK。与候选库比对并初筛后，保留 685 个新域名。另从官方资料发现 2 个新域名，共补查 687 个。对 234 个旧域名也尝试了资料表里的其他入口，并在有线索的网站继续查定价、表单和公开样本。表中“官方”指通过站方页面单独发现的候选。
- 本轮从新旧候选合计补入 51 家，详见[补充验证表](./补充验证.csv)。核验明细中的“本次新增”累计包含前一批和本次补充。候选仅用于追溯，不直接推荐。纯自动任务优先查[免登录接口](./免登录接口.csv)并按项目筛选。
- [PostLaunchKit](https://postlaunchkit.com/for-agents/)、[LaunchSignal](https://launchsignal.ai/docs/api) 和 [NeuronFeed](https://neuronfeed.com/agents/submit) 有免登录送审接口。接口测试使用公开只读数据和模拟提交回执。收件、编辑批准和验证实际外链分开统计。榜单、目录和可提交的渠道存在重叠，不累加。
- 免费申请也可能需账号、编辑审核、排期或符合特定行业。发现禁止代投的条款就跳过。可填表、免账号、确认有公开链接、实测自动投递成功分别记录。筛选条件不足以证明高质量或搜索排名提升。付费、需强制交换链接、缺证据的站点均不计入补充验证表。

- 先去重，再只读访问公开入口。按可用线索补查首页、定价、表单和产品样本。200 表示获取了页面，不代表可免费发布。异常、空页面、跨域跳转、登录或动态加载会影响自动读取。首次状态和补查结论可能不同。unsafe_url 表示地址校验未通过，没有请求相应地址。
- 本次新增逐家保留官网入口、免费规则页、公开样本页、实际链接目标、链接标记、适用范围和提交建议。排除已发现的付费限定、强制互链、无关广告、停运、低质量堆链等。免费档可见不保证最终免费获批、可自动提交、链接长期存在或有搜索流量。样本是第三方既有记录，通常无法确定其套餐。这里没有实投成功率、域名权威评分或流量审计。
- 普通直链是该链接未见限制标记。nofollow 表示搜索引擎不跟随提示，ugc 表示用户发布内容，sponsored 表示推广。不能仅凭普通链接判断平台价值。优先受众匹配、有使用场景、已有类似作品且官网可达的站点。可见网址输入框不能排除后续登录、验证和付费墙。
- 自动提交先查当日官方说明。CurlShip 的[免费接口](https://curlship.com/agents.md)省略套餐字段，[免费样本信息](https://curlship.com/api/listing/3549)可与[公开页](https://curlship.com/l/3549)对照。AZN8 有[开发文档](https://azn8.com/docs/agents)，需要完成邮箱验证并取得密钥。不要把程序接口、审核通过、实际官网外链混为一项。
- 筛选表只为已采用的平台列出入口。没有通过筛选的记录保留域名、访问结果和发现来源。对其他线索，先查官网，再决定是否扩大使用。筛选表记录本批次结果，后续平台修订见当期清单。

优先试投表是免费平台表的子集。入表时同时看到网址输入框和普通直链样本。实际投递按受众匹配度调整先后，不推断表单无需登录或免费档必然提供同样链接。

## GitHub 专题投稿

3,045 条均属于 github.com 这一个网站。每行是不同仓库，供匹配特定技术或领域的项目参考。专题需要维护者审核，不属于正式免费平台，无法保证允许商业自荐。此表不执行发布操作。

- 数据来自 [GitHub 仓库检索](https://github.com/search?type=repositories&q=awesome-list)与 [Ecosyste.ms 专题索引](https://awesome.ecosyste.ms/)。按仓库去重，排除明确归档、停止收录、派生仓库和明显异常内容。筛选近两年有过推送、至少 25 次收藏及 2 个派生仓库的项目。另收近一年仍推送且至少 10 次收藏及 4 个派生仓库的小众专题。收藏反映关注度，派生表示他人建立了独立副本。
- 从公开说明中提取贡献指南、征集新增资源或提交修改的线索，要求正文中能找到至少两个不同站外主机名的链接示例。规则为自动识别，可能只接受修正或指定类型的贡献。记录行号指说明文件快照，不一定与当前版本一致。样本是仓库中出现的网址，没有逐一复测目标可访问性。推送时间也可能来自自动更新，正式投稿前核对近期接受的同类记录。
- 说明文件部分使用索引快照。元数据来源和说明快照日分列。只保留网址、统计值及自行归类的元数据，不复制项目说明全文。对来自 [Ecosyste.ms](https://ecosyste.ms/) 的数据做了筛选、去重、分类与补充。专题表以 [知识共享署名－相同方式共享 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 提供，各项目内容保留原有许可。

## 候选发现来源

下列编号对应筛选表中的发现来源。每个平台能否发布以官方规则和公开样本为准。旧版清单参考 [Backlink Pilot](https://github.com/s87343472/backlink-pilot)。工作步骤参考 [X 实操文章](https://x.com/sujingshen/status/2112061360708403397) 和 [微信实操文章](https://mp.weixin.qq.com/s/I5noP82AYSN6HRrvYOxMNg)。

- G01 · [alvinunreal/awesome-submitlist](https://github.com/alvinunreal/awesome-submitlist/blob/6a041808a57526112a4ba4c5f8944fda8d1c9886/data/destinations.json)
- G02 · [foodpm/seo-backlink-directory](https://github.com/foodpm/seo-backlink-directory/blob/ae2de3bccc7906c2508034a03b943b61f38b91f5/README.md)
- G03 · [imsankz/backlinkflow](https://github.com/imsankz/backlinkflow/blob/b312c9e83b6f6e9b4fd012bc5eb505a7062dde7d/data/directories.yaml)
- G04 · [prajwal89/awesome-directories-list](https://github.com/prajwal89/awesome-directories-list/blob/d088b826e15cc6080615a58a3eac743ac7b8277c/data/directories.csv)
- G05 · [paulboguta/awesome-backlink-directories](https://github.com/paulboguta/awesome-backlink-directories/blob/7c96e7229c59719a442730dd9f3b60f026eb80c6/README.md)
- G06 · [volodstaimi/Startup-Launch-List](https://github.com/volodstaimi/Startup-Launch-List/blob/baab1a636451433e20eb93a53d324dfa41ffe3d8/data/directories.csv)
- G07 · [submit-directories/awesome-startup-directories](https://github.com/submit-directories/awesome-startup-directories/blob/6ff5a6fab2015aa537cd568a420888e662026189/README.md)
- G08 · [andrew-whitefield/saas-directories-list](https://github.com/andrew-whitefield/saas-directories-list/blob/03dd89e58f12983bcd7eff843011638b271d965e/README.md)
- G09 · [mmmmingos/where-to-submit-your-startup](https://github.com/mmmmingos/where-to-submit-your-startup/blob/3d56c389bb3928da35eb844202fc930bd20acf15/README.md)
- G11 · [flaqai/backlink_skills](https://github.com/flaqai/backlink_skills/blob/72fd587263f318f32aa596f63e401a7e4dbc5e8e/Free-backlink-list.md)
- G13 · [avinash201199/Awesome-Startup-Launch](https://github.com/avinash201199/Awesome-Startup-Launch/blob/5869597a71f73229cf2e068268a583353ffa2b5c/README.md)
- G14 · [awesome-directories/awesome-directories](https://github.com/awesome-directories/awesome-directories/blob/88a006f504ba8a675947b52ddaf61cc48897ac1f/supabase/seeds/directories.json)
- MAX · [maxlibin/free-directory-submissions](https://github.com/maxlibin/free-directory-submissions/tree/616f5faee5beee9050783af590ab24de433565a6)
- OI · [oiov/backlink-submission-kit](https://github.com/oiov/backlink-submission-kit/tree/9f796c5987c618fd6e5b97cd797ef69a0f92d19d)
- KI · [kites-dev/awesome-ai-directories](https://github.com/kites-dev/awesome-ai-directories/tree/e076d02a74e5d62143c20224a7d245864242e6a1)
- SD · [submitdirectories/submitdirectories](https://github.com/submitdirectories/submitdirectories/tree/0db5d790ea21dbed8a47bb7bf19db9bc3d9903d7)
- VK · [0xvibly/awesome-launch-directories](https://github.com/0xvibly/awesome-launch-directories/tree/f0376e26399580a05c3e56bd80253f3e31deedcd)
- CN · [ningshenlo/awesome-product-submission-sites](https://github.com/ningshenlo/awesome-product-submission-sites/tree/2a8311efbb6256c8eaf911459eed04c66dbd387b)
- MEZ · [mezmer90/saas-directories](https://github.com/mezmer90/saas-directories/tree/6e4ceb73db796261b2103f6abe169e1ba2099e6a)
- IH · [zhugezifang/indie-hackers-guide](https://github.com/zhugezifang/indie-hackers-guide/tree/7c4eb0f3de561767fd5e0844e7427adda2af89d7)
- TR · [truvery/ai-tool-directories](https://github.com/truvery/ai-tool-directories/tree/1910c195d38b8dd5b5a6e49c3f6e7cad7b8cf687)
- SH · [sherotree/free-backlink-sources](https://github.com/sherotree/free-backlink-sources/tree/5bbd75c3e0fea76f83c8be59930e7317d2f02a16)
- AZl、AZs、AZp · [AZN8 已上线、已投和待查记录](https://azn8.com/agent-directories)
- R88 · [R88Z](https://r88z.com/)
- LC · [Linkcost](https://www.linkcost.app/free-links)
- OP · [Outrank](https://www.outrank.so/directories)
- [ARUNAGIRINATHAN-K/awesome-ai-agents-2026](https://github.com/ARUNAGIRINATHAN-K/awesome-ai-agents-2026)
- [EinGuterWaran/awesome-free-seo-backlinks](https://github.com/EinGuterWaran/awesome-free-seo-backlinks)
- [JefferyLee/awesome-vibe-coded-apps](https://github.com/JefferyLee/awesome-vibe-coded-apps)
- [LearnPrompt/awesome-seedance](https://github.com/LearnPrompt/awesome-seedance)
- [Maimuzamilhu/awesome-grok-bot-templates](https://github.com/Maimuzamilhu/awesome-grok-bot-templates)
- [Neeeophytee/awesome-ai-workflows](https://github.com/Neeeophytee/awesome-ai-workflows)
- [T-Zevin/Awesome-Codex-Pets](https://github.com/T-Zevin/Awesome-Codex-Pets)
- [avinash201199/Awesome-Startup-Launch](https://github.com/avinash201199/Awesome-Startup-Launch)
- [awesome-directories/awesome-directories](https://github.com/awesome-directories/awesome-directories)
- [best-of-ai/ai-directories](https://github.com/best-of-ai/ai-directories)
- [emptymalei/awesome-research](https://github.com/emptymalei/awesome-research)
- [emreerdendev/Resource-Base](https://github.com/emreerdendev/Resource-Base)
- [fmerian/awesome-developer-first-channels](https://github.com/fmerian/awesome-developer-first-channels)
- [kraayenjon/awesome-jev](https://github.com/kraayenjon/awesome-jev)
- [mechko/awesome-maintainer-funding](https://github.com/mechko/awesome-maintainer-funding)
- [nejib1/Free-LLM](https://github.com/nejib1/Free-LLM)
- [rdmgator12/awesome-claude-plugins](https://github.com/rdmgator12/awesome-claude-plugins)
- [theshubh77/awesome-saas-directories](https://github.com/theshubh77/awesome-saas-directories)
- [ugurkocde/AwesomeIntune](https://github.com/ugurkocde/AwesomeIntune)
- [ummydev/awesome-ai-games](https://github.com/ummydev/awesome-ai-games)
- [web-casa/Awesome-DeepSeek-Harness-Plugins](https://github.com/web-casa/Awesome-DeepSeek-Harness-Plugins)
