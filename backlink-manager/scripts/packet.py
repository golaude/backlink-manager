"""Assemble selected listing fields from reusable copy and per-channel drafts."""

from library import BASE, read_json

SAMPLES = BASE / "references/samples.json"
VARIANTS = {
    "neuronfeed": "medium",
    "launchsignal": "medium",
    "startupbuffer": "medium",
    "orblaunch": "medium",
    "tooltrove": "long",
    "launchingnext": "long",
    "justhunt": "medium",
    "hunt0": "long",
    "producthunt": "medium",
    "techtools": "medium",
    "agentlaunch": "medium",
    "finderlaunch": "medium",
    "alternativeto": "long",
    "saasworthy": "medium",
    "uneed": "short",
    "devhunt": "medium",
    "buildvoyage": "medium",
    "saasplace": "medium",
    "lifto": "medium",
    "sustainabilitysoftwares": "long",
    "pitchwall": "medium",
    "startupbase": "medium",
    "aigc-cn": "long",
}
CHECKS = {
    "hiveindex": "免费档最多两个主题。不投普通软件或预约页，核对外链落到自有站还是第三方社群。",
    "buildvoyage": "核对作者身份与真实技术，邮箱确认后再补截图。无需注册。",
    "unita": "登录后复核免费条件，仅提交获授权的真实社群。确认链接指向项目官网。",
    "saasplace": "定位写实际用途，避免空泛宣传。人工审核通常在3个工作日内。",
    "lifto": "先核对首款产品免费资格，每天最多10个免费名额，跳过延长置顶的付费选项。",
    "sustainabilitysoftwares": "选 Free submission，跳过收费快审。以可验证信息说明工具用途与成效。",
    "producthunt": "只准备预览。官方要求本人确认此次预览再提交，纯 AI 跳过。",
    "builtindie": "改用 launch 走免登录接口。用正式网址，平台自动抓取首页。",
    "techtools": "改用 launch 先查重，发布后保存公开结果并复查总榜。",
    "agentlaunch": "只收可通过程序调用的智能体。改用 launch 并核对文档。",
    "finderlaunch": "AI 可生成载荷，按官方指南展示并等本人确认，纯 AI 跳过。",
    "startupbuffer": "核对业务邮箱和截图，介绍用 3 至 4 句，不选付费推广",
    "launchingnext": "只从获准使用的资料取联系人、项目阶段和预算，跳过加速",
    "justhunt": "检查方形标志、至少 1 张截图与发布日期",
    "hunt0": "检查标志、至少 1 张截图，选择普通免费排期",
    "uneed": "用 launch，只走已确认的产品和会话。免费排期需复查保留条件。",
    "productfinder": "检查网站自动提取内容，保留免费审核",
    "alternativeto": "确认账号邮箱已验证、软件适用平台和许可证，不按定价猜许可证",
    "saasworthy": "查重，核对供应商与业务类别",
    "aitoolnet": "确认是实际人工智能工具，先查重，选 START",
    "tooltrove": "核对至少 2 张截图、使用人群、痛点和功能",
    "uidiscovery": "检查正式页面，说明可供他人参考的设计细节",
    "designmunk": "确认提交人信息，选择 Standard 免费档",
    "startupeurope": "核对欧洲企业资格及真实地点",
    "aifindy": "按西语读者改写简介，列出实际支持的语言，选 Gratis",
    "ailib": "选 Free placement，核实英文或俄文材料与行业分类",
    "aitoolsup": "从 Free 跳到单独的免费表单，配图不超过10 MB，如需付款立即退出",
    "poweredbyai": "复核自动提取内容与方形标志，只有出现 Free Plan 才继续",
    "nextool": "定位 Submit for Free Review，跳过前面的推广选项",
    "toolscout": "先查重，开源仓库走专门入口，标准收录无需加速",
    "apprater": "核实支持平台与可用阶段，在预约期只交可访问的预约链接",
    "tenwords": "用一句英文说明具体用途，以邮件公开归档核验",
    "pitchwall": "选择 Free Launch，确认可以等待至少30天",
    "startupcollections": "插队和赞助选 No，核实最终目标确实是本项目",
    "startupranking": "先搜现有公司及官网，浏览器访问验证交给本人，不购买快审",
    "startupbase": "普通排队不加徽章，未通知发布日期前不填写排期",
    "unloc": "单行描述、一个分类，验证交给本人，跳过竞价与可选订阅",
    "websitehunt": "只推荐可直接使用的独立网站，选择 Free Queue",
    "whatlaunched": "Standard Launch 等待较久，先核实当期的免费名额和日期",
    "bizmenia": "核对企业归属及同一账户是否已有商家，免费只建一家",
    "jayde": "检查企业邮箱、行业、地区及商家重复记录，简介不能放网址",
    "aigc-cn": "核对真实备案号与邮件发送授权，先检查新收录列表",
    "aigclist": "核对账号剩余免费次数（共5次）及同产品重复记录，不挂标",
    "ababtools": "只投独立作品，介绍约30字且不含网址，提交码由本人保留",
    "devhunt": "仅免费建档，核对截图和标志，跳过49美元发布周",
}
EXTRAS = {
    "postlaunchkit": ["category", "why_try"],
    "launchsignal": ["category"],
    "neuronfeed": ["ai_startup"],
    "agentlaunch": ["api_docs_url", "instructions_url"],
    "buildvoyage": ["tech_stack"],
    "hiveindex": ["active_members"],
    "sustainabilitysoftwares": ["audience", "benefits"],
    "alternativeto": ["platforms", "license"],
    "tooltrove": ["audience", "problem"],
    "launchingnext": ["stage"],
    "hunt0": ["launch_week"],
    "justhunt": ["launch_date"],
    "apprater": ["platforms", "stage"],
    "aigc-cn": ["icp"],
    "aifindy": ["languages"],
}


