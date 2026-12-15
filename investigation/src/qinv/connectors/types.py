"""The connector types: each one makes real network calls to the system it names.

ServiceNow   REST Table API, basic auth or OAuth (password or client credentials grant); reads any table, creates problems.
OData / SAP  OData v2 or v4 services, such as SAP S/4HANA (API_PRODUCTION_ORDER_2_SRV, API_MATERIAL_DOCUMENT_SRV,
             API_QUALITYNOTIFICATION...) or the SAP Business Accelerator Hub sandbox (API key); lists entity sets, reads rows.
SQL database A plant's MES, historian or quality database (PostgreSQL or MySQL), read-only.
OPC UA       Ignition, Kepware or any OPC UA server: browses the address space, reads values and tag history. Security
             None, or Basic256Sha256 Sign & Encrypt with a client certificate the plant trusts.
REST / JSON  Any JSON API with a token: LIMS, MES, Ignition WebDev endpoints.
"""
from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlparse

import httpx

from .core import ConnectorError, check_host, check_url, table

TIMEOUT = httpx.Timeout(20.0, connect=10.0)
UA = {"User-Agent": "qinv-connector/1.0", "Accept": "application/json"}


def _http_error(e: Exception, what: str) -> ConnectorError:
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        hint = {401: "the user name, password or token is wrong", 403: "the account lacks a role to read this", 404: "the address or table does not exist",
                429: "too many requests; try again in a minute"}.get(code, "")
        body = e.response.text[:200].replace("\n", " ")
        return ConnectorError(f"{what}: HTTP {code}{' — ' + hint if hint else ''}. {body}")
    if isinstance(e, httpx.TimeoutException):
        return ConnectorError(f"{what}: no answer within 20 seconds. Is the system reachable from the internet?")
    if isinstance(e, httpx.RequestError):
        return ConnectorError(f"{what}: {type(e).__name__} {str(e)[:160]}")
    return ConnectorError(f"{what}: {type(e).__name__} {str(e)[:160]}")


class Base:
    type = label = ""
    blurb = ""
    fields: list[dict] = []
    presets: list[dict] = []

    async def test(self, cfg: dict, sec: dict) -> str: ...
    async def browse(self, cfg: dict, sec: dict) -> list[dict]: ...
    async def fetch(self, cfg: dict, sec: dict, item: str, limit: int) -> dict: ...


# ---------------------------------------------------------------- ServiceNow

