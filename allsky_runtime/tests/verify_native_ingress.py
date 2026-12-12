"""Exercise actual native PHP/FPM through a simulated HA Ingress administrator."""
import http.cookiejar
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

origin=sys.argv[1]
message_store=Path(sys.argv[2])  # Same server volume, mounted read-only in this CI client.
message_snapshot=(message_store.read_bytes(), message_store.stat().st_mtime_ns)
assert b"href='/?page=helper&helper=startrails_settings'" in message_snapshot[0]
assert b"\t/index.php?page=helper&helper=startrails_settings\n" in message_snapshot[0]
assert b"href='/index.php?page=helper&helper=bad_images&html=true'" in message_snapshot[0]
prefix="/api/hassio_ingress/ci_native_webui"
base=origin+"/native/"
headers={"X-Ingress-Path":prefix,"X-Remote-User-Id":"ci-admin",
         "X-Remote-User-Groups":"system-admin","X-Requested-With":"XMLHttpRequest"}
cookie=http.cookiejar.CookieJar()
# The CI request target is the container URL after stripping the HA prefix.
# Cookie paths are browser-facing; replay the exact session cookie explicitly.
session=None
last_location=None
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request(path, method="GET", data=None, admin=True, extra_headers=None, follow_redirect=True):
    global session, last_location
    last_location=None
    h=dict(headers)
    if extra_headers: h.update(extra_headers)
    if not admin: h["X-Remote-User-Groups"]="system-users"
    if session: h["Cookie"]=session
    req=urllib.request.Request(urljoin(base,path),headers=h,data=data,method=method)
    try:
        opener=urllib.request.build_opener() if follow_redirect else urllib.request.build_opener(NoRedirect())
        with opener.open(req,timeout=30) as r:
            last_location=r.headers.get("Location")
            for c in r.headers.get_all("Set-Cookie",[]):
                if c.startswith("AllskyNative="):session=c.split(";",1)[0]
            return r.status,r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        last_location=e.headers.get("Location")
        return e.code,e.read().decode(errors="replace")
code,body=request("index.php",admin=False)
assert code==403,(code,body[:300])
for page,marker in {"live_view":"liveview-root","list_days":"20261206","configuration":"conf_form",
                    "overlay":"oeeditor","module":"modules.js","charts":"as-create-chart"}.items():
    code,body=request("index.php?page="+page)
    assert code==200 and marker in body,(page,code,body[:500])
    assert prefix+"/native/" in body,(page,"missing prefix")
    assert not re.search(r'(?:src|href)=["\x27]/(?:js|css|allsky)/',body),(page,"escaped ingress")
    assert "</html>" in body.lower(),page
    assert "Fatal error" not in body,page
    assert "csrf-token" in body,page
    # A new upstream release must not appear as an in-container update action.
    assert "Updates via HA Apps only" in body, (page, "missing pinned upstream notice")
    assert "ha-allsky-app-update-guidance" in body, page
for path in ["js/jquery/dist/jquery.min.js","js/highcharts/code/highcharts.js","css/allsky.css"]:
    code,body=request(path)
    assert code==200 and len(body)>100,(path,code)
for path in ["includes/overlayutil.php?request=Status","includes/overlayutil.php?request=Config",
             "includes/moduleutil.php?request=ModulesSettings"]:
    code,body=request(path)
    assert code==200,(path,code,body[:500])
    json.loads(body)
for path,method,expected in [("index.php?page=unknown_admin_page","GET",404),
        ("includes/moduleutil.php?request=Reset","GET",404),
        ("includes/overlayutil.php?request=DeleteOverlay","GET",404),
        ("includes/overlayutil.php?request=Config","POST",500),
        ("includes/overlayutil.php?request=Config","GET",200)]:
    code,body=request(path,method,b"" if method=="POST" else None)
    assert code==expected,(path,method,code,body[:500])
print("Native Ingress pages, original AJAX reads, administrator boundary and upstream CSRF verified")

