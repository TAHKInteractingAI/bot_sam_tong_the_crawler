import os
import json
import zlib
import base64
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .browser import get_driver, display_screenshot, save_screenshot


def dismiss_teams_popups(driver):
    try:
        web_btns = driver.find_elements(
            By.XPATH,
            '//button[contains(., "Open Teams on the web") or contains(., "Mở Teams trên web")] | '
            '//a[contains(., "Open Teams on the web") or contains(., "Mở Teams trên web")] | '
            '//button[contains(text(), "Use the web app") or contains(text(), "Dùng ứng dụng web")] | '
            '//a[contains(text(), "Use the web app") or contains(text(), "Dùng ứng dụng web")]',
        )
        for btn in web_btns:
            try:
                if btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    time.sleep(2)
            except Exception:
                pass
    except Exception:
        pass

    try:
        close_banner_btns = driver.find_elements(
            By.XPATH,
            '//button[contains(@aria-label, "Dismiss") or contains(@aria-label, "Đóng") or contains(@aria-label, "Close") '
            'or contains(., "Dismiss") or contains(., "Not now") or contains(., "Got it") or contains(., "Không phải lúc này")] '
            '| //div[contains(., "desktop notifications")]//button[contains(@aria-label, "Close") or contains(@aria-label, "Dismiss") or text()="X"]',
        )
        for btn in close_banner_btns:
            try:
                if btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    time.sleep(0.5)
            except Exception:
                pass
    except Exception:
        pass


def ensure_chat_tab(driver):
    dismiss_teams_popups(driver)
    try:
        chat_btn = WebDriverWait(driver, 8).until(
            EC.element_to_be_clickable(
                (
                    By.XPATH,
                    '//button[contains(@data-tid, "app-bar-chat") '
                    'or contains(@aria-label, "Chat") '
                    'or contains(@aria-label, "Trò chuyện")] '
                    '| //div[@role="tab"][contains(@data-tid, "app-bar-chat") or contains(@aria-label, "Chat") or contains(@aria-label, "Trò chuyện")] '
                    '| //a[@role="tab"][contains(@data-tid, "app-bar-chat") or contains(@aria-label, "Chat") or contains(@aria-label, "Trò chuyện")]',
                )
            )
        )
        driver.execute_script("arguments[0].click();", chat_btn)
        time.sleep(2)
    except Exception as e:
        print(f"ℹ️ Tab Chat có thể đã chọn sẵn: {e}")


def is_chat_pane_ready(driver, timeout: int = 15) -> bool:
    """Kiểm tra khung nội dung tin nhắn của nhóm đã mở ra chưa."""
    pane_xpaths = [
        '//div[@data-tid="message-pane-list-viewport"]',
        '//div[@data-tid="chat-pane-message"]',
        '//div[@data-tid="message-body"]',
        '//div[@data-tid="ckeditor-replyConversation"]//div[@contenteditable="true"]',
        '//div[@role="main"]//div[@contenteditable="true"]',
    ]
    start = time.time()
    while time.time() - start < timeout:
        for xpath in pane_xpaths:
            try:
                for el in driver.find_elements(By.XPATH, xpath):
                    if el.is_displayed():
                        return True
            except Exception:
                pass
        time.sleep(1)
    return False


def _activate_chat_item(driver, item_el) -> bool:
    try:
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", item_el)
        time.sleep(0.5)
    except Exception:
        pass

    click_target = item_el
    try:
        sub_targets = item_el.find_elements(
            By.XPATH,
            './/span[string-length(normalize-space(text())) > 2] | .//button | .//a | .//*[@role="button"]',
        )
        if sub_targets:
            click_target = sub_targets[0]
    except Exception:
        pass

    try:
        ActionChains(driver).move_to_element(click_target).pause(0.2).click().perform()
    except Exception:
        try:
            click_target.click()
        except Exception:
            pass

    try:
        driver.execute_script(
            """
            const el = arguments[0], parent = arguments[1];
            el.focus(); el.click();
            if (parent && parent !== el) parent.click();
            """,
            click_target,
            item_el,
        )
    except Exception:
        pass

    try:
        item_el.send_keys(Keys.ENTER)
    except Exception:
        pass
    return True


def _find_matching_chat_element(driver, clean_chat_name: str):
    chat_item_xpath = (
        '//*[contains(@data-tid, "chat-list-item") '
        'or contains(@data-tid, "chat-item") '
        'or @data-item-type="chat" '
        'or @role="listitem" '
        'or @role="treeitem"]'
    )
    groups = driver.find_elements(By.XPATH, chat_item_xpath)
    candidates = []
    for g in groups:
        try:
            lines = [x.strip() for x in g.text.splitlines() if x.strip()]
            if lines and lines[0] in ["Unread", "Chưa đọc"]:
                lines.pop(0)
            if not lines:
                continue
            txt = lines[0]
            aria_label = g.get_attribute("aria-label") or ""
            title_attr = g.get_attribute("title") or ""
            target_str = (txt + " " + aria_label + " " + title_attr).lower()
            candidates.append((g, txt, target_str))
        except Exception:
            continue

    matched = next((c for c in candidates if c[1].strip().lower() == clean_chat_name), None)
    if not matched:
        matched = next((c for c in candidates if clean_chat_name in c[2]), None)
    return matched


