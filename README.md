# DMIT 放货与最新消息微信监控（GitHub Actions 免费云端版）

专注监控 **`LAX.AS3.Pro.TINY`** 实时补货，以及 `@vps_soso`（原 `@vpsing_de`）和 `@DMIT_INC_CN` 的最新动态，第一时间通过 **PushPlus** 推送到个人微信。

## 监控内容

1. **实时库存状态**（`https://vpsoso.com/vps/dmit`）：
   - 重点盯防 **`LAX.AS3.Pro.TINY`**（$11.9/月，1C/2G/20G，CN2 GIA）。
   - 从缺货变为有货时秒推微信，并附上官网直达下单链接：`https://www.dmit.io/cart.php?a=add&pid=253`。
2. **补货情报频道**（`https://t.me/s/vps_soso`）：有新消息（补货预告、回正、售罄提醒等）立即推送。
3. **DMIT 官方中文公告**（`https://t.me/s/DMIT_INC_CN`）：有新公告立即推送。

## 3 分钟部署步骤

> **费用提醒**：建议创建为 **Public（公开）仓库**，GitHub Actions 公开仓库**完全免费不限时长**。你的 `PUSHPLUS_TOKEN` 存在 GitHub Secrets 里，完全加密不会公开泄露；仓库中只有脚本和不含隐私的 `state.json`。

1. **获取 PushPlus Token**：
   - 打开 [https://www.pushplus.plus](https://www.pushplus.plus)，微信扫码登录并关注公众号，复制你的 **Token**（免费版 200 条/天，足够用）。
2. **推送代码到 GitHub 公开仓库并配置 Secret**：
   - 在仓库页面进入 **Settings → Secrets and variables → Actions → New repository secret**
   - Name 填：`PUSHPLUS_TOKEN`
   - Secret 填：刚才复制的 Token
3. **手动测试一次**：
   - 进入仓库的 **Actions → DMIT Stock & News Monitor → Run workflow**（保持勾选“发送一条微信测试通知”）
   - 几秒后微信收到当前状态汇总，说明云端监控已 24/7 自动生效！

## 本地调试

```bash
# 不填 PUSHPLUS_TOKEN 为演练模式（只打印日志，不发微信）
python3 monitor.py --state state.json --test

# 填入 Token 测试真实微信推送
PUSHPLUS_TOKEN="你的token" python3 monitor.py --state state.json --test
```
