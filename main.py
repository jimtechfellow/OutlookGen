import os
from json import load
from random import randint
from sys import exit
from time import time
from typing import Any

from cloakbrowser import launch
from colorama import Fore
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from Utils import Utils, Timer

SIGNUP_URL = "https://outlook.live.com/owa/?nlp=1&signup=1"


class eGen:
    def __init__(self):
        self.Utils = Utils()
        with open('config.json') as f:
            self.config: Any = load(f)
        self.check_config()
        self.Timer = Timer()
        self.email = None
        self.password = None
        self.first_name = None
        self.last_name = None

    def check_config(self):
        domain = self.config['EmailInfo']['Domain']
        if domain not in ('@outlook.com', '@hotmail.com'):
            self.print('Please set EmailInfo.Domain to @outlook.com or @hotmail.com')
            exit(1)

    def print(self, text: object, end: str = "\n"):
        print(self.Utils.replace(f"{self.config['Common']['Prefix']}&f{text}",
                                 {
                                     '&a': Fore.LIGHTGREEN_EX,
                                     '&4': Fore.RED,
                                     '&2': Fore.GREEN,
                                     '&b': Fore.LIGHTCYAN_EX,
                                     '&c': Fore.LIGHTRED_EX,
                                     '&6': Fore.LIGHTYELLOW_EX,
                                     '&f': Fore.RESET,
                                     '&e': Fore.LIGHTYELLOW_EX,
                                     '&3': Fore.CYAN,
                                     '&1': Fore.BLUE,
                                     '&9': Fore.LIGHTBLUE_EX,
                                     '&5': Fore.MAGENTA,
                                     '&d': Fore.LIGHTMAGENTA_EX,
                                     '&8': Fore.LIGHTBLACK_EX,
                                     '&0': Fore.BLACK}), end=end)

    def generate_info(self):
        self.email = self.Utils.eGen()
        self.password = self.Utils.makeString(self.config["EmailInfo"]["PasswordLength"])
        self.first_name = self.Utils.makeString(self.config["EmailInfo"]["FirstNameLength"])
        self.last_name = self.Utils.makeString(self.config["EmailInfo"]["LastNameLength"])

    @staticmethod
    def _mask_email(email: str) -> str:
        if '@' not in email:
            return '***'
        local, domain = email.split('@', 1)
        if len(local) <= 2:
            return f'{"*" * len(local)}@{domain}'
        return f'{local[:2]}***@{domain}'

    def _by_id(self, page: Page, element_id: str):
        loc = page.locator(f'#{element_id}')
        loc.wait_for(state='visible')
        return loc

    def _click_next(self, page: Page):
        self._by_id(page, 'iSignupAction').click()

    def _detect_challenge(self, page: Page) -> bool:
        try:
            page.locator('#enforcementFrame').wait_for(state='visible', timeout=3000)
            return True
        except PlaywrightTimeoutError:
            return False

    def _pause_for_manual_verification(self):
        self.print('&6Security verification detected — please complete it manually in the browser.')
        if not self.config['Browser']['headless']:
            input('Press Enter after handling verification (or to exit)...')

    def _format_elapsed(self) -> str:
        if self.config['Common'].get('Timer'):
            return f' in {int(self.Timer.timer(time()))}s'
        return ''

    def run_signup_test(self, page: Page):
        email_info = self.config['EmailInfo']
        browser_cfg = self.config['Browser']

        if self.config['Common'].get('Timer'):
            self.Timer.start(time())

        page.goto(SIGNUP_URL, wait_until='domcontentloaded')
        self._by_id(page, 'MemberName')

        if email_info['Domain'] == '@hotmail.com':
            self._by_id(page, 'LiveDomainBoxList').select_option(value='hotmail.com')

        self._by_id(page, 'MemberName').fill(self.email)
        self.print(f'Using test email: {self._mask_email(self.email + email_info["Domain"])}')
        self._click_next(page)

        try:
            page.locator('#MemberNameError').wait_for(state='visible', timeout=2000)
            self.print('&4Email alias unavailable for this test run')
            return
        except PlaywrightTimeoutError:
            pass

        self._by_id(page, 'PasswordInput').fill(self.password)
        self._click_next(page)

        self._by_id(page, 'FirstName').fill(self.first_name)
        self._by_id(page, 'LastName').fill(self.last_name)
        self._click_next(page)

        country = email_info.get('Country', '')
        if country:
            self._by_id(page, 'Country').select_option(label=country)

        self._by_id(page, 'BirthMonth').select_option(value=str(randint(1, 12)))
        self._by_id(page, 'BirthDay').select_option(value=str(randint(1, 28)))
        self._by_id(page, 'BirthYear').fill(
            str(randint(email_info['minBirthDate'], email_info['maxBirthDate']))
        )

        if browser_cfg.get('stop_before_submit', True):
            self.print(f'&2Smoke test complete (stopped before final submit){self._format_elapsed()}')
            return

        self._click_next(page)

        if self._detect_challenge(page):
            self._pause_for_manual_verification()
            return

        self.print(f'&2Flow reached post-submit step{self._format_elapsed()}')

    def run(self):
        self.print('&bOutlook signup smoke test (CloakBrowser)')
        self.generate_info()

        browser_cfg = self.config['Browser']
        launch_kwargs = {
            'headless': browser_cfg.get('headless', False),
            'locale': browser_cfg.get('locale', 'en-US'),
        }
        if key := os.environ.get('CLOAKBROWSER_LICENSE_KEY'):
            launch_kwargs['license_key'] = key

        browser = launch(**launch_kwargs)
        try:
            page = browser.new_page()
            page.set_default_timeout(browser_cfg.get('timeout_ms', 30000))
            self.run_signup_test(page)
        except KeyboardInterrupt:
            self.print('&4Interrupted')
        except Exception as e:
            self.print(f'&4Error | {str(e).split(chr(10))[0]}')
        finally:
            browser.close()


if __name__ == '__main__':
    eGen().run()
