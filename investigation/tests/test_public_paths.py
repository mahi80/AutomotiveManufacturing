"""Only the VERITAS site, its assistant and Ask SAP are open without sign-in; the rest of the app stays behind it."""
import veritas_site
from qinv.web.auth import OPEN_PATHS


def test_only_the_site_is_public():
    assert all(p in OPEN_PATHS for p in veritas_site.PUBLIC_PATHS)
    assert not any(p in ("/", "/api", "/api/", "/classic", "/twin", "/twin/") for p in OPEN_PATHS)


def test_insight_summary_stays_private():
    assert "/api/insight/event" in OPEN_PATHS
    assert not any("/api/insight".startswith(p) for p in OPEN_PATHS)   # the summary needs sign-in
