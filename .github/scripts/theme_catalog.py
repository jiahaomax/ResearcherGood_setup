"""Build the public gallery from signed ZIPs. Never import or execute theme files."""
from base64 import b64decode, b64encode
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from html import escape
from io import BytesIO
from pathlib import Path
import json
import os
import re
import sys
import urllib.request
import zipfile

from cryptography.hazmat.primitives.serialization import load_pem_public_key
from PIL import Image

REPO = "jiahaomax/ResearcherGood_setup"
BASE = "https://github.com/" + REPO
RELEASES = BASE + "/releases"
KEY = load_pem_public_key(b"""-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEANksnfZgtKgSE/UXItLY8wlOsrS4UwOE/Q4SV//ayjG8=
-----END PUBLIC KEY-----""")
ROOT = Path("themes")
TITLE = "researchgood-themes.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def pretty(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def date(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo, "Time zone missing")
    return parsed.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def text(value):
    return re.sub(r"([\\|*_\[\]!#~])", r"\\\1", escape(value.replace("\n", " ").replace("\r", "")))


def load_zip(path):
    folder = path.parent.name
    require(re.fullmatch("[a-z0-9][a-z0-9-]{0,31}", folder), "Invalid theme ID")
    require(path.stat().st_size <= 64 * 1024**2 + 65535, "Package is too large")
    packed = path.read_bytes()
    with zipfile.ZipFile(BytesIO(packed)) as z:
        require(0 < len(z.comment) < 8192, "Expected a signed publication receipt")
        receipt = json.loads(z.comment)
        # A normal ZIP comment carries the detached catalog signature. Rebuild
        # the original client archive by restoring its zero-length comment.
        end = len(packed) - len(z.comment)
        require(packed[end-22:end-18] == b"PK\x05\x06", "Unexpected ZIP format")
        raw = packed[:end-2] + b"\0\0"
        entries = z.infolist()
        require(len(entries) <= 201 and len({e.filename.lower() for e in entries}) == len(entries), "Duplicate or excessive files")
        require(sum(e.file_size for e in entries) <= 128 * 1024**2, "Expanded package too large")
        require(z.getinfo("theme.json").file_size < 256000, "Manifest too large")
        meta = z.read("theme.json")
        m = json.loads(meta)
        require(m["id"] == folder and re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,4}){2}", m["version"]), "Incorrect folder or version")
        require(set(z.namelist()) == {"theme.json", *m["files"]}, "Unlisted asset")
        require(m["author"].strip() and m["summary"].strip() and date(m["createdAt"]) <= date(m["updatedAt"]), "Missing developer or dates")
        require(m["version"] == receipt["header"]["batch"] and m["updatedAt"] == receipt["header"]["publishedAt"], "Inconsistent batch")
        preview = {}
        for name in ["home", "mono", "thumbnail"]:
            member = "assets/gallery/" + name + ".webp"
            require(0 < z.getinfo(member).file_size <= 4 * 1024**2, "Invalid preview size")
            preview[name] = z.read(member)
            require(digest(preview[name]) == m["files"][member]["sha256"], "Modified preview")
    filename = f"researchgood-theme-{folder}-{m['version']}.zip"
    item = {k: v for k, v in m.items() if k not in {"files", "wallpaper", "schema"}}
    item.update(size=len(raw), sha256=digest(raw), manifestSha256=digest(meta),
                url=RELEASES + "/download/themes-v" + m["version"] + "/" + filename,
                thumbnail="data:image/webp;base64," + b64encode(preview["thumbnail"]).decode())
    return dict(item=item, raw=raw, receipt=receipt, preview=preview, uploaded=digest(packed), filename=filename)


