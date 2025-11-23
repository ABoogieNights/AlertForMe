import requests
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import os
import json

# Load environment variables from .env
load_dotenv()

FROM_EMAIL = os.getenv("FROM_EMAIL")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
TO_EMAIL1 = os.getenv("TO_EMAIL1")
TO_EMAIL2 = os.getenv("TO_EMAIL2")
TARGET_EMAILS = [email for email in [TO_EMAIL1, TO_EMAIL2] if email]

url = "https://chintai.r6.ur-net.go.jp/chintai/api/bukken/detail/detail_bukken_room/"
kawasaki_rooms = [410, 401, 400, 405, 383, 307, 412, 420, 402, 406, 350, 419, 298, 387, 338]
tokyo_rooms = []
list_of_target_rooms = kawasaki_rooms + tokyo_rooms

headers = {
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Origin": "https://www.ur-net.go.jp",
    "Referer": "https://www.ur-net.go.jp/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
}

STORAGE_FILE = "storage.json"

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

def get_response(target_list: list):
    updates = []  # only new/changed info
    storage = load_storage()

    for danchi_id in target_list:
        payload = {
            "rent_low": "",
            "rent_high": "",
            "floorspace_low": "",
            "floorspace_high": "",
            "shisya": "40",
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
            print(f"Danchi {danchi_id} - Request failed with status code:", response.status_code)
            continue

        try:
            data = response.json()
            if not data:
                print(f"Danchi {danchi_id} - No data returned")
                continue

            selected_data = data[0]
            renovated = "NO_RENOVATED"
            if "design" in selected_data:
                designs = selected_data.get("design", [])
                has_renovation = any(d.get("デザイン_HTML") == "renovation" for d in designs)
                renovated = "YES_RENOVATED" if has_renovation else "NO_RENOVATED"

            new_info = {
                "renovated": renovated,
                "roomCount": selected_data.get("allCount", "0"),
                "danchi": selected_data.get("danchi", ""),
                "madori": selected_data.get("type", ""),
                "totalRent": f"{selected_data.get('rent', '0円')} + {selected_data.get('commonfee', '0円')}",
                "link": "https://www.ur-net.go.jp/" + selected_data.get("roomDetailLink", "")
            }

            # Check if new_info is different from stored
            prev_info = storage.get(str(danchi_id), {})
            if new_info != prev_info:
                updates.append(f"Danchi {danchi_id} update: {new_info}")
                storage[str(danchi_id)] = new_info  # update storage

        except Exception as e:
            print(f"Danchi {danchi_id} - Error parsing JSON:", e)

    # Save updated storage
    save_storage(storage)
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
    updates = get_response(list_of_target_rooms)
    if updates:
        send_email(
            subject="Automated: UR house updates",
            body="\n".join(updates),
            recipients=TARGET_EMAILS
        )
    else:
        print("No updates. No email sent.")

if __name__ == "__main__":
    main()
