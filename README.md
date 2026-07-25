<p align="center"><img src="images/01.png" alt="outlook"></p>
<div align="center" style="margin-top: 0;">
   <h1>OutlookGen</h1>
   <p>Outlook signup smoke test (CloakBrowser + Playwright)</p>
</div>
<em><h5 align="center">(Programming Language - Python 3)</h5></em>

---

## Overview

This project runs a **single-run, observable smoke test** against the Outlook/Hotmail signup page using [CloakBrowser](https://github.com/CloakHQ/CloakBrowser) (Playwright-compatible API).

It is **not** a batch account generator. By default (`stop_before_submit: true`) it fills the pre-submit form steps and stops before entering security verification or account creation.

## Install

```shell
pip3 install -r requirements.txt
```

On first run, CloakBrowser downloads its Chromium binary automatically (~200MB).

Optional pre-download:

```shell
python3 -m cloakbrowser install
```

### License (optional)

- **Free tier:** no License Key required — `launch()` works out of the box.
- **Pro (latest binary):** set `CLOAKBROWSER_LICENSE_KEY` in the environment, or run `python3 -m cloakbrowser login`.

## Run

```shell
python3 main.py
```

Default behavior: headed browser, fills signup form through birth date, then stops without clicking the post-birth submit button.

## Config

See [`config.json`](config.json). Key fields:

| Section | Field | Description |
|---------|-------|-------------|
| Common | Prefix | Log prefix |
| Common | Timer | Show elapsed time |
| Browser | headless | `false` (default) for visible browser |
| Browser | timeout_ms | Playwright default timeout (ms) |
| Browser | locale | Browser locale, e.g. `en-US` |
| Browser | stop_before_submit | Default `true` — stop after birth fields, before final submit |
| Browser | screenshot_on_failure | Default `false` |
| EmailInfo | Domain | `@outlook.com` or `@hotmail.com` |
| EmailInfo | Country | Optional; empty = do not touch Country field |
| EmailInfo | *Length / minBirthDate / maxBirthDate | Test data generation only |

Full spec: [`docs/PRD.md`](docs/PRD.md) and [`docs/reform-plan-cloakbrowser-migration.md`](docs/reform-plan-cloakbrowser-migration.md).

## Security

- Passwords, tokens, and credentials are never printed or written to disk.
- If security verification (captcha) appears when `stop_before_submit` is `false`, automation stops and prompts for manual handling.
- Historical `account.txt` credentials should be treated as **leaked** and rotated.
