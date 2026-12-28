import os
import re
import html
import json
import zlib
import base64
import time
import datetime
from typing import Optional

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .browser import get_driver, display_screenshot, save_screenshot
from .config import get_hcm_yesterday_range
from .composer.report_parser import parse_iso_to_hcm, parse_dom_datetime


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


def _name_matches(candidate_text: str, expected_name: str) -> bool:
    cand = re.sub(
        r"\s+", " ", (candidate_text or "")
    ).strip().lower()

    exp = re.sub(
        r"\s+", " ", (expected_name or "")
    ).strip().lower()

    if not cand or not exp:
        return False

    if cand == exp or exp in cand:
        return True

    if cand.endswith(("...", "…")):
        prefix = cand.rstrip(".…").strip()

        if len(prefix) >= 10 and exp.startswith(prefix):
            return True

    return False


def _verify_opened_chat_header(
    driver,
    expected_chat_name: str
) -> bool:
    header_xpaths = [
        '//*[@data-tid="chat-title"]',
        '//*[@data-tid="thread-header-title"]',
        '//div[@role="main"]//h2',
        '//header//h2',
        '//*[@data-tid="chat-header"]//span',
    ]

    found_headers = []

    for xpath in header_xpaths:
        try:
            for el in driver.find_elements(By.XPATH, xpath):
                if el.is_displayed():
                    txt = (el.text or "").strip()

                    if txt:
                        found_headers.append(txt)

                        if _name_matches(txt, expected_chat_name):
                            return True

        except Exception:
            pass

    if found_headers:
        print(
            f"⚠️ Tiêu đề khung chat hiện tại "
            f"({found_headers[:2]}) chưa khớp "
            f"'{expected_chat_name}'."
        )

    return False


def is_chat_pane_ready(
    driver,
    expected_chat_name: str = "",
    timeout: int = 15
) -> bool:
    pane_xpaths = [
        '//div[@data-tid="message-pane-list-viewport"]',
        '//div[@data-tid="chat-pane-message"]',
        '//div[@data-tid="message-body"]',
        '//div[@data-tid="ckeditor-replyConversation"]//div[@contenteditable="true"]',
        '//div[@role="main"]//div[@contenteditable="true"]',
    ]

    start = time.time()

    while time.time() - start < timeout:
        pane_visible = False

        for xpath in pane_xpaths:
            try:
                for el in driver.find_elements(By.XPATH, xpath):
                    if el.is_displayed():
                        pane_visible = True
                        break

                if pane_visible:
                    break

            except Exception:
                pass

        if pane_visible:
            if (
                not expected_chat_name
                or _verify_opened_chat_header(
                    driver,
                    expected_chat_name
                )
            ):
                return True

        time.sleep(1)

    return False


