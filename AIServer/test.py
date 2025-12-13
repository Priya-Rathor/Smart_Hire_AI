import requests
from concurrent.futures import ThreadPoolExecutor

def upload(file):
    return requests.post(
        "http://127.0.0.1:8000/upload_resume/",
        files={"file": open(file, "rb")}
    ).json()

files = ["D:\Priya_Rathor_Resume.pdf"]

with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(upload, files))

print(results)
