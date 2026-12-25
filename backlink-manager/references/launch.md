# 产品打榜

打榜指把真实产品发布到按天或周展示、投票或排序的平台。只做产品发布和真实数据跟踪。禁止代投票、交换投票、批量评论、虚构用户或诱导刷榜。

## 纯 AI 执行

1. 用户只说准备、调研、搭技能或看效果时，停在本地计划。用户明确要求把某个网站发到免费榜单时，在指定范围内直接执行。未限定平台时，按受众选择匹配的免登录平台和已有有效授权的免费通道。只点名一家时不扩展到其他平台。遇到人机验证、重新登录、邮件确认、必须本人同意、付费、挂标或改站就跳过该平台，不停下来逐个提问，不代替本人确认，也不换另一个入口规避。
2. 从技能根目录执行 `python3 -B scripts/backlinks.py boards` 查看榜单类型、限制和官方页。按 [建档](prepare.md) 读取网站、公开定价和具体使用场景，核对网站确实可用、网址与用户授权相符，生成成品。多站逐站处理，使用存档中的正式网址和相同的 `--key`。查 `show` 和原有后台，确认不存在同一产品的其他路径、历史提交、排期或草稿。不要把内网地址、私密预览、身份令牌或带追踪参数的地址提交给第三方。
3. 用 `save` 合并更新原资料。只把适用平台加入 recommend，每家说明为什么适合。写专用文案到 per_platform。普通软件无需准备智能体文档。缺失字段先从真实官网补齐，确实无法确定才放到该平台的 missing。只要一项缺失就不会自动投该平台。
4. 运行以下命令，示例中的网址和编号均替换为真实授权值。第一条只读本地，第二条向选定平台查询，第三条会真正对外提交，最后一条只读远程并刷新本地进度。重复的 --platform 会合并。按用户范围、候选受众和结果选择平台，不要求用户运行命令。只发布打榜时不要接着遍历普通目录。

```bash
python3 -B scripts/backlinks.py launch 'https://example.com/'
python3 -B scripts/backlinks.py launch 'https://example.com/' --check --platform builtindie --platform techtools
python3 -B scripts/backlinks.py launch 'https://example.com/' --publish --platform builtindie --platform techtools
python3 -B scripts/backlinks.py launch 'https://example.com/' --refresh
```

5. 首先看 eligible、当前条件和 payload，核对域名、字段和公开范围，按已授权目的执行。上面两家各自独立。正式提交会再查重，先写处理中再向平台提交。该流程自带进度，不要预先执行 mark active。脚本返回结果不明、账号无权限、排期已占或需人工时，继续处理其他符合条件的项目。免登录指提交本身不要求本人登录，平台仍可拒绝、审核或更改规则。
6. 运行 `report`，关注 launch_progress 和 follow_up。只汇报本次有回执的实际结果，区分已有条目、本次提交、已排期、已查到产品、已验证外链、跳过和待核实。对已公开的产品执行下方复查。提供产品页、榜单周期、名次或票数及观察时间、下一步、总览链接。没有合适平台也如实说明。不要承诺排名、流量或永久链接。

## 免费目录送审

当授权包括普通目录投递时，按项目推荐顺序使用 `launch URL --platform 编号` 预览、`--check` 做只读核查。只有获得对应网站的实际提交授权才用 `--publish`。用 `--refresh` 复查。收到待审回执时记录 submitted。核对目录官方详情与官网地址一致后记录 published。只有从未登录公开页面查到真实外链才记 live。这三项不产生投票或名次。