def adapt(kit, code, local):
    fields = {
        k: kit[k]
        for k in ("name", "pricing", "categories", "features", "media", "tags")
    }
    title = kit["tagline"]
    if code == "tenwords" and len(title.split()) > 10:
        title = kit["tagline_short"]
    if code == "saasplace" and len(title) > 60:
        title = kit["tagline_short"]
    if code == "justhunt" and len(title) >= 60:
        title = kit["tagline_short"]
    fields.update(tagline=title, description=kit[VARIANTS.get(code, "short")])
    for key in EXTRAS.get(code, []):
        fields[key] = kit.get(key)
    fields.update(local.get("fields", {}))
    if code in {"saasplace", "hiveindex"}:
        fields["categories"] = fields["categories"][:2]
    if code == "poweredbyai":
        fields["tags"] = fields["tags"][:3]
    if code == "unloc":
        fields["categories"] = fields["categories"][:1]
    if code == "hunt0":
        fields["categories"] = fields["categories"][:3]
    if code == "startupbuffer":
        fields["tags"] = fields["tags"][:8]
    return fields


def checks(code, fields):
    result = [CHECKS[code]] if code in CHECKS else []
    if code == "producthunt":
        if (
            len(fields["name"]) > 40
            or len(fields["tagline"]) > 60
            or len(fields["description"]) > 500
        ):
            result.append("名称最多 40 字符，标题 60，介绍 500，按真实含义重写")
        result.append("选 1–3 个主题，准备方形标志和至少一张产品演示图")
    if code == "launchingnext":
        if not 5 <= len(fields["tagline"].split()) <= 8:
            result.append("将标题改为 5 至 8 个英文单词")
        if not 5 <= len(fields["tags"]) <= 10:
            result.append("选取 5 至 10 个精确标签")
        if len(fields["description"]) > 2500:
            result.append("压缩描述至 2500 字符内")
    if code == "tooltrove" and (
        len(fields["description"].split()) < 60 or len(fields["features"]) < 3
    ):
        result.append("确认至少 60 个英文单词与 3 个真实功能")
    if code == "justhunt" and len(fields["tagline"]) >= 60:
        result.append("标题缩短到 60 个字符以内")
    title, description = fields["tagline"], fields["description"]
    if code == "tenwords" and (len(title.split()) > 10 or not title.isascii()):
        result.append("核对是否为不超过10个词的英文说明，保留必要的品牌写法")
    if code == "aigc-cn" and not 16 <= len(title) <= 20:
        result.append("准备16至20字的中文一句话简介")
    if code == "unloc" and (
        len(description.strip()) < 20 or len(description.splitlines()) != 1
    ):
        result.append("描述至少20个字符，写成一行")
    if code == "jayde" and not 20 <= len(description) <= 500:
        result.append("商家简介控制在20至500字符")
    if code in {"ababtools", "jayde"} and any(
        part in description.lower() for part in ("http:", "https:", "www.")
    ):
        result.append("删除介绍中的网址，链接只填在专用字段")
    if code == "buildvoyage" and (
        not 10 <= len(title) <= 80 or len(description.strip()) < 50
    ):
        result.append("产品定位10至80字符，简介至少50字符")
    if code == "saasplace" and len(title) > 60:
        result.append("定位缩短到60字符以内")
    if code == "macappslibrary":
        if len(title) > 80 or len(description) > 400:
            result.append("适用苹果电脑。定位不超过80字符，介绍不超过400字符")
    if code == "thefreshbake" and len(description) > 200:
        result.append("介绍控制在200字符以内，确认收件邮箱属于当前项目")
    if code == "nextweekai" and len(description) > 120:
        result.append("介绍控制在120字符内，检查同一邮箱的免费名额")
    if code == "orblaunch" and (
        len(fields["name"]) > 60 or len(title) < 20 or len(description) < 100
    ):
        result.append("名称最多60字符，定位至少20字符，介绍至少100字符")
    if code == "hiveindex":
        result.append("至少有10名活跃成员，具备真实聊天或论坛功能")
    return result


def next_packet(record, rows, platforms, requested=None):
    ready = [r for r in rows if r["status"] == "ready"]
    kit = record.get("profile", {})
    if not ready:
        return {"site": record["site"], "remaining": 0, "tasks": rows}
    selected = next((r for r in ready if not requested or r["code"] == requested), None)
    if selected is None:
        raise ValueError("指定平台不在待提交队列，请先核对当前状态")
    code = selected["code"]
    from channels import shortlist

    rules = shortlist([code]).get(code, {})
    local = kit.get("per_platform", {}).get(code, {})
    fields = adapt(kit, code, local)
    fields["website"] = record["url"]
    missing = [k for k, value in fields.items() if value is None] + local.get(
        "missing", []
    )
    return dict(
        site=record["site"],
        remaining=len(ready),
        platform=platforms[code],
        fit=selected["note"],
        fields=fields,
        check=checks(code, fields) or [platforms[code]["notes"]],
        missing=missing,
        sample=(
            dict(
                page=rules["sample"],
                target=rules.get("target"),
                observed=rules.get("observed"),
            )
            if rules.get("sample")
            else read_json(SAMPLES, {}).get(code)
        ),
        channel={
            k: rules.get(k)
            for k in (
                "quality",
                "quality_reason",
                "score",
                "reasons",
                "login",
                "price",
                "reciprocal",
                "verification",
                "review",
                "automation",
                "auto",
                "last_status",
                "last_note",
                "live",
                "lost",
                "version",
            )
        },
        source=kit["sources"],
    )
