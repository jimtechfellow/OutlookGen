# AGENTS.md

## Cursor Cloud specific instructions

- Python 3 project. Install dependencies with `pip3 install -r requirements.txt` (also run automatically via `.cursor/environment.json`).
- Browser automation uses Selenium + Google Chrome. Ensure `google-chrome` and matching `chromedriver` are on `PATH` (`bash .cursor/install-chromedriver.sh`).
- Quick smoke check (does not create accounts):

```bash
python3 -c "import selenium, requests, colorama, tqdm; from unique_names_generator import get_random_name; print('imports_ok')"
google-chrome --version
chromedriver --version
```

- Runtime config lives in `config.json` (`providers`, `api_key`, `Domain`). Proxies go in `proxy.txt`; generated output goes to `account.txt`.
- Do not commit secrets (captcha API keys, proxies, or generated accounts). Prefer Cursor Cloud Secrets for credentials.