def verify_saved_solar_coordinates():
    # The sample is an old installation with decimal coordinates and a non-UTC HA zone.
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("Europe/Prague")
    canonical = ["49N", "14E"]

    def sunwait(event, twilight):
        return subprocess.check_output(["sunwait", "list", event, twilight, *canonical],
                                       text=True).strip()

    def expected_phase():
        poll = subprocess.run(["sunwait", "poll", "exit", "set", "angle", "-6", *canonical], capture_output=True)
        assert poll.returncode in (2, 3), poll
        return "day" if poll.returncode == 2 else "night"

    first_phase = expected_phase()
    code, body = request("includes/moduleutil.php?request=SunData")
    assert code == 200, code
    sun = json.loads(body)
    assert (sun["lat"], sun["lon"]) == ("49", "14"), sun
    dawn, dusk = sunwait("rise", "civil"), sunwait("set", "civil")
    assert (sun["sunrise"], sun["sunset"]) == (dawn, dusk), sun
    sunrise, sunset = sunwait("rise", "daylight"), sunwait("set", "daylight")
    def minutes(value):
        hours, mins = value.split(":")
        return 60 * int(hours) + int(mins)

    noon_hour, noon_minute = divmod((minutes(sunrise) + minutes(sunset)) // 2, 60)
    before = datetime.now(zone)
    code, header = request("includes/uiutil.php?request=DayNightStatus")
    after = datetime.now(zone)
    assert code == 200, code
    day = re.search(r"Mode:</span>.*?class='label [^']*'>(Day|Night)</span>", header)
    assert day, header
    next_event = dusk if day[1] == "Day" else dawn
    events = {
        "Dawn": dawn, "Sunrise": sunrise, "Midday": f"{noon_hour:02}:{noon_minute:02}",
        "Sunset": sunset, "Dusk": dusk, "Next Transition": next_event,
    }
    for label, expected in events.items():
        assert f"<span>{label}</span><strong>{expected}</strong>" in header, (label, expected, header)
    duration = re.search(r"Transition in:</span><span[^>]*>(?:(\d+)h )?(\d+)m</span>", header)
    assert duration, header
    reported = 60 * int(duration[1] or 0) + int(duration[2])
    next_minute = minutes(next_event)
    transition = after.replace(hour=next_minute // 60, minute=next_minute % 60, second=30, microsecond=0)
    if transition < before:
        transition += timedelta(days=1)
    remaining = int((transition.timestamp() - after.timestamp()) // 60)
    assert abs(reported - remaining) <= 1, (reported, remaining)
    code, body = request("includes/moduleutil.php?request=ModuleBaseData")
    assert code == 200, code
    base_data = json.loads(body)
    assert (base_data["lat"], base_data["lon"]) == ("49", "14"), base_data
    phases = {first_phase, expected_phase()}  # A live request can straddle a transition.
    assert all(value in phases for value in (sun["tod"], base_data["tod"], day[1].lower()))
    print("Original PHP-FPM solar header: six local events, countdown and preserved decimal settings verified")


verify_saved_solar_coordinates()


class ArchiveLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.base = None
        self.links = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if tag == "base" and href and self.base is None:
            self.base = href
        if tag == "a" and href:
            self.links.append(href)


class HelpLinks(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.elements = {}
        self.anchors = []
        self.active_anchor = None
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.elements.setdefault(tag, []).append(attributes)
        if tag == "a":
            self.active_anchor = {"attributes": attributes, "text": ""}
            self.anchors.append(self.active_anchor)

    def handle_data(self, text):
        if self.active_anchor is not None:
            self.active_anchor["text"] += text

    def handle_endtag(self, tag):
        if tag == "a":
            self.active_anchor = None


def verify_native_archive():
    day = "20261206"
    frame = "image-20261206010203.jpg"
    code, days = request("index.php?page=list_days")
    assert code == 200, code
    navigation = ArchiveLinks()
    navigation.feed(days)
    assert navigation.base == prefix + "/native/", navigation.base
    href = next((link for link in navigation.links
                 if parse_qs(urlsplit(link).query) == {"page": ["list_images"], "day": [day]}), None)
    assert href, "The native day list has no link to the fixture night's frames"
    gallery_url = urljoin(navigation.base, href)
    assert gallery_url.startswith(prefix + "/native/index.php?"), gallery_url
    code, gallery = request(gallery_url.removeprefix(prefix))
    assert code == 200, code

    # The original gallery embeds its frame metadata and builds links in JavaScript.
    items = re.search(r"\bconst\s+imageItems\s*=\s*", gallery)
    assert items, "The native gallery did not emit its frame inventory"
    frames, _ = json.JSONDecoder().raw_decode(gallery[items.end():])
    item = next((record for record in frames if record["name"] == frame), None)
    assert item and item["lgSize"] == "32-24" and item["timestamp"] == "2026-12-06T01:02:03", item
    chosen = re.search(r"\bconst\s+chosenDay\s*=\s*", gallery)
    assert chosen and json.JSONDecoder().raw_decode(gallery[chosen.end():])[0] == day

    for variable, relative, geometry in [("imagePath", frame, "32x24"),
                                         ("thumbPath", "thumbnails/" + frame, "8x6")]:
        path = re.search(
            rf"""\bconst\s+{variable}\s*=\s*['"]([^'"]+)['"]\s*\+\s*"""
            r"""encodeURIComponent\(chosenDay\)\s*\+\s*['"]([^'"]+)['"]""", gallery
        )
        assert path, f"The native gallery did not emit a path for {variable}"
        media_url = path[1] + day + path[2] + frame
        assert media_url == prefix + "/native/images/" + day + "/" + relative, media_url
        req = urllib.request.Request(origin + media_url.removeprefix(prefix),
                                     headers={**headers, "Cookie": session})
        with urllib.request.urlopen(req, timeout=30) as response:
            assert response.status == 200 and response.headers.get_content_type() == "image/jpeg", media_url
            media = response.read()
        info = subprocess.check_output(["identify", "-format", "%m %wx%h", "-"], input=media)
        assert info.decode() == "JPEG " + geometry, (media_url, info)
    print("Native day link, frame metadata, full JPEG and thumbnail verified through Ingress")


verify_native_archive()


def assert_messages_unchanged():
    assert (message_store.read_bytes(), message_store.stat().st_mtime_ns) == message_snapshot, \
        "Reading messages or a denied action changed their raw bytes or file timestamp"


def verify_system_message_links():
    # CI stores the original root-relative link in messages.txt. Select its
    # unique marker so a correct sidebar link cannot mask a broken message.
    expected_query = {"page": ["helper"], "helper": ["startrails_settings"]}
    external_url = "https://example.invalid/?page=helper&helper=startrails_settings"
    timestamp = "December 09, 07:06:28 AM"
    saved_filetime = None
    for ingress in (prefix, "/api/hassio_ingress/ci_messages_alternate"):
        click_headers = {"X-Ingress-Path": ingress, "X-Requested-With": ""}
        code, markup = request("index.php?page=live_view", extra_headers=click_headers)
        assert code == 200 and timestamp in unescape(markup), (ingress, code, markup[:500])
        parsed = HelpLinks(markup)
        elements = parsed.elements
        bases = elements.get("base", [])
        assert len(bases) == 1 and bases[0].get("href") == ingress + "/native/", bases
        document_url = origin + ingress + "/native/index.php?page=live_view"
        document_base = urljoin(document_url, bases[0]["href"])

        def marked_anchor(marker):
            matches = [a for a in elements.get("a", []) if a.get("id") == marker]
            assert len(matches) == 1, (marker, matches)
            return matches[0]

        column_links = [a["attributes"] for a in parsed.anchors
                        if " ".join(a["text"].split()) == "CI internal URL-column fixture"]
        assert len(column_links) == 1, column_links
        for local in (marked_anchor("ci-legacy-startrails-link"), column_links[0]):
            # Native allsky.js opens external=true links in a new tab; the
            # URL-column renderer also sets target=_messages. Both app-local
            # links must retain ordinary navigation inside Ingress.
            assert str(local.get("external", "")).lower() != "true", local
            assert local.get("target") in (None, "", "_self"), local
            target = urlsplit(urljoin(document_base, local["href"]))
            expected_origin = urlsplit(origin)
            assert (target.scheme, target.netloc) == (expected_origin.scheme, expected_origin.netloc), target
            assert target.path == ingress + "/native/index.php", target
            assert parse_qs(target.query) == expected_query and not target.fragment, target

        warning = marked_anchor("ci-bad-images")
        assert warning.get("target") in (None, "", "_self") and not warning.get("external"), warning
        report = urlsplit(urljoin(document_base, warning["href"]))
        assert (report.scheme, report.netloc) == (expected_origin.scheme, expected_origin.netloc)
        assert report.path == ingress + "/native/index.php" and not report.fragment, report
        assert report.query == "page=helper&helper=bad_images", report
        relative = report.path.removeprefix(ingress) + "?" + report.query
        status, page = request(relative, extra_headers=click_headers, follow_redirect=False)
        assert status == 200 and "data-helper='bad_images'" in page, (status, page[:300])
        assert request(relative, admin=False, extra_headers=click_headers)[0] == 403
        assert request(relative + "&html=true", extra_headers=click_headers)[0] == 404
        assert request(relative + "&extra=1", extra_headers=click_headers)[0] == 404

        external = marked_anchor("ci-external-message-link")
        assert external.get("href") == external_url, external
        assert external.get("external") == "true" and external.get("target") == "_blank", external
        assert external.get("rel") == "noopener noreferrer", external

        times = [entry.get("value") for entry in elements.get("input", [])
                 if entry.get("name") == "filetime"]
        assert len(times) == 1 and times[0] and times[0].isdigit(), times
        if saved_filetime is None:
            saved_filetime = times[0]
        assert times[0] == saved_filetime, "Rendering a message changed its stored file timestamp"
        assert times[0] == str(message_snapshot[1] // 1_000_000_000), times

        # Strip the Supervisor prefix only after validating the browser's
        # resolved URL. Passing the raw href to request() could hide the bug.
        path = target.path.removeprefix(ingress) + "?" + target.query
        code, helper = request(path, extra_headers=click_headers, follow_redirect=False)
        assert code == 200 and "data-helper='startrails_settings'" in helper, (target, code, helper[:500])
        assert "Fatal error" not in helper and timestamp in unescape(helper), (target, helper[:500])
    assert_messages_unchanged()
    print("PASS: bad images warning opens the read-only helper under both Ingress prefixes")
    print("Legacy message and URL-column links open the original Startrails helper under both Ingress prefixes; external URL, raw message bytes and timestamp retained")
    return saved_filetime


messages_filetime = verify_system_message_links()


# Exercise the original Module Manager, not a handcrafted MQTT settings API.
from urllib.parse import urlencode

# Reproduce the original browser Clear messages form with a real message
# seeded by CI. The normal HTML form has no AJAX header and redirects via HA.
code,body=request("index.php?page=live_view")
assert code==200 and "CI clear-message fixture" in body,(code,body[:500])
forms=re.findall(r"<form\b[^>]*>.*?</form>",body,flags=re.S|re.I)
form=next(f for f in forms if "Clear messages" in f)
filetime=re.search(r"name='filetime' value='([0-9]+)'",form)
csrf=re.search(r'name="csrf_token" value="([^"]+)"',form)
action=re.search(r"action='([^']+)'",form)
assert filetime and csrf and action and action.group(1).startswith(prefix+"/native/index.php?_ts="),form
assert filetime.group(1) == messages_filetime, "Following a message link changed the message file timestamp"
clear_path=action.group(1).removeprefix(prefix+"/native/")
clear_payload={"page":"live_view","clear":"true","filetime":filetime.group(1),"csrf_token":csrf.group(1)}
clear_headers={"Content-Type":"application/x-www-form-urlencoded","X-Requested-With":"",
               "Referer":"https://untrusted.invalid/never-follow"}
def clear_request(payload, admin=True, path=clear_path):
    return request(path,"POST",urlencode(payload,doseq=True).encode(),
                   admin=admin,extra_headers=clear_headers,follow_redirect=False)
for invalid,expected in [
    (dict(clear_payload,csrf_token="incorrect"),403),
    ({k:v for k,v in clear_payload.items() if k!="csrf_token"},403),
    (dict(clear_payload,clear="false"),405),
    (dict(clear_payload,filetime="1e9"),400),
    ({**{k:v for k,v in clear_payload.items() if k!="filetime"}, "filetime[]":["1","2"]},400),
    (dict(clear_payload,page="configuration",save_settings=""),405),
]:
    code,body=clear_request(invalid)
    assert code==expected,(invalid,code,body[:500])
code,body=clear_request(clear_payload,admin=False)
assert code==403
code,body=clear_request(clear_payload,path="index.php?page=configuration")
assert code==405
code,body=clear_request(dict(clear_payload,filetime=str(int(filetime.group(1))-1)))
assert code==302 and last_location==prefix+"/native/index.php?page=live_view",(code,last_location)
code,body=request("index.php?page=live_view")
assert code==200 and "CI clear-message fixture" in body,"Stale or denied action removed messages"
assert_messages_unchanged()
code,body=clear_request(clear_payload)
assert code==302 and last_location==prefix+"/native/index.php?page=live_view",(code,last_location)
code,body=request("index.php?page=live_view")
assert code==200 and "CI clear-message fixture" not in body,"Original clear action did not remove the message"
assert "ci-legacy-startrails-link" not in body and "ci-external-message-link" not in body
code,body=clear_request(clear_payload)
assert code==302 and last_location==prefix+"/native/index.php?page=live_view",(code,last_location)
print("Original Clear messages form, session CSRF, administrator boundary, stale timestamp and safe redirect verified")

code,body=request("index.php?page=module")
assert code==200
token=re.search(r'<meta name="csrf-token" content="([^"]+)"',body)
assert token and token.group(1)

# The native support view lists local ZIPs. Its Raspberry Pi collector needs
# host diagnostics, so the add-on directs users to its own Log tab.
code, support_page = request("index.php?page=support")
assert code == 200 and 'id="as-support-files"' in support_page
assert 'id="as-support-generate"' not in support_page and "Home Assistant app diagnostics" in support_page
assert 'docs/allsky_guide/using/support.html' in support_page
code, support_js = request("js/allsky-support/allsky-support.js")
assert code == 200
help_link = re.search(r'href="(docs/allsky_guide/using/support.html)#([^"]+)"', support_js)
assert help_link
code, support_manual = request(help_link.group(1))
assert code == 200 and f'id="{help_link.group(2)}"' in support_manual
support_api = "includes/supportutils.php?request="
original_zip = "support-AS-type-none-20261206010203.zip"
linked_zip = "support-AS-discussion-123-20261206010203.zip"
def support_list():
    status, body = request(support_api + "SupportFilesList")
    assert status == 200, (status, body[:500])
    return {row["filename"]: row for row in json.loads(body)}
def support_post(action, **fields):
    return request(support_api + action, "POST", urlencode(fields).encode(),
                   extra_headers={"X-CSRF-Token": token.group(1)})
assert original_zip in support_list()
code, body = support_post("DownloadLog", logId=original_zip)
assert code == 200 and body.startswith("PK") and "Allsky support CI" in body
code, body = support_post("ChangeGithubId", logId=original_zip, repo="AS", newId="123")
assert code == 200 and json.loads(body)["ok"] is True, (code, body)
archives = support_list()
assert original_zip not in archives and archives[linked_zip]["ID"] == "123"
code, body = support_post("DeleteLog", logId=linked_zip)
assert code == 200 and json.loads(body)["ok"] is True and linked_zip not in support_list()
assert request(support_api + "GenerateLog")[0] == 404
code, lens = request("docs/allsky_guide/hardware/lens.html")
assert code == 200 and "<var>sensor_width</var> ×" in lens and "7.86&thinsp;mm" in lens
print("Native Getting Support lists, downloads, links and removes an app-local ZIP")

code,body=request("includes/moduleutil.php?request=Modules&event=night")
assert code==200,(code,body[:500])
data=json.loads(body)
assert "publishdata" in data["available"],"Native Publish Data not offered"
entry=data["available"]["publishdata"]

# Resolve links as a browser would, stripping the Supervisor prefix only when
# passing the request to the add-on. Module Manager sets href from metadata.docs.
def load_help_page(reference, page_url, mime):
    url = urljoin(page_url, reference)
    ingress = origin + prefix
    assert url.startswith(ingress + "/native/docs/"), url
    req = urllib.request.Request(origin + url[len(ingress):], headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        content_type = response.headers.get_content_type()
        assert response.status == 200 and content_type == mime, (url, response.status, content_type, mime)
        return url, response.read().decode()


code, module_page = request("index.php?page=module")
assert code == 200
links = HelpLinks(module_page).elements
page_url = urljoin(origin + prefix + "/native/index.php", links["base"][0]["href"])
sidebar = next(a["href"] for a in links["a"] if a.get("id") == "documentation")
page_help = next(a["href"] for a in links["a"] if a.get("title") == "Help")
for href, title in [(sidebar, "Allsky Documentation"), (page_help, "Modules - Allsky Documentation"),
                    (entry["metadata"]["docs"], "Publish Data - Allsky Documentation")]:
    doc_url, markup = load_help_page(href, page_url, "text/html")
    assert "<title>" + title + "</title>" in markup, doc_url

code, chart_page = request("index.php?page=charts")
assert code == 200
chart_links = HelpLinks(chart_page).elements
chart_base = urljoin(origin + prefix + "/native/index.php", chart_links["base"][0]["href"])
chart_href = next(a["href"] for a in chart_links["a"] if a.get("title") == "Help")
doc_url, markup = load_help_page(chart_href, chart_base, "text/html")
assert doc_url == origin + prefix + "/native/docs/allsky_guide/using/charts.html", doc_url
assert "<title>Charts - Allsky Documentation</title>" in markup, doc_url
assets = HelpLinks(markup).elements
style = next(a["href"] for a in assets["link"] if a.get("rel") == "stylesheet")
script = next(a["src"] for a in assets["script"] if a.get("src","").startswith("../"))
assert load_help_page(style, doc_url, "text/css")[1]
# Lighttpd normalizes JavaScript MIME to text/javascript (RFC 9239).
script_url, script_body = load_help_page(script, doc_url, "text/javascript")
assert script_url.endswith("/glightbox.min.js") and ".GLightbox=" in script_body, script_url
manual, _ = load_help_page(sidebar, page_url, "text/html")
_, index = load_help_page("search/search_index.json", manual, "application/json")
assert any("allsky_modules/extra/publish_data" in doc["location"] for doc in json.loads(index)["docs"])
print("Native sidebar, Chart Manager, Module Manager and Publish Data help, local assets and search index verified")

assert "extradata" in entry["metadata"]["argumentdetails"]
assert entry["metadata"]["argumentdetails"]["extradata"]["type"]["select"]=="multi"
entry["enabled"]=True
entry["metadata"]["arguments"].update({"mqttEnabled":"true","hadiscovery":"true",
    "extradata":"AS_GAIN,AS_TEMPERATURE_C","mqttHost":"native-mqtt-broker",
    "mqttTopic":"allsky/ci-native","mqttusesecure":"false","mqttPort":"1883",
    "mqttUsername":"ci-allsky","mqttPassword":"ci-only-password"})
flow=dict(data["selected"])
flow["publishdata"]=entry
# Preserve the original ordering (Publish Data before saveimage).
last=flow.pop("saveimage",None)
if last is not None: flow["saveimage"]=last
payload=urlencode({"config":"night","configData":json.dumps(flow)}).encode()
code,body=request("includes/moduleutil.php?request=Modules","POST",payload,
    extra_headers={"Content-Type":"application/x-www-form-urlencoded","X-CSRF-Token":token.group(1)})
assert code==200,(code,body[:500])
code,body=request("includes/moduleutil.php?request=Modules&event=night")
assert code==200,(code,body[:500])
saved=json.loads(body)["selected"]["publishdata"]["metadata"]["arguments"]
assert saved["extradata"]=="AS_GAIN,AS_TEMPERATURE_C"
assert saved["mqttHost"]=="native-mqtt-broker"
print("Original Module Manager exposes Publish Data metadata and saves freely selected native variables")

# Exercise the exact browser Test Module POST, including persisted credentials,
# the original shell/Python flow runner, native variables and an actual broker.
import copy
import threading
import paho.mqtt.client as mqtt
test_flow={"publishdata":json.loads(body)["selected"]["publishdata"]}
test_payload={"module":"publishdata","dayNight":"day","flow":json.dumps(test_flow)}
test_headers={"Content-Type":"application/x-www-form-urlencoded","X-CSRF-Token":token.group(1)}
test_path="includes/moduleutil.php?request=TestModule"
def test_request(payload, headers=test_headers, admin=True):
    return request(test_path,"POST",urlencode(payload).encode(),admin=admin,extra_headers=headers)

code,body=request(test_path)
assert code==404 and json.loads(body)["message"]
code,body=test_request(test_payload,admin=False)
assert code==403 and json.loads(body)["message"]
code,body=test_request(test_payload,{"Content-Type":"application/x-www-form-urlencoded"})
assert code==500 and "CSRF" in json.loads(body)["message"]
for invalid in [dict(test_payload,dayNight="../../night"),
                dict(test_payload,module="../publishdata"),
                dict(test_payload,module="starcount"),
                dict(test_payload,flow="[]")]:
    code,body=test_request(invalid)
    assert code==400 and json.loads(body)["message"]
invalid_flow=copy.deepcopy(test_flow)
invalid_flow["publishdata"]["module"]="../../allsky_publishdata.py"
code,body=test_request(dict(test_payload,flow=json.dumps(invalid_flow)))
assert code==400 and json.loads(body)["message"]

subscribed=threading.Event()
received=threading.Event()
messages={}
client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id="ci-native-http-observer")
client.username_pw_set("ci-allsky","ci-only-password")
def connected(client,userdata,flags,reason,properties):
    if reason==0: client.subscribe([("allsky/ci-native",1),("homeassistant/#",1)])
def message(client,userdata,msg):
    messages[msg.topic]=json.loads(msg.payload)
    state=messages.get("allsky/ci-native",{})
    discovery=[v for k,v in messages.items() if k.startswith("homeassistant/")]
    if state.get("AS_GAIN")==101 and state.get("AS_TEMPERATURE_C")==23 and len(discovery)==2:
        received.set()
client.on_connect=connected
client.on_subscribe=lambda c,u,m,reasons,p: subscribed.set() if all(not r.is_failure for r in reasons) else None
client.on_message=message
client.connect("native-mqtt-broker",1883,30)
client.loop_start()
try:
    assert subscribed.wait(10),"Native HTTP broker subscription failed"
    for mode in ("day","night"):
        received.clear()
        messages.clear()
        code,body=test_request(dict(test_payload,dayNight=mode))
        assert code==200,("Test Module HTTP",code,body[:1500])
        result=json.loads(body)
        assert isinstance(result.get("message"),str) and result["message"].strip(),result
        assert "ci-only-password" not in body,"Credential leaked in test output"
        assert received.wait(10),("No real state and Discovery after Test Module",mode,result)
        for topic,data in messages.items():
            if topic.startswith("homeassistant/"):
                assert data["state_topic"]=="allsky/ci-native"
                assert "ci-only-password" not in json.dumps(data)
finally:
    client.disconnect()
    client.loop_stop()
print("Browser Test Module published real state and Discovery in day/night modes; access and CSRF gates verified")


# Original settings writer: native CSRF and a real persisted camera value.
code,body=request("index.php?page=configuration")
assert code==200
csrf=re.search(r'name="csrf_token" id="csrf_token" value="([^"]+)"',body)
assert csrf, "Native settings form CSRF missing"
settings_payload={"page":"configuration","save_settings":"","gain":"123","csrf_token":csrf.group(1),"XX_END_XX":""}
code,body=request("index.php?_ts=1","POST",urlencode(settings_payload).encode(),extra_headers={"Content-Type":"application/x-www-form-urlencoded"})
assert code==200 and "Fatal error" not in body,(code,body[-1500:])
# The container worker checks disk contents separately below.

# Native overlay save/read (retains actual native field structure).
code,body=request("includes/overlayutil.php?request=Config")
overlay=json.loads(body)
overlay.setdefault("metadata",{})["name"]="CI native persisted overlay"
code,body=request("includes/overlayutil.php?request=Config","POST",urlencode({"overlay[name]":"overlay-ci.json","overlay[type]":"user","config":json.dumps(overlay)}).encode(),extra_headers={"Content-Type":"application/x-www-form-urlencoded","X-CSRF-Token":token.group(1)})
assert code==200,(code,body[:500])
code,body=request("includes/overlayutil.php?request=LoadOverlay&overlay=overlay-ci.json")
assert code==200 and json.loads(body)["metadata"]["name"]=="CI native persisted overlay",(code,body[:500])

# Native Highcharts dashboard layout persistence.
layout={"ci_layout":{"title":"CI native chart","series":[]}}
code,body=request("includes/chartutil.php?request=SaveCharts","POST",json.dumps(layout).encode(),extra_headers={"Content-Type":"application/json","X-CSRF-Token":token.group(1)})
assert code==200,(code,body[:500])
code,body=request("includes/chartutil.php?request=SaveCharts")
assert code==200 and json.loads(body)==layout,(code,body[:500])

# Native controls reach the running camera supervisor; CI has no camera.
code,body=request("includes/uiutil.php?request=AllskyControl","POST",b'{"action":"stop"}',extra_headers={"Content-Type":"application/json","X-CSRF-Token":token.group(1)})
assert code==200 and json.loads(body)["ok"] is True,(code,body[:500])
code,body=request("includes/uiutil.php?request=Multiple","POST",b'[{"data":"Uptime"}]',extra_headers={"Content-Type":"application/json","X-CSRF-Token":token.group(1)})
assert code==200 and "Uptime" in json.loads(body),(code,body[:500])
code,body=request("includes/uiutil.php?request=Multiple","POST",b'[{"data":"EditorFile"}]',extra_headers={"Content-Type":"application/json","X-CSRF-Token":token.group(1)})
assert code==400
print("Native camera settings, overlay, charts and acknowledged app-local stop verified")

# Follow all links generated by the actual native Helper Tools menu.
code, landing = request("index.php?page=live_view")
assert code == 200
landing_elements = HelpLinks(landing).elements
logout_buttons = [button for button in landing_elements.get("button", []) if button.get("id") == "logout"]
assert len(logout_buttons) == 1, logout_buttons
logout = logout_buttons[0]
assert logout.get("type") == "button" and "disabled" in logout, logout
assert logout.get("aria-disabled") == "true" and logout.get("tabindex") == "-1", logout
assert not any(attribute in logout for attribute in ("href", "formaction", "onclick")), logout
for tag, attribute in (("a", "href"), ("form", "action")):
    assert not any(parse_qs(urlsplit(element.get(attribute, "")).query).get("page") == ["logout"]
                   for element in landing_elements.get(tag, [])), (tag, "Clickable Logout remains")
logout_token = next(meta["content"] for meta in landing_elements.get("meta", [])
                    if meta.get("name") == "csrf-token")
session_before_logout = session
assert request("index.php?page=logout", follow_redirect=False)[0] == 404
assert request("index.php?page=logout", "POST", urlencode({"csrf_token": logout_token}).encode(),
               extra_headers={"Content-Type": "application/x-www-form-urlencoded",
                              "X-Requested-With": ""}, follow_redirect=False)[0] == 404
assert session == session_before_logout, "Denied Logout changed the native Ingress session"
code, after_logout = request("index.php?page=live_view")
assert code == 200 and "liveview-root" in after_logout and session == session_before_logout
assert next(meta["content"] for meta in HelpLinks(after_logout).elements.get("meta", [])
            if meta.get("name") == "csrf-token") == logout_token
print("Native Logout is disabled; direct GET/POST remain denied and the Ingress session stays usable")
menu = ArchiveLinks()
menu.feed(landing)
help_pages = {}
for href in menu.links:
    query = parse_qs(urlsplit(href).query)
    if query.get("page") == ["helper"] and len(query.get("helper", [])) == 1:
        help_pages[query["helper"][0]] = href

reports = {"check_allsky": "check_allsky", "bad_images": "bad_images_info"}
comparisons = {"startrails_settings": "startrails", "stretch_settings": "image_stretch",
               "timelapse_settings": "timelapse", "constellation_overlay": "constellation_overlay"}
assert help_pages.keys() == reports.keys() | comparisons.keys(), help_pages
for helper, href in help_pages.items():
    code, body = request(urljoin(menu.base, href).removeprefix(prefix))
    assert code == 200 and "data-helper='" + helper + "'" in body, (helper, code, body[-500:])
    assert "includes/helperutils.php" in body and "</html>" in body.lower()
    endpoint = "includes/helperutils.php?helper=" + helper + "&request="
    if helper in reports:
        code, output = request(endpoint + "HelperRun")
        payload = json.loads(output)
        assert code == 200 and payload.get("ok") and payload.get("output"), (helper, code, output[:400])
        assert reports[helper] in payload["command"], (helper, payload["command"])
    else:
        assert "<input disabled " in body and "Show Command" in body, helper
        page = ArchiveLinks()
        page.feed(body)
        guide = next(url for url in page.links if url.endswith("/helper_tools/" + comparisons[helper] + ".html"))
        code, doc = request(urljoin(page.base, guide).removeprefix(prefix))
        assert code == 200 and "</html>" in doc.lower(), (helper, guide, code)
        if helper in ("startrails_settings", "stretch_settings", "timelapse_settings"):
            settings_url = next(url for url in page.links if "/docs/" in url and "#" in url)
            guide, fragment = urljoin(page.base, settings_url).split("#", 1)
            code, markup = request(guide.removeprefix(prefix))
            assert code == 200 and f'id="{fragment}"' in markup, (helper, settings_url, code)
        form = {"helper": helper, "csrf_token": token.group(1)}
        code, output = request(endpoint + "HelperCommand", "POST", urlencode(form).encode())
        assert code == 200 and json.loads(output)["command"], (helper, code, output[:400])
        if helper == "timelapse_settings":
            assert "'compare_timelapses'" in json.loads(output)["command"], output
        code, _ = request(endpoint + "HelperRun", "POST", urlencode(form).encode())
        assert code == 405, (helper, code)
        if helper == "startrails_settings":
            form["command_button_index"] = "0"
            code, output = request(endpoint + "HelperCommandRun", "POST", urlencode(form).encode())
            assert code == 200 and "get_startrails_info" in json.loads(output)["command"], (helper, code, output[:400])

code, assets = request("js/jquery-allskydirectorybrowser/jquery-allskydirectorybrowser.js")
assert code == 200 and 'endpoint: "includes/uiutil.php?request=DirectoryBrowserList"' in assets
code, body = request("includes/uiutil.php?request=DirectoryBrowserList&baseFolder=images")
assert code == 200 and any(d["name"] == "20261206" for d in json.loads(body)["directories"])
code, body = request("includes/helperutils.php?request=ImagePickerList&path=20261206")
assert code == 200 and any(f["url"].startswith(prefix + "/native/images/20261206/") for f in json.loads(body)["files"])
for route in ["index.php?page=helper&helper=missing", "index.php?page=configuration&helper=check_allsky",
              "includes/helperutils.php?request=HelperRun&helper=missing"]:
    assert request(route)[0] == 404, route
assert request("includes/uiutil.php?request=DirectoryBrowserList&baseFolder=/")[0] == 400
assert request("includes/helperutils.php?request=HelperRun&helper=bad_images", admin=False)[0] == 403
print("All six native Helper Tools links, report execution, bounded media browsing, command previews and guides verified")


# Test the actual named menu groups and the underlying pinned declarations. A new
# upstream entry must be reviewed even if a feature flag hides it in this image.
def native_menus(markup):
    menus = {}
    for title, contents in re.findall(
            r'<a\b[^>]*\bclass="submenu-toggle"[^>]*>(.*?)</a>\s*'
            r'<ul\b[^>]*\bclass="dropdown-menu"[^>]*>(.*?)</ul>', markup, re.S):
        menus[" ".join(re.sub(r"<[^>]+>", "", title).split())] = contents
    return menus


def follow_native(href):
    resolved = urljoin(prefix + "/native/", href)
    assert resolved.startswith(prefix + "/native/"), href
    code, markup = request(resolved.removeprefix(prefix))
    assert code == 200 and "Fatal error" not in markup, (href, code, markup[:300])
    return markup


def editor_config(markup):
    template = re.search(r'<template id="allsky-editor-config">(.*?)</template>', markup, re.S)
    assert template, "Missing native Editor configuration"
    return json.loads(unescape(template.group(1)))


menus = native_menus(landing)
source_menus = native_menus(Path("/opt/upstream/html/index.php").read_text())
menu_members = {
    "Settings": {"configuration", "editor"},
    "Networking": {"LAN_info", "WLAN_info", "wifi", "dhcp_conf"},
    "System": {"system", "auth_conf"},
}
managed = {
    "LAN_info": "/config/network", "WLAN_info": "/config/network",
    "wifi": "/config/network", "dhcp_conf": "/config/network", "auth_conf": "/profile",
}
enabled_pages = {}
for group, ids in menu_members.items():
    declared = set(re.findall(r"insertMenuItem\(\s*'([^']+)'", source_menus[group]))
    assert declared == ids, (group, "review changed upstream menu", declared, ids)
    items = HelpLinks(menus[group]).elements
    known_entries = {el["id"]: el for tag in ("a", "span")
                     for el in items.get(tag, []) if el.get("id")}
    assert set(known_entries) == ids - {"dhcp_conf"}, (group, known_entries.keys())
    for key, el in known_entries.items():
        if key in managed:
            assert el.get("aria-disabled") == "true" and not el.get("href"), (key, el)
            assert el.get("title"), (key, "missing reason")
        else:
            assert el.get("href") == "index.php?page=" + key, (key, el)
            enabled_pages[key] = follow_native(el["href"])
    ha_target = {"Networking": "/config/network", "System": "/profile"}.get(group)
    if ha_target:
        assert any(a.get("href") == ha_target and a.get("target") == "_top" and a.get("external") != "true"
                   for a in items["a"]), (group, "Home Assistant settings link missing")

for page, target in managed.items():
    path = "index.php?page=" + page
    html = follow_native(path)
    assert "id='ha-native-host-panel'" in html and "</html>" in html.lower(), page
    panel = html.partition("id='ha-native-host-panel'")[2].split("</div></div>", 1)[0]
    links = HelpLinks(panel).elements.get("a", [])
    assert any(a.get("href") == target and a.get("target") == "_top" and a.get("external") != "true" for a in links), (page, target)
    assert request(path, "POST", urlencode({"page": page, "ci_noop": "1"}).encode())[0] == 405
    assert request(path, admin=False)[0] == 403, page

system = enabled_pages["system"]
assert "ha-native-host-panel" in system and "Capture state" in system and "Archive filesystem" in system
assert "Allsky version" in system and "Configured camera" in system
for caption in ("Reboot Pi", "Shut down Pi"):
    assert re.search(r"<button\b[^>]*\bdisabled[^>]*>" + caption + r"</button>", system), caption
system_elements = HelpLinks(system).elements
assert any(a.get("href") == "/config/system" and a.get("target") == "_top" and a.get("external") != "true" for a in system_elements["a"])
assert request("index.php?page=system", "POST", b"ci_noop=1")[0] == 405
print("Native Settings/System/Networking menu, app status and HA-managed deep links verified")

editor = enabled_pages["editor"]
config = editor_config(editor)
assert config["initialKey"] == "monitorable_logs" and config["initialSchema"]
elements = HelpLinks(editor).elements
assets = [el[attr] for tag, attr in (("script", "src"), ("link", "href"))
          for el in elements.get(tag, []) if el.get(attr)]
for asset in ("lib/codeMirror/codemirror.js", "lib/codeMirror/codemirror.css",
              "js/jedison/dist/umd/jedison.umd.js", "js/editor.js"):
    match = next(link for link in assets if urlsplit(link).path.endswith("/" + asset)
                 or urlsplit(link).path == asset)
    assert len(follow_native(match)) > 100, asset
editor_help = next(a["href"] for a in elements["a"] if a.get("title") == "Help")
assert urlsplit(editor_help).path.endswith("docs/allsky_guide/settings/website.html")
assert "</html>" in follow_native(editor_help).lower()
editor_api = "includes/uiutil.php?request=EditorFile"
code, body = request(editor_api + "s")
assert code == 200 and [f["key"] for f in json.loads(body)["files"]] == ["monitorable_logs"], (code, body[:500])
code, body = request(editor_api + "&key=monitorable_logs")
assert code == 200 and json.loads(json.loads(body)["content"]) == json.loads(config["initialContent"])
assert request(editor_api + "&key=unavailable_file")[0] == 400
assert request("includes/save_file.php", "POST", b"ci_noop=1")[0] in (403, 404)

def save_editor(key, content, csrf=True, admin=True):
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    if csrf:
        headers["X-CSRF-Token"] = token.group(1)
    return request(editor_api, "POST", urlencode({"key": key, "content": content}).encode(),
                   admin=admin, extra_headers=headers)

updated_logs = {"logs": [{"id": "allsky", "description": "CI camera log",
                          "location": "/var/log/allsky.log", "default": True}]}
serialized = json.dumps(updated_logs)
assert save_editor("monitorable_logs", serialized, csrf=False)[0] in (403, 500)
assert save_editor("monitorable_logs", serialized, admin=False)[0] == 403
assert save_editor("monitorable_logs", "{")[0] == 400
assert save_editor("unavailable_file", serialized)[0] == 400
invalid_log = {"logs": [{**updated_logs["logs"][0], "location": "/tmp/other.log"}]}
assert save_editor("monitorable_logs", json.dumps(invalid_log))[0] == 400
code, body = save_editor("monitorable_logs", serialized)
assert code == 200 and json.loads(body)["ok"], (code, body[:400])
assert json.loads(editor_config(follow_native("index.php?page=editor"))["initialContent"]) == updated_logs
print("Original Allsky Editor assets, schema, authenticated file save and persisted reload verified")