def build():
    require(ROOT.is_dir() and not ROOT.is_symlink(), "Missing themes directory")
    require(not any(p.is_symlink() for p in ROOT.rglob("*")), "Unexpected link in themes")
    packs = {p.parent.name: load_zip(p) for p in sorted(ROOT.glob("*/theme.zip"))}
    require(1 <= len(packs) <= 50, "Invalid number of themes")
    latest = max(packs.values(), key=lambda p: tuple(map(int, p["item"]["version"].split("."))))
    receipt = latest["receipt"]
    header, order = receipt["header"], receipt["order"]
    require(header["schema"] == 2 and sorted(order) == sorted(packs), "Incomplete publication")
    for p in packs.values():
        if p["item"]["version"] == header["batch"]:
            require(p["receipt"] == receipt, "Mixed publication receipts")
    catalog = dict(header, themes=[packs[slug]["item"] for slug in order])
    message = json.dumps(catalog, ensure_ascii=False, separators=(",", ":")).encode()
    KEY.verify(b64decode(receipt["signature"], validate=True), message)
    envelope = pretty(dict(catalog=catalog, signature=receipt["signature"]))
    require(len(envelope) <= 2 * 1024**2, "Catalog exceeds the client limit")
    return packs, catalog, envelope


def gallery(packs, catalog):
    lines = ["# 科研好主题库", "",
             f"**{len(packs)} 款主题**　·　[下载 Windows 安装程序]({RELEASES}/latest)　·　[查看更新记录]({BASE}/actions/workflows/theme-catalog.yml)", "",
             "打开「设置 → 外观与主题 → 预览 GitHub 主题」，点缩略图即可体验。选择「下载并应用」切换外观，也可以只下载，留到离线时使用。", "",
             "点下方图片查看彩色和黑白大图。所有时间均为北京时间。", "",
             "| 首页预览 | 主题与介绍 | 开发者 | 最近更新 |", "| --- | --- | --- | --- |"]
    index = []
    for m in catalog["themes"]:
        slug = m["id"]
        p = packs[slug]
        folder = ROOT / slug
        title = m["name"] if isinstance(m["name"], str) else m["name"].get("zh-CN", m["name"].get("en", slug))
        name, author, summary = map(text, (title, m["author"], m["summary"]))
        updated, created = date(m["updatedAt"]), date(m["createdAt"])
        (folder / "images").mkdir(exist_ok=True)
        images = []
        for i, kind in enumerate(["home", "mono"], 1):
            data = p["preview"][kind]
            with Image.open(BytesIO(data), formats=["WEBP"]) as image:
                require(image.size == (1080, 648) and not image.is_animated, "Unexpected image dimensions")
                image.load()
                if kind == "home":
                    small = image.convert("RGB").resize((360, 216), Image.Resampling.LANCZOS)
                    small.save(folder / "thumbnail.jpg", quality=88, optimize=True)
            path = f"images/0{i}-{kind}.webp"
            (folder / path).write_bytes(data)
            images.append(dict(name=path, size=len(data), sha256=digest(data)))
        thumb = (folder / "thumbnail.jpg").read_bytes()
        index.append(dict(folder=slug, title=title, author=m["author"], version=m["version"],
                          description=m["summary"], createdAt=m["createdAt"], updatedAt=m["updatedAt"],
                          minAppVersion=m["minAppVersion"], maxAppVersionExclusive=m["maxAppVersionExclusive"],
                          name="theme.zip", sha256=p["uploaded"], thumbnail="thumbnail.jpg",
                          thumbnailSha256=digest(thumb), images=images, download=m["url"],
                          downloadSha256=m["sha256"], downloadSize=m["size"]))
        lines.append(f'| [<img src="{slug}/thumbnail.jpg" width="210" alt="{escape(title)}"/>]({slug}/) | [**{name}**]({slug}/) · {m["version"]}<br>{summary} | {author} | {updated} |')
        info = [f"# {name}", "", f"开发者　{author}", "", summary, "",
                f"[下载主题包]({m['url']})　·　[返回全部主题](../)", "",
                "| 主题信息 | 详情 |", "| --- | --- |",
                f"| 主题版本 | {m['version']} |", f"| 首次发布 | {created}（北京时间） |",
                f"| 最后更新 | {updated}（北京时间） |",
                f"| 软件兼容范围 | {m['minAppVersion']} 起，低于 {m['maxAppVersionExclusive']} |",
                f"| 下载大小 | {m['size'] / 1024:,.0f} KB |",
                "", "## 彩色首页", "", f"![{name}彩色首页](images/01-home.webp)",
                "", "## 黑白首页", "", f"![{name}黑白首页](images/02-mono.webp)",
                "", "预览使用合成日程与笔记。软件内还可以查看月历、笔记和控件。", "",
                "下载包 SHA-256", "", m["sha256"], ""]
        (folder / "README.md").write_text("\n".join(info), encoding="utf8", newline="\n")
    lines.extend(["", "主题包更新后，刷新软件内的目录即可查看最新版本。", ""])
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf8", newline="\n")
    (ROOT / "catalog.json").write_bytes(pretty(dict(format=1, repository=REPO, batch=catalog["batch"],
                                                   publishedAt=catalog["publishedAt"], themes=index)))