def open_chat(driver, chat_name: str) -> bool:
    ensure_chat_tab(driver)
    dismiss_teams_popups(driver)
    clean_chat_name = chat_name.lower().strip()

    # 1. Tìm trực tiếp trong danh sách cuộc trò chuyện bên trái
    try:
        time.sleep(3)
        matched = _find_matching_chat_element(driver, clean_chat_name)
        if matched:
            g, txt, _ = matched
            print(f"👉 Tìm thấy nhóm trong danh sách: '{txt}'. Đang mở...")
            _activate_chat_item(driver, g)
            if is_chat_pane_ready(driver, timeout=15):
                display_screenshot(driver, "after_opening_chat.png")
                print(f"📂 Đã mở đúng nhóm: {txt}")
                return True
    except Exception as e:
        print(f"ℹ️ Quét danh sách ngoài ({e}). Chuyển sang tìm qua Filter...")

    # 2. Tìm qua thanh Filter (hỗ trợ chuẩn chữ tiếng Việt có dấu)
    try:
        try:
            filter_icon = driver.find_element(
                By.XPATH,
                '//button[@data-testid="simple-collab-left-rail-header-sticky-filter-v2-button"]'
                ' | //button[contains(@aria-keyshortcuts, "Ctrl+Shift+F")]'
                ' | //button[contains(@aria-label, "Filter") or contains(@aria-label, "Lọc")]',
            )
            driver.execute_script("arguments[0].click();", filter_icon)
            time.sleep(1)
        except Exception:
            pass

        search = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located(
                (
                    By.XPATH,
                    '//input[@data-testid="simple-collab-left-rail-sticky-filter-input"]'
                    ' | //input[@id="simple-collab-left-rail-sticky-filter-input-id"]'
                    ' | //input[contains(@placeholder, "Filter") or contains(@placeholder, "Lọc")]',
                )
            )
        )
        search.click()
        search.send_keys(Keys.CONTROL + "a")
        search.send_keys(Keys.BACKSPACE)

        print(f"🔍 Đang lọc danh sách với từ khóa: '{chat_name}'...")
        search.send_keys(chat_name)
        time.sleep(3)

        matched = _find_matching_chat_element(driver, clean_chat_name)
        if not matched:
            # Nếu vẫn chưa thấy ở Filter, thử lấy thẻ span có chứa text
            spans = driver.find_elements(By.XPATH, f"//span[contains(., '{chat_name}')]")
            if spans:
                _activate_chat_item(driver, spans[0])
            else:
                raise RuntimeError(f"Không tìm thấy nhóm chứa '{chat_name}' sau khi lọc.")
        else:
            _activate_chat_item(driver, matched[0])

        if is_chat_pane_ready(driver, timeout=15):
            display_screenshot(driver, "after_opening_chat.png")
            print(f"📂 Đã mở nhóm qua thanh Filter: {chat_name}")
            return True

        raise RuntimeError(f"Khung tin nhắn chưa sẵn sàng sau khi chọn '{chat_name}'")
    except Exception as e:
        display_screenshot(driver, "open_chat_error.png")
        print(f"❌ Lỗi khi mở chat '{chat_name}' (URL: {driver.current_url}): {e}")
        return False


def crawl_messages(driver) -> list[dict]:
    """
    Cuộn nhẹ khung chat để tải đủ tin nhắn hôm qua, sau đó gom tin từ:
    1. API fetch hook (window.__teamsCapturedMsgs) -> timestamp UTC chính xác.
    2. DOM fallback (nếu Teams load từ IndexedDB cache).
    """
    time.sleep(4)
    try:
        pane = driver.find_elements(
            By.XPATH,
            '//div[@data-tid="message-pane-list-viewport"] | //div[@role="main"]',
        )
        if pane:
            driver.execute_script(
                "arguments[0].scrollTop = Math.max(0, arguments[0].scrollTop - 2500);",
                pane[0],
            )
            time.sleep(3)
    except Exception:
        pass

    display_screenshot(driver, "after_scroll_chat.png")

    # 1. Lấy từ fetch hook
    api_msgs = driver.execute_script("return window.__teamsCapturedMsgs || [];") or []
    results = []
    seen = set()
    for m in api_msgs:
        msg_type = (m.get("messagetype") or "").lower()
        if not ("text" in msg_type or "richtext" in msg_type):
            continue
        ts = m.get("originalarrivaltime") or m.get("composetime") or ""
        content = m.get("content") or ""
        mid = m.get("id") or f"{ts}_{content[:30]}"
        if ts and content and mid not in seen:
            seen.add(mid)
            results.append({"id": mid, "timestamp_iso": ts, "content": content})

    if results:
        print(f"📥 Bắt được {len(results)} tin nhắn từ API nội bộ Teams.")
        return results

    # 2. Đọc dự phòng trực tiếp từ DOM nếu Teams phục vụ từ IndexedDB cache
    print("ℹ️ API hook không có dữ liệu (cache cục bộ), chuyển sang đọc trực tiếp từ DOM...")
    dom_msgs = driver.execute_script("""
        const items = [];
        const nodes = document.querySelectorAll('[data-tid="chat-pane-message"], [data-tid="message-body"]');
        nodes.forEach(node => {
            const box = node.closest('[data-tid="chat-pane-item"]') || node.parentElement?.parentElement;
            const timeEl = box ? box.querySelector('time[datetime]') : null;
            const dt = timeEl ? timeEl.getAttribute('datetime') : '';
            const headerTxt = box ? (box.innerText || '') : '';
            const html = node.innerHTML || node.innerText || '';
            if (html) {
                items.push({ timestamp_iso: dt, header_text: headerTxt, content: html });
            }
        });
        return items;
    """) or []
    print(f"📥 Đọc được {len(dom_msgs)} tin nhắn từ DOM.")
    return dom_msgs