class ServiceNow(Base):
    type, label = "servicenow", "ServiceNow"
    blurb = "Incidents, problems, changes and the CMDB over the REST Table API. Raising a problem from a CAPA creates it in your instance."
    fields = [
        {"name": "instance", "label": "Instance address", "placeholder": "https://dev12345.service-now.com", "required": True},
        {"name": "auth", "label": "Sign-in", "options": {"basic": "User name and password", "oauth": "OAuth (application registry)"}, "default": "basic"},
        {"name": "username", "label": "User name", "placeholder": "integration.user"},
        {"name": "password", "label": "Password", "secret": True},
        {"name": "client_id", "label": "OAuth client id", "show_if": {"auth": "oauth"}},
        {"name": "client_secret", "label": "OAuth client secret", "secret": True, "show_if": {"auth": "oauth"}},
    ]
    presets = [{"name": "ServiceNow developer instance", "values": {"instance": "https://devNNNNN.service-now.com", "auth": "basic", "username": "admin"},
                "help": "A free personal developer instance from developer.servicenow.com works for a trial."}]
    TABLES = [("incident", "Incidents"), ("problem", "Problems"), ("change_request", "Change requests"), ("cmdb_ci", "Configuration items"),
              ("cmdb_ci_equipment", "Equipment (CMDB)"), ("kb_knowledge", "Knowledge articles")]

    def _base(self, cfg):
        inst = cfg.get("instance", "").strip()
        if inst and not inst.startswith("http"):
            inst = f"https://{inst}.service-now.com"
        return check_url(inst, ("https",))

    async def _headers(self, client, cfg, sec) -> tuple[dict, tuple | None]:
        if cfg.get("auth") == "oauth":
            form = {"grant_type": "password", "client_id": cfg.get("client_id", ""), "client_secret": sec.get("client_secret", ""),
                    "username": cfg.get("username", ""), "password": sec.get("password", "")}
            if not cfg.get("username"):
                form = {"grant_type": "client_credentials", "client_id": form["client_id"], "client_secret": form["client_secret"]}
            r = await client.post(f"{self._base(cfg)}/oauth_token.do", data=form)
            r.raise_for_status()
            return {**UA, "Authorization": f"Bearer {r.json()['access_token']}"}, None
        return UA, (cfg.get("username", ""), sec.get("password", ""))

    async def _get(self, cfg, sec, path, params):
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            try:
                h, auth = await self._headers(c, cfg, sec)
                r = await c.get(f"{self._base(cfg)}{path}", params=params, headers=h, auth=auth)
                r.raise_for_status()
                return r.json()
            except ConnectorError:
                raise
            except Exception as e:
                raise _http_error(e, "ServiceNow")

    async def test(self, cfg, sec):
        await self._get(cfg, sec, "/api/now/table/sys_user", {"sysparm_limit": 1, "sysparm_fields": "sys_id"})
        return "Signed in to ServiceNow and read the user table."

    async def browse(self, cfg, sec):
        return [{"id": t, "label": l, "detail": f"Table {t}"} for t, l in self.TABLES]

    async def fetch(self, cfg, sec, item, limit):
        if not re.match(r"^[a-z0-9_]{2,80}$", item or ""):
            raise ConnectorError("Table names are lower case letters, digits and _.")
        j = await self._get(cfg, sec, f"/api/now/table/{item}", {"sysparm_limit": limit, "sysparm_display_value": "true", "sysparm_exclude_reference_link": "true"})
        return table(j.get("result", []), limit)

    async def create(self, cfg, sec, kind: str, fields: dict) -> dict:
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            try:
                h, auth = await self._headers(c, cfg, sec)
                r = await c.post(f"{self._base(cfg)}/api/now/table/{kind}", json=fields, headers=h, auth=auth)
                r.raise_for_status()
                rec = r.json()["result"]
            except Exception as e:
                raise _http_error(e, "ServiceNow")
        return {"number": rec.get("number"), "sys_id": rec.get("sys_id"), "link": f"{self._base(cfg)}/nav_to.do?uri={kind}.do?sys_id={rec.get('sys_id')}"}


# ---------------------------------------------------------------- OData (SAP)