def _activate_chat_item(driver, item_el) -> bool:
    try:
        driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});",
            item_el,
        )
        time.sleep(0.5)

    except Exception:
        pass

    click_target = item_el

    try:
        sub_targets = item_el.find_elements(
            By.XPATH,
            './/span[string-length(normalize-space(text())) > 2] '
            '| .//button | .//a | .//*[@role="button"]',
        )

        if sub_targets:
            click_target = sub_targets[0]

    except Exception:
        pass

    try:
        ActionChains(driver).move_to_element(
            click_target
        ).pause(0.2).click().perform()

    except Exception:
        try:
            click_target.click()
        except Exception:
            pass

    try:
        driver.execute_script(
            """
            const el = arguments[0], parent = arguments[1];

            el.focus();
            el.click();

            if (parent && parent !== el) {
                parent.click();
            }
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


def _find_matching_chat_element(driver, chat_name: str):
    chat_item_xpath = (
        '//*[contains(@data-tid, "chat-list-item") '
        'or contains(@data-tid, "chat-item") '
        'or @data-item-type="chat" '
        'or @role="listitem" '
        'or @role="treeitem"]'
    )

    clean_chat_name = chat_name.lower().strip()

    groups = driver.find_elements(
        By.XPATH,
        chat_item_xpath,
    )

    candidates = []

    for g in groups:
        try:
            lines = [
                x.strip()
                for x in g.text.splitlines()
                if x.strip()
            ]

            if lines and lines[0] in ["Unread", "Chưa đọc"]:
                lines.pop(0)

            if not lines:
                continue

            txt = lines[0]

            aria_label = g.get_attribute("aria-label") or ""
            title_attr = g.get_attribute("title") or ""

            candidates.append(
                (
                    g,
                    txt,
                    f"{txt} {aria_label} {title_attr}",
                )
            )

        except Exception:
            continue

    matched = next(
        (
            c
            for c in candidates
            if c[1].strip().lower() == clean_chat_name
        ),
        None,
    )

    if not matched:
        matched = next(
            (
                c
                for c in candidates
                if _name_matches(c[1], chat_name)
                or _name_matches(c[2], chat_name)
            ),
            None,
        )

    return matched


def open_chat(driver, chat_name: str) -> bool:
    ensure_chat_tab(driver)
    dismiss_teams_popups(driver)

    already_opened = _verify_opened_chat_header(
        driver,
        chat_name,
    )

    if not already_opened:
        try:
            driver.execute_script(
                "window.__teamsCapturedMsgs = [];"
            )
        except Exception:
            pass

    # Tìm trực tiếp trong danh sách cuộc trò chuyện bên trái.
    try:
        time.sleep(3)

        matched = _find_matching_chat_element(
            driver,
            chat_name,
        )

        if matched:
            g, txt, _ = matched

            print(
                f"👉 Tìm thấy nhóm trong danh sách: "
                f"'{txt}'. Đang mở..."
            )

            _activate_chat_item(driver, g)

            if is_chat_pane_ready(
                driver,
                expected_chat_name=chat_name,
                timeout=15,
            ):
                display_screenshot(
                    driver,
                    "after_opening_chat.png",
                )

                print(f"📂 Đã mở đúng nhóm: {txt}")
                return True

    except Exception as e:
        print(
            f"ℹ️ Quét danh sách ngoài ({e}). "
            f"Chuyển sang tìm qua Filter..."
        )

    # Tìm qua thanh Filter.
    try:
        try:
            filter_icon = driver.find_element(
                By.XPATH,
                '//button[@data-testid="simple-collab-left-rail-header-sticky-filter-v2-button"]'
                ' | //button[contains(@aria-keyshortcuts, "Ctrl+Shift+F")]'
                ' | //button[contains(@aria-label, "Filter") or contains(@aria-label, "Lọc")]',
            )

            driver.execute_script(
                "arguments[0].click();",
                filter_icon,
            )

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

        print(
            f"🔍 Đang lọc danh sách với từ khóa: "
            f"'{chat_name}'..."
        )

        search.send_keys(chat_name)
        time.sleep(3)

        matched = _find_matching_chat_element(
            driver,
            chat_name,
        )

        if not matched:
            target_span = None

            for sp in driver.find_elements(By.TAG_NAME, "span"):
                try:
                    if _name_matches(sp.text or "", chat_name):
                        target_span = sp
                        break
                except Exception:
                    continue

            if target_span:
                _activate_chat_item(driver, target_span)

            else:
                raise RuntimeError(
                    f"Không tìm thấy nhóm chứa "
                    f"'{chat_name}' sau khi lọc."
                )

        else:
            _activate_chat_item(driver, matched[0])

        if is_chat_pane_ready(
            driver,
            expected_chat_name=chat_name,
            timeout=15,
        ):
            display_screenshot(
                driver,
                "after_opening_chat.png",
            )

            print(
                f"📂 Đã mở đúng nhóm qua thanh Filter: "
                f"{chat_name}"
            )

            return True

        raise RuntimeError(
            f"Khung tin nhắn chưa mở đúng nhóm "
            f"'{chat_name}'"
        )

    except Exception as e:
        display_screenshot(
            driver,
            "open_chat_error.png",
        )

        print(
            f"❌ Lỗi khi mở chat '{chat_name}' "
            f"(URL: {driver.current_url}): {e}"
        )

        return False


def _plain_signature(raw_html: str) -> str:
    """
    Chuẩn hóa nội dung HTML để đối chiếu.

    Không cắt 120 ký tự đầu vì các báo cáo hằng ngày
    có thể sử dụng cùng một mẫu nội dung.
    """
    txt = html.unescape(
        re.sub(
            r"<[^>]+>",
            " ",
            raw_html or "",
        )
    )

    return re.sub(r"\s+", " ", txt).strip().lower()


def _extract_dom_messages(driver) -> list[dict]:
    return driver.execute_script(
        r"""
        const items = [];

        let currentDividerDate = '';
        let lastAuthor = '';

        const visitedNodes = new Set();

        const viewport = document.querySelector(
            '[data-tid="message-pane-list-viewport"], [role="main"]'
        ) || document.body;

        const vpRect = viewport.getBoundingClientRect();

        let selfName = 'Bot SAM';

        const meBtn = document.querySelector(
            '[data-tid="me-control-avatar"], button[aria-label*="Profile"], button[aria-label*="Hồ sơ"]'
        );

        if (meBtn) {
            const label = (
                meBtn.getAttribute('aria-label')
                || meBtn.getAttribute('title')
                || ''
            ).trim();

            if (
                label
                && label.length < 60
                && !/profile|hồ sơ/i.test(label)
            ) {
                selfName = label;
            }
        }

        const dateOnlyRegex = /(hôm\s*qua|hôm\s*nay|yesterday|today|thứ\s*(hai|ba|tư|năm|sáu|bảy|[2-7])|chủ\s*nhật|\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2})/i;

        const timeOnlyRegex = /^\d{1,2}:\d{2}(?:\s*(?:SA|CH|AM|PM))?$/i;

        const walker = document.createTreeWalker(
            viewport,
            NodeFilter.SHOW_ELEMENT
        );

        let node;

        while ((node = walker.nextNode())) {
            if (
                node.parentElement
                && node.parentElement.closest(
                    '[data-tid="chat-pane-message"], [data-tid="message-body"]'
                )
            ) {
                continue;
            }

            if (
                node.matches(
                    '[data-tid="chat-pane-message"], [data-tid="message-body"]'
                )
            ) {
                if (visitedNodes.has(node)) {
                    continue;
                }

                visitedNodes.add(node);

                const box = node.closest(
                    '[data-tid="chat-pane-item"], [role="listitem"]'
                ) || node.parentElement || node;

                const authorEl = box
                    ? box.querySelector(
                        '[data-tid="message-author-name"], [data-tid*="author"]'
                    )
                    : null;

                const author = authorEl
                    ? (authorEl.innerText || '').trim()
                    : '';

                const timeEl = box
                    ? box.querySelector(
                        'time[datetime], time, [data-tid*="timestamp"]'
                    )
                    : null;

                const dt = timeEl
                    ? (timeEl.getAttribute('datetime') || '')
                    : '';

                const timeLabel = timeEl
                    ? (
                        timeEl.innerText
                        || timeEl.getAttribute('aria-label')
                        || ''
                    ).replace(/\s+/g, ' ').trim()
                    : '';

                const msgRect = node.getBoundingClientRect();

                const isRightAligned = (
                    vpRect.width > 0
                    && (msgRect.left - vpRect.left) > vpRect.width * 0.25
                );

                let resolvedSender = '';

                if (author) {
                    resolvedSender = author;
                    lastAuthor = author;
                } else if (isRightAligned) {
                    resolvedSender = selfName;
                } else {
                    resolvedSender = lastAuthor;
                }

                let headerTxt = '';

                if (
                    timeLabel
                    && dateOnlyRegex.test(timeLabel)
                ) {
                    headerTxt = timeLabel;

                } else if (
                    currentDividerDate
                    && timeLabel
                ) {
                    headerTxt = currentDividerDate + ' | ' + timeLabel;

                } else {
                    headerTxt = timeLabel || currentDividerDate;
                }

                const bodyNode = node.querySelector(
                    '[data-tid="message-body"]'
                ) || node;

                const msgHtml = (
                    bodyNode.innerHTML
                    || bodyNode.innerText
                    || ''
                );

                if (msgHtml) {
                    items.push({
                        sender: resolvedSender,
                        timestamp_iso: dt,
                        header_text: headerTxt,
                        content: msgHtml,
                    });
                }

                continue;
            }

            const txt = (
                node.innerText || ''
            ).replace(/\s+/g, ' ').trim();

            if (!txt || txt.length > 50) {
                continue;
            }

            if (
                node.querySelector(
                    '[data-tid="chat-pane-message"], [data-tid="message-body"]'
                )
            ) {
                continue;
            }

            if (dateOnlyRegex.test(txt)) {
                currentDividerDate = txt;

            } else if (
                timeOnlyRegex.test(txt)
                && currentDividerDate
                && !/\d{1,2}:\d{2}/.test(currentDividerDate)
            ) {
                currentDividerDate = currentDividerDate + ' ' + txt;
            }
        }

        return items;
        """
    ) or []


def _earliest_loaded_dt(
    driver,
    dom_msgs: list[dict],
    start_vn: datetime.datetime,
) -> Optional[datetime.datetime]:
    now_hcm = start_vn + datetime.timedelta(days=1)

    earliest = None

    api_msgs = driver.execute_script(
        "return window.__teamsCapturedMsgs || [];"
    ) or []

    for m in api_msgs:
        ts = (
            m.get("originalarrivaltime")
            or m.get("composetime")
            or ""
        )

        dt = parse_iso_to_hcm(ts)

        if dt and (earliest is None or dt < earliest):
            earliest = dt

    for dm in dom_msgs:
        dt = parse_iso_to_hcm(
            dm.get("timestamp_iso", "")
        ) or parse_dom_datetime(
            dm.get("header_text", ""),
            now_hcm=now_hcm,
        )

        if dt and (earliest is None or dt < earliest):
            earliest = dt

    return earliest


def crawl_messages(driver) -> list[dict]:
    """
    Cuộn xuống đáy trước để không sót tin mới nhất.

    Sau đó cuộn lên trên tới khi chạm mốc
    trước ngày hôm qua (00:00 UTC+7).

    Giữ lại các báo cáo có nội dung giống nhau
    nhưng được gửi vào những ngày khác nhau.
    """
    time.sleep(3)

    # Cuộn xuống cuối khung chat.
    try:
        driver.execute_script(
            """
            const pane = document.querySelector(
                '[data-tid="message-pane-list-viewport"], [role="main"]'
            );

            if (pane) {
                pane.scrollTop = pane.scrollHeight;
            }
            """
        )

        time.sleep(2)

    except Exception:
        pass

    start_vn, _ = get_hcm_yesterday_range()

    dom_snapshot_map: dict[tuple, dict] = {}

    def _collect_dom_into_snapshot():
        batch = _extract_dom_messages(driver)

        for dm in batch:
            sig = _plain_signature(
                dm.get("content", "")
            )

            # Chống trùng giữa các lần cuộn.
            # Phải xét thời gian, người gửi và toàn bộ nội dung.
            key = (
                dm.get("timestamp_iso")
                or dm.get("header_text", ""),
                dm.get("sender", ""),
                dm.get("content", ""),
            )

            if sig and key not in dom_snapshot_map:
                dom_snapshot_map[key] = dm

        return batch

    current_dom = _collect_dom_into_snapshot()

    stuck_top_count = 0

    # Cuộn lên để lấy đủ dữ liệu ngày hôm qua.
    for step in range(15):
        earliest = _earliest_loaded_dt(
            driver,
            current_dom,
            start_vn,
        )

        if earliest and earliest < start_vn:
            print(
                f"⏹️ Đã cuộn tới tin lúc "
                f"{earliest.strftime('%d/%m %H:%M')} "
                f"(trước ngày hôm qua). Dừng cuộn."
            )
            break

        try:
            scroll_info = driver.execute_script(
                """
                const pane = document.querySelector(
                    '[data-tid="message-pane-list-viewport"], [role="main"]'
                );

                if (!pane) {
                    return null;
                }

                const prevTop = pane.scrollTop;

                pane.scrollTop = Math.max(
                    0,
                    prevTop - 1800
                );

                return {
                    prevTop: prevTop,
                    newTop: pane.scrollTop
                };
                """
            )

        except Exception:
            scroll_info = None

        time.sleep(2.5)

        current_dom = _collect_dom_into_snapshot()

        if not scroll_info or (
            scroll_info["prevTop"] == 0
            and scroll_info["newTop"] == 0
        ):
            stuck_top_count += 1

            if stuck_top_count >= 2:
                print(
                    f"⏹️ Đã chạm đỉnh khung chat "
                    f"sau {step + 1} bước cuộn."
                )
                break

        else:
            stuck_top_count = 0

    display_screenshot(
        driver,
        "after_scroll_chat.png",
    )

    # Xây dựng dữ liệu hỗ trợ nhận diện người gửi.
    dom_sender_by_sig = {}

    for dm in dom_snapshot_map.values():
        sig = _plain_signature(
            dm.get("content", "")
        )

        if sig and dm.get("sender"):
            dom_sender_by_sig[sig] = dm["sender"]

    results = []

    seen_ids = set()

    # Thu thập tin nhắn từ API nếu có.
    api_msgs = driver.execute_script(
        "return window.__teamsCapturedMsgs || [];"
    ) or []

    for m in api_msgs:
        msg_type = (
            m.get("messagetype") or ""
        ).lower()

        if not (
            "text" in msg_type
            or "richtext" in msg_type
        ):
            continue

        ts = (
            m.get("originalarrivaltime")
            or m.get("composetime")
            or ""
        )

        content = m.get("content") or ""

        mid = str(
            m.get("id")
            or m.get("clientmessageid")
            or f"{ts}_{content}"
        )

        sig = _plain_signature(content)

        sender = (
            m.get("imdisplayname")
            or m.get("fromDisplayNameInHeader")
            or dom_sender_by_sig.get(sig, "")
        )

        if ts and content and mid not in seen_ids:
            seen_ids.add(mid)

            results.append(
                {
                    "id": mid,
                    "messagetype": msg_type,
                    "sender": sender,
                    "timestamp_iso": ts,
                    "content": content,
                }
            )

    # QUAN TRỌNG:
    # Không loại tin nhắn DOM chỉ vì nội dung giống nhau.
    #
    # Báo cáo ngày 26/12 và 27/12 có thể giống hoàn toàn.
    # Cả hai phải được giữ lại để parser lọc đúng ngày.
    #
    # Parser sẽ đối chiếu API và DOM sau khi chuyển
    # thời gian về giờ Việt Nam và lọc ngày.
    added_from_dom = len(dom_snapshot_map)

    results.extend(dom_snapshot_map.values())

    print(
        f"📥 Thu thập được {len(results)} tin nhắn thô "
        f"(API: {len(results) - added_from_dom}, "
        f"DOM bổ sung: {added_from_dom})."
    )

    return results


def _load_session_data():
    encoded = os.getenv("TEAMS_SESSION")

    if not encoded and os.path.exists("teams_session.txt"):
        with open(
            "teams_session.txt",
            "r",
            encoding="utf-8",
        ) as f:
            encoded = f.read().strip()

    if not encoded:
        return None

    raw_bytes = zlib.decompress(
        base64.b64decode(encoded)
    )

    return json.loads(
        raw_bytes.decode("utf-8")
    )


def login():
    session_data = _load_session_data()

    if not session_data:
        print(
            "❌ Không tìm thấy TEAMS_SESSION "
            "hoặc file teams_session.txt của bot SAM!"
        )
        return None

    driver = None

    try:
        driver = get_driver()

        print(
            "⏳ Đang nạp TEAMS_SESSION "
            "đăng nhập tài khoản bot SAM..."
        )

        driver.execute_cdp_cmd(
            "Network.enable",
            {},
        )

        allowed_keys = {
            "name",
            "value",
            "domain",
            "path",
            "secure",
            "httpOnly",
            "sameSite",
            "expires",
            "priority",
        }

        clean_cookies = []

        for c in session_data.get("cookies", []):
            item = {
                k: v
                for k, v in c.items()
                if k in allowed_keys and v is not None
            }

            if item.get("expires", 1) <= 0:
                item.pop("expires", None)

            clean_cookies.append(item)

        driver.execute_cdp_cmd(
            "Network.setCookies",
            {
                "cookies": clean_cookies,
            },
        )

        driver.get("https://teams.live.com/v2/")

        time.sleep(3)

        local_storage = session_data.get(
            "localStorage",
            {},
        )

        if local_storage:
            for k, v in local_storage.items():
                driver.execute_script(
                    "window.localStorage.setItem(arguments[0], arguments[1]);",
                    k,
                    v,
                )

            driver.get("https://teams.live.com/v2/")

        try:
            sso_btn = WebDriverWait(driver, 6).until(
                EC.element_to_be_clickable(
                    (
                        By.XPATH,
                        '//button[contains(., "Sign in")] '
                        '| //button[contains(., "Đăng nhập")]',
                    )
                )
            )

            sso_btn.click()

        except Exception:
            pass

        try:
            WebDriverWait(driver, 8).until(
                EC.presence_of_element_located(
                    (
                        By.XPATH,
                        '//*[contains(text(), "Retry")]',
                    )
                )
            )

            driver.execute_script(
                "window.location.replace('https://teams.live.com/v2/');"
            )

        except Exception:
            pass

        print(
            "⏳ Đang chờ giao diện Teams nạp xong "
            "(tối đa 75s)..."
        )

        start_wait = time.time()

        max_wait = 75

        while time.time() - start_wait < max_wait:
            current_url = (
                driver.current_url or ""
            ).lower()

            dismiss_teams_popups(driver)

            is_login_domain = any(
                d in current_url
                for d in (
                    "login.microsoftonline.com",
                    "login.live.com",
                    "account.live.com",
                )
            )

            chat_indicators = driver.find_elements(
                By.XPATH,
                '//button[contains(@data-tid, "app-bar-chat") or contains(@aria-label, "Chat") or contains(@aria-label, "Trò chuyện")] '
                '| //div[@role="tablist"] '
                '| //div[contains(@data-tid, "chat-list-item") or contains(@data-tid, "chat-item")] '
                '| //*[@role="treeitem" or @role="listitem"]',
            )

            if chat_indicators and not is_login_domain:
                print(
                    f"✅ Tài khoản bot SAM đã sẵn sàng "
                    f"sau {int(time.time() - start_wait)}s!"
                )

                dismiss_teams_popups(driver)

                save_screenshot(
                    driver,
                    "after_login_success.png",
                )

                return driver

            time.sleep(3)

        save_screenshot(
            driver,
            "login_timeout_error.png",
        )

        print(
            f"❌ Hết thời gian chờ {max_wait}s "
            f"(có thể session hết hạn). "
            f"URL: {driver.current_url}"
        )

        driver.quit()

        return None

    except Exception as e:
        print(
            f"❌ Đăng nhập bằng Session thất bại: {e}"
        )

        if driver:
            save_screenshot(
                driver,
                "login_error.png",
            )

            try:
                driver.quit()
            except Exception:
                pass

        return None