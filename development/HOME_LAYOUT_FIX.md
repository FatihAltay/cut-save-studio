# Home catalog and brand layout

The Catalog component was gated to `/uygulama`, so home never rendered desktop downloads, plan cards or the feature table. Home now reuses that component; `/uygulama` remains available. The existing localized slogan moves from the hero to immediately below the header brand, retaining the accent color. Header controls wrap independently on narrow screens.

No quotas, prices, release catalog or retired editor entry points changed. Based on PR43 merge 1bb573b0f381c6e68f4c84bdaaa37199a358b037.

Validation: TypeScript/Vite production build passed (existing bundle-size advisory); all 32 client test files passed; git diff --check passed. The headless Edge browser test passed 24 route/locale/viewport combinations: home and /uygulama, tr/en/ar, widths 320/390/768/1440. It checks catalog presence, shared weekly values, page scroll, absence of horizontal overflow, and slogan position/accent color. Public-shell HTTP responses are mocked; this is not a live deployment or media-processing test.

To repeat from repository root after building, generate a UTF-8 JSON fixture from `{**web.plan_policy.public_policy(), "releases": []}`, then run `node development/test_home_layout_browser.mjs <fixture.json>`. Set PLAYWRIGHT_MODULE to an existing Playwright installation and BROWSER_EXECUTABLE to an existing Chromium/Edge executable if needed; the test installs nothing and mocks all HTTP requests.
