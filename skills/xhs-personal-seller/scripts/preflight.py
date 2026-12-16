"""Offline checks for an XHS product draft. Never contact the phone or print draft values."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata


EXAMPLE = {
    "title": "旅行手账打印模板",
    "description": "数字版 PDF 共 6 页，适合 A4 打印。图片为预览，购买后交付完整文件。仅供个人使用。",
    "price": "6.90",
    "quantity": 10,
    "delivery": "digital",
    "ai_generated": False,
    "images": ["01.png", "02.png"],
}

# Deliberately conservative. Image content and less obvious disclosures need human review.
RISKS = {
    "链接或网址": re.compile(
        r"[a-z][a-z0-9+.-]{0,20}://|www\.|[a-z0-9-]{1,63}\.(?:[a-z]{2,24}\b|com|cn|net|org|io|me|app|cc|xyz)"
        r"|(?:\d{1,3}\.){3}\d{1,3}|\.中国|网盘链接", re.I
    ),
    "提取码或凭据": re.compile(
        r"提取码|提取密码|取件码|访问码|分享码|解压码|口令|密码|密钥|令牌|验证码|"
        r"token|bearer|password|passwd|secret|api[_-]?key|cookie|sk-[a-z0-9_-]{12,}", re.I
    ),
    "个人信息或联系方式": re.compile(
        r"@|微信号|加微信|联系方式|手机号|身份证|收件地址|住址|(?:电话|微信|qq|vx)[:0-9]"
        r"|1[3-9](?:-?\d){9}|\d{15,18}|/users/|/home/|[a-z]:\\users\\", re.I
    ),
}


def check_text(field, value):
    if not isinstance(value, str) or not value.strip():
        return [f"{field} 不能为空，须为文本"]
    issues = []
    if field == "title" and (len(value) > 20 or len(value.splitlines()) != 1 or "\n" in value):
        issues.append("title 须为单行，最多 20 个字符")
    if value != value.strip() or any(
        unicodedata.category(c) in ("Cf", "Cs", "Cc") and c != "\n" for c in value
    ):
        issues.append(f"{field} 含首尾空白、控制字符或不可见字符")
    normalized = unicodedata.normalize("NFKC", value).replace("。", ".")
    compact = "".join(normalized.split())
    for label, pattern in RISKS.items():
        if pattern.search(compact):
            issues.append(f"{field} 疑似含{label}，请人工核查")
    return issues


def preview_hash(file):
    """Return a digest only for regular images with matching file signatures."""
    if file.is_symlink() or not file.is_file():
        return None
    with file.open("rb") as stream:
        head = stream.read(12)
        suffix = file.suffix.lower()
        if not (
            (suffix == ".png" and head.startswith(b"\x89PNG\r\n\x1a\n"))
            or (suffix in (".jpg", ".jpeg") and head.startswith(b"\xff\xd8\xff"))
            or (suffix == ".webp" and head.startswith(b"RIFF") and head[8:] == b"WEBP")
        ):
            return None
        digest = hashlib.sha256(head)
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
        return digest.digest()


def check_images(folder, names):
    if not isinstance(names, list) or not 1 <= len(names) <= 9:
        return ["images 须按展示顺序列出 1 至 9 张图片"]
    for name in names:
        if (not isinstance(name, str) or not name.strip() or name.startswith(".")
                or re.search(r"[/\\:\x00-\x1f]", name)
                or any(unicodedata.category(c) in ("Cf", "Cs") for c in name)):
            return ["images 只允许 public 目录内的普通文件名"]
    if len(set(names)) != len(names):
        return ["images 文件名重复"]
    if folder.is_symlink() or not folder.is_dir():
        return ["缺少独立 public 目录，或该目录为符号链接"]
    actual = {p.name for p in folder.iterdir() if p.name != ".DS_Store"}
    if actual != set(names):
        return ["public 内容与 images 不一致，请核对缺图或多余文件"]
    issues = []
    seen = set()
    for index, name in enumerate(names, 1):
        digest = preview_hash(folder / name)
        if digest is None:
            issues.append(f"第 {index} 张图须为非符号链接的 PNG、JPEG 或 WebP 文件，且文件头须匹配")
        elif digest in seen:
            issues.append(f"第 {index} 张图与前图内容重复")
        else:
            seen.add(digest)
    return issues


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def inspect_listing(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected an ordinary file")
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or data.keys() != EXAMPLE.keys():
        return ["清单字段与 --example 不符，请勿加入交付链接、提取码或其他私密字段"]
    issues = check_text("title", data["title"]) + check_text("description", data["description"])
    price = data["price"]
    if (not isinstance(price, str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{1,2})?", price)
            or not re.search("[1-9]", price)):
        issues.append('price 须为正数金额字符串，单位元，最多两位小数，如 "6.90"')
    quantity = data["quantity"]
    unlimited = data["delivery"] == "digital" and quantity == "unlimited"
    if not unlimited and (type(quantity) is not int or quantity <= 0):
        issues.append('quantity 须为正整数，数字文件也可填 "unlimited" 表示不限数量')
    if data["delivery"] not in ("digital", "physical"):
        issues.append("delivery 须为 digital 或 physical")
    if type(data["ai_generated"]) is not bool:
        issues.append("ai_generated 须按实际情况填 true 或 false")
    return issues + check_images(path.parent / "public", data["images"])


def main():
    parser = argparse.ArgumentParser(description="小红书个人售卖商品离线预检，不操作手机")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--example", action="store_true", help="输出虚构清单模板")
    mode.add_argument("listing", type=Path, nargs="?", help="UTF-8 JSON 清单路径")
    args = parser.parse_args()
    if args.example:
        print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))
        return 0
    try:
        issues = inspect_listing(args.listing)
    except (OSError, ValueError, RecursionError):
        print("无法读取清单或图片，请检查文件类型、路径、权限、UTF-8 JSON 格式和重复字段。", file=sys.stderr)
        return 2
    if issues:
        for issue in issues:
            print(f"需检查 · {issue}", file=sys.stderr)
        return 1
    print("离线预检通过。仍需人工核对图片内容、授权、兼容性、AI 标识、交付设置及应用内最终值。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
