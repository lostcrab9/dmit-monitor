#!/usr/bin/env python3
"""
DMIT LAX.AS3.Pro.TINY 补货与消息监控脚本（纯 Python 标准库，零第三方依赖）

监控源：
1. https://vpsoso.com/vps/dmit          — 实时库存（重点盯防 LAX.AS3.Pro.TINY）
2. https://t.me/s/vps_soso              — VPS实时监控网补货情报频道（@vpsing_de 迁移新站）
3. https://t.me/s/DMIT_INC_CN           — DMIT 官方中文公告频道

推送渠道：
- iPhone Bark（推荐，免实名免注册，通过环境变量 BARK_URL 配置，支持完整 URL 或 Key）
- PushPlus（可选，通过环境变量 PUSHPLUS_TOKEN 配置）
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

VPSOSO_DMIT_URL = "https://vpsoso.com/vps/dmit"
DMIT_BUY_URL_MAP = {
    "LAX.AS3.Pro.TINY": "https://www.dmit.io/cart.php?a=add&pid=253",
}

TG_CHANNELS = [
    ("vps_soso", "VPS实时监控网(@vps_soso)"),
    ("DMIT_INC_CN", "DMIT官方中文(@DMIT_INC_CN)"),
]

CST = dt.timezone(dt.timedelta(hours=8))


def log(msg: str) -> None:
    now = dt.datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] {msg}", flush=True)


def http_get(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Cache-Control": "no-cache",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def normalize_bark_endpoint(bark_url: str) -> str:
    """支持传入完整 Bark URL（如 https://api.day.app/xxx/）或纯 device_key。"""
    val = bark_url.strip().rstrip("/")
    if not val:
        return ""
    if not val.startswith("http://") and not val.startswith("https://"):
        return f"https://api.day.app/{val}"
    return val


