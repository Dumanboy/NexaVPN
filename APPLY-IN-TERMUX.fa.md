# اعمال بستهٔ ادغام NexaVPN در Termux

این بسته باید مستقیماً در ریشهٔ مخزن Git استخراج شود. شاخهٔ `integration/full-source-merge` که قبلاً ساخته‌ای را نگه دار؛ دیگر از `git checkout -B` استفاده نکن.

```bash
termux-setup-storage
pkg install git gh unzip -y
cd ~/NexaVPN/NexaVPN-Merge-Kit
PATCH=~/storage/downloads/NexaVPN-Full-Merge-CI-Patch-v2.zip
test -s "$PATCH" || { echo "ZIP در Downloads پیدا نشد"; exit 1; }
unzip -o "$PATCH" -d .
git checkout integration/full-source-merge
git status --short
```

بعد از استخراج درست، `git status --short` باید فایل‌های جدید/تغییریافته مثل `.github/workflows/build-nexavpn.yml` و `scripts/integrate-nexavpn-sources.sh` را نشان بدهد. **اگر خروجی خالی بود commit نکن.**

```bash
git add -A
git commit -m "Add NexaVPN full-source integration and Android build workflow"
git push -u origin integration/full-source-merge
```

با Push، workflow خودکار اجرا می‌شود: https://github.com/Dumanboy/NexaVPN/actions

در صورت موفقیت، APK یونیورسال و آرشیو سورس از Releases قابل دریافت هستند: https://github.com/Dumanboy/NexaVPN/releases

این ZIP خودش APK نیست. ساخت APK منوط به موفقیت jobهای کامپایل و تست است. اولین نسخه با کلید debug مربوط به CI امضا می‌شود و برای انتشار Play Store مناسب نیست.