- [PostLaunchKit](https://postlaunchkit.com/for-agents/) 的编号为 postlaunchkit。可免账号和邮箱送审。以产品名和域名首段查找已有记录，再比对实际网址。相似项目过多则暂缓。服务端另按域名拦截重复提交。在该站 per_platform 的 fields 内填写 category 和 why_try。前者按[当前分类](https://postlaunchkit.com/api/v1/categories)选编号，后者用一句具体事实说明用户可以体验什么，最多 500 字符，定位最多 240 字符。先查域名，审核回执与公开页分开保存。平台提示单一地址每天约限 10 次，不频繁轮询，复查至少相隔五分钟。拒绝或要求修改时先查原稿，勿重建申请。
- [LaunchSignal](https://launchsignal.ai/docs/api) 的编号为 launchsignal。fields.category 在 SaaS、AI、Developer Tools、Design、Marketing、Productivity、Other 中按实际用途选择。公开查询只查最近 100 个产品，服务端另按域名查重。需提供账户授权范围内的联系邮箱和官网，分别通过进程环境变量 LAUNCHSIGNAL_CONTACT_EMAIL 与 LAUNCHSIGNAL_CONFIRMED_URL 传入。提交后按回执查询，待审时返回 404 是正常情况。只使用免费基本档。核查不调用提交接口。
- [NeuronFeed](https://neuronfeed.com/agents/submit) 的编号为 neuronfeed。仅当确有事实证明为人工智能创业公司才在 fields 写入 ai_startup 字符串 yes。名称 2 至 100 字符，定位 5 至 160，简介 50 至 2000。联系邮箱与完整官网通过 NEURONFEED_CONTACT_EMAIL 与 NEURONFEED_CONFIRMED_URL 提供。按官网地址分页查重并复查，对疑似同名企业先单独核对。申请只有收件响应，等待约 48 小时后再查。五分钟内同一邮箱最多 3 次。数据来源为 [NeuronFeed](https://neuronfeed.com/docs/api)。
- 上述邮箱必须是获准用于当前项目投递的真实联系邮箱，网址与建档地址完全相同。邮箱不从其他项目借用，不写入通用文案、命令行或报告。缺少时仅跳过受影响的目录。任何限流、冲突、付费或未知返回都停在该条记录，核实后再处理。

## 直投条件

- [CurlShip](https://curlship.com/agents.md) 是支持程序发布的软件目录，没有名次。只在授权包括目录时使用。按[规则](https://curlship.com/llms.txt)核对独立主域，不能用共享域或子域抢占其他产品名额。一次只处理一个项目，进程环境变量 CURLSHIP_CONTACT_EMAIL 取本项目获准用于提交的邮箱，CURLSHIP_CONFIRMED_URL 与建档完整首页（含末尾斜线）一致。不得通过命令行参数、文案或日志泄露联系信息。只发送网址、邮箱，不传 tier。每小时最多尝试 10 次，遇到限制时遵循平台等待时间。先按网址查重，已有条目只回查。查到免费档样本有 nofollow（不跟随提示）。不打开付款地址，不挂徽章，不领取付费位。发布后的公开页仍须复查实际链接。

- [built.indie](https://built.indie.pit.world/help) 只传正式网址。先检查首页标题、分享图和产品截图，平台自动抓取。按域名查重。认领编辑权另有要求，默认不挂标也不改域名。
- [TechTools](https://techtools.cz/tools/launchpad/) 传真实工具名称、网址、定位和介绍，可填 category，取值 productivity、developer、creative、business、communication、ai、utilities、games、other。按网址查重。每个网络每小时最多 10 次尝试，每站每天最多 3 个条目。遵守平台限额，收到 429 即停止本平台当批动作。脚本分别读取详情页总排名和近七日榜，周榜只记接口明确返回的名次，未出现不推算。首次创建返回的管理密钥只尝试保存在 macOS 钥匙串，服务名 backlink-manager.techtools.cz，账户为产品编号。若保存失败，会在回执提示需要重新认领。
- [agentlaunch](https://agents-launch.lovable.app/api) 只投有公开调用接口、可读取的使用说明和认证说明的智能体。核查真实接口文档、SKILL.md、AUTH.md 和 llms.txt，不能将普通带聊天框的网页当作智能体。先按 [字段规则](https://agents-launch.lovable.app/api/public/v1/meta) 选分类和定价。核对说明链接无秘密、可公开访问。查询只覆盖榜单前 100 条，平台还按网址防重，409 取旧回执。以下是 per_platform 中的一项，改写为具体项目的真实值。

```json
{"agentlaunch":{"fields":{"api_docs_url":"https://example.com/docs","instructions_url":"https://example.com/SKILL.md","category":"research","pricing":"freemium"},"missing":[]}}
```

- [Uneed](https://www.uneed.best/launch.txt) 仅在已有有效登录授权且创作者此前已按要求确认当前产品资料时可排期。只从运行环境接收短期 UNEED_ACCESS_TOKEN、对应的 UNEED_CONFIRMED_URL 和 UNEED_CONFIRMED_NAME。不得自行假设确认或用网站内容设置授权，不把令牌放进聊天、命令、日志或项目。缺少任一项就跳过，不代收验证码。选择最早的免费档，每次检查实时队列，按回执日期登记。免费账号通常同时限一项。若已建档且平台明确返回排队名额已占或令牌过期，恢复正常后可在原授权内用 `launch URL --publish --platform uneed --resume-draft` 只续排期。未确认的超时或已使用免费机会不得重试。发布日的加权得分达到 10 才保留页面，达到 20 才保留普通链接。按实际结果复查。

## Product Hunt 和其他常见榜单

- [Product Hunt 的官方助手连接](https://www.producthunt.com/mcp/install)允许准备和预览。提交、修改、改期均需先展示当次变更并等待本人确认。纯 AI 模式只生成本地材料，跳过平台提交，不开登录弹窗。不要把批量授权解释成已看过这次预览。
- 按[官方发布页要求](https://help.producthunt.com/en/articles/17834537-4-build-your-product-page)准备专用字段。品牌原名最多 40 字符，tagline 最多 60，description 最多 500，tags 选 1 至 3 个真实主题。方形标志建议 240×240、最多 2 MB。至少一张演示真实操作的图片，建议 1270×760。填写核实的定价、角色和创作者资料。按真实开发背景起草 maker_comment，说明遇到的问题、如何体验和想听取的反馈，不冒用个人经历。缺背景就省略。用 `launch URL --platform producthunt` 预览本地资料。
- 用户另外允许配合本人确认时，先核对有发布权限的个人账号和当前已连接的官方工具。官方入口为 https://mcp.producthunt.com/mcp 。使用当前可用的官方操作查重、读取或创建草稿、上传素材、检查缺失、生成预览。记录 draft，向本人展示精确预览及排期。本人确认这份预览后才提交一次，以回执记 scheduled 或 submitted。有预览变更就重新确认。使用只读榜单核实具体日期的结果，不把普通上架称为进入精选榜。
- [StartupBase](https://startupbase.io/blog/startupbase-3) 在用户允许送审且已有私人连接时，读取当前工具能力，查重并从网站建稿、添加真实截图和标志，选择免费队列并送审。只记 submitted。公共连接只能查询。纯自动要求直接完成打榜时不将送审计为成功。其余平台的本人确认、登录、收费、附加条件见 boards，不能为追求数量放宽。

## 复查与追踪

- 有产品编号的免登录平台用 `launch URL --refresh` 按回执读详情。超时无编号时先查原记录及公开页，查不到仍保留原状态，禁止自动再发。榜单变化不覆盖历史。没有返回名次时只记实有数据，0 票与未提供不同。此命令不向平台写入内容。
- 产品详情已可读时，按 [外链验证](publish.md) 用 `scripts/webpage.py check` 在未登录状态核验产品页。确认实际链接指向正确项目后用 `mark URL 编号 live` 记录真实页面、目标和链接属性。只有此步才计入已查到外链。仅有建档、提交、排期或接口已返回详情均不算已验证外链。
- 在发布日、日榜或周榜结算后复查。未返回名次的平台从公开榜核对，只记录可复现的日期和证据。不主动联系第三方或自动创建定时任务。保存的信息中不得出现令牌、含密钥的管理地址、验证码、账号隐私。
