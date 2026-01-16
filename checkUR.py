#!/bin/env python3
import requests
import smtplib
from email.mime.text import MIMEText 
from email.mime.multipart import MIMEMultipart 
from dotenv import load_dotenv
import os
import json
from bs4 import BeautifulSoup
import re

# Load environment variables from .env
load_dotenv()

FROM_EMAIL = os.getenv("FROM_EMAIL")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
TO_EMAIL1 = os.getenv("TO_EMAIL1")
TO_EMAIL2 = os.getenv("TO_EMAIL2")
TARGET_EMAILS = [email for email in [TO_EMAIL1, TO_EMAIL2] if email]

url = "https://chintai.r6.ur-net.go.jp/chintai/api/bukken/detail/detail_bukken_room/"
# TODO: need to fix problem of same number causing json file looping.
#kanagawa_rooms = [410, 401, 400, 405, 383, 307, 412, 420, 402, 406, 350, 419, 298, 387, 338]
tadded_rooms = [597, 514, 627, 417, 630, 659, 621, 644, 593, 213, 367, 406, 540, 636, 599, 696, 135, 338, 552, 723, 252, 129, 242, 413, 549, 338, 632, 102, 427, 385, 496, 505, 197, 484, 433, 474, 509, 272]
kadded_rooms = [262, 129, 130, 168, 204, 326, 227, 358, 376, 224, 225, 269, 307, 334, 264, 342, 260, 219, 248, 302, 266, 310, 241, 265, 419, 184, 368, 386, 251, 232]
kanagawa_rooms = [340, 151, 177, 395, 360, 309, 319, 352, 379, 425, 133, 278, 274, 136, 388, "093", 137, 286, 422, 400, 175, 246, 205, 148, 410, 401, 400, 405, 307, 412, 420, 402, 406, 350, 419, 298, 387, 338]
kanagawa_rooms += kadded_rooms
tokyo_rooms = [517, 382, 569, 492, 402, 522, 559, 500, 544, 554, 548, 464, 563, 320, 381, 364, 534, 320, 327, 310, 251, 356, 241, 238, 166, 346, 282, 396, 254, 164, 270, 445, 501, '031', 402, 490, 492, 399, 206, 207, 383, 440, 329]
tokyo_rooms += tadded_rooms
#list_of_target_rooms = kanagawa_rooms + tokyo_rooms

headers = {
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Origin": "https://www.ur-net.go.jp",
    "Referer": "https://www.ur-net.go.jp/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
}

STORAGE_FILE = "storage.json"
CURRENT_VACANCIES = []