def send_bark(
    bark_url: str,
    title: str,
    body: str,
    click_url: str = "",
    urgent: bool = False,
    ring_call: bool = False,
) -> bool:
    endpoint = normalize_bark_endpoint(bark_url)
    if not endpoint:
        return False

    payload_dict: dict[str, Any] = {
        "title": title[:100],
        "body": body[:1800],
        "group": "DMIT",
        "level": "timeSensitive" if urgent else "active",
    }
    if click_url:
        payload_dict["url"] = click_url
    if urgent:
        payload_dict["sound"] = "alarm"
    if ring_call:
        payload_dict["call"] = "1"

    payload = json.dumps(payload_dict, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            res = json.loads(raw)
            if res.get("code") == 200:
                log(f"Bark 推送成功：{title}")
                return True
            log(f"Bark 推送返回异常：{raw}")
            return False
    except Exception as exc:
        log(f"Bark 推送失败：{exc}")
        return False


def send_pushplus(token: str, title: str, content_html: str) -> bool:
    if not token:
        return False

    payload = json.dumps(
        {
            "token": token,
            "title": title[:100],
            "content": content_html,
            "template": "html",
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://www.pushplus.plus/send",
        data=payload,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            res = json.loads(raw)
            if res.get("code") == 200:
                log(f"PushPlus 推送成功：{title}")
                return True
            log(f"PushPlus 推送返回异常：{raw}")
            return False
    except Exception as exc:
        log(f"PushPlus 推送失败：{exc}")
        return False


def notify_all(
    bark_url: str,
    pushplus_token: str,
    title: str,
    plain_body: str,
    html_body: str,
    click_url: str = "",
    urgent: bool = False,
    ring_call: bool = False,
) -> bool:
    if not bark_url and not pushplus_token:
        log(f"[DRY-RUN] 未配置 BARK_URL / PUSHPLUS_TOKEN，跳过推送：{title}")
        return False
    ok = False
    if bark_url:
        ok = send_bark(bark_url, title, plain_body, click_url=click_url, urgent=urgent, ring_call=ring_call) or ok
    if pushplus_token:
        ok = send_pushplus(pushplus_token, title, html_body) or ok
    return ok


def format_cst_time(iso_str: str) -> str:
    if not iso_str:
        return ""
    try:
        parsed = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return parsed.astimezone(CST).strftime("%Y-%m-%d %H:%M:%S (北京时间)")
    except Exception:
        return iso_str


def fetch_dmit_inventory() -> dict[str, dict[str, str]]:
    """从 vpsoso.com/vps/dmit 解析 DMIT 各机型实时库存状态。"""
    body = http_get(VPSOSO_DMIT_URL, timeout=15)
    products: dict[str, dict[str, str]] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("@type") == "Product" and node.get("name"):
                offers = node.get("offers") or {}
                avail_raw = str(offers.get("availability", ""))
                avail = avail_raw.rsplit("/", 1)[-1] if avail_raw else "Unknown"
                name = str(node["name"]).strip()
                products[name] = {
                    "name": name,
                    "availability": avail,
                    "price": str(offers.get("price", "")),
                    "currency": str(offers.get("priceCurrency", "USD")),
                    "description": str(node.get("description", "")),
                    "url": DMIT_BUY_URL_MAP.get(name, VPSOSO_DMIT_URL),
                }
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for block in re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        body,
        flags=re.S | re.I,
    ):
        try:
            walk(json.loads(block))
        except Exception:
            continue

    return products


def fetch_tg_channel(channel: str) -> list[dict[str, Any]]:
    """抓取公开 Telegram 频道预览页 t.me/s/{channel} 的近期消息。"""
    url = f"https://t.me/s/{channel}"
    body = http_get(url, timeout=15)

    # 按单条消息块切分，避免跨消息正则误配
    blocks = re.split(r'(?=<div class="tgme_widget_message_wrap)', body)
    posts: list[dict[str, Any]] = []

    for blk in blocks:
        m_post = re.search(rf'data-post="{re.escape(channel)}/(\d+)"', blk)
        if not m_post:
            continue
        post_id = int(m_post.group(1))

        m_text = re.search(
            r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            blk,
            flags=re.S,
        )
        raw_html = m_text.group(1) if m_text else ""

        links = [
            html.unescape(u)
            for u in re.findall(r'href="([^"]+)"', raw_html)
            if u.startswith("http")
        ]
        # 去重保序
        dedup_links: list[str] = []
        for lk in links:
            if lk not in dedup_links:
                dedup_links.append(lk)

        text = re.sub(r"<br\s*/?>", "\n", raw_html, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        text = html.unescape(text).strip()
        # 压缩过多空行
        text = re.sub(r"\n{3,}", "\n\n", text)

        m_time = re.search(r'<time[^>]*datetime="([^"]+)"', blk)
        ts = m_time.group(1) if m_time else ""

        if not text:
            continue

        posts.append(
            {
                "id": post_id,
                "time": ts,
                "text": text,
                "links": dedup_links,
                "url": f"https://t.me/{channel}/{post_id}",
            }
        )

    posts.sort(key=lambda x: x["id"])
    return posts


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"inventory": {}, "tg_last_id": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("inventory", {})
        data.setdefault("tg_last_id", {})
        return data
    except Exception as exc:
        log(f"读取状态文件失败，将重新初始化：{exc}")
        return {"inventory": {}, "tg_last_id": {}}


def save_state(path: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = dt.datetime.now(CST).isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def render_stock_html(item: dict[str, str], is_restock: bool) -> str:
    badge = "🚨 有货！快冲！" if is_restock else "⚪ 已售罄"
    buy_url = item["url"]
    return (
        f"<h3>{badge} {html.escape(item['name'])}</h3>"
        f"<p><b>价格：</b>${html.escape(item['price'])} {html.escape(item['currency'])}</p>"
        f"<p><b>配置：</b>{html.escape(item['description'])}</p>"
        f"<p><b>直达下单：</b><a href=\"{html.escape(buy_url)}\">{html.escape(buy_url)}</a></p>"
        f"<p><b>库存大盘：</b><a href=\"{VPSOSO_DMIT_URL}\">{VPSOSO_DMIT_URL}</a></p>"
        f"<p style=\"color:#888;font-size:12px;\">检测时间：{dt.datetime.now(CST).strftime('%Y-%m-%d %H:%M:%S')}</p>"
    )


def render_tg_html(label: str, post: dict[str, Any]) -> str:
    body_html = html.escape(post["text"]).replace("\n", "<br>")
    links_html = ""
    if post["links"]:
        items = "".join(
            f'<li><a href="{html.escape(u)}">{html.escape(u)}</a></li>'
            for u in post["links"][:5]
        )
        links_html = f"<p><b>相关链接：</b></p><ul>{items}</ul>"
    buy_hint = (
        f'<p><b>LAX.AS3.Pro.TINY 直达：</b>'
        f'<a href="{DMIT_BUY_URL_MAP["LAX.AS3.Pro.TINY"]}">'
        f'{DMIT_BUY_URL_MAP["LAX.AS3.Pro.TINY"]}</a></p>'
    )
    return (
        f"<h3>📢 {html.escape(label)}</h3>"
        f"<p style=\"color:#666;font-size:12px;\">发布时间：{html.escape(format_cst_time(post['time']))}</p>"
        f"<div style=\"padding:10px;background:#f7f7f7;border-radius:6px;\">{body_html}</div>"
        f"{links_html}"
        f"{buy_hint}"
        f"<p><a href=\"{html.escape(post['url'])}\">查看 Telegram 原帖</a></p>"
    )


def run_once(
    state: dict[str, Any],
    target_models: set[str],
    bark_url: str,
    pushplus_token: str,
    notify_other_restock: bool,
    send_test: bool = False,
) -> tuple[bool, bool]:
    """
    执行一轮全量检测。
    返回 (state_changed, notified_any)
    """
    changed = False
    notified = False
    prev_inv: dict[str, str] = state.setdefault("inventory", {})
    tg_last: dict[str, int] = state.setdefault("tg_last_id", {})
    is_first_inv = len(prev_inv) == 0

    latest_inv: dict[str, dict[str, str]] = {}
    # 1. 检测 vpsoso.com/vps/dmit 实时库存
    try:
        latest_inv = fetch_dmit_inventory()
        log(f"抓取 DMIT 库存成功：共 {len(latest_inv)} 款机型")
        for name, item in latest_inv.items():
            cur = item["availability"]
            old = prev_inv.get(name)
            if old != cur:
                prev_inv[name] = cur
                changed = True
                if is_first_inv:
                    continue
                is_target = name in target_models
                if cur == "InStock" and (is_target or notify_other_restock):
                    title = f"🚨【DMIT补货】{name} (${item['price']}) 有货啦！"
                    plain = (
                        f"配置：{item['description']}\n"
                        f"价格：${item['price']} {item['currency']}\n"
                        f"点击本通知直达下单页：{item['url']}"
                    )
                    notify_all(
                        bark_url=bark_url,
                        pushplus_token=pushplus_token,
                        title=title,
                        plain_body=plain,
                        html_body=render_stock_html(item, True),
                        click_url=item["url"],
                        urgent=True,
                        ring_call=is_target,
                    )
                    notified = True
                elif cur == "OutOfStock" and old == "InStock" and is_target:
                    title = f"⚪【DMIT售罄】{name} 已无货"
                    plain = f"{item['description']} 已售罄。\n库存页：{VPSOSO_DMIT_URL}"
                    notify_all(
                        bark_url=bark_url,
                        pushplus_token=pushplus_token,
                        title=title,
                        plain_body=plain,
                        html_body=render_stock_html(item, False),
                        click_url=VPSOSO_DMIT_URL,
                        urgent=False,
                    )
                    notified = True
    except Exception as exc:
        log(f"抓取 DMIT 库存失败：{exc}")

    # 2. 检测 Telegram 频道最新消息
    latest_posts_summary_html: list[str] = []
    latest_posts_summary_plain: list[str] = []
    for channel, label in TG_CHANNELS:
        try:
            posts = fetch_tg_channel(channel)
            if not posts:
                log(f"频道 {channel} 未解析到消息")
                continue
            newest = posts[-1]
            latest_posts_summary_html.append(
                f"<b>{html.escape(label)}</b>（{html.escape(format_cst_time(newest['time']))}）："
                f"{html.escape(newest['text'][:120])}"
            )
            latest_posts_summary_plain.append(f"{label}：{newest['text'][:80]}")
            last_id = tg_last.get(channel)
            if last_id is None:
                # 首次运行只记录基线，不把历史旧消息一次性轰炸出去
                tg_last[channel] = newest["id"]
                changed = True
                log(f"初始化频道 {channel} 基线 ID = {newest['id']}")
                continue

            new_posts = [p for p in posts if p["id"] > last_id]
            if new_posts:
                # 防止意外大批量补推，最多连续推最近 5 条
                for post in new_posts[-5:]:
                    first_line = post["text"].splitlines()[0][:45]
                    is_hot = any(
                        k in post["text"].upper()
                        for k in ("LAX.AS3.PRO.TINY", "补货", "放货", "回正", "上新")
                    )
                    prefix = "🔥" if is_hot else "📢"
                    title = f"{prefix} {label}: {first_line}"
                    plain = f"{post['text']}\n\n时间：{format_cst_time(post['time'])}"
                    click = DMIT_BUY_URL_MAP["LAX.AS3.Pro.TINY"] if is_hot else post["url"]
                    notify_all(
                        bark_url=bark_url,
                        pushplus_token=pushplus_token,
                        title=title,
                        plain_body=plain,
                        html_body=render_tg_html(label, post),
                        click_url=click,
                        urgent=is_hot,
                    )
                    notified = True
                tg_last[channel] = new_posts[-1]["id"]
                changed = True
                log(f"频道 {channel} 新增 {len(new_posts)} 条消息，更新 last_id={tg_last[channel]}")
            else:
                log(f"频道 {channel} 无新消息（last_id={last_id}）")
        except Exception as exc:
            log(f"抓取频道 {channel} 失败：{exc}")

    # 3. 如果请求了测试推送，发送当前状态汇总
    if send_test:
        target_lines_html = []
        target_lines_plain = []
        for m in sorted(target_models):
            info = latest_inv.get(m)
            if info:
                status_cn = "✅ 有货" if info["availability"] == "InStock" else "❌ 缺货"
                target_lines_html.append(
                    f"<li><b>{html.escape(m)}</b>：{status_cn}（${html.escape(info['price'])}，{html.escape(info['description'])}）</li>"
                )
                target_lines_plain.append(f"{m}：{status_cn}（${info['price']}）")
            else:
                target_lines_html.append(f"<li><b>{html.escape(m)}</b>：暂未获取到状态</li>")
                target_lines_plain.append(f"{m}：暂未获取到状态")
        summary_html = (
            "<h3>✅ DMIT 补货监控已就绪</h3>"
            "<p><b>当前重点机型状态：</b></p>"
            f"<ul>{''.join(target_lines_html)}</ul>"
            f"<p><b>直达购买页：</b><a href=\"{DMIT_BUY_URL_MAP['LAX.AS3.Pro.TINY']}\">"
            f"{DMIT_BUY_URL_MAP['LAX.AS3.Pro.TINY']}</a></p>"
            "<p><b>最近频道动态基线：</b></p>"
            "<ul>" + "".join(f"<li>{line}</li>" for line in latest_posts_summary_html) + "</ul>"
        )
        summary_plain = (
            "重点机型：" + "；".join(target_lines_plain) + "\n"
            + "\n".join(latest_posts_summary_plain)
            + "\n\n点本通知可直达 LAX.AS3.Pro.TINY 下单页"
        )
        notify_all(
            bark_url=bark_url,
            pushplus_token=pushplus_token,
            title="✅ DMIT 补货监控已上线（测试成功）",
            plain_body=summary_plain,
            html_body=summary_html,
            click_url=DMIT_BUY_URL_MAP["LAX.AS3.Pro.TINY"],
            urgent=True,
        )
        notified = True

    return changed, notified


def main() -> int:
    parser = argparse.ArgumentParser(description="DMIT 放货与频道消息监控")
    parser.add_argument("--state", default="state.json", help="状态文件路径")
    parser.add_argument(
        "--targets",
        default=os.environ.get("TARGET_MODELS", "LAX.AS3.Pro.TINY"),
        help="重点盯守型号，逗号分隔",
    )
    parser.add_argument(
        "--loop-seconds",
        type=int,
        default=int(os.environ.get("LOOP_SECONDS", "0")),
        help="单次运行内循环检测总时长（秒），0 表示只查一次",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.environ.get("INTERVAL_SECONDS", "30")),
        help="循环检测间隔（秒）",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        default=os.environ.get("SEND_TEST_NOTIFY", "").lower() in ("1", "true", "yes"),
        help="发送一条测试通知",
    )
    args = parser.parse_args()

    bark_url = os.environ.get("BARK_URL", "").strip()
    pushplus_token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    notify_other = os.environ.get("NOTIFY_OTHER_RESTOCK", "").lower() in ("1", "true", "yes")
    target_models = {m.strip() for m in args.targets.split(",") if m.strip()}
    state_path = Path(args.state)
    state = load_state(state_path)

    start_ts = time.monotonic()
    any_changed = False
    round_num = 0

    while True:
        round_num += 1
        log(f"=== 开始第 {round_num} 轮检测（重点型号：{', '.join(sorted(target_models))}） ===")
        changed, notified = run_once(
            state=state,
            target_models=target_models,
            bark_url=bark_url,
            pushplus_token=pushplus_token,
            notify_other_restock=notify_other,
            send_test=(args.test and round_num == 1),
        )
        if changed:
            any_changed = True
            save_state(state_path, state)
        if notified:
            log("已触发推送并保存最新状态，本轮任务提前结束以便立即提交 state.json")
            break
        if args.loop_seconds <= 0:
            break
        elapsed = time.monotonic() - start_ts
        if elapsed + args.interval > args.loop_seconds:
            log(f"已运行 {elapsed:.0f}s，达到循环窗口上限，正常结束")
            break
        time.sleep(args.interval)

    if any_changed:
        save_state(state_path, state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