class OData(Base):
    type, label = "odata", "SAP / OData"
    blurb = "SAP S/4HANA or any OData v2 or v4 service: production orders, material documents, quality notifications, inspection lots."
    fields = [
        {"name": "service_url", "label": "Service address", "placeholder": "https://sandbox.api.sap.com/s4hanacloud/sap/opu/odata/sap/API_PRODUCTION_ORDER_2_SRV", "required": True},
        {"name": "auth", "label": "Sign-in", "options": {"none": "None", "basic": "User name and password", "apikey": "API key header", "oauth": "OAuth client credentials"}, "default": "apikey"},
        {"name": "username", "label": "User name", "show_if": {"auth": "basic"}},
        {"name": "password", "label": "Password", "secret": True, "show_if": {"auth": "basic"}},
        {"name": "key_header", "label": "Key header name", "placeholder": "APIKey", "show_if": {"auth": "apikey"}},
        {"name": "api_key", "label": "API key", "secret": True, "show_if": {"auth": "apikey"}},
        {"name": "token_url", "label": "Token address", "show_if": {"auth": "oauth"}},
        {"name": "client_id", "label": "Client id", "show_if": {"auth": "oauth"}},
        {"name": "client_secret", "label": "Client secret", "secret": True, "show_if": {"auth": "oauth"}},
        {"name": "sap_client", "label": "SAP client (sap-client)", "placeholder": "100"},
    ]
    presets = [
        {"name": "SAP sandbox: production orders", "values": {"service_url": "https://sandbox.api.sap.com/s4hanacloud/sap/opu/odata/sap/API_PRODUCTION_ORDER_2_SRV", "auth": "apikey", "key_header": "APIKey"},
         "help": "Sign in at api.sap.com and copy your API key (Settings → Show API Key)."},
        {"name": "SAP sandbox: material documents", "values": {"service_url": "https://sandbox.api.sap.com/s4hanacloud/sap/opu/odata/sap/API_MATERIAL_DOCUMENT_SRV", "auth": "apikey", "key_header": "APIKey"}},
        {"name": "SAP sandbox: quality notifications", "values": {"service_url": "https://sandbox.api.sap.com/s4hanacloud/sap/opu/odata/sap/API_QUALITYNOTIFICATION", "auth": "apikey", "key_header": "APIKey"}},
        {"name": "Public OData demo (Northwind)", "values": {"service_url": "https://services.odata.org/V4/Northwind/Northwind.svc", "auth": "none"},
         "help": "A public test service, to see the connector work without credentials."},
    ]

    async def _client_args(self, c, cfg, sec) -> dict:
        h = dict(UA)
        auth = None
        a = cfg.get("auth", "none")
        if a == "basic":
            auth = (cfg.get("username", ""), sec.get("password", ""))
        elif a == "apikey":
            h[cfg.get("key_header") or "APIKey"] = sec.get("api_key", "")
        elif a == "oauth":
            tok = check_url(cfg.get("token_url", ""), ("https",))
            r = await c.post(tok, data={"grant_type": "client_credentials"}, auth=(cfg.get("client_id", ""), sec.get("client_secret", "")))
            r.raise_for_status()
            h["Authorization"] = f"Bearer {r.json()['access_token']}"
        return {"headers": h, "auth": auth}

    async def _get(self, cfg, sec, path: str, params: dict | None = None):
        base = check_url(cfg.get("service_url", ""))
        params = dict(params or {})
        if cfg.get("sap_client"):
            params["sap-client"] = cfg["sap_client"]
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as c:
            try:
                kw = await self._client_args(c, cfg, sec)
                r = await c.get(base + path, params=params, **kw)
                r.raise_for_status()
                ct = r.headers.get("content-type", "")
                if "json" not in ct:
                    raise ConnectorError(f"The service answered with {ct or 'no content type'}, not JSON. Check the address ends at the service, not an entity set.")
                return r.json()
            except ConnectorError:
                raise
            except Exception as e:
                raise _http_error(e, "OData service")

    async def test(self, cfg, sec):
        sets = await self.browse(cfg, sec)
        return f"Read the service document: {len(sets)} entity sets."

    async def browse(self, cfg, sec):
        j = await self._get(cfg, sec, "/", {"$format": "json"})
        if "d" in j and "EntitySets" in j["d"]:
            return [{"id": s, "label": s, "detail": "OData v2 entity set"} for s in j["d"]["EntitySets"]]
        if "value" in j:
            return [{"id": s.get("url") or s.get("name"), "label": s.get("name"), "detail": f"OData v4 {s.get('kind', 'EntitySet')}"} for s in j["value"] if s.get("kind", "EntitySet") == "EntitySet"]
        raise ConnectorError("No entity sets in the service document.")

    async def fetch(self, cfg, sec, item, limit):
        if not re.match(r"^[A-Za-z0-9_.]{1,120}$", item or ""):
            raise ConnectorError("Choose an entity set from the list.")
        j = await self._get(cfg, sec, "/" + quote(item), {"$top": limit, "$format": "json"})
        rows = (j.get("d", {}).get("results") if isinstance(j.get("d"), dict) else None) or j.get("value") or []
        clean = [{k: v for k, v in r.items() if k != "__metadata" and not (isinstance(v, dict) and "__deferred" in v)} for r in rows]
        return table(clean, limit)


# ---------------------------------------------------------------- SQL database