def _load_session_data():
    encoded = os.getenv("TEAMS_SESSION")
    if not encoded and os.path.exists("teams_session.txt"):
        with open("teams_session.txt", "r", encoding="utf-8") as f:
            encoded = f.read().strip()
    if not encoded:
        return None
    raw_bytes = zlib.decompress(base64.b64decode(encoded))
    return json.loads(raw_bytes.decode("utf-8"))


def login():
    session_data = _load_session_data()
    if not session_data:
        print("❌ Không tìm thấy TEAMS_SESSION hoặc file teams_session.txt của bot SAM!")
        return None

    driver = None
    try:
        driver = get_driver()
        print("⏳ Đang nạp TEAMS_SESSION đăng nhập tài khoản bot SAM...")

        driver.execute_cdp_cmd("Network.enable", {})
        allowed_keys = {
            "name", "value", "domain", "path", "secure", "httpOnly", "sameSite", "expires", "priority"
        }
        clean_cookies = []
        for c in session_data.get("cookies", []):
            item = {k: v for k, v in c.items() if k in allowed_keys and v is not None}
            if item.get("expires", 1) <= 0:
                item.pop("expires", None)
            clean_cookies.append(item)

        driver.execute_cdp_cmd("Network.setCookies", {"cookies": clean_cookies})
        driver.get("https://teams.live.com/v2/")
        time.sleep(3)

        local_storage = session_data.get("localStorage", {})
        if local_storage:
            for k, v in local_storage.items():
                driver.execute_script(
                    "window.localStorage.setItem(arguments[0], arguments[1]);", k, v
                )
            driver.get("https://teams.live.com/v2/")

        try:
            sso_btn = WebDriverWait(driver, 6).until(
                EC.element_to_be_clickable(
                    (By.XPATH, '//button[contains(., "Sign in")] | //button[contains(., "Đăng nhập")]')
                )
            )
            sso_btn.click()
        except Exception:
            pass

        try:
            WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.XPATH, '//*[contains(text(), "Retry")]'))
            )
            driver.execute_script("window.location.replace('https://teams.live.com/v2/');")
        except Exception:
            pass

        print("⏳ Đang chờ giao diện Teams nạp xong (tối đa 75s)...")
        start_wait = time.time()
        max_wait = 75
        while time.time() - start_wait < max_wait:
            current_url = (driver.current_url or "").lower()
            dismiss_teams_popups(driver)

            is_login_domain = any(
                d in current_url
                for d in ("login.microsoftonline.com", "login.live.com", "account.live.com")
            )
            chat_indicators = driver.find_elements(
                By.XPATH,
                '//button[contains(@data-tid, "app-bar-chat") or contains(@aria-label, "Chat") or contains(@aria-label, "Trò chuyện")] '
                '| //div[@role="tablist"] '
                '| //div[contains(@data-tid, "chat-list-item") or contains(@data-tid, "chat-item")] '
                '| //*[@role="treeitem" or @role="listitem"]',
            )
            if chat_indicators and not is_login_domain:
                print(f"✅ Tài khoản bot SAM đã sẵn sàng sau {int(time.time() - start_wait)}s!")
                dismiss_teams_popups(driver)
                save_screenshot(driver, "after_login_success.png")
                return driver
            time.sleep(3)

        save_screenshot(driver, "login_timeout_error.png")
        print(f"❌ Hết thời gian chờ {max_wait}s (có thể session hết hạn). URL: {driver.current_url}")
        driver.quit()
        return None
    except Exception as e:
        print(f"❌ Đăng nhập bằng Session thất bại: {e}")
        if driver:
            save_screenshot(driver, "login_error.png")
            try:
                driver.quit()
            except Exception:
                pass
        return None