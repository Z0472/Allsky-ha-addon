"""Exercise the pinned Local/Remote Website through actual PHP and native uploads.

Run prepare before remoteWebsiteInstall.sh --auto --text, verify after the native
installer and publication helpers, then persisted after restarting the app.
The state mount is read-only; only the separate CI evidence path is writable.
"""
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit


ORIGIN, PHASE, STATE, REMOTE = sys.argv[1:5]
STATE = Path(STATE)
REMOTE = REMOTE.rstrip("/") + "/"
SNAPSHOT = Path(sys.argv[5] if len(sys.argv) > 5 else "/ci-results/website-before-restart.json")
PREFIXES = ("/api/hassio_ingress/ci_native_website", "/api/hassio_ingress/ci_website_second")
LOCAL_TITLE = "CI original Local Website 0.0.39"
REMOTE_TITLE = "CI original Remote Website 0.0.39"
EXTERNAL = "https://example.invalid/ci-website"
MEDIA = {
    "keograms": "keogram-20261206.jpg",
    "startrails": "startrails-20261206.jpg",
    "meteors": "meteor-20261206.jpg",
    "videos": "allsky-20261206.mp4",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Document(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.elements = {}
        self.base = None
        self.feed(body)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.setdefault(tag, []).append(attrs)
        if tag == "base":
            assert self.base is None, "Multiple document bases"
            self.base = attrs.get("href")


class NativeClient:
    def __init__(self, prefix):
        self.prefix = prefix
        self.session = None

    def request(self, path, method="GET", data=None, *, admin=True, authenticated=True, headers=None):
        supplied = {}
        if authenticated:
            supplied = {"X-Ingress-Path": self.prefix, "X-Remote-User-Id": "ci-website-admin",
                        "X-Remote-User-Groups": "system-admin" if admin else "system-users"}
        if self.session:
            supplied["Cookie"] = self.session
        supplied.update(headers or {})
        url = urljoin(ORIGIN.rstrip("/") + "/native/", path)
        if urlsplit(url).path.startswith("/native/includes/"):
            supplied.setdefault("X-Requested-With", "XMLHttpRequest")
        req = urllib.request.Request(url, data=data, method=method, headers=supplied)
        try:
            response = urllib.request.build_opener(NoRedirect()).open(req, timeout=40)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            for value in response.headers.get_all("Set-Cookie", []):
                if value.startswith("AllskyNative="):
                    self.session = value.split(";", 1)[0]
            return response.status, response.read(), response.headers

    def html(self, path):
        code, raw, _ = self.request(path)
        assert code == 200 and b"Fatal error" not in raw, (path, code, raw[:500])
        body = raw.decode()
        assert "</html>" in body.lower(), (path, body[-300:])
        return body, Document(body)

    def csrf(self):
        body, doc = self.html("index.php?page=configuration")
        fields = {a["name"] for tag in ("input", "select", "textarea")
                  for a in doc.elements.get(tag, []) if a.get("name")}
        forms = [a for a in doc.elements.get("form", []) if a.get("name") == "conf_form"]
        tokens = [a.get("value", "") for a in doc.elements.get("input", [])
                  if a.get("name") == "csrf_token" and a.get("id") == "csrf_token"]
        buttons = {a.get("name") for a in doc.elements.get("button", [])}
        required = {"page", "uselocalwebsite", "useremotewebsite", "remotewebsiteprotocol"}
        # XX_END_XX is an internal options/settings sentinel. The pinned PHP
        # renderer explicitly skips it instead of emitting a form control.
        diagnostic = {"route": "index.php?page=configuration", "forms": forms,
                      "csrf_inputs": len(tokens), "field_count": len(fields),
                      "missing_fields": sorted(required - fields),
                      "save_button": "save_settings" in buttons}
        assert len(forms) == 1 and forms[0].get("method", "").lower() == "post", diagnostic
        assert len(tokens) == 1 and tokens[0] and required <= fields and "save_settings" in buttons, diagnostic
        return tokens[0], fields

    def settings(self, changes, *, csrf=True, admin=True):
        token, fields = self.csrf()
        assert changes.keys() <= fields, ("Not an original form field", changes.keys() - fields)
        payload = {"page": "configuration", "save_settings": "", **changes}
        if csrf:
            payload["csrf_token"] = token
        return self.request("index.php", "POST", urlencode(payload).encode(), admin=admin,
                            headers={"Content-Type": "application/x-www-form-urlencoded"})

    def editor(self, key):
        code, raw, _ = self.request("includes/uiutil.php?request=EditorFile&" + urlencode({"key": key}))
        assert code == 200, (key, code, raw[:500])
        return json.loads(raw)

    def save_editor(self, key, content, *, csrf=True, admin=True):
        token, _ = self.csrf()
        headers = {"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest"}
        if csrf:
            headers["X-CSRF-Token"] = token
        return self.request("includes/uiutil.php?request=EditorFile", "POST",
                            urlencode({"key": key, "content": content}).encode(), admin=admin, headers=headers)

    def resolve(self, href, page, doc):
        browser_page = ORIGIN.rstrip("/") + self.prefix + "/native/" + page
        resolved = urlsplit(urljoin(urljoin(browser_page, doc.base or ""), href))
        expected = urlsplit(ORIGIN)
        assert (resolved.scheme, resolved.netloc) == (expected.scheme, expected.netloc), href
        assert resolved.path.startswith(self.prefix + "/native/"), ("Escaped Ingress", href, resolved.path)
        return urlunsplit(("", "", resolved.path.removeprefix(self.prefix), resolved.query, ""))


def disk_json(relative):
    return json.loads((STATE / relative).read_bytes())


def native_bool(value):
    # Native PHP forms and native jq helpers may serialize these differently.
    assert value in (True, False, "true", "false", 1, 0), ("Unexpected native boolean", value)
    return value in (True, "true", 1)


def remote_get(relative):
    with urllib.request.urlopen(urljoin(REMOTE, relative), timeout=40) as response:
        assert response.status == 200
        return response.read()


def completed_config(config, remote=False):
    # These are deliberate CI choices made through the original JSON editor.
    def fill(value):
        if isinstance(value, dict):
            return {key: fill(item) for key, item in value.items()}
        if isinstance(value, list):
            return [fill(item) for item in value]
        return "CI configured" if value == "XX_NEED_TO_UPDATE_XX" else value

    config = fill(config)
    config["config"].update(imageName="image.jpg" if remote else "/current/image.jpg",
                            auroraForecast=False, owner="CI Website owner", location="CI sky",
                            latitude="49N", longitude="14E")
    config["homePage"]["title"] = REMOTE_TITLE if remote else LOCAL_TITLE
    config["homePage"]["og_description"] = "Original Allsky Website acceptance"
    config["homePage"]["og_url"] = REMOTE if remote else EXTERNAL
    config["homePage"]["personalLink"].update(url=EXTERNAL, message="CI external website link", title="External CI link")
    return json.dumps(config, indent=2) + "\n"


def verify_editor_boundaries(client, key, relative, content):
    before = (STATE / relative).read_bytes()
    for kwargs in ({"csrf": False}, {"admin": False}):
        code, _, _ = client.save_editor(key, content, **kwargs)
        assert code in (400, 403, 500), ("Editor authorization", key, code)
        assert (STATE / relative).read_bytes() == before
    code, _, _ = client.save_editor(key, "{")
    assert code == 400 and (STATE / relative).read_bytes() == before
    code, raw, _ = client.save_editor(key, content)
    result = json.loads(raw)
    assert code == 200 and result.get("ok") and not result.get("warning"), (key, code, result)
    assert (STATE / relative).read_bytes() == content.encode()
    assert json.loads(client.editor(key)["content"]) == json.loads(content)


def verify_editor_files(client, expected):
    body, _ = client.html("index.php?page=editor")
    template = re.search(r'<template id="allsky-editor-config">(.*?)</template>', body, re.S)
    assert template, "Original editor configuration is missing"
    config = json.loads(unescape(template[1]))
    assert [entry["key"] for entry in config["files"]] == expected, config["files"]
    assert config["initialKey"] == "local" and config["initialSchema"]
    code, raw, _ = client.request("includes/uiutil.php?request=EditorFiles")
    assert code == 200 and [entry["key"] for entry in json.loads(raw)["files"]] == expected


def verify_local(client, *, galleries):
    local_config = STATE / "website/configuration.json"
    raw_config, timestamp = local_config.read_bytes(), local_config.stat().st_mtime_ns
    landing, menu = client.html("index.php")
    links = [a for a in menu.elements.get("a", []) if "allsky/index.php" in a.get("href", "")]
    assert len(links) == 1, ("Original Local View link", links)
    link = links[0]
    assert link.get("external") != "true" and link.get("target") in (None, "_self"), link
    target = client.resolve(link["href"], "index.php", menu)
    assert urlsplit(target).path == "/native/allsky/index.php", target
    body, page = client.html(target)
    assert LOCAL_TITLE in body and 'ng-app="allsky"' in body and "js/controller.js" in body
    assert page.base == client.prefix + "/native/allsky/", page.base
    assert re.search(r'imageName:\s*"' + re.escape(client.prefix + "/native/current/image.jpg") + r'"', body), body[:500]
    assert any(a.get("href") == EXTERNAL for a in page.elements.get("a", []))

    for tag, attribute in (("script", "src"), ("link", "href"), ("img", "src")):
        for element in page.elements.get(tag, []):
            href = element.get(attribute)
            if not href or urlsplit(href).scheme or href.startswith("//"):
                continue
            code, asset, _ = client.request(client.resolve(href, "allsky/index.php", page))
            assert code == 200 and len(asset) > 10, ("Original Website asset", href, code)

    for relative in ("data.json", "configuration.json", "virtualsky/stars.json", "virtualsky/lines_latin.json"):
        code, raw, _ = client.request("allsky/" + relative)
        assert code == 200, (relative, code)
        json.loads(raw)
        if relative == "configuration.json":
            assert raw == raw_config, "Serving the Website must not rewrite stored configuration"
    code, _, response_headers = client.request("allsky/data.json", "HEAD")
    assert code == 200 and response_headers.get("Last-Modified"), response_headers
    code, image, _ = client.request("current/image.jpg")
    assert code == 200 and image.startswith(b"\xff\xd8"), ("Original current image", code)
    readonly, settings_page = client.html("allsky/viewSettings.php")
    assert "Allsky Settings" in readonly and "READ ONLY" in readonly
    assert not any(a.get("name") == "save_settings" for a in settings_page.elements.get("button", []))
    assert "ci-website-only" not in readonly

    if galleries:
        for directory in (*MEDIA, "keolapses"):
            route = "allsky/" + directory + "/index.php"
            markup, gallery = client.html(route)
            assert gallery.base == client.prefix + "/native/allsky/" + directory + "/", (directory, gallery.base)
            if directory == "keolapses":
                continue
            filename = MEDIA[directory]
            href = next(a["href"] for a in gallery.elements.get("a", []) if a.get("href", "").endswith(filename))
            media_path = client.resolve(href, route, gallery)
            expected = (STATE / "website" / directory / filename).read_bytes()
            code, media, _ = client.request(media_path)
            assert code == 200 and media == expected, (directory, filename, code)
            thumbnails = [a["src"] for a in gallery.elements.get("img", []) if a.get("src")]
            assert thumbnails, (directory, "No original gallery thumbnail")
            for src in thumbnails:
                code, thumbnail, _ = client.request(client.resolve(src, route, gallery))
                assert code == 200 and thumbnail.startswith(b"\xff\xd8"), (directory, src, code)
            if directory == "videos":
                code, partial, response_headers = client.request(media_path, headers={"Range": "bytes=0-31"})
                assert code == 206 and partial == expected[:32], ("Original video Range", code)
                assert response_headers.get("Content-Range") == f"bytes 0-31/{len(expected)}"

    for path in ("allsky/index.php", "allsky/viewSettings.php", "allsky/keograms/index.php"):
        assert client.request(path, admin=False)[0] == 403, path
        assert client.request(path, authenticated=False)[0] == 403, path
        assert client.request(path, "POST", b"ci_noop=1")[0] in (404, 405), path
    for path in ("allsky/runCommands.php", "allsky/functions.php", "allsky/show_thumbnails.php",
                 "allsky/viewSettings/allskySettings.php", "allsky/myFiles/footer.php"):
        # Lighttpd may reject before the native PHP entrypoint allowlist runs.
        assert client.request(path)[0] in (403, 404), path
    assert local_config.read_bytes() == raw_config and local_config.stat().st_mtime_ns == timestamp
    print("Original Local Website, Ingress links/assets/data, immutable PHP and galleries verified:", client.prefix)


def persisted_snapshot():
    relatives = ["config/settings.json", "env.json", "config/remote_configuration.json",
                 "website/configuration.json", "website/data.json", "website/image.jpg"]
    relatives += ["website/viewSettings/" + name for name in ("settings.json", "options.json", "allskySettings.php", "allsky.css")]
    relatives += ["website/" + directory + "/" + name for directory, name in MEDIA.items()]
    result = {}
    for relative in relatives:
        path = STATE / relative
        result[relative] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "mtime_ns": path.stat().st_mtime_ns}
    return result


client = NativeClient(PREFIXES[0])
if PHASE == "prepare":
    assert not native_bool(disk_json("config/settings.json")["uselocalwebsite"]), "Website seed must start disabled"
    before = (STATE / "config/settings.json").read_bytes()
    for kwargs in ({"csrf": False}, {"admin": False}):
        code, _, _ = client.settings({"uselocalwebsite": "true"}, **kwargs)
        assert code in (200, 400, 403, 500), code
        assert (STATE / "config/settings.json").read_bytes() == before
        assert not (STATE / "website/configuration.json").exists()
    code, raw, _ = client.settings({"uselocalwebsite": "true", "useremotewebsite": "false", "showonmap": "false"})
    assert code == 200 and b"Fatal error" not in raw, (code, raw[-500:])
    assert native_bool(disk_json("config/settings.json")["uselocalwebsite"])
    assert (STATE / "website/data.json").is_file() and (STATE / "website/viewSettings/settings.json").is_file()
    content = completed_config(json.loads(client.editor("local")["content"]))
    verify_editor_boundaries(client, "local", "website/configuration.json", content)
    verify_editor_files(client, ["local", "monitorable_logs"])
    for prefix in PREFIXES:
        verify_local(NativeClient(prefix), galleries=False)
    remote_settings = {
        "useremotewebsite": "false", "remotewebsiteprotocol": "ftp", "remotewebsiteimagedir": "/allsky",
        "remotewebsiteurl": REMOTE, "remotewebsiteimageurl": urljoin(REMOTE, "image.jpg"),
        "REMOTEWEBSITE_HOST": urlsplit(REMOTE).hostname, "REMOTEWEBSITE_PORT": "2121",
        "REMOTEWEBSITE_USER": "ciwebsite", "REMOTEWEBSITE_PASSWORD": "ci-website-only",
        "REMOTEWEBSITE_LFTP_COMMANDS": "set ftp:ssl-allow no; set net:max-retries 1; set net:timeout 5",
    }
    code, raw, _ = client.settings(remote_settings)
    assert code == 200 and b"Fatal error" not in raw, (code, raw[-500:])
    settings, environment = disk_json("config/settings.json"), disk_json("env.json")
    assert not native_bool(settings["useremotewebsite"]) and settings["remotewebsiteprotocol"] == "ftp"
    assert environment["REMOTEWEBSITE_HOST"] == urlsplit(REMOTE).hostname and environment["REMOTEWEBSITE_USER"] == "ciwebsite"
    assert client.request("includes/uiutil.php?request=EditorFile&key=remote")[0] == 400
    print("Native settings form/CSRF created Local Website and persisted isolated Remote Website connection settings")
elif PHASE == "verify":
    assert native_bool(disk_json("config/settings.json")["useremotewebsite"])
    content = completed_config(json.loads(client.editor("remote")["content"]), remote=True)
    verify_editor_boundaries(client, "remote", "config/remote_configuration.json", content)
    verify_editor_files(client, ["local", "remote", "monitorable_logs"])
    assert remote_get("configuration.json") == content.encode(), "Original editor upload did not reach FTP target"
    for prefix in PREFIXES:
        verify_local(NativeClient(prefix), galleries=True)
    remote_home = remote_get("index.php")
    assert REMOTE_TITLE.encode() in remote_home and b'ng-app="allsky"' in remote_home and b"Fatal error" not in remote_home
    assert b"/api/hassio_ingress/" not in remote_home, "Remote Website inherited the HA prefix"
    remote_readonly = remote_get("viewSettings.php").decode()
    remote_settings_page = Document(remote_readonly)
    assert "Allsky Settings" in remote_readonly and "READ ONLY" in remote_readonly
    assert "</html>" in remote_readonly.lower() and "Fatal error" not in remote_readonly
    assert not any(a.get("name") == "save_settings" for a in remote_settings_page.elements.get("button", []))
    assert "ci-website-only" not in remote_readonly and "/api/hassio_ingress/" not in remote_readonly
    for relative in ("image.jpg", "data.json", "viewSettings/settings.json", "viewSettings/options.json"):
        assert remote_get(relative) == (STATE / "website" / relative).read_bytes(), relative
    for directory, filename in MEDIA.items():
        assert remote_get(directory + "/" + filename) == (STATE / "website" / directory / filename).read_bytes()
        assert filename.encode() in remote_get(directory + "/index.php"), directory
    for relative in ("css/allsky.css", "js/controller.js", "virtualsky/stars.json"):
        assert len(remote_get(relative)) > 100, relative
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(persisted_snapshot(), indent=2) + "\n")
    print("Original Remote installer, editor FTP save, postData, live image and archive publication verified")
elif PHASE == "persisted":
    expected = json.loads(SNAPSHOT.read_text())
    assert persisted_snapshot() == expected, "Website settings or published data changed across restart"
    assert disk_json("website/configuration.json")["homePage"]["title"] == LOCAL_TITLE
    assert disk_json("config/remote_configuration.json")["homePage"]["title"] == REMOTE_TITLE
    assert remote_get("configuration.json") == (STATE / "config/remote_configuration.json").read_bytes()
    for prefix in PREFIXES:
        verify_local(NativeClient(prefix), galleries=True)
    assert persisted_snapshot() == expected, "Read-only Website navigation changed persistent files"
    print("Original Local/Remote Website configuration and published data survived app restart byte-for-byte")
else:
    raise SystemExit("Expected prepare, verify or persisted phase")