class SqlDb(Base):
    type, label = "sql", "SQL database (MES, historian)"
    blurb = "A plant's MES, historian or quality database, read-only: browse its tables and read rows."
    fields = [{"name": "url", "label": "Connection string", "secret": True, "required": True, "placeholder": "postgresql://reader:password@db.example.com:5432/mes"}]
    presets = [{"name": "PostgreSQL", "values": {}, "help": "Use a read-only database user. MySQL works too: mysql://user:password@host:3306/db"}]

    def _engine(self, sec):
        from sqlalchemy import create_engine
        from sqlalchemy.pool import NullPool
        url = sec.get("url", "").strip()
        u = urlparse(url)
        if u.scheme in ("postgres", "postgresql"):
            url = "postgresql+psycopg://" + url.split("://", 1)[1]
        elif u.scheme == "mysql":
            url = "mysql+pymysql://" + url.split("://", 1)[1]
        elif u.scheme == "sqlite":
            import os
            if os.environ.get("ALLOW_PRIVATE_CONNECTORS") != "1":
                raise ConnectorError("SQLite files are for local development only.")
            return create_engine(url, poolclass=NullPool)
        else:
            raise ConnectorError("Use a postgresql:// or mysql:// connection string.")
        check_host(u.hostname or "", u.port)
        args = {"connect_timeout": 10} if "psycopg" in url else {"connect_timeout": 10, "read_timeout": 20}
        return create_engine(url, poolclass=NullPool, connect_args=args)

    def _run(self, sec, fn):
        try:
            eng = self._engine(sec)
            with eng.connect() as c:
                if eng.dialect.name == "postgresql":
                    from sqlalchemy import text
                    c.execute(text("SET TRANSACTION READ ONLY"))
                out = fn(c, eng)
                c.rollback()
            return out
        except ConnectorError:
            raise
        except Exception as e:
            raise ConnectorError(f"Database: {type(e).__name__} {str(e).splitlines()[0][:200]}")

    async def test(self, cfg, sec):
        from sqlalchemy import text
        v = await asyncio.to_thread(self._run, sec, lambda c, e: c.execute(text("SELECT 1")).scalar())
        return f"Connected ({'read-only transaction' if v == 1 else 'ok'})."

    async def browse(self, cfg, sec):
        def go(c, eng):
            from sqlalchemy import inspect
            ins = inspect(c)
            out = []
            schemas = [s for s in ins.get_schema_names() if s not in ("information_schema", "pg_catalog", "pg_toast", "mysql", "performance_schema", "sys")][:12]
            for s in schemas or [None]:
                for t in ins.get_table_names(schema=s)[:200]:
                    out.append({"id": f"{s}.{t}" if s else t, "label": f"{s}.{t}" if s else t, "detail": "table"})
            return out[:400]
        return await asyncio.to_thread(self._run, sec, go)

    async def fetch(self, cfg, sec, item, limit):
        names = {b["id"] for b in await self.browse(cfg, sec)}
        if item not in names:
            raise ConnectorError("Choose a table from the list.")

        def go(c, eng):
            from sqlalchemy import MetaData, Table, select
            sch, _, name = item.rpartition(".")
            t = Table(name, MetaData(), schema=sch or None, autoload_with=c)
            res = c.execute(select(t).limit(limit))
            return [dict(r._mapping) for r in res]
        return table(await asyncio.to_thread(self._run, sec, go), limit)


# ---------------------------------------------------------------- OPC UA

