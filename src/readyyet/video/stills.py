"""`uv run --group stills stills [folder]`: screenshots of the real app for the video.

Seeds a fresh SQLite database in a temporary folder, starts the app on a free
local port, and drives it in Chromium at a phone viewport, signed in as the
reviewer Vendor (REVIEWER_VENDOR in seed.py). Each step waits for its expected screen and saves a
numbered still; if a screen doesn't appear, the run stops with a message naming
the step. It only ever talks to 127.0.0.1, never the live site.

The passwords are random for each run and only passed to the seed and the
browser through the environment, so none is ever written down.
"""

import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from readyyet.config import REPO_ROOT
from readyyet.seed import DEMO_PASSWORD_VARIABLE, REVIEWER_PASSWORD_VARIABLE, REVIEWER_VENDOR
from readyyet.video.files import has_content

DEFAULT_FOLDER = REPO_ROOT / "stills"
REVIEWER_LOGIN = REVIEWER_VENDOR.login
REVIEWER_NAME = REVIEWER_VENDOR.display_name
# A phone viewport that Chromium emulates natively (touch, mobile, device scale).
DEVICE = "Pixel 7"
# The Board and the Vendor list refresh every 5 seconds on their own.
SCREEN_TIMEOUT_MS = 15_000


@dataclass(frozen=True)
class Still:
    filename: str
    shows: str


STILLS: tuple[Still, ...] = (
    Still("01-vendor-sign-in.png", "攤商登入畫面，已填好評審試用攤的帳號"),
    Still("02-vendor-qr-code.png", "攤商按「+」後的一次性 QR code"),
    Still("03-board-waiting.png", "顧客認領後的「我的號碼牌」：製作中"),
    Still("04-vendor-ready-refused.png", "還沒認領就按可取餐：攤商看到的拒絕訊息"),
    Still("05-vendor-ready-after-claim.png", "顧客認領後，攤商再按一次：完成"),
    Still("06-board-ready.png", "「我的號碼牌」：可取餐"),
    Still("07-board-collected.png", "「我的號碼牌」：已取餐"),
)


def missing_stills(folder: Path) -> list[str]:
    """The filenames of the stills that are absent from the folder, or empty."""
    return [still.filename for still in STILLS if not has_content(folder / still.filename)]


class StepFailed(Exception):
    pass


def main() -> None:
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()

    reviewer_password = secrets.token_urlsafe(16)
    with tempfile.TemporaryDirectory(prefix="readyyet-stills-") as tmp:
        env = {
            **os.environ,
            "READYYET_DB_PATH": str(Path(tmp) / "stills.db"),
            DEMO_PASSWORD_VARIABLE: secrets.token_urlsafe(16),
            REVIEWER_PASSWORD_VARIABLE: reviewer_password,
            "READYYET_SECRET_KEY": secrets.token_urlsafe(32),
            "READYYET_HOST": "127.0.0.1",
            "READYYET_PORT": str(_free_port()),
            "READYYET_SECURE_COOKIES": "0",
            "READYYET_BEHIND_CLOUDFLARE": "0",
        }
        base_url = f"http://127.0.0.1:{env['READYYET_PORT']}"
        log_path = Path(tmp) / "serve.log"

        print("Seeding a fresh database…")
        subprocess.run(_cli("seed"), env=env, check=True, cwd=REPO_ROOT, stdout=subprocess.DEVNULL)
        print(f"Starting the app on {base_url} (building the front end first)…")
        with open(log_path, "w") as log:
            server = subprocess.Popen(
                _cli("serve"), env=env, cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT
            )
        try:
            _wait_for_health(base_url, server, log_path)
            _take_stills(base_url, reviewer_password, folder)
        except StepFailed as failure:
            print(f"\nFAILED: {failure}", file=sys.stderr)
            raise SystemExit(1) from None
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()

    missing = missing_stills(folder)
    if missing:
        print(f"\nFAILED: stills missing from {folder}: {', '.join(missing)}", file=sys.stderr)
        raise SystemExit(1)
    print(f"\nAll {len(STILLS)} stills saved in {folder}:")
    for still in STILLS:
        print(f"  {still.filename}  {still.shows}")


def _cli(name: str) -> list[str]:
    """Run one of the app's own commands (`uv run seed`, `uv run serve`)."""
    return [sys.executable, "-c", f"from readyyet.cli import {name}; {name}()"]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_health(base_url: str, server: subprocess.Popen, log_path: Path) -> None:
    deadline = time.monotonic() + 180  # the front-end build comes first
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise StepFailed(f"the app exited before it started:\n{log_path.read_text()[-2000:]}")
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.5)
    raise StepFailed(f"the app did not answer /api/health within 3 minutes:\n{log_path.read_text()[-2000:]}")