# Load previous data
def load_storage(storage_file=STORAGE_FILE):
    if os.path.exists(storage_file):
        with open(storage_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

# Save new data
def save_storage(data):
    with open(STORAGE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_station(region_num: int, given_id: int):
    region_name = "kanagawa" if region_num == 40 else "tokyo" 
    
    page_url = f"https://www.ur-net.go.jp/chintai/kanto/{region_name}/{region_num}_{given_id}0.html"
    res = requests.get(page_url)
    res.encoding = res.apparent_encoding # "shift_jis"

    if res.status_code != 200:
        print("ERROR! Could not get response")
        return [], ""

    soup = BeautifulSoup(res.text, "html.parser")
    stations = []

    bracket_pattern = r"「(.*?)」"

    # Find the row with <th> containing "交通"
    for row in soup.find_all("tr"):
        th = row.find("th")
        if th and "交通" in th.get_text():
            for li in row.find_all("li"):
                raw = li.get_text(strip=True)

                # Extract station name and access details
                match = re.match(r"(.+?駅)(.*)", raw)
                # bracket_match = re.match(bracket_match,)s
                if match:
                    station_name = match.group(1).replace("駅", "")
                    access = match.group(2).strip()
                    bracket_match = re.search(r"「(.*?)」", raw)
                    bracket_info = bracket_match.group(1) if bracket_match else ""
                else:
                    station_name = raw
                    access = ""

                stations.append({
                    "station_long": station_name,
                    "access": access,
                    "station_map": bracket_info
                })
            break

    # If stations found, build a Maps search URL for the first one
    map_url = ""
    if stations:
        first = stations[0]

        # Prefer bracket_info ("station_map"), fallback to station name
        search_target = first["station_map"] if first["station_map"] else first["station_long"]

        map_url = f"https://www.google.com/maps/search/{search_target}駅/"
    else:
        # fallback in case no stations found
        map_url = "https://www.google.com/maps/search/"


    return stations, map_url

def format_storage_summary(storage: dict) -> str:
    lines = []
    for danchi_id, info in sorted(storage.items(), key=lambda x: int(x[0])):
        room_count = info.get("roomCount", "0")
        link = info.get("link", "")
        station_link = info.get(" map: ", "")
        lines.append(
            f'building: {danchi_id} ({link}) station: ({station_link}) room# {room_count}\n'
        )
    return "\n".join(lines)


def get_response(target_num: int, target_list: list):
    global CURRENT_VACANCIES;
    updates = []  # only new/changed info
    storage = load_storage()
    total_count = len(target_list)

    for index, danchi_id in enumerate(target_list):
        payload = {
            "rent_low": "",
            "rent_high": "",
            "floorspace_low": "",
            "floorspace_high": "",
            "shisya": str(target_num),
            "danchi": str(danchi_id),
            "shikibetu": "0",
            "newBukkenRoom": "",
            "orderByField": "0",
            "orderBySort": "0",
            "pageIndex": "0",
            "sp": ""
        }

        response = requests.post(url, data=payload, headers=headers)
        if response.status_code != 200:
            print(f"{index}/{total_count} Danchi {danchi_id} - Request failed with status code:", response.status_code)
            continue

        try:
            data = response.json()
            if not data:
                print(f"{index}/{total_count} Danchi {danchi_id} - No vacancies.")
                continue
            selected_data = data[0]
            renovated = "NO_RENOVATED"
            if "design" in selected_data:
                designs = selected_data.get("design", [])
                has_renovation = any(d.get("デザイン_HTML") == "renovation" for d in designs)
                renovated = "YES_RENOVATED" if has_renovation else "NO_RENOVATED"
            _, station_url = get_station(target_num, danchi_id)

            new_info = {
                "renovated": renovated,
                "roomCount": selected_data.get("allCount", "0"),
                "danchi": selected_data.get("danchi", ""),
                "madori": selected_data.get("type", ""),
                "totalRent": f"{selected_data.get('rent', '0円')} + {selected_data.get('commonfee', '0円')}",
                "link": "https://www.ur-net.go.jp/" + selected_data.get("roomDetailLink", ""),
                " map: ": station_url
            }

            # Check if new_info is different from stored
            prev_info = storage.get(str(danchi_id), {})
            if new_info != prev_info:
                print(f"{index}/{total_count} Updated Danchi{danchi_id} with new info!")
                updates.append(f"Danchi {danchi_id} update: {new_info}")
                storage[str(danchi_id)] = new_info  # update storage
            else:
                print(f"{index}/{total_count} Danchi{danchi_id} NO new info! Not updated.")

        except Exception as e:
            print(f"{index}/{total_count} Danchi {danchi_id} - Error parsing JSON:", e)

    # Save updated storage
    save_storage(storage)
    CURRENT_VACANCIES = storage;
    return updates

def send_email(subject: str, body: str, recipients: list):
    if not recipients or not body:
        print("No recipients or no updates. Email not sent.")
        return

    msg = MIMEMultipart()
    msg['From'] = FROM_EMAIL
    msg['To'] = ", ".join(recipients)
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(FROM_EMAIL, EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        print(f"Email sent to {', '.join(recipients)}")
    except Exception as e:
        print(f"Failed to send email: {e}")

def main():
    updates_kanagawa = get_response(40, kanagawa_rooms)
    updates_tokyo = get_response(20, tokyo_rooms)
    updates = updates_kanagawa + updates_tokyo
<<<<<<< HEAD

=======
    print(CURRENT_VACANCIES)
>>>>>>> refs/remotes/origin/checkURHouse
    if updates:
        storage = load_storage()
        summary = format_storage_summary(storage)

        email_body = (
            "=== New Updates ===\n"
            + "\n".join(updates)
            + "\n\n=== Current Vacancy Summary ===\n"
            + summary
        )
        print(email_body)
        send_email(
            subject="Automated: UR house updates",
<<<<<<< HEAD
            body=email_body,
=======
            body="\n".join(updates).join(CURRENT_VACANCIES),
>>>>>>> refs/remotes/origin/checkURHouse
            recipients=TARGET_EMAILS
        )
    else:
        print("No updates. No email sent.")
        
if __name__ == "__main__":
    main()