class OpcUa(Base):
    type, label = "opcua", "OPC UA (Ignition, Kepware, PLC)"
    blurb = "Browse an OPC UA server's tags and read their values and history. Ignition's OPC UA server listens on port 62541; Kepware on 49320."
    fields = [
        {"name": "endpoint", "label": "Endpoint", "placeholder": "opc.tcp://ignition.example.com:62541/discovery", "required": True},
        {"name": "security", "label": "Security", "options": {"none": "None", "basic256sha256": "Basic256Sha256, Sign & Encrypt"}, "default": "none"},
        {"name": "username", "label": "User name (optional)"},
        {"name": "password", "label": "Password", "secret": True},
        {"name": "root", "label": "Start browsing at (node id, optional)", "placeholder": "ns=2;s=[default]"},
    ]
    presets = [
        {"name": "Ignition OPC UA server", "values": {"endpoint": "opc.tcp://your-gateway:62541/discovery", "security": "basic256sha256"},
         "help": "In Ignition: Config → OPC UA → Security, trust our client certificate (download it after saving)."},
        {"name": "Kepware KEPServerEX", "values": {"endpoint": "opc.tcp://your-kepware:49320", "security": "basic256sha256"}},
        {"name": "Public OPC UA demo (Eclipse Milo)", "values": {"endpoint": "opc.tcp://milo.digitalpetri.com:62541/milo", "security": "none"},
         "help": "A public test server, to see browsing and reading work."},
    ]

    async def _client(self, cfg, sec):
        from asyncua import Client
        ep = cfg.get("endpoint", "").strip()
        u = urlparse(ep)
        if u.scheme != "opc.tcp":
            raise ConnectorError("The endpoint starts with opc.tcp://")
        check_host(u.hostname or "", u.port or 4840)
        c = Client(url=ep, timeout=15)
        c.application_uri = "urn:qinv:connector"
        if cfg.get("username"):
            c.set_user(cfg["username"])
            c.set_password(sec.get("password", ""))
        if cfg.get("security") == "basic256sha256":
            if not sec.get("cert_pem") or not sec.get("key_pem"):
                raise ConnectorError("No client certificate yet: save the connection first, then trust the certificate on the server.")
            import tempfile, os
            d = tempfile.mkdtemp()
            cp, kp = os.path.join(d, "c.pem"), os.path.join(d, "k.pem")
            open(cp, "w").write(sec["cert_pem"]); open(kp, "w").write(sec["key_pem"])
            await c.set_security_string(f"Basic256Sha256,SignAndEncrypt,{cp},{kp}")
        return c

    async def _with(self, cfg, sec, fn):
        try:
            c = await self._client(cfg, sec)
            async with c:
                return await asyncio.wait_for(fn(c), 40)
        except ConnectorError:
            raise
        except asyncio.TimeoutError:
            raise ConnectorError("OPC UA: no answer within 40 seconds.")
        except Exception as e:
            msg = str(e)[:200] or type(e).__name__
            if "BadSecurityChecksFailed" in msg or "BadCertificate" in msg:
                msg += " — the server does not trust our client certificate yet."
            raise ConnectorError(f"OPC UA: {msg}")

    async def test(self, cfg, sec):
        async def go(c):
            st = await c.get_node("i=2256").read_value()   # Server_ServerStatus
            return f"Connected. Server state {getattr(st, 'State', '?')}, product {getattr(getattr(st, 'BuildInfo', None), 'ProductName', '?')}."
        return await self._with(cfg, sec, go)

    async def browse(self, cfg, sec):
        from asyncua import ua

        async def go(c):
            root = c.get_node(cfg["root"]) if cfg.get("root") else c.nodes.objects
            out, frontier, seen = [], [(root, "")], set()
            for depth in range(4):
                nxt = []
                for node, path in frontier:
                    for ch in (await node.get_children())[:200]:
                        nid = ch.nodeid.to_string()
                        if nid in seen or nid.startswith("i=") and depth == 0 and nid in ("i=2253",):
                            continue
                        seen.add(nid)
                        name = (await ch.read_browse_name()).Name
                        cls = await ch.read_node_class()
                        p = f"{path}/{name}" if path else name
                        if cls == ua.NodeClass.Variable:
                            out.append({"id": nid, "label": p, "detail": "variable"})
                        elif cls == ua.NodeClass.Object:
                            nxt.append((ch, p))
                        if len(out) >= 300:
                            return out
                frontier = nxt[:150]
            return out
        return await self._with(cfg, sec, go)

    async def fetch(self, cfg, sec, item, limit):
        ids = [i.strip() for i in (item or "").split(",") if i.strip()][:50]
        if not ids:
            raise ConnectorError("Choose one or more tags.")

        async def go(c):
            rows = []
            for nid in ids:
                n = c.get_node(nid)
                tag = (await n.read_browse_name()).Name
                if len(ids) == 1:   # one tag: try its history first
                    try:
                        end = datetime.now(timezone.utc)
                        hist = await n.read_raw_history(end - timedelta(hours=24), end, numvalues=limit)
                        for dv in hist:
                            rows.append({"tag": tag, "node": nid, "value": dv.Value.Value, "status": dv.StatusCode_.name if hasattr(dv, "StatusCode_") else str(dv.StatusCode),
                                         "source_ts": dv.SourceTimestamp})
                        if rows:
                            return rows
                    except Exception:
                        pass
                dv = await n.read_data_value()
                rows.append({"tag": tag, "node": nid, "value": dv.Value.Value if dv.Value else None, "status": str(dv.StatusCode.name if hasattr(dv.StatusCode, "name") else dv.StatusCode),
                             "source_ts": dv.SourceTimestamp or dv.ServerTimestamp})
            return rows
        return table(await self._with(cfg, sec, go), limit)


