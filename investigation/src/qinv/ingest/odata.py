"""Read-only OData client for SAP Gateway / released CDS views (S/4HANA) and standard OData (ECC).

Phase: after the first paying SAP plant (roadmap months 7-9). Only GET is implemented on purpose.
Technical user, least privilege, credentials from the plant's vault, never stored in this repo.
"""
from __future__ import annotations


class ODataReader:
    def __init__(self, base_url: str, session):
        self.base_url, self.session = base_url.rstrip("/"), session   # a requests.Session the plant configures

    def get(self, entity_set: str, select: list[str], filter_: str | None = None, top: int = 5000) -> list[dict]:
        params = {"$select": ",".join(select), "$top": str(top), "$format": "json"}
        if filter_:
            params["$filter"] = filter_
        r = self.session.get(f"{self.base_url}/{entity_set}", params=params, timeout=60)
        r.raise_for_status()
        body = r.json()
        return body.get("value") or body.get("d", {}).get("results", [])