def github(method, route, obj=None, data=None):
    host = "uploads.github.com" if data is not None else "api.github.com"
    url = "https://" + host + "/repos/" + REPO + route
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json",
               "User-Agent": "ResearchGood-ThemeCatalog", "X-GitHub-Api-Version": "2022-11-28",
               "Content-Type": "application/zip" if data is not None and route.endswith(".zip") else "application/json"}
    request = urllib.request.Request(url, method=method, headers=headers, data=pretty(obj) if obj else data)
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.loads(response.read() or b"null")


def upload(release, filename, data):
    item = next((a for a in release["assets"] if a["name"] == filename), None)
    if not item:
        item = github("POST", f"/releases/{release['id']}/assets?name={filename}", data=data)
    require(item["state"] == "uploaded" and item["digest"] == "sha256:" + digest(data), "Release hash mismatch: " + filename)
    return item


def publish(packs, catalog, envelope):
    require(os.environ.get("GITHUB_REPOSITORY") == REPO and os.environ.get("GITHUB_REF") == "refs/heads/main", "Only the public main branch may publish")
    require(not github("GET", "")["private"], "Expected public repository")
    channel = github("GET", "/releases/tags/theme-catalog")
    old = next(a for a in channel["assets"] if a["name"] == TITLE)
    batch = catalog["batch"]
    if old["digest"] == "sha256:" + digest(envelope):
        print("Signed directory already current.")
        return
    require(old["digest"] == "sha256:" + catalog["previousSha256"], "Stale catalog. Rebuild from the current public directory.")
    tag = "themes-v" + batch
    changed = [p for p in packs.values() if p["item"]["version"] == batch]
    release = next((r for r in github("GET", "/releases?per_page=100") if r["tag_name"] == tag), None)
    if not release:
        notes = f"本批更新 {len(changed)} 款主题。[查看全部 {len(packs)} 款主题及预览图]({BASE}/tree/main/themes)。\n\n打开「设置 → 外观与主题 → 预览 GitHub 主题」，刷新目录即可预览或下载。"
        release = github("POST", "/releases", dict(tag_name=tag, target_commitish="main", name="科研好主题 " + batch,
                                                   body=notes, draft=True, prerelease=True, make_latest="false"))
    require(release["prerelease"] and all(a["name"] in {p["filename"] for p in changed} for a in release["assets"]), "Unexpected release assets")
    for p in changed:
        upload(release, p["filename"], p["raw"])
    if release["draft"]:
        github("PATCH", "/releases/" + str(release["id"]), dict(draft=False, prerelease=True, make_latest="false"))
    new = upload(channel, "next-" + batch + ".json", envelope)
    active = github("GET", f"/releases/assets/{old['id']}")
    require(active["name"] == TITLE and active["digest"] == old["digest"], "Directory changed while uploading")

    def rename(asset, name):
        github("PATCH", f"/releases/assets/{asset['id']}", dict(name=name))

    rename(old, f"previous-{old['id']}.json")
    try:
        rename(new, TITLE)
    except Exception:
        rename(old, TITLE)
        raise
    github("DELETE", f"/releases/assets/{old['id']}")
    print("Published " + RELEASES + "/tag/" + tag)


if __name__ == "__main__":
    bundles, directory, signed = build()
    gallery(bundles, directory)
    print(f"Verified {len(bundles)} signed themes, catalog SHA-256 {digest(signed)}")
    if sys.argv[1:] == ["--publish"]:
        publish(bundles, directory, signed)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as summary:
            summary.write(f"### 主题批次 {directory['batch']}\n\n[查看全部 {len(bundles)} 款主题]({BASE}/tree/main/themes)\n\n")
            for m in directory["themes"]:
                summary.write(f"- {text(m['id'])} · {text(m['author'])} · {date(m['updatedAt'])}\n")
