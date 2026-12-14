"""Manual browser smoke test: python frontend/tests/transit-ui-smoke.py"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


frontend = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(frontend)))
Thread(target=server.serve_forever, daemon=True).start()

try:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, channel="chrome")
        page = browser.new_page()
        page.route("https://**/*", lambda route: route.abort())
        page.add_init_script("""
            localStorage.setItem('reschool_auth_user', JSON.stringify({
                uid: 'test-receiver', displayName: 'Học sinh thử nghiệm',
                studentClass: '7A1', school: 'Trường THCS Ái Quốc',
                profileCompleted: true
            }));
        """)
        page.goto(f"http://127.0.0.1:{server.server_port}/index.html", wait_until="domcontentloaded")
        page.wait_for_function("window.reschoolApp && window.reschoolApp.allItems.length > 0", timeout=20000)
        code = page.evaluate("""async () => {
            const { api } = await import('./js/api.js');
            const request = await api.createItemRequest({
                item_id: 'item-hp-aq-01', item_title: 'Bộ SGK lớp 7',
                item_category: 'TEXTBOOK', giver_id: 'test-giver', giver_name: 'Bạn cho',
                requester_id: 'test-receiver', requester_name: 'Học sinh thử nghiệm',
                transit_station: 'Thư viện trường', transit_code: null
            });
            window.reschoolApp.switchTab('requests');
            document.querySelector('[data-requests-subtab="sent"]').click();
            await window.reschoolApp.loadData();
            return request.transit_code;
        }""")
        button = page.locator(".btn-view-my-sent-ticket").filter(has_text="Xem lại mã")
        button.click()
        assert page.locator("#display-transit-code").inner_text() == code
        assert page.locator(".transit-steps-guide").is_hidden()
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("window.reschoolApp && window.reschoolApp.allItems.length > 0", timeout=20000)
        page.evaluate("""() => {
            window.reschoolApp.switchTab('requests');
            document.querySelector('[data-requests-subtab="sent"]').click();
        }""")
        page.locator(".btn-view-my-sent-ticket").filter(has_text="Xem lại mã").click()
        assert page.locator("#display-transit-code").inner_text() == code
        page.evaluate("""async () => {
            const { api } = await import('./js/api.js');
            const request = api.getItemRequests().find(r => r.requester_id === 'test-receiver');
            await api.updateRequestStatus(request.id, 'ACCEPTED');
            await window.reschoolApp.loadData();
        }""")
        page.locator(".btn-close-transit-modal").click()
        page.locator(".btn-view-my-sent-ticket").filter(has_text="Xem phiếu nhận đồ").click()
        assert page.locator("#display-transit-code").inner_text() == code
        assert page.locator(".transit-steps-guide").is_visible()
        browser.close()
        print("PASS: transit code visible, retained after reload and approval")
finally:
    server.shutdown()