def _take_stills(base_url: str, reviewer_password: str, folder: Path) -> None:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import Page, expect, sync_playwright

    expect.set_options(timeout=SCREEN_TIMEOUT_MS)
    stills = iter(STILLS)

    def see(locator, what: str) -> None:
        """Wait for an expected screen element, or fail naming the step."""
        try:
            expect(locator).to_be_visible()
        except AssertionError as error:
            raise StepFailed(f"step {current.filename}: expected {what}, but it did not appear.\n{error}") from None
        except PlaywrightError as error:
            raise StepFailed(f"step {current.filename}: expected {what}: {error.message}") from None

    def save(page: Page) -> None:
        page.screenshot(path=folder / current.filename)
        print(f"  saved {current.filename}")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        phone = {**p.devices[DEVICE], "locale": "zh-TW", "timezone_id": "Asia/Taipei"}
        vendor = browser.new_context(**phone, base_url=base_url).new_page()
        customer = browser.new_context(**phone, base_url=base_url).new_page()
        # A second Customer, so the first one's Board keeps only Ticket 1.
        other_customer = browser.new_context(**phone, base_url=base_url).new_page()

        def issue_ticket() -> tuple[int, str]:
            with vendor.expect_response(
                lambda r: r.url.endswith("/api/vendor/tickets") and r.request.method == "POST"
            ) as response:
                vendor.get_by_role("button", name="發一張新號碼牌").click()
            if response.value.status != 201:
                raise StepFailed(f"step {current.filename}: issuing a Ticket got HTTP {response.value.status}")
            body = response.value.json()
            return body["number"], body["claim_url"]

        def vendor_row(number: int):
            # Waiting and Ready Tickets both offer 取消, labelled with their number.
            return vendor.get_by_role("listitem").filter(
                has=vendor.get_by_role("button", name=f"{number} 號取消", exact=True)
            )

        def board_row(state: str):
            # Board rows are buttons (tapping one marks its pin), so match the <li> itself.
            return customer.locator("li").filter(has_text=REVIEWER_NAME).filter(has_text=state)

        # 1. The Vendor signs in.
        current = next(stills)
        vendor.goto("/vendor")
        see(vendor.get_by_role("heading", name="攤商登入"), "the sign-in form (攤商登入)")
        vendor.get_by_label("帳號").fill(REVIEWER_LOGIN)
        vendor.get_by_label("密碼").fill(reviewer_password)
        save(vendor)
        vendor.get_by_role("button", name="登入").click()
        see(vendor.get_by_role("heading", name=REVIEWER_NAME), f"the Vendor screen headed {REVIEWER_NAME}")

        # 2. The Vendor presses + and gets the one-time QR code.
        current = next(stills)
        first, first_claim_url = issue_ticket()
        see(vendor.get_by_role("img", name=f"{first} 號的 QR code"), f"the QR code for Ticket {first}")
        see(vendor.get_by_text("請顧客掃描 QR code"), "the scan prompt above the QR code")
        save(vendor)

        # 3. The Customer Claims the Ticket and the Board shows it Waiting.
        current = next(stills)
        customer.goto(first_claim_url)
        customer.wait_for_url("**/board/**", timeout=SCREEN_TIMEOUT_MS)
        see(customer.get_by_role("heading", name="我的號碼牌"), "the Board (我的號碼牌)")
        see(board_row("製作中").filter(has_text=str(first)), f"{REVIEWER_NAME}'s Ticket {first} as 製作中")
        save(customer)

        # 4. Error path: marking an unclaimed Ticket Ready is refused.
        current = next(stills)
        second, second_claim_url = issue_ticket()
        see(vendor.get_by_role("img", name=f"{second} 號的 QR code"), f"the QR code for Ticket {second}")
        see(vendor_row(second).get_by_text("未認領（需喊號）"), f"Ticket {second} marked 未認領")
        vendor.get_by_role("button", name=f"{second} 號可取餐").click()
        refusal = vendor.get_by_role("alert").filter(has_text=f"{second} 號無法變更")
        see(refusal.filter(has_text="未認領的請喊號"), "the refusal telling the Vendor to call the number")
        refusal.scroll_into_view_if_needed()
        save(vendor)

        # ...and the recovery: once a Customer scans it, the same tap works.
        current = next(stills)
        other_customer.goto(second_claim_url)
        other_customer.wait_for_url("**/board/**", timeout=SCREEN_TIMEOUT_MS)
        vendor.get_by_role("button", name="重新整理清單").click()
        see(vendor_row(second).get_by_text("已認領"), f"Ticket {second} marked 已認領 after the scan")
        vendor.get_by_role("button", name=f"{second} 號可取餐").click()
        done = vendor.get_by_role("status").filter(has_text=f"完成：{second} 號已標為可取餐")
        see(done, f"the note that Ticket {second} is now 可取餐")
        done.scroll_into_view_if_needed()
        save(vendor)

        # 5. The Vendor marks Ticket 1 Ready and the Board shows 可取餐.
        current = next(stills)
        vendor.get_by_role("button", name=f"{first} 號可取餐").click()
        see(vendor.get_by_role("status").filter(has_text=f"完成：{first} 號已標為可取餐"), "the Ready note")
        see(board_row("可取餐").filter(has_text=str(first)), f"{REVIEWER_NAME}'s Ticket {first} as 可取餐 on the Board")
        save(customer)

        # 6. The Vendor marks it Collected and the Board shows 已取餐.
        current = next(stills)
        vendor.get_by_role("button", name=f"{first} 號已取餐").click()
        see(vendor.get_by_role("status").filter(has_text=f"完成：{first} 號已標為已取餐"), "the Collected note")
        finished = customer.get_by_text("已取餐或已取消（1）")
        see(finished, "the collapsed 已取餐或已取消（1） group on the Board")
        finished.click()
        see(board_row("已取餐").filter(has_text=str(first)), f"{REVIEWER_NAME}'s Ticket {first} as 已取餐")
        save(customer)

        browser.close()


if __name__ == "__main__":
    main()
