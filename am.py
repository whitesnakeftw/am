import json
import binascii
import re
import requests
import traceback
import os
from utils import hex_to_oct_keys, fix_time, base64decode, TIMES_DICT
from dotenv import load_dotenv

load_dotenv()

HOME_URL = "https://test34344.herokuapp.com/filter.php"
PASSWORD = os.getenv("MK_PW")
DEVICE_ID = "2K1WPN"
VERSION = "2.0.0"
MK_USER_AGENT = f"MandraKodi2@@{VERSION}@@{PASSWORD}@@{DEVICE_ID}"
HEADERS = {"User-Agent": MK_USER_AGENT, "X-Forwarded-For": "89.119.255.255"}


def fix_api_url(url: str) -> str:
    return url.replace('filter.php', 'filter_new.php')


def getAmChannelsDict() -> dict:
    try:
        home_dict = requests.get(fix_api_url(HOME_URL), headers=HEADERS).json()
        sport_url = next((i for i in home_dict["items"] if i["info"].lower() == 'sport'))["externallink"]
        sport_dict = requests.get(fix_api_url(sport_url), headers=HEADERS).json()
        last_minute_url = next((i for i in sport_dict["items"] if i["info"].lower() == 'last minute'))["externallink"]
        last_minute_dict = requests.get(fix_api_url(last_minute_url), headers=HEADERS).json()
        print('DEBUG:\n', last_minute_dict)
        return last_minute_dict
    except Exception as e:
        print(f'(am) {e.__class__.__module__}.{e.__class__.__name__}: {e}')
        traceback.print_exc()
        return []


def isStringBase64(s: str) -> bool:
    try:
        base64decode(s)
        return True
    except (binascii.Error, UnicodeDecodeError):
        return False


def clean_item(item: dict) -> dict:
    headers = None
    manifest_reference = item["myresolve"].rsplit("@@")[1].rsplit("|")[0]
    try:
        resolve = base64decode(manifest_reference)
    except (binascii.Error, UnicodeDecodeError):
        resolve = manifest_reference

    manifest_url = resolve.rsplit("|")[0].strip()

    if "|" in item["myresolve"]:
        kid_key_pair = item["myresolve"].rsplit("|")[1].strip()
    elif "|" in resolve:
        resolve_parts = resolve.split("|")
        kid_key_pair = resolve_parts[1].strip()
        if isStringBase64(kid_key_pair):
            kid_key_pair = base64decode(kid_key_pair)
        if len(resolve_parts) > 2:
            headers = f'User-Agent={resolve_parts[2].strip()}'
    if '=' in kid_key_pair:
        headers = kid_key_pair
        kid_key_pair = ""
    if ',' in kid_key_pair:
        kid_key_pair = hex_to_oct_keys(kid_key_pair)
    if len(kid_key_pair) < 64 or re.search(r'^0+:0+$', kid_key_pair):
        kid_key_pair = ""

    title = re.sub(r'(\d{2}:\d{2}).+\| ?(.+-.+)', r'\1 \2', item["title"])  # Remove string before pipe
    title = "[AM] " + re.sub(r"\[/?[A-Z]+[^\]]*\]", "", title, flags=re.IGNORECASE)
    title = re.sub(r' ?\([^)(]+\)', '', title).strip()
    if not any(time in title for time in list(dict.fromkeys(TIMES_DICT.values()))):
        title = fix_time(title)
    if any(s in manifest_url for s in ('.dazn.', '.daznedge.', '.indazn.')):
        title += ' [DAZN]'
    elif '_dazn_' in manifest_url:
        title += ' [DAZN-CH]'
    elif '_spalk_' in manifest_url:
        title += ' [SKY-CH]'
    elif '_blue_' in manifest_url:
        title += ' [BLUE SPORT]'

    item["title"] = title
    item["manifest_url"] = manifest_url
    item["kid_key_pair"] = kid_key_pair
    if headers:
        item["headers"] = headers
    del item["myresolve"]
    del item["thumbnail"]
    del item["fanart"]
    del item["info"]
    return item


def filter_items(channels_dict: dict) -> list[dict]:
    filtered_items = []
    for item in channels_dict["items"]:
        if "myresolve" in item:
            if "amstaff@@" in item["myresolve"] or any(x in item["myresolve"] for x in [".m3u8", ".mpd", ".livx"]):
                # Avoid linear channels
                if 'CH 0' in item["title"]:
                    break
                filtered_items.append(clean_item(item))
        # elif 'volley' in item["info"].lower():
        #     continue
    # sorted_by_time = sorted(filtered_items, key=lambda x: extract_time(x["title"]))
    return filtered_items


if __name__ == "__main__":
    channels_dict = getAmChannelsDict()
    filtered_items = filter_items(channels_dict)
    print(json.dumps(filtered_items, indent=4))
    print(f"✅ Found {len(filtered_items)} channels from AM.")