def make_client_cert() -> dict:
    """A self-signed client certificate for OPC UA Basic256Sha256, for the plant to trust on its server."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "qinv connector"), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Quality investigation")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=730))
            .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier("urn:qinv:connector")]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=True, key_encipherment=True, data_encipherment=True, key_agreement=False,
                                         key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH, ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .sign(key, hashes.SHA256()))
    return {"cert_pem": cert.public_bytes(serialization.Encoding.PEM).decode(),
            "key_pem": key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()).decode()}


# ---------------------------------------------------------------- REST / JSON

class Rest(Base):
    type, label = "rest", "REST / JSON API"
    blurb = "Any JSON API: a LIMS, an MES, Ignition WebDev endpoints. Lists the paths you give, reads the JSON as rows."
    fields = [
        {"name": "base_url", "label": "Base address", "placeholder": "https://lims.example.com/api", "required": True},
        {"name": "auth", "label": "Sign-in", "options": {"none": "None", "bearer": "Bearer token", "basic": "User name and password", "header": "Custom header"}, "default": "bearer"},
        {"name": "username", "label": "User name", "show_if": {"auth": "basic"}},
        {"name": "header_name", "label": "Header name", "placeholder": "X-API-Key", "show_if": {"auth": "header"}},
        {"name": "token", "label": "Token, password or key", "secret": True},
        {"name": "paths", "label": "Paths, one per line", "multiline": True, "placeholder": "/samples?status=complete\n/results"},
    ]
    presets = [{"name": "Ignition WebDev endpoint", "values": {"base_url": "https://your-gateway:8043/system/webdev/project", "auth": "basic", "paths": "/tags"}},
               {"name": "Public JSON demo", "values": {"base_url": "https://jsonplaceholder.typicode.com", "auth": "none", "paths": "/todos\n/users"},
                "help": "A public test API, to see the connector work."}]

    async def _get(self, cfg, sec, path):
        base = check_url(cfg.get("base_url", ""))
        if not path.startswith("/") or ".." in path:
            raise ConnectorError("Paths start with / and stay under the base address.")
        h, auth = dict(UA), None
        a = cfg.get("auth", "none")
        if a == "bearer":
            h["Authorization"] = f"Bearer {sec.get('token', '')}"
        elif a == "basic":
            auth = (cfg.get("username", ""), sec.get("token", ""))
        elif a == "header":
            h[cfg.get("header_name") or "X-API-Key"] = sec.get("token", "")
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as c:
            try:
                r = await c.get(base + path, headers=h, auth=auth)
                r.raise_for_status()
                return r.json()
            except ValueError:
                raise ConnectorError(f"{path} did not answer with JSON.")
            except Exception as e:
                raise _http_error(e, "REST API")

    def _paths(self, cfg):
        return [p.strip() for p in (cfg.get("paths") or "").splitlines() if p.strip()][:30] or ["/"]

    async def test(self, cfg, sec):
        await self._get(cfg, sec, self._paths(cfg)[0])
        return f"Read {self._paths(cfg)[0]}."

    async def browse(self, cfg, sec):
        return [{"id": p, "label": p, "detail": "path"} for p in self._paths(cfg)]

    async def fetch(self, cfg, sec, item, limit):
        if item not in self._paths(cfg):
            raise ConnectorError("Choose one of the saved paths.")
        j = await self._get(cfg, sec, item)
        if isinstance(j, dict):
            j = next((j[k] for k in ("value", "data", "items", "results", "records", "rows") if isinstance(j.get(k), list)), [j])
        return table([r if isinstance(r, dict) else {"value": r} for r in (j if isinstance(j, list) else [j])], limit)


TYPES: dict[str, Base] = {t.type: t for t in (ServiceNow(), OData(), SqlDb(), OpcUa(), Rest())}


async def timed(coro):
    t0 = time.perf_counter()
    out = await coro
    return out, round((time.perf_counter() - t0) * 1000)
