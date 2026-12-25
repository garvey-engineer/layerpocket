# LayerPocket Pages

Production static pages for LayerPocket product support and privacy information.
This is not a marketing website. The LayerPocket application source remains in
a separate private project.

## Public routes

- `/support/` — support contact information
- `/privacy/` — privacy policy
- `/zh-cn/support/` and `/zh-cn/privacy/` — Simplified Chinese localizations

The root URL is a no-index redirect to `/support/`; it is not a separate
landing or marketing page.

## Required release configuration

The source contains build-time tokens so placeholder identity or contact data
cannot be deployed accidentally. Configure all three values:

- `SUPPORT_EMAIL` — a real, monitored public support address
- `SITE_URL` — the final HTTPS site root, with no trailing slash
- `LEGAL_NAME` — the independent developer's real legal name, normally matching the public App Store seller name

Example local build:

```sh
SUPPORT_EMAIL='support@your-domain.com' \
SITE_URL='https://ACCOUNT.github.io/layerpocket' \
LEGAL_NAME='Your actual App Store seller name' \
python3 scripts/build-site.py
python3 scripts/check-site.py _site
python3 -m http.server 8000 --directory _site
```

Replace every sample value before running the build; placeholder values are
rejected intentionally.

Open <http://localhost:8000/> for the preview. `_site/` is generated and is not
committed.

## Publish with GitHub Pages

1. Create a public GitHub repository named `layerpocket`.
2. Push this project's `main` branch to it.
3. Under **Settings → Secrets and variables → Actions → Variables**, create
   `SUPPORT_EMAIL`, `SITE_URL`, and `LEGAL_NAME` with the final values.
4. Under **Settings → Pages**, select **GitHub Actions** as the source.
5. Push to `main`, or manually run **Deploy LayerPocket Pages**.

Pages must be enabled once in repository settings before the workflow can
deploy. A `Get Pages site failed` / `Not Found` error from `configure-pages`
means this step has not been completed.

For the GitHub account `ACCOUNT`, use:

```text
https://ACCOUNT.github.io/layerpocket/support/
https://ACCOUNT.github.io/layerpocket/privacy/
```

The first URL is suitable for App Store **Support URL** and the second for
**Privacy Policy URL**. The same support address should be compiled into the
LayerPocket release build.

## Release ownership

The policy reflects the LayerPocket implementation reviewed on 2026-12-25:
offline document processing, no developer-operated analytics or advertising,
local drafts, in-memory diagnostic codes, and StoreKit purchases handled by Apple.
Version 1.0.3 adds user-initiated image and project exports through Files
(including iCloud Drive) and the system share sheet.

Review the pages whenever file limits, data flows, dependencies, support
providers, hosting, or purchase behavior changes. Do not add trackers, remote
fonts, third-party JavaScript, or a contact form without updating both this
policy and the App Store privacy disclosure.

Unless a lawyer prepares and reviews a custom license for the intended sales
regions, leave the App Store Connect custom EULA field unset. Apple's Standard
EULA then applies automatically and supplies the app's warranty disclaimer and
limitation-of-liability terms. Recheck this choice if distribution, business
status, app risk, or target regions change.
