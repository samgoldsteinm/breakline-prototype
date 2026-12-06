# Creates the game's Game Center achievements in App Store Connect (user, 5 December 2026), from awards.json (a copy of
# Assets/Breakline/Resources/Data/awards.json). Runs on GitHub (Tools/ios/achievements.yml) with the App Store Connect
# key from the repo Secrets; never with a key file in the project. Safe to run again: what is already there is skipped.
# Each achievement gets an English name and words, and a 1024 x 1024 picture drawn here.
import io, json, os, sys, time, urllib.error, urllib.request

import jwt
from PIL import Image, ImageDraw, ImageFont

API = "https://api.appstoreconnect.apple.com/v1/"
BUNDLE = os.environ.get("BUNDLE_ID", "com.breaklinegame.prototype")
PREFIX = "breakline."  # View/Awards.cs: Award.Apple
KEY = os.environ["ASC_KEY_P8"]
token, token_at = None, 0


def auth():
    global token, token_at
    if token is None or time.time() - token_at > 600:
        token_at = time.time()
        token = jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": int(token_at), "exp": int(token_at) + 1100, "aud": "appstoreconnect-v1"},
                           KEY, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})
    return token


def call(method, path, body=None, ok404=False):
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Authorization": "Bearer " + auth(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            t = r.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")
        if ok404 and e.code == 404:
            return None
        print(f"!! {method} {path}: {e.code} {text[:1500]}")
        raise


def all_pages(path):
    out = []
    while path:
        j = call("GET", path)
        out += j.get("data", [])
        path = j.get("links", {}).get("next")
    return out


GROUPS = {"Matches": (255, 59, 78), "How you win": (255, 120, 60), "Arcade": (255, 201, 58), "Trials": (120, 200, 255),
          "Survival": (140, 230, 140), "Modes": (190, 140, 255), "Fighters": (255, 150, 200), "Online": (143, 240, 224), "Extras": (200, 200, 210)}


def font(size):
    for f in ("/System/Library/Fonts/Supplemental/Arial Black.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size=size)


def picture(a):
    """A badge: the group's colour, a ring, the award's mark, the game's name."""
    n = 1024
    c = GROUPS.get(a["group"], (255, 59, 78))
    im = Image.new("RGB", (n, n), (14, 10, 20))
    d = ImageDraw.Draw(im)
    for r in range(470, 0, -6):  # a soft glow towards the middle
        k = 1 - r / 470
        d.ellipse([n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r], fill=tuple(int(14 + (v * 0.35 - 14) * k) for v in c))
    d.ellipse([92, 92, n - 92, n - 92], outline=c, width=36)
    d.ellipse([150, 150, n - 150, n - 150], outline=tuple(int(v * 0.5) for v in c), width=8)
    mark = a["mark"]
    size = 360 if len(mark) <= 2 else 270 if len(mark) == 3 else 200
    f = font(size)
    d.text((n / 2, n / 2 - 10), mark, font=f, fill=(255, 255, 255), anchor="mm")
    d.text((n / 2, n - 250), "BREAKLINE", font=font(64), fill=c, anchor="mm")
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def upload_picture(loc_id, a):
    have = call("GET", f"gameCenterAchievementLocalizations/{loc_id}/gameCenterAchievementImage", ok404=True)
    if have and have.get("data"):
        st = (have["data"]["attributes"].get("assetDeliveryState") or {}).get("state")
        if st not in ("AWAITING_UPLOAD", "FAILED"):
            return "picture already there"
        call("DELETE", f"gameCenterAchievementImages/{have['data']['id']}")
    png = picture(a)
    name = a["id"] + ".png"
    j = call("POST", "gameCenterAchievementImages", {"data": {"type": "gameCenterAchievementImages",
             "attributes": {"fileSize": len(png), "fileName": name},
             "relationships": {"gameCenterAchievementLocalization": {"data": {"type": "gameCenterAchievementLocalizations", "id": loc_id}}}}})
    img = j["data"]
    for op in img["attributes"]["uploadOperations"]:
        part = png[op["offset"]:op["offset"] + op["length"]]
        req = urllib.request.Request(op["url"], data=part, method=op["method"], headers={h["name"]: h["value"] for h in op.get("requestHeaders", [])})
        urllib.request.urlopen(req).read()
    call("PATCH", f"gameCenterAchievementImages/{img['id']}", {"data": {"type": "gameCenterAchievementImages", "id": img["id"], "attributes": {"uploaded": True}}})
    return "picture uploaded"


def main():
    awards = json.load(open(sys.argv[1], encoding="utf-8"))
    apps = call("GET", f"apps?filter[bundleId]={BUNDLE}")["data"]
    if not apps:
        sys.exit(f"No app with bundle ID {BUNDLE}")
    app = apps[0]["id"]
    print("App found")
    det = call("GET", f"apps/{app}/gameCenterDetail", ok404=True)
    if det and det.get("data"):
        gcd = det["data"]["id"]
        print("Game Center is already on for the app")
    else:
        gcd = call("POST", "gameCenterDetails", {"data": {"type": "gameCenterDetails", "relationships": {"app": {"data": {"type": "apps", "id": app}}}}})["data"]["id"]
        print("Game Center turned on for the app")
    have = {x["attributes"]["vendorIdentifier"]: x["id"] for x in all_pages(f"gameCenterDetails/{gcd}/gameCenterAchievements?limit=200")}
    print(f"{len(have)} achievements there already")
    made = 0
    for a in awards:
        vid = PREFIX + a["id"]
        if vid in have:
            ach = have[vid]
        else:
            ach = call("POST", "gameCenterAchievements", {"data": {"type": "gameCenterAchievements",
                       "attributes": {"referenceName": a["name"], "vendorIdentifier": vid, "points": a["points"], "showBeforeEarned": True, "repeatable": False},
                       "relationships": {"gameCenterDetail": {"data": {"type": "gameCenterDetails", "id": gcd}}}}})["data"]["id"]
            made += 1
        locs = all_pages(f"gameCenterAchievements/{ach}/localizations?limit=50")
        loc = next((l["id"] for l in locs if l["attributes"]["locale"] == "en-US"), None)
        if loc is None:
            loc = call("POST", "gameCenterAchievementLocalizations", {"data": {"type": "gameCenterAchievementLocalizations",
                       "attributes": {"locale": "en-US", "name": a["name"], "beforeEarnedDescription": a["about"], "afterEarnedDescription": "Done: " + a["about"][0].lower() + a["about"][1:]},
                       "relationships": {"gameCenterAchievement": {"data": {"type": "gameCenterAchievements", "id": ach}}}}})["data"]["id"]
        print(f"{vid}: {a['points']} points, words in, {upload_picture(loc, a)}")
    total = len(all_pages(f"gameCenterDetails/{gcd}/gameCenterAchievements?limit=200"))
    print(f"Made {made} new; {total} achievements in App Store Connect now")


if __name__ == "__main__":
    main()
